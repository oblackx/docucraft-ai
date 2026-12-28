"""Tests for CLI output-path containment (path traversal rejection)."""

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

from typer.testing import CliRunner

from docucraft.cli import app
from docucraft.config import settings
from docucraft.llm import LLMResponse

runner = CliRunner()


def _output_text(result) -> str:
    """Collapse whitespace so terminal-width wrapping can't break assertions."""
    return " ".join(result.output.split())


def test_generate_output_escaping_root_is_rejected(tmp_path: Path) -> None:
    """generate -o pointing outside the project root must exit with an error."""
    outside = tmp_path.parent / "outside_root.md"
    result = runner.invoke(app, ["generate", str(tmp_path), "-o", str(outside)])

    assert result.exit_code == 1
    assert "escapes the project root" in _output_text(result)
    assert not outside.exists()


def test_generate_output_to_directory_is_rejected(tmp_path: Path) -> None:
    """generate -o pointing at an existing directory must exit with an error."""
    result = runner.invoke(app, ["generate", str(tmp_path), "-o", str(tmp_path)])

    assert result.exit_code == 1
    assert "is a directory, not a file" in _output_text(result)


def test_generate_output_inside_root_writes_file(tmp_path: Path) -> None:
    """generate -o inside the project root writes the README there."""
    out = tmp_path / "docs" / "README.md"
    result = runner.invoke(app, ["generate", str(tmp_path), "-o", str(out)])

    assert result.exit_code == 0, result.output
    assert out.exists()
    assert out.read_text(encoding="utf-8").strip()


def test_quickstart_flag_overrides_project_template(tmp_path: Path) -> None:
    (tmp_path / ".docucraft.toml").write_text('[generator]\ntemplate = "api"\n')
    (tmp_path / "main.py").write_text("print('hello')\n")
    with (
        patch("docucraft.cli.settings", settings.model_copy(deep=True)),
        patch("docucraft.generator.core.get_provider") as provider,
    ):
        provider.return_value.generate = AsyncMock(
            return_value=LLMResponse(content="", model="test", error="offline")
        )
        result = runner.invoke(app, ["generate", str(tmp_path), "--template", "quickstart"])

    assert result.exit_code == 0, result.output
    prompt = provider.return_value.generate.call_args.args[0]
    assert "Usage with one runnable example" in prompt
    readme = (tmp_path / "README.md").read_text(encoding="utf-8")
    assert "python main.py --help" in readme
    assert "## API Reference" not in readme
    assert "## Contributing" not in readme


def test_scan_repeatable_exclude(tmp_path: Path) -> None:
    """Exclude files and prune matching directories for this invocation only."""
    included = ("app.js", "src/app.min.js", "src/vendor-old/lib.js")
    for name in (*included, "node_modules/pkg.js"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("export default 1;", encoding="utf-8")

    args = ["scan", str(tmp_path), "--json"]
    result = runner.invoke(app, [*args, "--exclude", "*.min.js", "--exclude", "src/vendor-*"])
    assert result.exit_code == 0, result.output
    report = json.loads(result.output)
    assert report["total_files"] == 1
    assert report["directory_structure"].strip() == "src/"

    unfiltered = runner.invoke(app, args)
    assert unfiltered.exit_code == 0, unfiltered.output
    assert json.loads(unfiltered.output)["total_files"] == len(included)
