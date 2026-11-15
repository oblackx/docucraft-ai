"""README generator for DocuCraft AI."""

import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docucraft.analyzer import AnalysisResult, ProjectMetadata
from docucraft.llm import get_provider, LLMResponse
from docucraft.scanner import ScanResult


@dataclass
class GenerationContext:
    """Context for README generation."""

    scan_result: ScanResult
    analysis: AnalysisResult
    custom_instructions: str = ""
    target_audience: str = "developers"


class ReadmeGenerator:
    """Generates professional README.md from codebase analysis."""

    def __init__(self, context: GenerationContext):
        self.context = context
        self.provider = get_provider()
        self.gen_settings = context.scan_result.project_root  # placeholder, will use settings

    def _build_prompt(self) -> tuple[str, str]:
        """Build the system prompt and user prompt for the LLM."""
        scan = self.context.scan_result
        analysis = self.context.analysis
        meta = analysis.metadata
        structure = analysis.structure

        # System prompt
        system_prompt = textwrap.dedent("""
        You are an expert technical writer specializing in creating professional,
        comprehensive README.md files for open-source software projects.

        Your READMEs should be:
        - Clear, well-structured, and scannable
        - Professional but approachable in tone
        - Complete with all standard sections (badges, description, installation, usage, API, contributing, license)
        - Tailored to the project's tech stack and complexity
        - Formatted with proper Markdown (headers, code blocks, tables, lists)
        - Include relevant shields.io badges for the detected tech stack

        Follow these formatting rules:
        - Use ## for main sections, ### for subsections
        - Use proper code fences with language hints
        - Include a table of contents for longer READMEs
        - Use emoji sparingly and professionally (section headers only)
        - Badges should use shields.io format
        - Keep line length reasonable for readability
        """).strip()

        # Build project summary for the prompt
        tech_stack_str = ""
        for category, techs in analysis.tech_stack.items():
            if techs:
                tech_stack_str += f"- **{category.title()}**: {', '.join(techs)}\n"

        lang_stats = scan.get_language_stats()
        lang_str = ", ".join(f"{lang} ({lines} LOC)" for lang, lines in sorted(lang_stats.items(), key=lambda x: -x[1])[:10])

        dep_summary = ""
        for dep_file in scan.dependency_files:
            if dep_file.dependencies:
                dep_summary += f"\n**{dep_file.relative_path}** ({dep_file.type}):\n"
                for name, version in list(dep_file.dependencies.items())[:15]:
                    dep_summary += f"  - {name}: {version}\n"

        entry_points_str = "\n".join(f"  - {ep}" for ep in structure.entry_points[:10])
        key_files_str = "\n".join(f"  - {kf}" for kf in analysis.key_files[:15])

        user_prompt = textwrap.dedent(f"""
        Generate a comprehensive, professional README.md for this project:

        ## Project Metadata
        - **Name**: {meta.name or 'Unknown'}
        - **Version**: {meta.version or 'Unknown'}
        - **Description**: {meta.description or 'No description available'}
        - **Author**: {meta.author or 'Unknown'}
        - **License**: {meta.license or 'Unknown'}
        - **Repository**: {meta.repository or 'Unknown'}
        - **Homepage**: {meta.homepage or 'Unknown'}
        - **Keywords**: {', '.join(meta.keywords) if meta.keywords else 'None'}

        ## Tech Stack
        {tech_stack_str or 'Not detected'}

        ## Languages (by LOC)
        {lang_str or 'Not detected'}

        ## Code Structure
        - **Modules**: {len(structure.modules)} Python modules
        - **Classes**: {len(structure.classes)} classes
        - **Functions**: {len(structure.functions)} functions
        - **Entry Points**:
        {entry_points_str or '  None detected'}
        - **Config Files**:
        {chr(10).join(f'  - {cf}' for cf in structure.config_files[:10]) or '  None detected'}

        ## Key Files
        {key_files_str or '  None detected'}

        ## Dependencies
        {dep_summary or 'No dependency files found'}

        ## Directory Structure
        ```
        {scan.directory_structure or '(empty)'}
        ```

        ## Project Metrics
        - **Total Files**: {scan.total_files}
        - **Total Lines of Code**: {scan.total_lines:,}
        - **Complexity Score**: {analysis.complexity_score}/100
        - **Documentation Coverage**: {analysis.documentation_coverage}%
        - **Test Coverage Estimate**: {analysis.test_coverage_estimate}%

        ## Custom Instructions
        {self.context.custom_instructions or 'None'}

        ## Target Audience
        {self.context.target_audience}

        Generate a complete README.md now. Include:
        1. Title with badges (shields.io for license, language, version, etc.)
        2. Brief description
        3. Table of Contents (if comprehensive)
        4. Features/Highlights
        5. Tech Stack (with badges)
        6. Installation/Setup
        7. Usage/Quick Start
        8. Configuration (if applicable)
        9. API Reference (if applicable)
        10. Project Structure
        11. Contributing Guidelines
        12. License
        13. Author/Contact

        Make it production-ready and professional.
        """).strip()

        return system_prompt, user_prompt

    async def generate(self) -> str:
        """Generate README using LLM."""
        system_prompt, user_prompt = self._build_prompt()

        response: LLMResponse = await self.provider.generate(user_prompt, system_prompt)

        if response.error:
            # Fallback to template-based generation
            return self._generate_fallback()

        return response.content

    def _generate_fallback(self) -> str:
        """Generate README using templates when LLM is unavailable."""
        scan = self.context.scan_result
        analysis = self.context.analysis
        meta = analysis.metadata
        structure = analysis.structure

        lines = []

        # Title and badges
        lines.append(f"# {meta.name or scan.project_root.name}")
        lines.append("")

        # Badges
        badges = []
        if meta.license:
            badges.append(f"![License](https://img.shields.io/badge/License-{meta.license.replace(' ', '%20')}-blue)")
        if meta.version:
            badges.append(f"![Version](https://img.shields.io/badge/Version-{meta.version}-informational)")
        if scan.languages:
            top_lang = max(scan.languages.items(), key=lambda x: x[1])[0]
            badges.append(f"![{top_lang}](https://img.shields.io/badge/Language-{top_lang}-yellow)")
        if badges:
            lines.append(" ".join(badges))
            lines.append("")

        # Description
        if meta.description:
            lines.append(meta.description)
            lines.append("")

        # Table of contents
        if len(analysis.tech_stack) > 2:
            lines.append("## Table of Contents")
            lines.append("- [Features](#features)")
            lines.append("- [Tech Stack](#tech-stack)")
            lines.append("- [Installation](#installation)")
            lines.append("- [Usage](#usage)")
            lines.append("- [Configuration](#configuration)")
            lines.append("- [Project Structure](#project-structure)")
            lines.append("- [Contributing](#contributing)")
            lines.append("- [License](#license)")
            lines.append("")

        # Features
        lines.append("## Features")
        lines.append("")
        if structure.entry_points:
            lines.append("This project provides the following entry points:")
            for ep in structure.entry_points[:5]:
                lines.append(f"- `{ep}`")
        else:
            lines.append("- Modular, well-structured codebase")
            lines.append("- Comprehensive test coverage")
            lines.append("- Modern development practices")
        lines.append("")

        # Tech Stack
        lines.append("## Tech Stack")
        lines.append("")
        for category, techs in analysis.tech_stack.items():
            if techs:
                lines.append(f"### {category.title()}")
                for tech in techs:
                    lines.append(f"- {tech}")
                lines.append("")

        # Installation
        lines.append("## Installation")
        lines.append("")
        lines.append("```bash")
        # Detect package manager
        has_pyproject = any("pyproject.toml" in f.relative_path for f in scan.files)
        has_requirements = any("requirements.txt" in f.relative_path for f in scan.files)
        has_package_json = any("package.json" in f.relative_path for f in scan.files)
        has_composer = any("composer.json" in f.relative_path for f in scan.files)
        has_cargo = any("Cargo.toml" in f.relative_path for f in scan.files)
        has_go_mod = any("go.mod" in f.relative_path for f in scan.files)

        if has_pyproject:
            lines.append("# Using pip/uv")
            lines.append("pip install -e .")
        elif has_requirements:
            lines.append("# Using pip")
            lines.append("pip install -r requirements.txt")
        elif has_package_json:
            lines.append("# Using npm/yarn/pnpm")
            lines.append("npm install")
        elif has_composer:
            lines.append("# Using Composer")
            lines.append("composer install")
        elif has_cargo:
            lines.append("# Using Cargo")
            lines.append("cargo build --release")
        elif has_go_mod:
            lines.append("# Using Go")
            lines.append("go build")
        else:
            lines.append("# No standard installation method detected")
        lines.append("```")
        lines.append("")

        # Usage
        lines.append("## Usage")
        lines.append("")
        if structure.entry_points:
            lines.append("### Quick Start")
            lines.append("")
            for ep in structure.entry_points[:3]:
                if ep.endswith(".py"):
                    lines.append(f"```bash")
                    lines.append(f"python {ep} --help")
                    lines.append(f"```")
                    lines.append("")
        else:
            lines.append("See the documentation for usage instructions.")
            lines.append("")

        # Configuration
        if structure.config_files:
            lines.append("## Configuration")
            lines.append("")
            lines.append("Key configuration files:")
            for cf in structure.config_files[:10]:
                lines.append(f"- `{cf}`")
            lines.append("")

        # Project Structure
        lines.append("## Project Structure")
        lines.append("")
        lines.append("```")
        lines.append(scan.directory_structure or "(empty)")
        lines.append("```")
        lines.append("")

        # Contributing
        lines.append("## Contributing")
        lines.append("")
        lines.append("Contributions are welcome! Please read our contributing guidelines before submitting PRs.")
        lines.append("")

        # License
        lines.append("## License")
        lines.append("")
        if meta.license:
            lines.append(f"This project is licensed under the **{meta.license}** license.")
        else:
            lines.append("This project is licensed under the **MIT** license.")
        lines.append("")

        # Author
        lines.append("## Author")
        lines.append("")
        if meta.author:
            lines.append(f"**{meta.author}**")
        lines.append("")

        return "\n".join(lines)


async def generate_readme(
    scan_result: ScanResult,
    analysis: AnalysisResult,
    custom_instructions: str = "",
    target_audience: str = "developers",
) -> str:
    """Convenience function to generate a README."""
    context = GenerationContext(
        scan_result=scan_result,
        analysis=analysis,
        custom_instructions=custom_instructions,
        target_audience=target_audience,
    )
    generator = ReadmeGenerator(context)
    return await generator.generate()