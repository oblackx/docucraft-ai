"""Codebase analyzer for DocuCraft AI."""

import ast
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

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
            content = dep_file.content
            dep_type = dep_file.type

            try:
                if dep_type in ("poetry/uv", "setuptools"):
                    # pyproject.toml or setup.py
                    if dep_file.path.suffix == ".toml":
                        import tomllib
                        data = tomllib.loads(content)
                        project = data.get("project", {})
                        metadata.name = project.get("name")
                        metadata.version = project.get("version")
                        metadata.description = project.get("description")
                        metadata.author = project.get("authors", [{}])[0].get("name") if project.get("authors") else None
                        metadata.license = project.get("license", {}).get("text") if isinstance(project.get("license"), dict) else project.get("license")
                        metadata.keywords = project.get("keywords", [])
                        urls = project.get("urls", {})
                        metadata.homepage = urls.get("Homepage") or urls.get("Repository")
                        metadata.repository = urls.get("Repository")
                    elif "setup.py" in dep_file.path.name:
                        # Simple regex extraction from setup.py
                        name_match = re.search(r'name\s*=\s*["\']([^"\']+)["\']', content)
                        if name_match:
                            metadata.name = name_match.group(1)
                        version_match = re.search(r'version\s*=\s*["\']([^"\']+)["\']', content)
                        if version_match:
                            metadata.version = version_match.group(1)

                elif dep_type == "npm/yarn/pnpm":
                    import json
                    data = json.loads(content)
                    metadata.name = data.get("name")
                    metadata.version = data.get("version")
                    metadata.description = data.get("description")
                    metadata.author = data.get("author", {}).get("name") if isinstance(data.get("author"), dict) else data.get("author")
                    metadata.license = data.get("license")
                    metadata.keywords = data.get("keywords", [])
                    metadata.homepage = data.get("homepage")
                    metadata.repository = data.get("repository", {}).get("url") if isinstance(data.get("repository"), dict) else data.get("repository")

                elif dep_type == "composer":
                    import json
                    data = json.loads(content)
                    metadata.name = data.get("name")
                    metadata.version = data.get("version")
                    metadata.description = data.get("description")
                    metadata.author = data.get("authors", [{}])[0].get("name") if data.get("authors") else None
                    metadata.license = data.get("license", [None])[0] if isinstance(data.get("license"), list) else data.get("license")
                    metadata.keywords = data.get("keywords", [])
                    metadata.homepage = data.get("homepage")

                elif dep_type == "cargo":
                    import tomllib
                    data = tomllib.loads(content)
                    package = data.get("package", {})
                    metadata.name = package.get("name")
                    metadata.version = package.get("version")
                    metadata.description = package.get("description")
                    metadata.author = package.get("authors", [None])[0] if package.get("authors") else None
                    metadata.license = package.get("license")
                    metadata.keywords = package.get("keywords", [])
                    metadata.repository = package.get("repository")
                    metadata.homepage = package.get("homepage")

            except Exception:
                continue

        # Fallback: use directory name
        if not metadata.name:
            metadata.name = self.scan_result.project_root.name

        return metadata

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
            tree = ast.parse(file_info.content)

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
            if "typer" in file_info.content or "click" in file_info.content or "argparse" in file_info.content:
                if "if __name__ == \"__main__\"" in file_info.content:
                    return True

        return False

    def _is_config_file(self, file_info: FileInfo) -> bool:
        """Check if a file is a configuration file."""
        config_names = {
            "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt",
            "package.json", "tsconfig.json", "webpack.config.js", "vite.config.js",
            "composer.json", "go.mod", "Cargo.toml", "pom.xml", "build.gradle",
            ".env.example", "docker-compose.yml", "docker-compose.yaml",
            "Dockerfile", ".gitignore", "README.md", "LICENSE",
        }
        return file_info.path.name in config_names

    def _detect_tech_stack(self) -> dict[str, list[str]]:
        """Detect technologies used in the project."""
        tech_stack = {
            "languages": [],
            "frameworks": [],
            "databases": [],
            "tools": [],
            "cloud": [],
            "testing": [],
        }

        # Languages from scan result
        tech_stack["languages"] = list(self.scan_result.languages.keys())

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

        all_imports = set()
        for file_info in self.files:
            if file_info.content:
                # Extract imports from content (simple regex)
                imports = re.findall(r'(?:import|from)\s+([a-zA-Z_][a-zA-Z0-9_.]*)', file_info.content)
                all_imports.update(imports)

        for imp in all_imports:
            for key, framework in framework_indicators.items():
                if key in imp.lower():
                    if framework not in tech_stack["frameworks"]:
                        tech_stack["frameworks"].append(framework)

        # From dependency files
        for dep_file in self.scan_result.dependency_files:
            for dep_name in dep_file.dependencies:
                for key, framework in framework_indicators.items():
                    if key in dep_name.lower():
                        if framework not in tech_stack["frameworks"]:
                            tech_stack["frameworks"].append(framework)

        # Databases
        db_indicators = {
            "postgresql": "PostgreSQL", "psycopg": "PostgreSQL", "asyncpg": "PostgreSQL",
            "mysql": "MySQL", "pymysql": "MySQL", "mysqlclient": "MySQL",
            "sqlite": "SQLite", "aiosqlite": "SQLite",
            "redis": "Redis", "aioredis": "Redis",
            "mongodb": "MongoDB", "pymongo": "MongoDB", "motor": "MongoDB",
            "sqlalchemy": "SQLAlchemy", "alembic": "Alembic",
            "prisma": "Prisma", "typeorm": "TypeORM",
            "pgvector": "pgvector",
            "chromadb": "ChromaDB", "pinecone": "Pinecone", "weaviate": "Weaviate",
        }

        for imp in all_imports:
            for key, db in db_indicators.items():
                if key in imp.lower():
                    if db not in tech_stack["databases"]:
                        tech_stack["databases"].append(db)

        for dep_file in self.scan_result.dependency_files:
            for dep_name in dep_file.dependencies:
                for key, db in db_indicators.items():
                    if key in dep_name.lower():
                        if db not in tech_stack["databases"]:
                            tech_stack["databases"].append(db)

        # Tools
        tool_indicators = {
            "docker": "Docker", "dockerfile": "Docker",
            "kubernetes": "Kubernetes", "k8s": "Kubernetes",
            "github-actions": "GitHub Actions", "gitlab-ci": "GitLab CI",
            "jenkins": "Jenkins", "terraform": "Terraform",
            "ansible": "Ansible", "prometheus": "Prometheus",
            "grafana": "Grafana", "elasticsearch": "Elasticsearch",
            "celery": "Celery", "rq": "RQ", "dramatiq": "Dramatiq",
        }

        for imp in all_imports:
            for key, tool in tool_indicators.items():
                if key in imp.lower():
                    if tool not in tech_stack["tools"]:
                        tech_stack["tools"].append(tool)

        # Testing
        test_indicators = {
            "pytest": "pytest", "unittest": "unittest", "nose": "nose",
            "jest": "Jest", "vitest": "Vitest", "mocha": "Mocha",
            "cypress": "Cypress", "playwright": "Playwright",
            "selenium": "Selenium", "robotframework": "Robot Framework",
        }

        for imp in all_imports:
            for key, test in test_indicators.items():
                if key in imp.lower():
                    if test not in tech_stack["testing"]:
                        tech_stack["testing"].append(test)

        for dep_file in self.scan_result.dependency_files:
            for dep_name in dep_file.dependencies:
                for key, test in test_indicators.items():
                    if key in dep_name.lower():
                        if test not in tech_stack["testing"]:
                            tech_stack["testing"].append(test)

        # Remove empty categories
        return {k: v for k, v in tech_stack.items() if v}

    def _calculate_complexity(self) -> float:
        """Calculate a rough complexity score (0-100)."""
        total_files = self.scan_result.total_files
        total_lines = self.scan_result.total_lines
        total_classes = len(self.scan_result.files)  # Placeholder

        # Simple heuristic
        score = min(100, (total_lines / 100) + (total_files / 2) + (total_classes / 5))
        return round(score, 1)

    def _estimate_doc_coverage(self) -> float:
        """Estimate documentation coverage based on docstrings and README."""
        documented = 0
        total = 0

        for file_info in self.files:
            if file_info.extension == ".py" and file_info.content:
                total += 1
                # Check for module docstring
                if file_info.content.strip().startswith('"""') or file_info.content.strip().startswith("'''"):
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
                if name.startswith("test_") or name.endswith("_test.py") or "tests" in file_info.relative_path:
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
            elif name.startswith("readme") or name.startswith("license") or name.startswith("contributing"):
                key_files.append(rel)

        return key_files[:20]  # Limit to top 20


def analyze_codebase(scan_result: ScanResult) -> AnalysisResult:
    """Convenience function to analyze a scanned codebase."""
    analyzer = CodebaseAnalyzer(scan_result)
    return analyzer.analyze()