"""Configuration settings for DocuCraft AI."""

import os
from pathlib import Path
from typing import Any, Literal

import tomllib
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LLMSettings(BaseSettings):
    """LLM provider configuration."""

    model_config = SettingsConfigDict(env_prefix="DOCUCRAFT_LLM_")

    provider: Literal["ollama", "openai", "anthropic"] = "ollama"
    model: str = "llama3.1:8b"
    base_url: str = "http://localhost:11434"
    api_key: str | None = None
    temperature: float = 0.3
    max_tokens: int = 4096
    timeout: int = 120


class ScannerSettings(BaseSettings):
    """Codebase scanner configuration."""

    model_config = SettingsConfigDict(env_prefix="DOCUCRAFT_SCANNER_")

    max_file_size_kb: int = 500
    # Aggregate caps so very large repos / monorepos cannot OOM the scanner.
    max_total_files: int = 10_000
    max_total_bytes: int = 50_000_000  # ~50 MB of file contents in memory
    excluded_dirs: list[str] = Field(
        default_factory=lambda: [
            ".git",
            "__pycache__",
            ".venv",
            "venv",
            "env",
            "node_modules",
            "dist",
            "build",
            ".pytest_cache",
            ".mypy_cache",
            ".tox",
            "htmlcov",
            "target",
            ".idea",
            ".vscode",
            # Secret / credential directories must never be scanned.
            ".ssh",
            ".aws",
        ]
    )
    excluded_files: list[str] = Field(
        default_factory=lambda: [
            ".DS_Store",
            "Thumbs.db",
            "*.pyc",
            "*.pyo",
            "*.pyd",
            "*.so",
            "*.dll",
            "*.exe",
            "*.bin",
            "*.lock",
            # Secret / credential files must never be scanned or sent to an LLM.
            ".env",
            "*.env",
            ".env.*",
            "*.pem",
            "*.key",
            "*.crt",
            "id_*",
            "secrets.*",
        ]
    )
    supported_extensions: list[str] = Field(
        default_factory=lambda: [
            ".py",
            ".js",
            ".ts",
            ".tsx",
            ".jsx",
            ".java",
            ".php",
            ".go",
            ".rs",
            ".cpp",
            ".c",
            ".h",
            ".cs",
            ".rb",
            ".swift",
            ".kt",
            ".scala",
            ".clj",
            ".html",
            ".css",
            ".scss",
            ".json",
            ".yaml",
            ".yml",
            ".toml",
            ".ini",
            ".cfg",
            ".conf",
            ".md",
            ".rst",
            ".txt",
            ".sql",
            ".sh",
            ".bash",
            ".zsh",
            ".fish",
            ".dockerfile",
            ".dockerignore",
            ".gitignore",
            ".env.example",
        ]
    )


class GeneratorSettings(BaseSettings):
    """README generator configuration."""

    model_config = SettingsConfigDict(env_prefix="DOCUCRAFT_GENERATOR_")

    template: str = "comprehensive"
    include_badges: bool = True
    include_toc: bool = True
    include_installation: bool = True
    include_usage: bool = True
    include_api_docs: bool = True
    include_contributing: bool = True
    include_license: bool = True
    output_file: str = "README.md"


class Settings(BaseSettings):
    """Main application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    llm: LLMSettings = Field(default_factory=LLMSettings)
    scanner: ScannerSettings = Field(default_factory=ScannerSettings)
    generator: GeneratorSettings = Field(default_factory=GeneratorSettings)

    project_root: Path = Field(default_factory=Path.cwd)
    verbose: bool = False
    dry_run: bool = False


def load_toml_config(project_root: Path) -> dict[str, Any]:
    """Load ``.docucraft.toml`` from the project root if it exists.

    Returns an empty dict when the file is absent so callers can merge safely.
    """
    toml_path = project_root / ".docucraft.toml"
    if not toml_path.exists():
        return {}
    with open(toml_path, "rb") as f:
        data: dict[str, Any] = tomllib.load(f)
    return data


def apply_toml_config(settings_instance: Settings, project_root: Path) -> None:
    """Apply ``.docucraft.toml`` values as the lowest-priority layer.

    Environment variables already applied at construction take precedence, so
    keys whose env var is set are skipped. CLI flags are applied separately by
    the command handlers after this call and therefore win over both.
    """
    data = load_toml_config(project_root)
    section_map = {
        "llm": "llm",
        "scanner": "scanner",
        "generator": "generator",
    }
    for section, attr in section_map.items():
        raw = data.get(section)
        if not isinstance(raw, dict):
            continue
        sub = getattr(settings_instance, attr)
        for key, value in raw.items():
            if not hasattr(sub, key):
                continue
            env_var = f"DOCUCRAFT_{attr.upper()}_{key.upper()}"
            if env_var in os.environ:
                continue  # env var already set: it wins
            try:
                setattr(sub, key, value)
            except Exception:
                # Ignore malformed values from the toml file.
                continue


settings = Settings()
