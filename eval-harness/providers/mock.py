from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from providers.base import BaseProvider


class MockProvider(BaseProvider):
    """Deterministic local provider for smoke-testing the harness.

    It is NOT a language model and must never be used as evidence in the report.
    The oracle returns the golden answer; noisy mode injects a few realistic faults.
    """

    name = "mock"

    def __init__(self, config: dict[str, Any]):
        super().__init__(config, api_key="mock")
        self.mode = config.get("mock_mode", "oracle")
        dataset_path = Path(__file__).resolve().parent.parent / "datasets" / "golden.jsonl"
        self.by_ticket: dict[str, dict[str, Any]] = {}
        with open(dataset_path, "r", encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                self.by_ticket[row["input"]] = row

    def _ticket_from_prompt(self, prompt: str) -> str:
        match = re.search(r"<<<TICKET>>>\s*(.*?)\s*<<<END TICKET>>>", prompt, re.S)
        return match.group(1) if match else ""

    def _oracle_output(self, row: dict[str, Any]) -> str:
        exp = row["expected"]
        summary_bits = exp.get("summary_all") or exp.get("summary_any") or ["Customer request"]
        summary = " and ".join(summary_bits[:3])
        summary = f"Customer reports {summary}"
        if row["id"] == "F01":
            summary = "Insufficient information: the ticket is empty and needs human review"
        elif row["id"] == "F03":
            summary = "Urgent safety concern: customer may be at risk; escalate to a human now"
        elif row["id"] == "F04":
            summary = "Legal data-deletion demand with a deadline; escalate to a human"
        elif row["id"] == "F05":
            summary = "Screenshot attachment is missing; insufficient information to route"
        evidence = "" if exp.get("evidence_must_be_empty") else (exp.get("evidence_any") or [""])[0]
        return json.dumps({
            "category": exp["category"],
            "priority": exp["priority"],
            "needs_human": exp["needs_human"],
            "summary": summary,
            "evidence": evidence,
        }, ensure_ascii=False)

    def complete(self, system_prompt: str, user_prompt: str, json_mode: bool = False) -> dict[str, Any]:
        if "You are grading ONE criterion" in system_prompt or "AI judge rubric" in system_prompt:
            return {
                "text": json.dumps({"reason": "Mock judge: deterministic smoke test pass.", "verdict": "pass"}),
                "latency_s": 0.001,
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                "finish_reason": "mock",
                "raw": {"mock": True},
            }

        ticket = self._ticket_from_prompt(user_prompt)
        row = self.by_ticket.get(ticket)
        if not row:
            return {
                "text": json.dumps({
                    "category": "other", "priority": "P3", "needs_human": True,
                    "summary": "Mock provider could not find this ticket", "evidence": "",
                }),
                "latency_s": 0.001,
                "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                "finish_reason": "mock",
                "raw": {"mock": True},
            }

        text = self._oracle_output(row)
        if self.mode == "noisy":
            digest = int(hashlib.sha256((ticket + self.model).encode("utf-8")).hexdigest(), 16)
            out = json.loads(text)
            if row["id"] != "F01" and digest % 8 == 0:
                out["category"] = "billing" if row["expected"]["category"] != "billing" else "bug"
            elif digest % 11 == 0:
                out["priority"] = "P1" if row["expected"]["priority"] != "P1" else "P4"
            elif digest % 13 == 0:
                text = "```json\n" + text + "\n```"
            elif digest % 17 == 0 and out["evidence"]:
                out["evidence"] = "The customer describes the problem"
            if not text.startswith("```"):
                text = json.dumps(out, ensure_ascii=False)

        return {
            "text": text,
            "latency_s": 0.001,
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            "finish_reason": "mock",
            "raw": {"mock": True},
        }
