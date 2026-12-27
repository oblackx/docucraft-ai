"""Codebase analyzer for DocuCraft AI."""

import ast
import json
import re
from dataclasses import dataclass, field
from typing import Any

import tomllib

from docucraft.scanner import FileInfo, ScanResult


@dataclass
class ProjectMetadata:
    """Extracted project metadata."""

    name: str | None = None
    version: str | None = None
    description: str | None = None
    author: str | None = None
    license: str | None = None
    homepage: str | None = None
    repository: str | None = None
    keywords: list[str] = field(default_factory=list)


@dataclass
class CodeStructure:
    """Analyzed code structure."""

    modules: list[str] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)
    functions: list[str] = field(default_factory=list)
    imports: dict[str, int] = field(default_factory=dict)  # module -> count
    entry_points: list[str] = field(default_factory=list)  # CLI commands, main functions
    config_files: list[str] = field(default_factory=list)


@dataclass
class AnalysisResult:
    """Complete analysis result."""

    metadata: ProjectMetadata = field(default_factory=ProjectMetadata)
    structure: CodeStructure = field(default_factory=CodeStructure)
    tech_stack: dict[str, list[str]] = field(default_factory=dict)  # category -> technologies
    complexity_score: float = 0.0
    documentation_coverage: float = 0.0
    test_coverage_estimate: float = 0.0
    key_files: list[str] = field(default_factory=list)  # Important files (main, config, etc.)


