"""README generator for DocuCraft AI."""

import textwrap
from dataclasses import dataclass
from shlex import quote

from docucraft.analyzer import AnalysisResult, CodeStructure, ProjectMetadata
from docucraft.llm import LLMResponse, get_provider
from docucraft.scanner import ScanResult

MIN_TECH_STACK_SECTIONS = 2


@dataclass
class GenerationContext:
    """Context for README generation."""

    scan_result: ScanResult
    analysis: AnalysisResult
    custom_instructions: str = ""
    target_audience: str = "developers"
    template: str = "comprehensive"


def _inclusion_list(template: str) -> str:
    """Return the numbered section list a README should include, per template."""
    if template == "quickstart":
        items = [
            "1. Title with badges (shields.io)",
            "2. Installation",
            "3. Usage with one runnable example",
        ]
    elif template == "minimal":
        items = [
            "1. Title with badges (shields.io)",
            "2. Brief description",
            "3. Installation/Setup",
            "4. Usage/Quick Start",
            "5. License",
        ]
    elif template == "api":
        items = [
            "1. Title with badges (shields.io)",
            "2. Brief description",
            "3. Installation/Setup",
            "4. Quick Start",
            "5. API Reference (endpoints, classes, functions)",
            "6. Project Structure",
            "7. License",
        ]
    else:  # comprehensive (default)
        items = [
            "1. Title with badges (shields.io for license, language, version, etc.)",
            "2. Brief description",
            "3. Table of Contents",
            "4. Features/Highlights",
            "5. Tech Stack (with badges)",
            "6. Installation/Setup",
            "7. Usage/Quick Start",
            "8. Configuration (if applicable)",
            "9. API Reference (if applicable)",
            "10. Project Structure",
            "11. Contributing Guidelines",
            "12. License",
            "13. Author/Contact",
        ]
    return "\n".join(items)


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
        - Complete with all standard sections (badges, description,
          installation, usage, API, contributing, license)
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
        lang_str = ", ".join(
            f"{lang} ({lines} LOC)"
            for lang, lines in sorted(lang_stats.items(), key=lambda x: -x[1])[:10]
        )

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
        - **Name**: {meta.name or "Unknown"}
        - **Version**: {meta.version or "Unknown"}
        - **Description**: {meta.description or "No description available"}
        - **Author**: {meta.author or "Unknown"}
        - **License**: {meta.license or "Unknown"}
        - **Repository**: {meta.repository or "Unknown"}
        - **Homepage**: {meta.homepage or "Unknown"}
        - **Keywords**: {", ".join(meta.keywords) if meta.keywords else "None"}

        ## Tech Stack
        {tech_stack_str or "Not detected"}

        ## Languages (by LOC)
        {lang_str or "Not detected"}

        ## Code Structure
        - **Modules**: {len(structure.modules)} Python modules
        - **Classes**: {len(structure.classes)} classes
        - **Functions**: {len(structure.functions)} functions
        - **Entry Points**:
        {entry_points_str or "  None detected"}
        - **Config Files**:
        {chr(10).join(f"  - {cf}" for cf in structure.config_files[:10]) or "  None detected"}

        ## Key Files
        {key_files_str or "  None detected"}

        ## Dependencies
        {dep_summary or "No dependency files found"}

        ## Directory Structure
        ```
        {scan.directory_structure or "(empty)"}
        ```

        ## Project Metrics
        - **Total Files**: {scan.total_files}
        - **Total Lines of Code**: {scan.total_lines:,}
        - **Complexity Score**: {analysis.complexity_score}/100
        - **Documentation Coverage**: {analysis.documentation_coverage}%
        - **Test Coverage Estimate**: {analysis.test_coverage_estimate}%

        ## Custom Instructions
        {self.context.custom_instructions or "None"}

        ## Target Audience
        {self.context.target_audience}

        Generate a complete README.md now using the **{self.context.template}** template. Include:
        {_inclusion_list(self.context.template)}

        Make it production-ready and professional.
        """).strip()

        return system_prompt, user_prompt

    async def generate(self) -> str:
        """Generate README using LLM."""
        system_prompt, user_prompt = self._build_prompt()

        response: LLMResponse = await self.provider.generate(user_prompt, system_prompt)

        if response.error:
            # Fallback to template-based generation
            return self._generate_fallback(self.context.template)

        return response.content

    def _generate_fallback(self, template: str = "comprehensive") -> str:
        """Generate README using templates when LLM is unavailable."""
        scan = self.context.scan_result
        analysis = self.context.analysis
        meta = analysis.metadata
        structure = analysis.structure

        if template == "quickstart":
            return self._generate_quickstart(scan, analysis, meta, structure)
        if template == "minimal":
            return self._generate_minimal(scan, analysis, meta, structure)
        if template == "api":
            return self._generate_api(scan, analysis, meta, structure)
        return self._generate_comprehensive(scan, analysis, meta, structure)

    def _generate_comprehensive(
        self,
        scan: ScanResult,
        analysis: AnalysisResult,
        meta: ProjectMetadata,
        structure: CodeStructure,
    ) -> str:
        """Full-featured README fallback template."""
        lines: list[str] = []
        lines.extend(self._title_lines(scan, meta))
        lines.extend(self._badge_lines(meta, scan))
        lines.extend(self._description_lines(meta))
        lines.extend(self._table_of_contents_lines(analysis))
        lines.extend(self._features_lines(structure))
        lines.extend(self._tech_stack_lines(analysis))
        lines.extend(self._installation_lines(scan))
        lines.extend(self._usage_lines(structure))
        lines.extend(self._configuration_lines(structure))
        lines.extend(self._project_structure_lines(scan))
        lines.extend(self._contributing_lines())
        lines.extend(self._license_lines(meta))
        lines.extend(self._author_lines(meta))
        return "\n".join(lines)

    @staticmethod
    def _title_lines(scan: ScanResult, meta: ProjectMetadata) -> list[str]:
        return [f"# {meta.name or scan.project_root.name}", ""]

    @staticmethod
    def _badge_lines(meta: ProjectMetadata, scan: ScanResult) -> list[str]:
        badges: list[str] = []
        if meta.license:
            badges.append(
                f"![License](https://img.shields.io/badge/License-"
                f"{meta.license.replace(' ', '%20')}-blue)"
            )
        if meta.version:
            badges.append(
                f"![Version](https://img.shields.io/badge/Version-{meta.version}-informational)"
            )
        if scan.languages:
            top_lang = max(scan.languages.items(), key=lambda x: x[1])[0]
            badges.append(f"![{top_lang}](https://img.shields.io/badge/Language-{top_lang}-yellow)")
        if not badges:
            return []
        return [" ".join(badges), ""]

    @staticmethod
    def _description_lines(meta: ProjectMetadata) -> list[str]:
        if not meta.description:
            return []
        return [meta.description, ""]

    @staticmethod
    def _table_of_contents_lines(analysis: AnalysisResult) -> list[str]:
        if len(analysis.tech_stack) <= MIN_TECH_STACK_SECTIONS:
            return []
        return [
            "## Table of Contents",
            "- [Features](#features)",
            "- [Tech Stack](#tech-stack)",
            "- [Installation](#installation)",
            "- [Usage](#usage)",
            "- [Configuration](#configuration)",
            "- [Project Structure](#project-structure)",
            "- [Contributing](#contributing)",
            "- [License](#license)",
            "",
        ]

    @staticmethod
    def _features_lines(structure: CodeStructure) -> list[str]:
        lines: list[str] = ["## Features", ""]
        if structure.entry_points:
            lines.append("This project provides the following entry points:")
            for ep in structure.entry_points[:5]:
                lines.append(f"- `{ep}`")
        else:
            lines.append("- Modular, well-structured codebase")
            lines.append("- Comprehensive test coverage")
            lines.append("- Modern development practices")
        lines.append("")
        return lines

    @staticmethod
    def _tech_stack_lines(analysis: AnalysisResult) -> list[str]:
        lines: list[str] = ["## Tech Stack", ""]
        for category, techs in analysis.tech_stack.items():
            if techs:
                lines.append(f"### {category.title()}")
                for tech in techs:
                    lines.append(f"- {tech}")
                lines.append("")
        return lines

    @staticmethod
    def _installation_lines(scan: ScanResult) -> list[str]:
        lines: list[str] = ["## Installation", "", "```bash"]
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
        return lines

    @staticmethod
    def _usage_lines(structure: CodeStructure) -> list[str]:
        lines: list[str] = ["## Usage", ""]
        if structure.entry_points:
            lines.append("### Quick Start")
            lines.append("")
            for ep in structure.entry_points[:3]:
                if ep.endswith(".py"):
                    lines.append("```bash")
                    lines.append(f"python {ep} --help")
                    lines.append("```")
                    lines.append("")
        else:
            lines.append("See the documentation for usage instructions.")
            lines.append("")
        return lines

    @staticmethod
    def _configuration_lines(structure: CodeStructure) -> list[str]:
        if not structure.config_files:
            return []
        lines: list[str] = ["## Configuration", "", "Key configuration files:"]
        for cf in structure.config_files[:10]:
            lines.append(f"- `{cf}`")
        lines.append("")
        return lines

    @staticmethod
    def _project_structure_lines(scan: ScanResult) -> list[str]:
        return [
            "## Project Structure",
            "",
            "```",
            scan.directory_structure or "(empty)",
            "```",
            "",
        ]

    @staticmethod
    def _contributing_lines() -> list[str]:
        return [
            "## Contributing",
            "",
            "Contributions are welcome! Please read our contributing guidelines "
            "before submitting PRs.",
            "",
        ]

    @staticmethod
    def _license_lines(meta: ProjectMetadata) -> list[str]:
        lines: list[str] = ["## License", ""]
        if meta.license:
            lines.append(f"This project is licensed under the **{meta.license}** license.")
        else:
            lines.append("This project is licensed under the **MIT** license.")
        lines.append("")
        return lines

    @staticmethod
    def _author_lines(meta: ProjectMetadata) -> list[str]:
        lines: list[str] = ["## Author", ""]
        if meta.author:
            lines.append(f"**{meta.author}**")
        lines.append("")
        return lines

    def _generate_quickstart(
        self,
        scan: ScanResult,
        analysis: AnalysisResult,
        meta: ProjectMetadata,
        structure: CodeStructure,
    ) -> str:
        """Show installation and one usage example based on a detected entry point."""
        lines = self._title_lines(scan, meta)
        lines.extend(self._badge_lines(meta, scan))
        lines.extend(self._installation_lines(scan))
        lines.extend(["## Usage", ""])
        for entry in structure.entry_points:
            if entry.endswith((".py", ".js")):
                runtime = "python" if entry.endswith(".py") else "node"
                path = "./" + entry if entry.startswith("-") else entry
                lines.extend(["```bash", f"{runtime} {quote(path)} --help", "```", ""])
                break
        else:
            lines.extend(["See the documentation for usage instructions.", ""])
        return "\n".join(lines)

    def _generate_minimal(
        self,
        scan: ScanResult,
        analysis: AnalysisResult,
        meta: ProjectMetadata,
        structure: CodeStructure,
    ) -> str:
        """Minimal README fallback template."""
        lines = []
        lines.append(f"# {meta.name or scan.project_root.name}")
        lines.append("")
        if meta.description:
            lines.append(meta.description)
            lines.append("")
        lines.append("## Installation")
        lines.append("")
        lines.append("```bash")
        lines.append("pip install -e .")
        lines.append("```")
        lines.append("")
        lines.append("## Usage")
        lines.append("")
        if structure.entry_points:
            for ep in structure.entry_points[:3]:
                lines.append("```bash")
                lines.append(f"python {ep}")
                lines.append("```")
                lines.append("")
        lines.append("## License")
        lines.append("")
        lines.append(f"This project is licensed under the **{meta.license or 'MIT'}** license.")
        lines.append("")
        return "\n".join(lines)

    def _generate_api(
        self,
        scan: ScanResult,
        analysis: AnalysisResult,
        meta: ProjectMetadata,
        structure: CodeStructure,
    ) -> str:
        """API-focused README fallback template."""
        lines = []
        lines.append(f"# {meta.name or scan.project_root.name}")
        lines.append("")
        if meta.description:
            lines.append(meta.description)
            lines.append("")
        lines.append("## Installation")
        lines.append("")
        lines.append("```bash")
        lines.append("pip install -e .")
        lines.append("```")
        lines.append("")
        lines.append("## Quick Start")
        lines.append("")
        lines.append("```python")
        lines.append("from docucraft import scan_codebase, analyze_codebase, generate_readme")
        lines.append("```")
        lines.append("")
        lines.append("## API Reference")
        lines.append("")
        if structure.classes:
            lines.append("### Classes")
            for cls in structure.classes[:10]:
                lines.append(f"- `{cls}`")
            lines.append("")
        if structure.functions:
            lines.append("### Functions")
            for fn in structure.functions[:10]:
                lines.append(f"- `{fn}`")
            lines.append("")
        if not structure.classes and not structure.functions:
            lines.append("No public classes or functions detected.")
            lines.append("")
        lines.append("## License")
        lines.append("")
        lines.append(f"This project is licensed under the **{meta.license or 'MIT'}** license.")
        lines.append("")
        return "\n".join(lines)


async def generate_readme(
    scan_result: ScanResult,
    analysis: AnalysisResult,
    custom_instructions: str = "",
    target_audience: str = "developers",
    template: str = "comprehensive",
) -> str:
    """Convenience function to generate a README."""
    context = GenerationContext(
        scan_result=scan_result,
        analysis=analysis,
        custom_instructions=custom_instructions,
        target_audience=target_audience,
        template=template,
    )
    generator = ReadmeGenerator(context)
    return await generator.generate()
