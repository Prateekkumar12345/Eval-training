from __future__ import annotations

import time
from typing import Any

from harness.config import groq_base_url, ollama_base_url, require_key
from providers.base import BaseProvider, ProviderError, elapsed


class OpenAICompatibleProvider(BaseProvider):
    name = "openai_compatible"

    def __init__(self, config: dict[str, Any]):
        provider = config.get("provider", "groq")
        if provider == "groq":
            super().__init__(config, api_key=require_key("groq"))
            self.base_url = groq_base_url()
        elif provider == "ollama":
            super().__init__(config, api_key="ollama")
            self.base_url = ollama_base_url()
        else:
            super().__init__(config, api_key=config.get("api_key", ""))
            self.base_url = config.get("base_url", "").rstrip("/")
        if not self.base_url:
            raise ProviderError(f"No base URL configured for provider {provider}")
        self.name = provider

    def complete(self, system_prompt: str, user_prompt: str, json_mode: bool = False) -> dict[str, Any]:
        url = f"{self.base_url}/chat/completions"
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_output_tokens,
            "stream": False,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}
        if self.config.get("reasoning_effort"):
            body["reasoning_effort"] = self.config["reasoning_effort"]

        headers = {"Content-Type": "application/json"}
        if self.api_key and self.api_key != "ollama":
            headers["Authorization"] = f"Bearer {self.api_key}"

        started = time.perf_counter()
        try:
            data = self._post_json(url, headers, body)
        except ProviderError as exc:
            # Some OpenAI-compatible servers reject response_format. Retry once without it.
            if json_mode and "response_format" in str(exc).lower():
                body.pop("response_format", None)
                data = self._post_json(url, headers, body)
            else:
                raise

        choices = data.get("choices") or []
        if not choices:
            raise ProviderError(f"{self.name} returned no choices: {str(data)[:500]}")
        message = choices[0].get("message") or {}
        text = (message.get("content") or "").strip()
        if not text:
            raise ProviderError(f"{self.name} returned empty content: {str(message)[:500]}")

        usage = data.get("usage", {})
        return {
            "text": text,
            "latency_s": elapsed(started),
            "usage": {
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "total_tokens": usage.get("total_tokens"),
            },
            "finish_reason": choices[0].get("finish_reason"),
            "raw": data,
        }
