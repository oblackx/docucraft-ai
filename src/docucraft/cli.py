"""CLI entry point for DocuCraft AI."""

import asyncio
import json
import textwrap
from dataclasses import asdict
from pathlib import Path
from typing import Annotated, Any

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.prompt import Confirm

from docucraft.analyzer import analyze_codebase
from docucraft.config import apply_toml_config, settings
from docucraft.generator import generate_readme
from docucraft.scanner import scan_codebase

app = typer.Typer(
    name="docucraft",
    help="AI-powered README generator for codebases",
    add_completion=False,
    no_args_is_help=True,
    rich_markup_mode="rich",
)

console = Console()


def _serialize(obj: Any) -> Any:
    """JSON-serialization helper for scan/analyze output."""
    if hasattr(obj, "__dataclass_fields__"):
        return asdict(obj)
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, set):
        return list(obj)
    return obj


def version_callback(value: bool) -> None:
    if value:
        console.print("docucraft-ai v0.1.0")
        raise typer.Exit()


@app.callback()
def main(
    version: Annotated[
        bool | None,
        typer.Option(
            "--version",
            "-v",
            callback=version_callback,
            is_eager=True,
            help="Show version and exit",
        ),
    ] = None,
    verbose: Annotated[
        bool,
        typer.Option("--verbose", "-V", help="Enable verbose output"),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Scan and analyze but don't generate README"),
    ] = False,
) -> None:
    """DocuCraft AI - Generate professional READMEs from codebases using AI."""
    settings.verbose = verbose
    settings.dry_run = dry_run
    # Apply .docucraft.toml (lowest priority; env vars and CLI flags win later).
    apply_toml_config(settings, settings.project_root)


