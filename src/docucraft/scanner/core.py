"""Codebase scanner for DocuCraft AI."""

import fnmatch
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar

import tomllib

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
    total_bytes: int = 0
    languages: dict[str, int] = field(default_factory=dict)
    directory_structure: str = ""
    truncated: bool = False

    def get_language_stats(self) -> dict[str, int]:
        """Get lines of code per language."""
        stats: dict[str, int] = {}
        for file in self.files:
            if file.language:
                stats[file.language] = stats.get(file.language, 0) + file.lines_of_code
        return stats


class CodebaseScanner:
    """Scans a codebase directory and extracts structure, files, and dependencies."""

    LANGUAGE_MAP: ClassVar[dict[str, str]] = {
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

    DEPENDENCY_FILES: ClassVar[dict[str, str]] = {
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
        # Case-insensitive lookup so e.g. "Package.swift" matches on Linux.
        self._dep_files_lookup = {
            name.lower(): dtype for name, dtype in self.DEPENDENCY_FILES.items()
        }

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
        # Accept these exact names without admitting unrelated .lock or .sum files.
        if file_name.lower() in {"cargo.lock", "go.sum"}:
            return True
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
            if (
                stripped.startswith("/*")
                or stripped.startswith('"""')
                or stripped.startswith("'''")
            ):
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
        deps: dict[str, str] = {}
        content = dep_file.content
        dep_type = dep_file.type

        try:
            if dep_type == "pip":
                self._parse_pip_requirements(content, deps)
            elif dep_type == "poetry/uv":
                self._parse_poetry_dependencies(content, deps)
            elif dep_type == "npm/yarn/pnpm":
                self._parse_json_dependencies(
                    content,
                    deps,
                    ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"),
                )
            elif dep_type == "composer":
                self._parse_json_dependencies(content, deps, ("require", "require-dev"))
            elif dep_file.path.name.lower() == "cargo.lock":
                self._parse_cargo_lock_dependencies(content, deps)
            elif dep_file.path.name.lower() == "go.sum":
                self._parse_go_sum_dependencies(content, deps)
            elif dep_type == "cargo":
                self._parse_cargo_dependencies(content, deps)
        except Exception:
            pass  # Silently fail on parsing errors

        return deps

    @staticmethod
    def _parse_pip_requirements(content: str, deps: dict[str, str]) -> None:
        """Parse a requirements.txt-style file into ``deps``."""
        separators = ["==", ">=", "<=", "~=", "!=", ">", "<"]
        for raw_line in content.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            for sep in separators:
                if sep in line:
                    name, version = line.split(sep, 1)
                    deps[name.strip()] = version.strip()
                    break
            else:
                deps[line] = "*"

    @staticmethod
    def _parse_poetry_dependencies(content: str, deps: dict[str, str]) -> None:
        """Parse pyproject.toml [project] dependencies (PEP 621 / TOML)."""
        data = tomllib.loads(content)
        separators = ["==", ">=", "<=", "~=", "!=", ">", "<"]
        for raw_dep in data.get("project", {}).get("dependencies", []):
            dep = raw_dep.strip()
            if not dep:
                continue
            for sep in separators:
                if sep in dep:
                    name, version = dep.split(sep, 1)
                    deps[name.strip()] = version.strip()
                    break
            else:
                deps[dep] = "*"

    @staticmethod
    def _parse_json_dependencies(content: str, deps: dict[str, str], keys: tuple[str, ...]) -> None:
        """Parse dependency maps from a JSON file (package.json / composer.json)."""
        data = json.loads(content)
        for key in keys:
            if key in data:
                deps.update(data[key])

    @staticmethod
    def _parse_cargo_dependencies(content: str, deps: dict[str, str]) -> None:
        """Parse Cargo.toml [dependencies] into ``deps``."""
        data = tomllib.loads(content)
        if "dependencies" in data:
            for name, spec in data["dependencies"].items():
                if isinstance(spec, str):
                    deps[name] = spec
                elif isinstance(spec, dict) and "version" in spec:
                    deps[name] = spec["version"]

    @staticmethod
    def _parse_cargo_lock_dependencies(content: str, deps: dict[str, str]) -> None:
        """Keep every recorded version when multiple packages share a name."""
        versions: dict[str, set[str]] = {}
        for package in tomllib.loads(content).get("package", []):
            if not isinstance(package, dict):
                continue
            name, version = package.get("name"), package.get("version")
            if isinstance(name, str) and isinstance(version, str):
                versions.setdefault(name, set()).add(version)
        deps.update({name: ", ".join(sorted(values)) for name, values in versions.items()})

    @staticmethod
    def _parse_go_sum_dependencies(content: str, deps: dict[str, str]) -> None:
        """Collect recorded module versions, combining archive and go.mod entries."""
        versions: dict[str, set[str]] = {}
        for line in content.splitlines():
            match line.split():
                case [name, version, checksum] if version.startswith("v") and ":" in checksum:
                    versions.setdefault(name, set()).add(version.removesuffix("/go.mod"))
        deps.update({name: ", ".join(sorted(values)) for name, values in versions.items()})

    def scan(self, *, exclude: tuple[str, ...] = ()) -> ScanResult:
        """Scan the codebase and return a ScanResult."""
        result = ScanResult(project_root=self.root_path)
        dirs_to_show: list[str] = []
        max_files = self.scanner_settings.max_total_files
        max_bytes = self.scanner_settings.max_total_bytes
        total_bytes = 0

        for root, dirs, files in os.walk(self.root_path):
            rel_root = Path(root).relative_to(self.root_path)
            # Prune directories before os.walk descends into them.
            dirs[:] = [
                d
                for d in dirs
                if not self._should_exclude_dir(d) and not _matches_exclude(rel_root, d, exclude)
            ]
            if rel_root != Path():
                depth = len(rel_root.parts)
                indent = "  " * depth
                dirs_to_show.append(f"{indent}{rel_root.name}/")

            for file_name in files:
                if _matches_exclude(rel_root, file_name, exclude):
                    continue
                # Enforce aggregate caps so monorepos cannot OOM the scanner.
                if len(result.files) >= max_files or total_bytes >= max_bytes:
                    result.truncated = True
                    break
                _, total_bytes = self._scan_file(file_name, root, result, total_bytes)

            if result.truncated:
                break

        result.total_files = len(result.files)
        result.total_lines = sum(f.lines_of_code for f in result.files)
        result.total_bytes = total_bytes
        result.directory_structure = (
            "\n".join(dirs_to_show) if dirs_to_show else "  (empty or all excluded)"
        )
        if result.truncated:
            result.directory_structure += "\n  ... (scan truncated: aggregate limits reached)"

        return result

    def _scan_file(
        self, file_name: str, root: str, result: ScanResult, total_bytes: int
    ) -> tuple[bool, int]:
        """Process a single file during the scan.

        Returns ``(keep_scanning, total_bytes)``. Mutates ``result`` in place.
        """
        if self._should_exclude_file(file_name):
            return True, total_bytes
        if not self._is_supported_extension(file_name):
            return True, total_bytes

        file_path = Path(root) / file_name
        rel_path = file_path.relative_to(self.root_path)

        try:
            size_bytes = file_path.stat().st_size
        except OSError:
            return True, total_bytes
        total_bytes += size_bytes

        content = self._read_file_safely(file_path)
        if content is None:
            return True, total_bytes

        language = self._get_language(file_name)
        lines = self._count_lines_of_code(content)

        file_info = FileInfo(
            path=file_path,
            relative_path=str(rel_path),
            size_bytes=size_bytes,
            extension=file_path.suffix,
            language=language,
            content=content,
            lines_of_code=lines,
        )
        result.files.append(file_info)

        if language:
            result.languages[language] = result.languages.get(language, 0) + 1

        # Check for dependency files (case-insensitive match)
        dtype = self._dep_files_lookup.get(file_name.lower())
        if dtype is not None:
            dep_file = DependencyFile(
                path=file_path,
                relative_path=str(rel_path),
                type=dtype,
                content=content,
            )
            dep_file.dependencies = self._parse_dependencies(dep_file)
            result.dependency_files.append(dep_file)

        return True, total_bytes


def _matches_exclude(directory: Path, name: str, patterns: tuple[str, ...]) -> bool:
    return any(
        fnmatch.fnmatch((directory / name).as_posix() if "/" in pattern else name, pattern)
        for pattern in patterns
    )


def scan_codebase(root_path: Path | None = None, *, exclude: tuple[str, ...] = ()) -> ScanResult:
    """Convenience function to scan a codebase."""
    scanner = CodebaseScanner(root_path)
    return scanner.scan(exclude=exclude)
