"""Configuration settings for DocuCraft AI."""

from pathlib import Path
from typing import Literal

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


settings = Settings()