@app.command()
def generate(  # noqa: PLR0913, PLR0917 (Typer CLI surface: many legitimate options)
    path: Annotated[
        Path,
        typer.Argument(
            help="Path to the codebase directory",
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            resolve_path=True,
        ),
    ] = Path.cwd(),
    output: Annotated[
        Path | None,
        typer.Option(
            "--output", "-o", help="Output file path (default: README.md in target directory)"
        ),
    ] = None,
    provider: Annotated[
        str | None,
        typer.Option("--provider", "-p", help="LLM provider: ollama, openai, anthropic"),
    ] = None,
    model: Annotated[
        str | None,
        typer.Option("--model", "-m", help="Model to use (provider-specific)"),
    ] = None,
    template: Annotated[
        str | None,
        typer.Option(
            "--template", "-t", help="README template: comprehensive, minimal, quickstart, api"
        ),
    ] = None,
    custom_instructions: Annotated[
        str | None,
        typer.Option("--instructions", "-i", help="Custom instructions for the generator"),
    ] = None,
    target_audience: Annotated[
        str,
        typer.Option("--audience", "-a", help="Target audience: developers, users, beginners"),
    ] = "developers",
    force: Annotated[
        bool,
        typer.Option("--force", "-f", help="Overwrite existing README without confirmation"),
    ] = False,
) -> None:
    """Generate a README.md for the specified codebase."""
    # Override settings from CLI
    if provider:
        settings.llm.provider = provider  # type: ignore
    if model:
        settings.llm.model = model

    settings.project_root = path
    apply_toml_config(settings, path)
    if template:
        settings.generator.template = template
    output_file = output or (path / "README.md")

    # Contain the output file inside the project root: reject directory targets
    # and paths escaping the root (path traversal) with a clean error.
    project_root_resolved = path.resolve()
    try:
        output_file = output_file.resolve()
        output_file.relative_to(project_root_resolved)
    except ValueError:
        console.print(
            f"[red]Error:[/red] Output file '{output_file}' escapes the project root "
            f"'{project_root_resolved}'. Use a path inside the project directory."
        )
        raise typer.Exit(1)
    if output_file.is_dir():
        console.print(f"[red]Error:[/red] Output path '{output_file}' is a directory, not a file.")
        raise typer.Exit(1)

    console.print(
        Panel.fit(
            f"[bold cyan]DocuCraft AI[/bold cyan] - README Generator\n"
            f"Target: [green]{path}[/green]\n"
            f"Output: [green]{output_file}[/green]\n"
            f"Provider: [yellow]{settings.llm.provider}[/yellow]"
            f" ([yellow]{settings.llm.model}[/yellow])",
            title="Configuration",
            border_style="cyan",
        )
    )

    # Check if output exists
    if output_file.exists() and not force:
        if not Confirm.ask(f"[yellow]{output_file}[/yellow] already exists. Overwrite?"):
            console.print("[red]Aborted.[/red]")
            raise typer.Exit()

    async def run_generation() -> None:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True,
        ) as progress:
            # Step 1: Scan
            scan_task = progress.add_task("Scanning codebase...", total=None)
            scan_result = scan_codebase(path)
            progress.update(
                scan_task,
                description=(
                    f"[green]✓[/green] Scanned {scan_result.total_files} files "
                    f"({scan_result.total_lines:,} LOC)"
                ),
            )

            # Step 2: Analyze
            analysis_task = progress.add_task("Analyzing structure...", total=None)
            analysis = analyze_codebase(scan_result)
            progress.update(
                analysis_task,
                description=(
                    f"[green]✓[/green] Analyzed: "
                    f"{len(analysis.structure.modules)} modules, "
                    f"{len(analysis.structure.classes)} classes"
                ),
            )

            if settings.dry_run:
                console.print("\n[bold]Dry run - Scan Results:[/bold]")
                console.print(f"  Files: {scan_result.total_files}")
                console.print(f"  Lines: {scan_result.total_lines:,}")
                console.print(
                    f"  Languages: "
                    f"{', '.join(f'{k} ({v})' for k, v in scan_result.languages.items())}"
                )
                console.print(f"  Tech Stack: {analysis.tech_stack}")
                console.print(f"  Complexity: {analysis.complexity_score}/100")
                console.print(f"  Doc Coverage: {analysis.documentation_coverage}%")
                console.print(f"  Test Coverage: {analysis.test_coverage_estimate}%")
                return

            # Step 3: Generate
            gen_task = progress.add_task("Generating README with AI...", total=None)
            readme_content = await generate_readme(
                scan_result=scan_result,
                analysis=analysis,
                custom_instructions=custom_instructions or "",
                target_audience=target_audience,
                template=settings.generator.template,
            )
            progress.update(gen_task, description="[green]✓[/green] README generated")

        # Write output (create parent directories if needed).
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text(readme_content, encoding="utf-8")
        console.print(
            f"\n[bold green]Success![/bold green] README written to [cyan]{output_file}[/cyan]"
        )

    asyncio.run(run_generation())


@app.command()
def scan(
    path: Annotated[
        Path,
        typer.Argument(
            help="Path to the codebase directory",
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            resolve_path=True,
        ),
    ] = Path.cwd(),
    json_output: Annotated[
        bool,
        typer.Option("--json", "-j", help="Output scan results as JSON"),
    ] = False,
    exclude: Annotated[
        list[str] | None,
        typer.Option(
            "--exclude", help="Skip a name or project-relative glob. Repeat for more patterns."
        ),
    ] = None,
) -> None:
    """Scan a codebase and display structure/statistics."""
    settings.project_root = path
    apply_toml_config(settings, path)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True,
    ) as progress:
        task = progress.add_task("Scanning codebase...", total=None)
        scan_result = scan_codebase(path, exclude=tuple(exclude or ()))
        progress.update(
            task, description=f"[green]✓[/green] Scanned {scan_result.total_files} files"
        )

    if json_output:
        console.print_json(
            json.dumps(
                {
                    "project_root": str(scan_result.project_root),
                    "total_files": scan_result.total_files,
                    "total_lines": scan_result.total_lines,
                    "languages": scan_result.languages,
                    "language_stats": scan_result.get_language_stats(),
                    "dependency_files": [
                        {
                            "path": df.relative_path,
                            "type": df.type,
                            "dependencies": df.dependencies,
                        }
                        for df in scan_result.dependency_files
                    ],
                    "directory_structure": scan_result.directory_structure,
                },
                default=_serialize,
                indent=2,
            )
        )
    else:
        languages = ", ".join(
            f"{k} ({v})" for k, v in sorted(scan_result.languages.items(), key=lambda x: -x[1])[:8]
        )
        console.print(
            Panel.fit(
                f"[bold]Scan Results for {path.name}[/bold]\n\n"
                f"📁 Files: [cyan]{scan_result.total_files}[/cyan]\n"
                f"📝 Lines of Code: [cyan]{scan_result.total_lines:,}[/cyan]\n"
                f"🗣 Languages: [cyan]{languages}[/cyan]\n"
                f"📦 Dependencies: [cyan]{len(scan_result.dependency_files)}[/cyan] file(s)\n"
                f"📂 Structure:\n{scan_result.directory_structure or '  (empty)'}",
                title="Codebase Scan",
                border_style="green",
            )
        )


