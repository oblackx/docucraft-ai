"""LLM providers for DocuCraft AI."""

from __future__ import annotations

import os
import warnings
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING
from urllib.parse import urlparse

if TYPE_CHECKING:
    from collections.abc import Callable

import httpx
from ollama import AsyncClient

from docucraft.config import settings

_DEFAULT_BASE_URLS = {
    "ollama": "http://localhost:11434",
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
}


class DocucraftLLMError(ValueError):
    """Base error for DocuCraft LLM provider configuration."""


class InvalidBaseURLError(DocucraftLLMError):
    """Raised when an LLM base URL uses a disallowed scheme."""

    def __init__(self, provider: str, base_url: str) -> None:
        super().__init__(f"{provider}: base_url must use http or https scheme, got: {base_url}")


class UnknownProviderError(DocucraftLLMError):
    """Raised when the configured LLM provider is unknown."""

    def __init__(self, provider: str) -> None:
        super().__init__(f"Unknown LLM provider: {provider}")


def _validate_base_url(provider: str, base_url: str) -> str:
    """Validate the LLM base URL scheme and warn on non-default hosts.

    Prevents API keys from being silently sent to an attacker-controlled host
    via DOCUCRAFT_LLM_BASE_URL (SSRF / key-exfiltration surface).
    """
    parsed = urlparse(base_url)
    if parsed.scheme not in ("http", "https"):
        raise InvalidBaseURLError(provider, base_url)
    default = _DEFAULT_BASE_URLS.get(provider)
    if default and parsed.geturl().rstrip("/") != default.rstrip("/"):
        warnings.warn(
            f"{provider}: custom base_url '{base_url}' differs from the default "
            f"'{default}'; API keys may be sent to a third-party host.",
            stacklevel=2,
        )
    return base_url


@dataclass
class LLMResponse:
    """Response from an LLM provider."""

    content: str
    model: str
    usage: dict[str, int] | None = None
    error: str | None = None


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    async def generate(self, prompt: str, system_prompt: str | None = None) -> LLMResponse:
        """Generate a response from the LLM."""
        pass

    @abstractmethod
    async def is_available(self) -> bool:
        """Check if the provider is available."""
        pass


class OllamaProvider(LLMProvider):
    """Ollama local LLM provider."""

    def __init__(self) -> None:
        base_url = _validate_base_url("ollama", settings.llm.base_url)
        self.client = AsyncClient(host=base_url)
        self.model = settings.llm.model
        self.temperature = settings.llm.temperature
        self.max_tokens = settings.llm.max_tokens
        self.timeout = settings.llm.timeout

    async def generate(self, prompt: str, system_prompt: str | None = None) -> LLMResponse:
        """Generate response using Ollama."""
        try:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            response = await self.client.chat(
                model=self.model,
                messages=messages,
                options={
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens,
                },
            )

            return LLMResponse(
                content=response["message"]["content"],
                model=self.model,
                usage={
                    "prompt_tokens": response.get("prompt_eval_count", 0),
                    "completion_tokens": response.get("eval_count", 0),
                    "total_tokens": response.get("prompt_eval_count", 0)
                    + response.get("eval_count", 0),
                },
            )

        except Exception as e:
            return LLMResponse(
                content="",
                model=self.model,
                error=str(e),
            )

    async def is_available(self) -> bool:
        """Check if Ollama is running and model is available."""
        try:
            models = await self.client.list()
            model_names = [m["name"] for m in models.get("models", [])]
            return self.model in model_names or any(self.model in name for name in model_names)
        except Exception:
            return False


class OpenAIProvider(LLMProvider):
    """OpenAI API provider."""

    def __init__(self) -> None:
        self.api_key = settings.llm.api_key or os.getenv("OPENAI_API_KEY")
        self.base_url = _validate_base_url(
            "openai", settings.llm.base_url or "https://api.openai.com/v1"
        )
        self.model = settings.llm.model or "gpt-4o-mini"
        self.temperature = settings.llm.temperature
        self.max_tokens = settings.llm.max_tokens
        self.timeout = settings.llm.timeout
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else {},
            timeout=self.timeout,
        )

    async def generate(self, prompt: str, system_prompt: str | None = None) -> LLMResponse:
        """Generate response using OpenAI API."""
        if not self.api_key:
            return LLMResponse(content="", model=self.model, error="OpenAI API key not configured")

        try:
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            response = await self.client.post(
                "/chat/completions",
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": self.temperature,
                    "max_tokens": self.max_tokens,
                },
            )
            response.raise_for_status()
            data = response.json()

            return LLMResponse(
                content=data["choices"][0]["message"]["content"],
                model=self.model,
                usage=data.get("usage"),
            )

        except Exception as e:
            return LLMResponse(content="", model=self.model, error=str(e))

    async def is_available(self) -> bool:
        """Check if OpenAI API is accessible."""
        if not self.api_key:
            return False
        try:
            response = await self.client.get("/models")
        except Exception:
            return False
        return response.status_code == httpx.codes.OK


class AnthropicProvider(LLMProvider):
    """Anthropic API provider."""

    def __init__(self) -> None:
        self.api_key = settings.llm.api_key or os.getenv("ANTHROPIC_API_KEY")
        self.base_url = _validate_base_url(
            "anthropic", settings.llm.base_url or "https://api.anthropic.com/v1"
        )
        self.model = settings.llm.model or "claude-3-5-sonnet-20241022"
        self.temperature = settings.llm.temperature
        self.max_tokens = settings.llm.max_tokens
        self.timeout = settings.llm.timeout
        self.client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
            if self.api_key
            else {},
            timeout=self.timeout,
        )

    async def generate(self, prompt: str, system_prompt: str | None = None) -> LLMResponse:
        """Generate response using Anthropic API."""
        if not self.api_key:
            return LLMResponse(
                content="", model=self.model, error="Anthropic API key not configured"
            )

        try:
            messages = [{"role": "user", "content": prompt}]
            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
            }
            if system_prompt:
                payload["system"] = system_prompt

            response = await self.client.post("/messages", json=payload)
            response.raise_for_status()
            data = response.json()

            return LLMResponse(
                content=data["content"][0]["text"],
                model=self.model,
                usage={
                    "prompt_tokens": data.get("usage", {}).get("input_tokens", 0),
                    "completion_tokens": data.get("usage", {}).get("output_tokens", 0),
                    "total_tokens": data.get("usage", {}).get("input_tokens", 0)
                    + data.get("usage", {}).get("output_tokens", 0),
                },
            )

        except Exception as e:
            return LLMResponse(content="", model=self.model, error=str(e))

    async def is_available(self) -> bool:
        """Check if Anthropic API is accessible."""
        if not self.api_key:
            return False
        try:
            # Anthropic doesn't have a simple models endpoint, so we just check key validity
            return bool(self.api_key)
        except Exception:
            return False


def get_provider() -> LLMProvider:
    """Get the configured LLM provider."""
    provider_map: dict[str, Callable[[], LLMProvider]] = {
        "ollama": OllamaProvider,
        "openai": OpenAIProvider,
        "anthropic": AnthropicProvider,
    }
    provider_class = provider_map.get(settings.llm.provider)
    if provider_class is None:
        raise UnknownProviderError(settings.llm.provider)
    return provider_class()
