"""Tests for documentation coverage across scanned Python files."""

from pathlib import Path

import pytest

from docucraft.analyzer import analyze_codebase
from docucraft.scanner import CodebaseScanner


def test_coverage_counts_definitions_across_files(tmp_path: Path) -> None:
    (tmp_path / "client.py").write_text(
        'class Client:\n    """Remote client."""\n    def close(self): pass\n',
        encoding="utf-8",
    )
    (tmp_path / "tasks.py").write_text(
        'async def refresh():\n    "Refresh data."\n', encoding="utf-8"
    )
    (tmp_path / "broken.py").write_text("def invalid(:\n", encoding="utf-8")

    result = analyze_codebase(CodebaseScanner(tmp_path).scan())

    # Weight each definition equally, even when files have different sizes.
    assert result.documentation_coverage == pytest.approx(66.7)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ('"""Module only."""\n', 0.0),
        ('"""Module."""\ndef work():\n    pass\n    "Too late."\n', 0.0),
        ('def outer():\n    def inner(): "Inner."\n    def other(): pass\n', 33.3),
        ('def outer():\n    "Outer."\n    def inner():\n        "Inner."\n', 100.0),
    ],
)
def test_coverage_ignores_readme_and_module_docs(
    tmp_path: Path, source: str, expected: float
) -> None:
    (tmp_path / "README.md").write_text("# Example", encoding="utf-8")
    (tmp_path / "app.py").write_text(source, encoding="utf-8")

    result = analyze_codebase(CodebaseScanner(tmp_path).scan())

    assert result.documentation_coverage == expected
