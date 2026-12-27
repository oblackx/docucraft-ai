"""Tests for the README generator fallback templates."""

from pathlib import Path

from docucraft.analyzer import AnalysisResult, CodeStructure, ProjectMetadata
from docucraft.generator import GenerationContext, ReadmeGenerator
from docucraft.scanner import FileInfo, ScanResult


def _build_context(tmp_path: Path, template: str) -> GenerationContext:
    scan = ScanResult(
        project_root=tmp_path,
        files=[
            FileInfo(
                path=tmp_path / "a.py",
                relative_path="a.py",
                size_bytes=1,
                extension=".py",
                language="Python",
                content="",
                lines_of_code=1,
            )
        ],
        total_files=1,
        total_lines=1,
        languages={"Python": 1},
    )
    meta = ProjectMetadata(
        name="pkg",
        version="0.1.0",
        description="A test package.",
        author="Ada",
        license="MIT",
    )
    structure = CodeStructure(
        modules=["a.py"],
        classes=["a.py:Foo"],
        functions=["a.py:bar"],
        entry_points=["a.py"],
    )
    analysis = AnalysisResult(
        metadata=meta,
        structure=structure,
        tech_stack={"languages": ["Python"], "frameworks": ["Typer"]},
        complexity_score=10.0,
        documentation_coverage=50.0,
        test_coverage_estimate=0.0,
        key_files=["a.py"],
    )
    return GenerationContext(
        scan_result=scan,
        analysis=analysis,
        template=template,
    )


def test_fallback_comprehensive(tmp_path: Path) -> None:
    ctx = _build_context(tmp_path, "comprehensive")
    readme = ReadmeGenerator(ctx)._generate_fallback("comprehensive")

    assert "# pkg" in readme
    assert "## Installation" in readme
    assert "## Usage" in readme
    assert "## License" in readme
    assert "MIT" in readme
    assert "Ada" in readme


def test_fallback_minimal(tmp_path: Path) -> None:
    ctx = _build_context(tmp_path, "minimal")
    readme = ReadmeGenerator(ctx)._generate_fallback("minimal")

    assert "# pkg" in readme
    assert "## Installation" in readme
    assert "## License" in readme
    # Minimal template should not include a full table of contents.
    assert "Table of Contents" not in readme


def test_fallback_api(tmp_path: Path) -> None:
    ctx = _build_context(tmp_path, "api")
    readme = ReadmeGenerator(ctx)._generate_fallback("api")

    assert "# pkg" in readme
    assert "## API Reference" in readme
    assert "## License" in readme
