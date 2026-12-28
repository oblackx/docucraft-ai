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


def test_quickstart_uses_one_entry_point_and_detected_installer(tmp_path: Path) -> None:
    ctx = _build_context(tmp_path, "quickstart")
    ctx.scan_result.files[0].relative_path = "requirements.txt"
    ctx.analysis.structure.entry_points = ["tools/run demo.py", "second.py"]
    generator = ReadmeGenerator(ctx)
    readme = generator._generate_fallback(ctx.template)

    assert readme.startswith("# pkg\n")
    assert "![License]" in readme
    assert "pip install -r requirements.txt" in readme
    assert "python 'tools/run demo.py' --help" in readme
    assert "second.py" not in readme
    assert [line for line in readme.splitlines() if line.startswith("## ")] == [
        "## Installation",
        "## Usage",
    ]


def test_quickstart_selects_a_supported_entry_point(tmp_path: Path) -> None:
    ctx = _build_context(tmp_path, "quickstart")
    ctx.analysis.structure.entry_points = ["index.ts", "app.js", "main.py"]
    readme = ReadmeGenerator(ctx)._generate_fallback(ctx.template)
    assert "node app.js --help" in readme
    assert "index.ts" not in readme
    assert "main.py" not in readme


def test_quickstart_does_not_invent_an_entry_point(tmp_path: Path) -> None:
    ctx = _build_context(tmp_path, "quickstart")
    ctx.analysis.structure.entry_points = []
    readme = ReadmeGenerator(ctx)._generate_fallback(ctx.template)
    assert "See the documentation for usage instructions." in readme
    assert "--help" not in readme
    assert "## Project Structure" not in readme


def test_fallback_api(tmp_path: Path) -> None:
    ctx = _build_context(tmp_path, "api")
    readme = ReadmeGenerator(ctx)._generate_fallback("api")

    assert "# pkg" in readme
    assert "## API Reference" in readme
    assert "## License" in readme
