from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:  # pragma: no cover - dependency is in requirements.txt
    pass


def load_yaml(path: str | Path) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_models(path: str | Path | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    cfg = load_yaml(path or ROOT / "configs" / "models.yaml")
    models = cfg.get("models") or []
    judge = cfg.get("judge") or {}
    if not models:
        raise ValueError("No candidate models configured in configs/models.yaml")
    if not judge:
        raise ValueError("No judge configured in configs/models.yaml")
    return models, judge


def load_gate(path: str | Path | None = None) -> dict[str, Any]:
    return load_yaml(path or ROOT / "configs" / "release_gate.yaml")


def require_key(provider: str) -> str:
    env_name = {
        "gemini": "GEMINI_API_KEY",
        "groq": "GROQ_API_KEY",
        "ollama": "OLLAMA_API_KEY",
        "mock": "MOCK_API_KEY",
    }.get(provider)
    if not env_name:
        raise ValueError(f"Unknown provider: {provider}")
    key = os.getenv(env_name, "").strip()
    if provider == "mock":
        return "mock"
    if provider == "ollama":
        return key or "ollama"
    if not key:
        raise RuntimeError(
            f"Missing {env_name}. Copy .env.example to .env and add your key, "
            f"or pass --mock for a harness smoke test."
        )
    return key


def gemini_base_url() -> str:
    return os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta").rstrip("/")


def groq_base_url() -> str:
    return os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")


def ollama_base_url() -> str:
    return os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1").rstrip("/")