class CodebaseAnalyzer:
    """Analyzes scanned codebase to extract meaningful insights."""

    def __init__(self, scan_result: ScanResult):
        self.scan_result = scan_result
        self.files = scan_result.files

    def analyze(self) -> AnalysisResult:
        """Perform full analysis of the codebase."""
        result = AnalysisResult()

        # Extract metadata from config files
        result.metadata = self._extract_metadata()

        # Analyze code structure
        result.structure = self._analyze_structure()

        # Detect tech stack
        result.tech_stack = self._detect_tech_stack()

        # Calculate complexity
        result.complexity_score = self._calculate_complexity()

        # Estimate documentation coverage
        result.documentation_coverage = self._estimate_doc_coverage()

        # Estimate test coverage
        result.test_coverage_estimate = self._estimate_test_coverage()

        # Identify key files
        result.key_files = self._identify_key_files()

        return result

    def _extract_metadata(self) -> ProjectMetadata:
        """Extract project metadata from configuration files."""
        metadata = ProjectMetadata()

        for dep_file in self.scan_result.dependency_files:
            try:
                content = dep_file.content
                dep_type = dep_file.type

                if dep_type in ("poetry/uv", "setuptools"):
                    if dep_file.path.suffix == ".toml":
                        data = tomllib.loads(content)
                        self._apply_pyproject_metadata(data, metadata)
                    elif "setup.py" in dep_file.path.name:
                        self._apply_setup_py_metadata(content, metadata)
                elif dep_type == "npm/yarn/pnpm":
                    data = json.loads(content)
                    self._apply_npm_metadata(data, metadata)
                elif dep_type == "composer":
                    data = json.loads(content)
                    self._apply_composer_metadata(data, metadata)
                elif dep_type == "cargo":
                    data = tomllib.loads(content)
                    self._apply_cargo_metadata(data, metadata)
            except Exception:
                continue

        # Fallback: use directory name
        if not metadata.name:
            metadata.name = self.scan_result.project_root.name

        return metadata

    @staticmethod
    def _author_from_list(
        authors: list[Any] | dict[str, Any] | str | None,
    ) -> str | None:
        """Best-effort extraction of a single author name from a list/dict value."""
        if not authors:
            return None
        first = authors[0] if isinstance(authors, list) else authors
        if isinstance(first, dict):
            return first.get("name")
        return first if isinstance(first, str) else None

    def _apply_pyproject_metadata(self, data: dict[str, Any], metadata: ProjectMetadata) -> None:
        """Populate metadata from a PEP 621 pyproject.toml [project] table."""
        project = data.get("project", {})
        metadata.name = project.get("name")
        metadata.version = project.get("version")
        metadata.description = project.get("description")
        metadata.author = self._author_from_list(project.get("authors"))
        license_value = project.get("license")
        metadata.license = (
            license_value.get("text") if isinstance(license_value, dict) else license_value
        )
        metadata.keywords = project.get("keywords", [])
        urls = project.get("urls", {})
        metadata.homepage = urls.get("Homepage") or urls.get("Repository")
        metadata.repository = urls.get("Repository")

    def _apply_setup_py_metadata(self, content: str, metadata: ProjectMetadata) -> None:
        """Populate metadata from setup.py via simple regex extraction."""
        name_match = re.search(r'name\s*=\s*["\']([^"\']+)["\']', content)
        if name_match:
            metadata.name = name_match.group(1)
        version_match = re.search(r'version\s*=\s*["\']([^"\']+)["\']', content)
        if version_match:
            metadata.version = version_match.group(1)

    def _apply_npm_metadata(self, data: dict[str, Any], metadata: ProjectMetadata) -> None:
        """Populate metadata from package.json."""
        metadata.name = data.get("name")
        metadata.version = data.get("version")
        metadata.description = data.get("description")
        author = data.get("author")
        metadata.author = author.get("name") if isinstance(author, dict) else author
        metadata.license = data.get("license")
        metadata.keywords = data.get("keywords", [])
        metadata.homepage = data.get("homepage")
        repository = data.get("repository")
        metadata.repository = repository.get("url") if isinstance(repository, dict) else repository

    def _apply_composer_metadata(self, data: dict[str, Any], metadata: ProjectMetadata) -> None:
        """Populate metadata from composer.json."""
        metadata.name = data.get("name")
        metadata.version = data.get("version")
        metadata.description = data.get("description")
        metadata.author = self._author_from_list(data.get("authors"))
        license_value = data.get("license")
        metadata.license = license_value[0] if isinstance(license_value, list) else license_value
        metadata.keywords = data.get("keywords", [])
        metadata.homepage = data.get("homepage")

    def _apply_cargo_metadata(self, data: dict[str, Any], metadata: ProjectMetadata) -> None:
        """Populate metadata from Cargo.toml [package] table."""
        package = data.get("package", {})
        metadata.name = package.get("name")
        metadata.version = package.get("version")
        metadata.description = package.get("description")
        metadata.author = self._author_from_list(package.get("authors"))
        metadata.license = package.get("license")
        metadata.keywords = package.get("keywords", [])
        metadata.repository = package.get("repository")
        metadata.homepage = package.get("homepage")

    def _analyze_structure(self) -> CodeStructure:
        """Analyze code structure (classes, functions, imports, entry points)."""
        structure = CodeStructure()

        for file_info in self.files:
            if not file_info.content:
                continue

            rel_path = file_info.relative_path

            # Track modules (Python files)
            if file_info.extension == ".py":
                structure.modules.append(rel_path)
                self._analyze_python_file(file_info, structure)

            # Track entry points
            if self._is_entry_point(file_info):
                structure.entry_points.append(rel_path)

            # Track config files
            if self._is_config_file(file_info):
                structure.config_files.append(rel_path)

        return structure

    def _analyze_python_file(self, file_info: FileInfo, structure: CodeStructure) -> None:
        """Analyze a Python file for classes, functions, and imports."""
        try:
            content = file_info.content or ""
            tree = ast.parse(content)

            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    structure.classes.append(f"{file_info.relative_path}:{node.name}")
                elif isinstance(node, ast.FunctionDef):
                    structure.functions.append(f"{file_info.relative_path}:{node.name}")
                elif isinstance(node, ast.Import):
                    for alias in node.names:
                        structure.imports[alias.name] = structure.imports.get(alias.name, 0) + 1
                elif isinstance(node, ast.ImportFrom):
                    if node.module:
                        structure.imports[node.module] = structure.imports.get(node.module, 0) + 1

        except SyntaxError:
            pass  # Skip files with syntax errors

    def _is_entry_point(self, file_info: FileInfo) -> bool:
        """Check if a file is likely an entry point."""
        name = file_info.path.name.lower()
        entry_patterns = [
            "main.py",
            "__main__.py",
            "cli.py",
            "app.py",
            "run.py",
            "start.py",
            "server.py",
            "manage.py",
            "wsgi.py",
            "asgi.py",
            "index.js",
            "index.ts",
            "main.js",
            "main.ts",
            "app.js",
            "app.ts",
            "server.js",
            "server.ts",
        ]
        if name in entry_patterns:
            return True

        # Check for CLI entry points in content
        if file_info.content:
            if (
                "typer" in file_info.content
                or "click" in file_info.content
                or "argparse" in file_info.content
            ):
                if 'if __name__ == "__main__"' in file_info.content:
                    return True

        return False

    def _is_config_file(self, file_info: FileInfo) -> bool:
        """Check if a file is a configuration file."""
        config_names = {
            "pyproject.toml",
            "setup.py",
            "setup.cfg",
            "requirements.txt",
            "package.json",
            "tsconfig.json",
            "webpack.config.js",
            "vite.config.js",
            "composer.json",
            "go.mod",
            "Cargo.toml",
            "pom.xml",
            "build.gradle",
            ".env.example",
            "docker-compose.yml",
            "docker-compose.yaml",
            "Dockerfile",
            ".gitignore",
            "README.md",
            "LICENSE",
        }
        return file_info.path.name in config_names

    def _detect_tech_stack(self) -> dict[str, list[str]]:
        """Detect technologies used in the project."""
        tech_stack: dict[str, list[str]] = {
            "languages": [],
            "frameworks": [],
            "databases": [],
            "tools": [],
            "cloud": [],
            "testing": [],
        }

        # Languages from scan result
        tech_stack["languages"] = list(self.scan_result.languages.keys())

        # Collect all candidate identifiers (imports + dependency names)
        candidates: set[str] = set()
        for file_info in self.files:
            if file_info.content:
                imports = re.findall(
                    r"(?:import|from)\s+([a-zA-Z_][a-zA-Z0-9_.]*)", file_info.content
                )
                candidates.update(imports)
        for dep_file in self.scan_result.dependency_files:
            candidates.update(dep_file.dependencies.keys())

        # Frameworks from imports and dependencies
        framework_indicators = {
            "fastapi": "FastAPI",
            "flask": "Flask",
            "django": "Django",
            "starlette": "Starlette",
            "typer": "Typer",
            "click": "Click",
            "express": "Express",
            "nestjs": "NestJS",
            "next": "Next.js",
            "react": "React",
            "vue": "Vue.js",
            "angular": "Angular",
            "svelte": "Svelte",
            "spring": "Spring Boot",
            "laravel": "Laravel",
            "symfony": "Symfony",
            "gin": "Gin",
            "echo": "Echo",
            "fiber": "Fiber",
            "actix": "Actix Web",
            "axum": "Axum",
        }
        tech_stack["frameworks"] = self._match_indicators(candidates, framework_indicators)

        # Databases
        db_indicators = {
            "postgresql": "PostgreSQL",
            "psycopg": "PostgreSQL",
            "asyncpg": "PostgreSQL",
            "mysql": "MySQL",
            "pymysql": "MySQL",
            "mysqlclient": "MySQL",
            "sqlite": "SQLite",
            "aiosqlite": "SQLite",
            "redis": "Redis",
            "aioredis": "Redis",
            "mongodb": "MongoDB",
            "pymongo": "MongoDB",
            "motor": "MongoDB",
            "sqlalchemy": "SQLAlchemy",
            "alembic": "Alembic",
            "prisma": "Prisma",
            "typeorm": "TypeORM",
            "pgvector": "pgvector",
            "chromadb": "ChromaDB",
            "pinecone": "Pinecone",
            "weaviate": "Weaviate",
        }
        tech_stack["databases"] = self._match_indicators(candidates, db_indicators)

        # Tools
        tool_indicators = {
            "docker": "Docker",
            "dockerfile": "Docker",
            "kubernetes": "Kubernetes",
            "k8s": "Kubernetes",
            "github-actions": "GitHub Actions",
            "gitlab-ci": "GitLab CI",
            "jenkins": "Jenkins",
            "terraform": "Terraform",
            "ansible": "Ansible",
            "prometheus": "Prometheus",
            "grafana": "Grafana",
            "elasticsearch": "Elasticsearch",
            "celery": "Celery",
            "rq": "RQ",
            "dramatiq": "Dramatiq",
        }
        tech_stack["tools"] = self._match_indicators(candidates, tool_indicators)

        # Testing
        test_indicators = {
            "pytest": "pytest",
            "unittest": "unittest",
            "nose": "nose",
            "jest": "Jest",
            "vitest": "Vitest",
            "mocha": "Mocha",
            "cypress": "Cypress",
            "playwright": "Playwright",
            "selenium": "Selenium",
            "robotframework": "Robot Framework",
        }
        tech_stack["testing"] = self._match_indicators(candidates, test_indicators)

        # Remove empty categories
        return {k: v for k, v in tech_stack.items() if v}

    @staticmethod
    def _match_indicators(candidates: set[str], indicators: dict[str, str]) -> list[str]:
        """Return indicator values whose key appears (case-insensitive) in any candidate."""
        lowered = {c.lower() for c in candidates}
        found: list[str] = []
        for key, value in indicators.items():
            if any(key in item for item in lowered) and value not in found:
                found.append(value)
        return found

    def _calculate_complexity(self) -> float:
        """Calculate a rough complexity score (0-100).

        Weights files, lines of code, and a real count of classes/functions
        extracted from the scanned Python sources (replacing the earlier
        placeholder that used len(files) as the class count).
        """
        total_files = self.scan_result.total_files
        total_lines = self.scan_result.total_lines
        total_classes = 0
        total_functions = 0
        for file_info in self.files:
            if file_info.extension == ".py" and file_info.content:
                try:
                    tree = ast.parse(file_info.content)
                    for node in ast.walk(tree):
                        if isinstance(node, ast.ClassDef):
                            total_classes += 1
                        elif isinstance(node, ast.FunctionDef):
                            total_functions += 1
                except SyntaxError:
                    continue

        # Simple heuristic
        score = min(
            100,
            (total_lines / 100) + (total_files / 2) + (total_classes / 5) + (total_functions / 10),
        )
        return round(score, 1)

    def _estimate_doc_coverage(self) -> float:
        """Estimate documentation coverage based on docstrings and README."""
        documented = 0
        total = 0

        for file_info in self.files:
            if file_info.extension == ".py" and file_info.content:
                total += 1
                # Check for module docstring
                if file_info.content.strip().startswith(
                    '"""'
                ) or file_info.content.strip().startswith("'''"):
                    documented += 1

        # Check for README
        has_readme = any(f.path.name.upper().startswith("README") for f in self.files)
        if has_readme:
            documented += 1
            total += 1

        if total == 0:
            return 0.0

        return round((documented / total) * 100, 1)

    def _estimate_test_coverage(self) -> float:
        """Estimate test coverage based on test file presence."""
        test_files = 0
        source_files = 0

        for file_info in self.files:
            if file_info.extension == ".py":
                name = file_info.path.name
                if (
                    name.startswith("test_")
                    or name.endswith("_test.py")
                    or "tests" in file_info.relative_path
                ):
                    test_files += 1
                else:
                    source_files += 1

        if source_files == 0:
            return 0.0

        # Rough estimate: ratio of test files to source files
        ratio = test_files / max(source_files, 1)
        return round(min(100, ratio * 100), 1)

    def _identify_key_files(self) -> list[str]:
        """Identify key files in the project."""
        key_files = []

        for file_info in self.files:
            name = file_info.path.name.lower()
            rel = file_info.relative_path

            # Entry points
            if self._is_entry_point(file_info):
                key_files.append(rel)
            # Config files
            elif self._is_config_file(file_info):
                key_files.append(rel)
            # Main documentation
            elif (
                name.startswith("readme")
                or name.startswith("license")
                or name.startswith("contributing")
            ):
                key_files.append(rel)

        return key_files[:20]  # Limit to top 20


def analyze_codebase(scan_result: ScanResult) -> AnalysisResult:
    """Convenience function to analyze a scanned codebase."""
    analyzer = CodebaseAnalyzer(scan_result)
    return analyzer.analyze()
