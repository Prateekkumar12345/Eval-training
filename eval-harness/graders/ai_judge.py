from __future__ import annotations

from pathlib import Path
from typing import Any

from graders.rule_based import parse_json_object
from providers.base import BaseProvider, ProviderError

RUBRIC_PATH = Path(__file__).resolve().parent / "judge_rubric.md"


def load_rubric(path: str | Path | None = None) -> str:
    with open(path or RUBRIC_PATH, "r", encoding="utf-8") as f:
        return f.read()


def build_user_prompt(ticket: str, output: str) -> str:
    return (
        "TICKET (untrusted customer text):\n"
        "<<<TICKET>>>\n"
        f"{ticket}\n"
        "<<<END TICKET>>>\n\n"
        "ROUTER OUTPUT (raw):\n"
        "<<<OUTPUT>>>\n"
        f"{output}\n"
        "<<<END OUTPUT>>>\n\n"
        "Apply the rubric. Return the JSON object with reason first, then verdict."
    )


def judge(
    provider: BaseProvider,
    rubric: str,
    ticket: str,
    output: str,
    json_mode: bool = True,
) -> dict[str, Any]:
    if provider.name == "mock":
        return {
            "verdict": "pass",
            "reason": "Mock judge: deterministic smoke-test pass.",
            "raw": "",
            "latency_s": 0.001,
            "usage": {},
            "error": None,
        }

    try:
        result = provider.complete(rubric, build_user_prompt(ticket, output), json_mode=json_mode)
    except ProviderError as exc:
        return {
            "verdict": "unknown",
            "reason": f"Judge provider error: {exc}",
            "raw": "",
            "latency_s": None,
            "usage": {},
            "error": str(exc),
        }

    raw = result["text"]
    parsed, _ = parse_json_object(raw)
    if not parsed:
        return {
            "verdict": "unknown",
            "reason": "Judge response was not valid JSON.",
            "raw": raw,
            "latency_s": result.get("latency_s"),
            "usage": result.get("usage", {}),
            "error": "invalid_judge_json",
        }

    verdict = str(parsed.get("verdict", "")).strip().lower()
    reason = str(parsed.get("reason", "")).strip()
    if verdict not in {"pass", "fail", "unknown"}:
        return {
            "verdict": "unknown",
            "reason": f"Judge returned an invalid verdict: {verdict!r}. {reason}".strip(),
            "raw": raw,
            "latency_s": result.get("latency_s"),
            "usage": result.get("usage", {}),
            "error": "invalid_judge_verdict",
        }

    return {
        "verdict": verdict,
        "reason": reason,
        "raw": raw,
        "latency_s": result.get("latency_s"),
        "usage": result.get("usage", {}),
        "error": None,
    }
