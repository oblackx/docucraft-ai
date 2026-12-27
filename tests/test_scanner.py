"""Tests for the codebase scanner (exclusions, dependency files, limits)."""

from pathlib import Path

from docucraft.config.settings import ScannerSettings, settings
from docucraft.scanner import CodebaseScanner

MAX_FILES = 5
MAX_BYTES = 1000


def _write(root: Path, name: str, content: str = "") -> Path:
    p = root / name
    p.write_text(content, encoding="utf-8")
    return p


def test_secret_files_are_excluded(tmp_path: Path) -> None:
    """Secret/credential files must never be scanned or sent to an LLM."""
    _write(tmp_path, "main.py", "print('hi')\n")
    _write(tmp_path, ".env", "SECRET=1\n")
    _write(tmp_path, "id_rsa", "-----BEGIN KEY-----\n")
    _write(tmp_path, "secrets.json", '{"key": "value"}\n')
    _write(tmp_path, "README.md", "# hello\n")

    result = CodebaseScanner(tmp_path).scan()
    rel = {f.relative_path for f in result.files}

    assert "main.py" in rel
    assert "README.md" in rel
    assert ".env" not in rel
    assert "id_rsa" not in rel
    assert "secrets.json" not in rel


def test_package_swift_case_insensitive(tmp_path: Path) -> None:
    """Dependency file names match case-insensitively (Package.swift on Linux)."""
    _write(tmp_path, "Package.swift", "// swift-tools-version: 5.0\n")
    _write(tmp_path, "main.py", "print('hi')\n")

    result = CodebaseScanner(tmp_path).scan()
    dep_rel = {df.relative_path for df in result.dependency_files}

    assert "Package.swift" in dep_rel


def test_aggregate_limits_truncate_scan(tmp_path: Path, monkeypatch) -> None:
    """Very large repos must not OOM: scan truncates at aggregate caps."""
    for i in range(20):
        _write(tmp_path, f"file_{i}.py", "x = 1\n" * 10)

    monkeypatch.setattr(
        settings,
        "scanner",
        ScannerSettings(max_total_files=MAX_FILES, max_total_bytes=MAX_BYTES),
    )

    result = CodebaseScanner(tmp_path).scan()

    assert result.truncated is True
    assert result.total_files <= MAX_FILES
    assert result.total_bytes <= MAX_BYTES + max(f.size_bytes for f in result.files)
