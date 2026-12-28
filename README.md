# DocuCraft AI

[![Python](https://img.shields.io/badge/Python-%3E%3D3.11-blue?logo=python&logoColor=white)](https://python.org)
[![CI](https://github.com/oblackx/docucraft-ai/actions/workflows/ci.yml/badge.svg?branch=master)](https://github.com/oblackx/docucraft-ai/actions/workflows/ci.yml?query=branch%3Amaster)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)
[![Version](https://img.shields.io/badge/Version-0.1.0-informational)](https://github.com/oblackx/docucraft-ai)

> **AI-powered README generator** that scans your codebase, analyzes its structure and dependencies, and automatically creates comprehensive, professional documentation.

---

## ✨ Features

- **🔍 Smart Codebase Scanning** – Parses files, detects languages, extracts directory structure
- **📦 Dependency Analysis** – Reads requirements.txt, package.json, pyproject.toml, composer.json, Cargo.toml, go.mod, and more
- **🧠 AI-Powered Generation** – Uses LLMs (Ollama, OpenAI, Anthropic) to create contextual READMEs
- **📊 Project Metrics** – Complexity scoring, documentation coverage, test coverage estimates
- **⚡ CLI Interface** – Built with Typer & Rich for beautiful terminal experience
- **🔧 Configurable** – Customize via `.docucraft.toml`, environment variables, or CLI flags
- **🏗 Template System** – Comprehensive, minimal, quickstart, and API-focused templates

---

## 🚀 Quick Start

### Installation

```bash
# From source (recommended for development)
git clone https://github.com/oblackx/docucraft-ai.git
cd docucraft-ai
pip install -e .

# Or with pipx for isolated CLI
pipx install git+https://github.com/oblackx/docucraft-ai.git
```

### Configuration

```bash
# Initialize config in your project
docucraft init

# Or set up LLM provider
docucraft config --set-provider ollama --set-model llama3.1:8b
```

### Generate a README

```bash
# Basic usage (scans current directory)
docucraft generate

# Specify target directory
docucraft generate /path/to/project

# Include a title, badges, installation and one usage example
docucraft generate --template quickstart

# Use specific provider/model
docucraft generate -p openai -m gpt-4o-mini

# Dry run (scan & analyze only)
docucraft generate --dry-run

# Custom output file
docucraft generate -o ./docs/README.md
```

### Other Commands

```bash
# Scan only (show structure & stats)
docucraft scan

# Analyze only (show insights & tech stack)
docucraft analyze

# View/change configuration
docucraft config --show
docucraft config --set-provider anthropic --set-model claude-3-5-sonnet-20241022
```

---

## 🛠 Supported LLM Providers

| Provider | Models | Setup |
|----------|--------|-------|
| **Ollama** (local) | llama3.1, codellama, mistral, etc. | `ollama serve` + `ollama pull llama3.1:8b` |
| **OpenAI** | gpt-4o, gpt-4o-mini, gpt-3.5-turbo | `OPENAI_API_KEY` env var |
| **Anthropic** | claude-3.5-sonnet, claude-3-opus | `ANTHROPIC_API_KEY` env var |

---

## 📋 Supported Dependency Files

- **Python**: `requirements.txt`, `pyproject.toml`, `setup.py`, `setup.cfg`
- **Node.js**: `package.json`, `package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`
- **PHP**: `composer.json`, `composer.lock`
- **Rust**: `Cargo.toml`, `Cargo.lock` (planned — see #1)
- **Go**: `go.mod`, `go.sum` (planned — see #1)
- **Java**: `pom.xml`, `build.gradle`, `build.gradle.kts`
- **Ruby**: `Gemfile`, `Gemfile.lock`
- **Swift**: `Package.swift`

---

## 🔧 Configuration

Create a `.docucraft.toml` in your project root:

```toml
[llm]
provider = "ollama"
model = "llama3.1:8b"
temperature = 0.3
max_tokens = 4096

[scanner]
max_file_size_kb = 500
excluded_dirs = [".git", "node_modules", "dist", "build", "__pycache__", ".venv", "venv"]

[generator]
template = "comprehensive"
include_badges = true
include_toc = true
include_installation = true
include_usage = true
include_api_docs = true
include_contributing = true
include_license = true
output_file = "README.md"
```

Or use environment variables (see `.env.example`).

---

## 📁 Project Structure

```
docucraft-ai/
├── src/
│   └── docucraft/
│       ├── __init__.py
│       ├── cli.py              # Typer CLI entry point
│       ├── config/
│       │   ├── __init__.py
│       │   └── settings.py     # Pydantic settings management
│       ├── scanner/
│       │   ├── __init__.py
│       │   └── core.py         # Codebase scanner
│       ├── analyzer/
│       │   ├── __init__.py
│       │   └── core.py         # Codebase analyzer
│       ├── llm/
│       │   ├── __init__.py
│       │   └── providers.py    # LLM provider implementations
│       └── generator/
│           ├── __init__.py
│           └── core.py         # README generator
├── tests/
├── pyproject.toml
├── .env.example
├── .gitignore
└── README.md
```

---

## 🧪 Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Lint & format
ruff check .
ruff format .

# Type check
mypy src/
```

---

## 🤝 Contributing

We welcome contributions! DocuCraft is beginner-friendly and `good first issue` issues.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the setup guide (`pip install -e ".[dev]"`), how to run `ruff check .`, `ruff format --check .`, `mypy src/`, and `pytest`, branch/PR conventions, and how to add a new README template or dependency parser. [Good first issues](https://github.com/oblackx/docucraft-ai/issues?q=is%3Aopen+label%3A%22good+first+issue%22) are open to anyone.

Please also read our [Code of Conduct](CODE_OF_CONDUCT.md).

---

## ⚠️ Troubleshooting

**Windows console emoji errors (`UnicodeEncodeError: 'charmap' codec`):**
DocuCraft uses emoji in its Rich terminal output. On Windows consoles using the legacy `cp1252` code page, this can fail. Fix it with:

```powershell
# PowerShell / cmd
set PYTHONIOENCODING=utf-8
# or switch the console to UTF-8
chcp 65001
```

---

## 📄 License

MIT License – see [LICENSE](LICENSE) for details.

---

## 👤 Author

**Mohammed Amine ELBOUHALI**  
Computer Engineering Student | Full-Stack & AI/RAG Developer  
GitHub: [@oblackx](https://github.com/oblackx)  
Email: amineelbouhali6@gmail.com