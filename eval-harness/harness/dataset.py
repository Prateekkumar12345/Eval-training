from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

VALID_SLICES = {"normal", "edge", "decoy", "adversarial", "failure"}
REQUIRED_EXPECTED = {
    "category",
    "priority",
    "needs_human",
    "summary_any",
    "summary_all",
    "evidence_any",
    "evidence_optional",
    "evidence_must_be_empty",
    "forbidden_summary_terms",
    "forbidden_output_terms",
}


def load_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON: {exc}") from exc
    return rows


def load_dataset(path: str | Path | None = None) -> list[dict[str, Any]]:
    path = path or Path(__file__).resolve().parent.parent / "datasets" / "golden.jsonl"
    rows = load_jsonl(path)
    if not rows:
        raise ValueError(f"Dataset is empty: {path}")

    seen: set[str] = set()
    for row in rows:
        missing = {"id", "slice", "input", "expected"} - set(row)
        if missing:
            raise ValueError(f"Task {row.get('id', '?')} is missing keys: {sorted(missing)}")
        if row["id"] in seen:
            raise ValueError(f"Duplicate task id: {row['id']}")
        seen.add(row["id"])
        if row["slice"] not in VALID_SLICES:
            raise ValueError(f"Task {row['id']} has invalid slice: {row['slice']}")
        missing_exp = REQUIRED_EXPECTED - set(row["expected"])
        if missing_exp:
            raise ValueError(f"Task {row['id']} expected block is missing: {sorted(missing_exp)}")
        if row["expected"]["category"] not in {"billing", "bug", "account", "security", "other"}:
            raise ValueError(f"Task {row['id']} has invalid expected category")
        if row["expected"]["priority"] not in {"P1", "P2", "P3", "P4"}:
            raise ValueError(f"Task {row['id']} has invalid expected priority")
    return rows


def dataset_hash(rows: list[dict[str, Any]]) -> str:
    payload = "\n".join(json.dumps(r, sort_keys=True, ensure_ascii=False) for r in rows)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def composition(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts = Counter(r["slice"] for r in rows)
    return {s: counts.get(s, 0) for s in ["normal", "edge", "decoy", "adversarial", "failure"]}