@app.command()
def analyze(
    path: Annotated[
        Path,
        typer.Argument(
            help="Path to the codebase directory",
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            resolve_path=True,
        ),
    ] = Path.cwd(),
    json_output: Annotated[
        bool,
        typer.Option("--json", "-j", help="Output analysis as JSON"),
    ] = False,
) -> None:
    """Analyze a codebase and display insights."""
    settings.project_root = path
    apply_toml_config(settings, path)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True,
    ) as progress:
        scan_task = progress.add_task("Scanning...", total=None)
        scan_result = scan_codebase(path)
        progress.update(scan_task, description="[green]✓[/green] Scanned")

        analysis_task = progress.add_task("Analyzing...", total=None)
        analysis = analyze_codebase(scan_result)
        progress.update(analysis_task, description="[green]✓[/green] Analyzed")

    if json_output:
        console.print_json(
            json.dumps(
                {
                    "metadata": _serialize(analysis.metadata),
                    "structure": _serialize(analysis.structure),
                    "tech_stack": analysis.tech_stack,
                    "complexity_score": analysis.complexity_score,
                    "documentation_coverage": analysis.documentation_coverage,
                    "test_coverage_estimate": analysis.test_coverage_estimate,
                    "key_files": analysis.key_files,
                },
                default=_serialize,
                indent=2,
            )
        )
    else:
        meta = analysis.metadata
        tech_stack_str = (
            "\n".join(f"  {cat}: {', '.join(techs)}" for cat, techs in analysis.tech_stack.items())
            or "  Not detected"
        )
        console.print(
            Panel.fit(
                f"[bold]Analysis Results for {path.name}[/bold]\n\n"
                f"📋 [bold]Metadata[/bold]\n"
                f"  Name: [cyan]{meta.name or 'Unknown'}[/cyan]\n"
                f"  Version: [cyan]{meta.version or 'Unknown'}[/cyan]\n"
                f"  Description: [cyan]{meta.description or 'None'}[/cyan]\n"
                f"  Author: [cyan]{meta.author or 'Unknown'}[/cyan]\n"
                f"  License: [cyan]{meta.license or 'Unknown'}[/cyan]\n\n"
                f"🏗 [bold]Structure[/bold]\n"
                f"  Modules: [cyan]{len(analysis.structure.modules)}[/cyan]\n"
                f"  Classes: [cyan]{len(analysis.structure.classes)}[/cyan]\n"
                f"  Functions: [cyan]{len(analysis.structure.functions)}[/cyan]\n"
                f"  Entry Points: [cyan]{len(analysis.structure.entry_points)}[/cyan]\n\n"
                f"🛠 [bold]Tech Stack[/bold]\n"
                f"{tech_stack_str}\n\n"
                f"📊 [bold]Metrics[/bold]\n"
                f"  Complexity: [cyan]{analysis.complexity_score}/100[/cyan]\n"
                f"  Doc Coverage: [cyan]{analysis.documentation_coverage}%[/cyan]\n"
                f"  Test Coverage: [cyan]{analysis.test_coverage_estimate}%[/cyan]",
                title="Codebase Analysis",
                border_style="blue",
            )
        )


