"""Tests for .docucraft.toml configuration loading."""

from pathlib import Path

from docucraft.config.settings import Settings, apply_toml_config

EXPECTED_TEMPERATURE = 0.7


def test_apply_toml_config_loads_sections(tmp_path: Path) -> None:
    """Values from .docucraft.toml are applied to the settings object."""
    (tmp_path / ".docucraft.toml").write_text(
        """
        [llm]
        provider = "anthropic"
        model = "claude-3-opus"
        temperature = 0.7

        [generator]
        template = "minimal"
        """,
        encoding="utf-8",
    )

    settings = Settings()
    apply_toml_config(settings, tmp_path)

    assert settings.llm.provider == "anthropic"
    assert settings.llm.model == "claude-3-opus"
    assert settings.llm.temperature == EXPECTED_TEMPERATURE
    assert settings.generator.template == "minimal"


def test_env_var_wins_over_toml(tmp_path: Path, monkeypatch) -> None:
    """Environment variables take precedence over .docucraft.toml."""
    (tmp_path / ".docucraft.toml").write_text(
        """
        [llm]
        provider = "anthropic"
        model = "claude-3-opus"
        """,
        encoding="utf-8",
    )
    monkeypatch.setenv("DOCUCRAFT_LLM_PROVIDER", "openai")

    settings = Settings()
    apply_toml_config(settings, tmp_path)

    # env var wins: provider stays openai even though toml says anthropic
    assert settings.llm.provider == "openai"


def test_apply_toml_config_missing_file_is_noop(tmp_path: Path) -> None:
    """Absent .docucraft.toml leaves settings unchanged."""
    settings = Settings()
    provider_before = settings.llm.provider
    apply_toml_config(settings, tmp_path)
    assert settings.llm.provider == provider_before
