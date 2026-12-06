from __future__ import annotations

import random
import threading
import time
from typing import Any

import requests


class ProviderError(RuntimeError):
    pass


class RateLimiter:
    """Reserve request start times so we stay under a requests-per-minute limit."""

    def __init__(self, rpm: int | float | None):
        self.rpm = float(rpm) if rpm else 0
        self.interval = 60.0 / self.rpm if self.rpm > 0 else 0.0
        self._next = 0.0
        self._lock = threading.Lock()

    def wait(self) -> None:
        if self.interval <= 0:
            return
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next)
            self._next = start + self.interval
        delay = start - time.monotonic()
        if delay > 0:
            time.sleep(delay)


class BaseProvider:
    name = "base"

    def __init__(self, config: dict[str, Any], api_key: str | None = None):
        self.config = config
        self.api_key = api_key or ""
        self.model = config["model"]
        self.temperature = float(config.get("temperature", 0.2))
        self.max_output_tokens = int(config.get("max_output_tokens", 512))
        self.rate_limiter = RateLimiter(config.get("rpm"))
        self._session_local = threading.local()
        self.timeout = float(config.get("timeout_s", 90))
        self.retries = int(config.get("retries", 4))

    def _session(self) -> requests.Session:
        session = getattr(self._session_local, "session", None)
        if session is None:
            session = requests.Session()
            self._session_local.session = session
        return session

    def complete(self, system_prompt: str, user_prompt: str, json_mode: bool = False) -> dict[str, Any]:
        raise NotImplementedError

    def _post_json(self, url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
        last_error: str = ""
        for attempt in range(self.retries + 1):
            self.rate_limiter.wait()
            try:
                response = self._session().post(url, headers=headers, json=body, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                if attempt < self.retries:
                    time.sleep(min(2**attempt, 20) + random.random())
                    continue
                raise ProviderError(last_error) from exc

            if 200 <= response.status_code < 300:
                try:
                    return response.json()
                except ValueError as exc:
                    raise ProviderError(f"Provider returned non-JSON HTTP body: {response.text[:300]}") from exc

            body_text = response.text[:800]
            last_error = f"HTTP {response.status_code}: {body_text}"
            if response.status_code in {408, 409, 425, 429, 500, 502, 503, 504} and attempt < self.retries:
                retry_after = response.headers.get("retry-after")
                try:
                    delay = float(retry_after) if retry_after else min(2**attempt, 30)
                except ValueError:
                    delay = min(2**attempt, 30)
                time.sleep(delay + random.random())
                continue
            raise ProviderError(last_error)
        raise ProviderError(last_error or "Unknown provider error")


def elapsed(start: float) -> float:
    return round(time.perf_counter() - start, 3)