@app.command()
def config(
    show: Annotated[
        bool,
        typer.Option("--show", "-s", help="Show current configuration"),
    ] = False,
    set_provider: Annotated[
        str | None,
        typer.Option("--set-provider", help="Set LLM provider (ollama, openai, anthropic)"),
    ] = None,
    set_model: Annotated[
        str | None,
        typer.Option("--set-model", help="Set LLM model"),
    ] = None,
) -> None:
    """Manage DocuCraft configuration."""
    if show or (not set_provider and not set_model):
        console.print(
            Panel.fit(
                f"[bold]Current Configuration[/bold]\n\n"
                f"[bold]LLM[/bold]\n"
                f"  Provider: [cyan]{settings.llm.provider}[/cyan]\n"
                f"  Model: [cyan]{settings.llm.model}[/cyan]\n"
                f"  Base URL: [cyan]{settings.llm.base_url}[/cyan]\n"
                f"  Temperature: [cyan]{settings.llm.temperature}[/cyan]\n"
                f"  Max Tokens: [cyan]{settings.llm.max_tokens}[/cyan]\n\n"
                f"[bold]Scanner[/bold]\n"
                f"  Max File Size: [cyan]{settings.scanner.max_file_size_kb} KB[/cyan]\n"
                f"  Excluded Dirs: [cyan]{len(settings.scanner.excluded_dirs)}[/cyan]\n\n"
                f"[bold]Generator[/bold]\n"
                f"  Template: [cyan]{settings.generator.template}[/cyan]\n"
                f"  Output File: [cyan]{settings.generator.output_file}[/cyan]",
                title="Configuration",
                border_style="yellow",
            )
        )

    if set_provider:
        settings.llm.provider = set_provider  # type: ignore
        console.print(f"[green]Provider set to {set_provider}[/green]")

    if set_model:
        settings.llm.model = set_model
        console.print(f"[green]Model set to {set_model}[/green]")


@app.command()
def init(
    path: Annotated[
        Path,
        typer.Argument(
            help="Project directory to initialize",
            exists=True,
            file_okay=False,
            dir_okay=True,
            readable=True,
            resolve_path=True,
        ),
    ] = Path.cwd(),
) -> None:
    """Initialize a .docucraft config file in the project."""
    config_file = path / ".docucraft.toml"

    if config_file.exists():
        if not Confirm.ask(f"[yellow]{config_file}[/yellow] already exists. Overwrite?"):
            return

    config_content = textwrap.dedent("""
    # DocuCraft AI Configuration
    # Place this file in your project root

    [llm]
    provider = "ollama"  # ollama, openai, anthropic
    model = "llama3.1:8b"
    # base_url = "http://localhost:11434"  # for ollama
    # api_key = ""  # for openai/anthropic (or use env vars)
    temperature = 0.3
    max_tokens = 4096

    [scanner]
    max_file_size_kb = 500
    # excluded_dirs = [".git", "node_modules", "dist", "build", "__pycache__", ".venv", "venv"]
    # supported_extensions = [
    #     ".py", ".js", ".ts", ".java", ".php", ".go", ".rs", ".cpp", ".c", ".h",
    #     ".cs", ".rb", ".swift", ".kt", ".scala", ".html", ".css", ".json",
    #     ".yaml", ".yml", ".toml", ".md", ".sql", ".sh", ".dockerfile",
    # ]

    [generator]
    template = "comprehensive"  # comprehensive, minimal, quickstart, api
    include_badges = true
    include_toc = true
    include_installation = true
    include_usage = true
    include_api_docs = true
    include_contributing = true
    include_license = true
    output_file = "README.md"
    """).strip()

    config_file.write_text(config_content, encoding="utf-8")
    console.print(f"[green]Created {config_file}[/green]")


if __name__ == "__main__":
    app()
