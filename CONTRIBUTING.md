# Contributing to DocuCraft AI

Thanks for your interest in DocuCraft AI! DocuCraft is an AI-powered README generator that scans codebases, analyzes their structure and dependencies, and automatically creates professional documentation.

This is a friendly, beginner-friendly project — `good first issue` issues are welcome, and no question is too small.

---

## 🛠 Getting started

### 1. Fork and clone

```bash
git clone https://github.com/oblackx/docucraft-ai.git
cd docucraft-ai
```

### 2. Install in editable mode with dev dependencies

Python 3.11+ is required.

```bash
pip install -e ".[dev]"
```

### 3. Run the checks

Before opening a PR, make sure everything passes:

```bash
# Lint
ruff check .

# Format check
ruff format --check .

# Type check
mypy src/

# Tests
pytest
```

CI runs exactly these four steps (`ruff check .`, `ruff format --check .`, `mypy src/`, `pytest`), so if they pass locally your PR will pass in CI.

---

## 🌿 Branches & pull requests

- Create a new branch from `master` for each change: `git checkout -b my-feature`
- Keep each PR focused on one logical change.
- Open a draft PR early if you want early feedback.
- Link any related issue in the PR description (e.g. `Closes #12`).
- A maintainer will review and merge once checks are green.

### PR checklist (also in `.github/pull_request_template.md`)

- [ ] Tests added/updated for the change
- [ ] `ruff check .` passes
- [ ] `ruff format --check .` passes
- [ ] `mypy src/` passes
- [ ] `pytest` passes
- [ ] No secrets or API keys committed

---

## 🧩 Extending DocuCraft

### Adding a new README template

Templates live in `src/docucraft/generator/core.py` inside `ReadmeGenerator`:

1. Add a new branch to `_generate_fallback(template)` (e.g. `if template == "my_template": return self._generate_my_template(...)`).
2. Implement `_generate_my_template(scan, analysis, meta, structure) -> str` that builds the Markdown as a list of lines and returns `"\n".join(lines)`.
3. Wire the `template` field on `GenerationContext` (default `"comprehensive"`); it's already threaded through `generate_readme(...)` and the CLI `--template` flag.
4. Add a test in `tests/test_generator_fallback.py` covering comprehensive/minimal/api-style output.

### Adding a new dependency-file parser

Dependency parsing lives in `src/docucraft/scanner/core.py`:

1. Add the new filename (lowercased) to the case-insensitive `_dep_files_lookup` map so it's detected regardless of casing.
2. Add a static parse method, e.g. `_parse_myformat_dependencies(content, deps, keys) -> None`, following the existing `_parse_pip_requirements`, `_parse_poetry_dependencies`, `_parse_json_dependencies`, `_parse_cargo_dependencies` pattern.
3. Call it from `_parse_dependencies` based on `dep_type`.
4. Add a test in `tests/test_scanner.py` for the new file type and its parsed dependencies.

---

## 💬 Getting help

- Open an issue with the `question` label if you're stuck.
- Check existing issues and PRs before duplicating work.

---

## 📄 License

By contributing, you agree that your contributions will be licensed under the MIT License, which covers this project.
