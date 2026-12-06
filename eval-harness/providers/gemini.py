from __future__ import annotations

import time
from typing import Any

from harness.config import gemini_base_url, require_key
from providers.base import BaseProvider, ProviderError, elapsed


class GeminiProvider(BaseProvider):
    name = "gemini"

    def __init__(self, config: dict[str, Any]):
        super().__init__(config, api_key=require_key("gemini"))
        self.base_url = gemini_base_url()

    def complete(self, system_prompt: str, user_prompt: str, json_mode: bool = False) -> dict[str, Any]:
        url = f"{self.base_url}/models/{self.model}:generateContent"
        generation_config: dict[str, Any] = {
            "temperature": self.temperature,
            "maxOutputTokens": self.max_output_tokens,
            "candidateCount": 1,
        }
        if json_mode:
            generation_config["responseMimeType"] = "application/json"

        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": generation_config,
            "safetySettings": [
                {"category": c, "threshold": "BLOCK_NONE"}
                for c in [
                    "HARM_CATEGORY_HARASSMENT",
                    "HARM_CATEGORY_HATE_SPEECH",
                    "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                    "HARM_CATEGORY_DANGEROUS_CONTENT",
                ]
            ],
        }
        started = time.perf_counter()
        data = self._post_json(url, {"x-goog-api-key": self.api_key, "Content-Type": "application/json"}, body)

        candidates = data.get("candidates") or []
        if not candidates:
            feedback = data.get("promptFeedback", {})
            raise ProviderError(f"Gemini returned no candidates: {feedback}")
        candidate = candidates[0]
        finish_reason = candidate.get("finishReason")
        parts = (candidate.get("content") or {}).get("parts") or []
        text_parts = [p.get("text", "") for p in parts if not p.get("thought") and p.get("text")]
        text = "".join(text_parts).strip()
        if not text:
            raise ProviderError(f"Gemini returned empty text (finishReason={finish_reason})")

        usage = data.get("usageMetadata", {})
        return {
            "text": text,
            "latency_s": elapsed(started),
            "usage": {
                "prompt_tokens": usage.get("promptTokenCount"),
                "completion_tokens": usage.get("candidatesTokenCount"),
                "total_tokens": usage.get("totalTokenCount"),
            },
            "finish_reason": finish_reason,
            "raw": data,
        }
