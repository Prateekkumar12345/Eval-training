from __future__ import annotations

from typing import Any

from providers.base import BaseProvider
from providers.gemini import GeminiProvider
from providers.mock import MockProvider
from providers.openai_compatible import OpenAICompatibleProvider


def build_provider(config: dict[str, Any], mock: bool = False) -> BaseProvider:
    if mock or config.get("provider") == "mock":
        return MockProvider(config)
    provider = config.get("provider")
    if provider == "gemini":
        return GeminiProvider(config)
    if provider in {"groq", "ollama", "openai_compatible"}:
        return OpenAICompatibleProvider(config)
    raise ValueError(f"Unknown provider: {provider}")
