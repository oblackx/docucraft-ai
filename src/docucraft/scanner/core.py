"""Codebase scanner for DocuCraft AI."""

import fnmatch
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

from docucraft.config import settings


@dataclass
class FileInfo:
    """Information about a scanned file."""

    path: Path
    relative_path: str
    size_bytes: int
    extension: str
    language: str | None = None
    content: str | None = None
    lines_of_code: int = 0


@dataclass
class DependencyFile:
    """Represents a dependency configuration file."""

    path: Path
    relative_path: str
    type: str  # requirements.txt, package.json, composer.json, pyproject.toml, etc.
    content: str
    dependencies: dict[str, str] = field(default_factory=dict)


@dataclass
class ScanResult:
    """Result of a codebase scan."""

    project_root: Path
    files: list[FileInfo] = field(default_factory=list)
    dependency_files: list[DependencyFile] = field(default_factory=list)
    total_files: int = 0
    total_lines: int = 0
    languages: dict[str, int] = field(default_factory=dict)
    directory_structure: str = ""

    def get_language_stats(self) -> dict[str, int]:
        """Get lines of code per language."""
        stats = {}
        for file in self.files:
            if file.language:
                stats[file.language] = stats.get(file.language, 0) + file.lines_of_code
        return stats


class CodebaseScanner:
    """Scans a codebase directory and extracts structure, files, and dependencies."""

    LANGUAGE_MAP = {
        ".py": "Python",
        ".js": "JavaScript",
        ".ts": "TypeScript",
        ".tsx": "TSX",
        ".jsx": "JSX",
        ".java": "Java",
        ".php": "PHP",
        ".go": "Go",
        ".rs": "Rust",
        ".cpp": "C++",
        ".cc": "C++",
        ".cxx": "C++",
        ".c": "C",
        ".h": "C/C++ Header",
        ".hpp": "C++ Header",
        ".cs": "C#",
        ".rb": "Ruby",
        ".swift": "Swift",
        ".kt": "Kotlin",
        ".scala": "Scala",
        ".clj": "Clojure",
        ".html": "HTML",
        ".css": "CSS",
        ".scss": "SCSS",
        ".json": "JSON",
        ".yaml": "YAML",
        ".yml": "YAML",
        ".toml": "TOML",
        ".ini": "INI",
        ".cfg": "Config",
        ".conf": "Config",
        ".md": "Markdown",
        ".rst": "reStructuredText",
        ".txt": "Text",
        ".sql": "SQL",
        ".sh": "Shell",
        ".bash": "Bash",
        ".zsh": "Zsh",
        ".fish": "Fish",
        ".dockerfile": "Dockerfile",
        ".dockerignore": "Dockerignore",
        ".gitignore": "Gitignore",
        ".env.example": "Env Example",
    }

    DEPENDENCY_FILES = {
        "requirements.txt": "pip",
        "requirements-dev.txt": "pip",
        "requirements-test.txt": "pip",
        "pyproject.toml": "poetry/uv",
        "setup.py": "setuptools",
        "setup.cfg": "setuptools",
        "package.json": "npm/yarn/pnpm",
        "package-lock.json": "npm",
        "yarn.lock": "yarn",
        "pnpm-lock.yaml": "pnpm",
        "composer.json": "composer",
        "composer.lock": "composer",
        "go.mod": "go modules",
        "go.sum": "go modules",
        "Cargo.toml": "cargo",
        "Cargo.lock": "cargo",
        "pom.xml": "maven",
        "build.gradle": "gradle",
        "build.gradle.kts": "gradle",
        "settings.gradle": "gradle",
        "Gemfile": "bundler",
        "Gemfile.lock": "bundler",
        "mix.exs": "mix",
        "package.swift": "swift package manager",
    }

    def __init__(self, root_path: Path | None = None):
        self.root_path = root_path or settings.project_root
        self.scanner_settings = settings.scanner

    def _should_exclude_dir(self, dir_name: str) -> bool:
        """Check if a directory should be excluded from scanning."""
        return dir_name in self.scanner_settings.excluded_dirs

    def _should_exclude_file(self, file_name: str) -> bool:
        """Check if a file should be excluded from scanning."""
        for pattern in self.scanner_settings.excluded_files:
            if fnmatch.fnmatch(file_name, pattern):
                return True
        return False

    def _is_supported_extension(self, file_name: str) -> bool:
        """Check if a file has a supported extension."""
        for ext in self.scanner_settings.supported_extensions:
            if file_name.endswith(ext):
                return True
        return False

    def _get_language(self, file_name: str) -> str | None:
        """Get the programming language for a file based on extension."""
        for ext, lang in self.LANGUAGE_MAP.items():
            if file_name.endswith(ext):
                return lang
        return None

    def _read_file_safely(self, file_path: Path) -> str | None:
        """Read file content safely, handling encoding issues."""
        try:
            if file_path.stat().st_size > self.scanner_settings.max_file_size_kb * 1024:
                return None
            return file_path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError, PermissionError):
            return None

    def _count_lines_of_code(self, content: str) -> int:
        """Count non-empty, non-comment lines of code (simplified)."""
        lines = content.splitlines()
        code_lines = 0
        in_block_comment = False

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            # Handle block comments (simplified)
            if stripped.startswith("/*") or stripped.startswith('"""') or stripped.startswith("'''"):
                in_block_comment = True
                continue
            if in_block_comment:
                if stripped.endswith("*/") or stripped.endswith('"""') or stripped.endswith("'''"):
                    in_block_comment = False
                continue
            # Skip single-line comments
            if stripped.startswith("//") or stripped.startswith("#") or stripped.startswith("--"):
                continue
            code_lines += 1

        return code_lines

    def _parse_dependencies(self, dep_file: DependencyFile) -> dict[str, str]:
        """Parse dependencies from a dependency file (simplified)."""
        deps = {}
        content = dep_file.content
        dep_type = dep_file.type

        try:
            if dep_type in ("pip", "poetry/uv"):
                # Simple requirements.txt parsing
                for line in content.splitlines():
                    line = line.strip()
                    if line and not line.startswith("#"):
                        # Handle package==version, package>=version, etc.
                        for sep in ["==", ">=", "<=", "~=", "!=", ">", "<"]:
                            if sep in line:
                                name, version = line.split(sep, 1)
                                deps[name.strip()] = version.strip()
                                break
                        else:
                            deps[line] = "*"
            elif dep_type == "npm/yarn/pnpm":
                import json
                data = json.loads(content)
                for dep_dict in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                    if dep_dict in data:
                        deps.update(data[dep_dict])
            elif dep_type == "composer":
                import json
                data = json.loads(content)
                for dep_dict in ("require", "require-dev"):
                    if dep_dict in data:
                        deps.update(data[dep_dict])
            elif dep_type == "cargo":
                import tomllib
                data = tomllib.loads(content)
                if "dependencies" in data:
                    for name, spec in data["dependencies"].items():
                        if isinstance(spec, str):
                            deps[name] = spec
                        elif isinstance(spec, dict) and "version" in spec:
                            deps[name] = spec["version"]
        except Exception:
            pass  # Silently fail on parsing errors

        return deps

    def scan(self) -> ScanResult:
        """Scan the codebase and return a ScanResult."""
        result = ScanResult(project_root=self.root_path)
        dirs_to_show: list[str] = []

        for root, dirs, files in os.walk(self.root_path):
            # Filter out excluded directories in-place
            dirs[:] = [d for d in dirs if not self._should_exclude_dir(d)]

            # Build relative path for directory structure
            rel_root = Path(root).relative_to(self.root_path)
            if rel_root != Path("."):
                depth = len(rel_root.parts)
                indent = "  " * depth
                dirs_to_show.append(f"{indent}{rel_root.name}/")

            for file_name in files:
                if self._should_exclude_file(file_name):
                    continue
                if not self._is_supported_extension(file_name):
                    continue

                file_path = Path(root) / file_name
                rel_path = file_path.relative_to(self.root_path)

                content = self._read_file_safely(file_path)
                if content is None:
                    continue

                language = self._get_language(file_name)
                lines = self._count_lines_of_code(content)

                file_info = FileInfo(
                    path=file_path,
                    relative_path=str(rel_path),
                    size_bytes=file_path.stat().st_size,
                    extension=file_path.suffix,
                    language=language,
                    content=content,
                    lines_of_code=lines,
                )
                result.files.append(file_info)

                if language:
                    result.languages[language] = result.languages.get(language, 0) + 1

                # Check for dependency files
                if file_name in self.DEPENDENCY_FILES:
                    dep_file = DependencyFile(
                        path=file_path,
                        relative_path=str(rel_path),
                        type=self.DEPENDENCY_FILES[file_name],
                        content=content,
                    )
                    dep_file.dependencies = self._parse_dependencies(dep_file)
                    result.dependency_files.append(dep_file)

        result.total_files = len(result.files)
        result.total_lines = sum(f.lines_of_code for f in result.files)
        result.directory_structure = "\n".join(dirs_to_show) if dirs_to_show else "  (empty or all excluded)"

        return result


def scan_codebase(root_path: Path | None = None) -> ScanResult:
    """Convenience function to scan a codebase."""
    scanner = CodebaseScanner(root_path)
    return scanner.scan()