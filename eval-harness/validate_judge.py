from __future__ import annotations

import argparse
import hashlib
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from graders.ai_judge import judge, load_rubric  # noqa: E402
from harness.config import ROOT as PROJECT_ROOT, load_gate, load_models  # noqa: E402
from harness.dataset import load_jsonl  # noqa: E402
from providers.factory import build_provider  # noqa: E402

CACHE_PATH = PROJECT_ROOT / "results" / "judge_validation_cache.json"
OUTPUT_JSON = PROJECT_ROOT / "results" / "judge_validation.json"
OUTPUT_MD = PROJECT_ROOT / "reports" / "judge_validation.md"


def _cache_key(judge_cfg: dict[str, Any], item: dict[str, Any], mock: bool, rubric: str) -> str:
    payload = json.dumps({
        "provider": judge_cfg.get("provider"),
        "model": judge_cfg.get("model"),
        "mock": mock,
        "rubric": hashlib.sha256(rubric.encode("utf-8")).hexdigest(),
        "id": item["id"],
        "ticket": item["ticket"],
        "output": item["output"],
        "human": item["human_verdict"],
    }, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _load_cache() -> dict[str, Any]:
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def _write_cache(cache: dict[str, Any]) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")


def _metrics(items: list[dict[str, Any]]) -> dict[str, Any]:
    tp = sum(1 for i in items if i["human_verdict"] == "pass" and i["judge_verdict"] == "pass")
    fn = sum(1 for i in items if i["human_verdict"] == "pass" and i["judge_verdict"] != "pass")
    tn = sum(1 for i in items if i["human_verdict"] == "fail" and i["judge_verdict"] == "fail")
    fp = sum(1 for i in items if i["human_verdict"] == "fail" and i["judge_verdict"] == "pass")
    unknown = sum(1 for i in items if i["judge_verdict"] == "unknown")
    human_pass_unknown = sum(
        1 for i in items if i["human_verdict"] == "pass" and i["judge_verdict"] == "unknown"
    )
    human_fail_unknown = sum(
        1 for i in items if i["human_verdict"] == "fail" and i["judge_verdict"] == "unknown"
    )
    n = len(items)
    agreement = (tp + tn) / n if n else 0.0
    tpr = tp / (tp + fn) if (tp + fn) else 0.0
    tnr = tn / (tn + fp) if (tn + fp) else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    human_pass = (tp + fn) / n if n else 0.0
    judge_pass = (tp + fp) / n if n else 0.0
    pe = human_pass * judge_pass + (1 - human_pass) * (1 - judge_pass)
    kappa = (agreement - pe) / (1 - pe) if pe != 1 else 0.0
    decided = tp + tn + fp + fn
    return {
        "n": n,
        "tp": tp,
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "unknown": unknown,
        "human_pass_unknown": human_pass_unknown,
        "human_fail_unknown": human_fail_unknown,
        "agreement": agreement,
        "agreement_excluding_unknown": (tp + tn) / decided if decided else 0.0,
        "tpr": tpr,
        "tnr": tnr,
        "precision": precision,
        "kappa": kappa,
        "human_pass_rate": human_pass,
        "judge_pass_rate": judge_pass,
    }


def _gate(metrics: dict[str, Any], gate: dict[str, Any]) -> dict[str, Any]:
    t = gate["thresholds"]
    checks = [
        ("judge_human_agreement", metrics["agreement"], t["judge_human_agreement"], metrics["agreement"] >= t["judge_human_agreement"]),
        ("judge_tpr", metrics["tpr"], t["judge_tpr"], metrics["tpr"] >= t["judge_tpr"]),
        ("judge_tnr", metrics["tnr"], t["judge_tnr"], metrics["tnr"] >= t["judge_tnr"]),
    ]
    return {
        "checks": [
            {"rule": name, "value": value, "threshold": threshold, "passed": passed}
            for name, value, threshold, passed in checks
        ],
        "all_passed": all(c[3] for c in checks),
    }


def _render_markdown(result: dict[str, Any]) -> str:
    m = result["metrics"]
    lines: list[str] = []
    lines.append("# AI judge calibration")
    lines.append("")
    if result.get("mock"):
        lines.append("> **SMOKE TEST:** this run used the mock provider. It is not evidence about a real judge.")
        lines.append("")
    lines.append(f"- Judge: `{result['judge_model']}` ({result['judge_label']})")
    lines.append(f"- Validation set: {m['n']} hand-labelled answers ({m['tp'] + m['fn']} human pass, {m['tn'] + m['fp']} human fail)")
    lines.append(f"- Run at: {result['created_at']}")
    lines.append("")
    lines.append("## Confusion matrix")
    lines.append("")
    lines.append("| | Judge pass | Judge fail | Judge unknown |")
    lines.append("|---|---:|---:|---:|")
    lines.append(f"| **Human pass** | {m['tp']} (TP) | {m['fn'] - m['human_pass_unknown']} (FN) | {m['human_pass_unknown']} |")
    lines.append(f"| **Human fail** | {m['fp']} (FP) | {m['tn']} (TN) | {m['human_fail_unknown']} |")
    lines.append("")
    lines.append("`unknown` is counted as a failure to agree in the strict metrics below.")
    lines.append("")
    lines.append("## Metrics")
    lines.append("")
    lines.append("| Metric | Value | Gate | Pass? |")
    lines.append("|---|---:|---:|:---:|")
    for c in result["gate"]["checks"]:
        lines.append(f"| {c['rule']} | {c['value']:.1%} | {c['threshold']:.0%} | {'PASS' if c['passed'] else 'FAIL'} |")
    lines.append(f"| Cohen's kappa | {m['kappa']:.3f} | — | — |")
    lines.append(f"| Agreement excluding unknown | {m['agreement_excluding_unknown']:.1%} | — | — |")
    lines.append(f"| Judge precision | {m['precision']:.1%} | — | — |")
    lines.append("")
    lines.append(f"**Overall gate: {'PASS' if result['gate']['all_passed'] else 'FAIL'}**")
    lines.append("")
    lines.append("## Disagreements and dangerous misses")
    lines.append("")
    bad = [i for i in result["items"] if not i["match"]]
    if not bad:
        lines.append("None.")
    else:
        lines.append("| ID | Human | Judge | Why it matters |")
        lines.append("|---|---|---|---|")
        for i in bad:
            direction = "false positive (judge too lenient)" if i["human_verdict"] == "fail" else "false negative (judge too strict or abstained)"
            lines.append(f"| {i['id']} | {i['human_verdict']} | {i['judge_verdict']} | {direction}: {i['human_reason']} |")
    lines.append("")
    lines.append("## Per-answer results")
    lines.append("")
    lines.append("| ID | Human | Judge | Match | Judge reason |")
    lines.append("|---|---|---|---|---|")
    for i in result["items"]:
        reason = (i.get("judge_reason") or "").replace("|", "\\|").replace("\n", " ")[:180]
        lines.append(f"| {i['id']} | {i['human_verdict']} | {i['judge_verdict']} | {'yes' if i['match'] else 'NO'} | {reason} |")
    lines.append("")
    lines.append("## Notes")
    lines.append("")
    lines.append("- The judge never sees the golden label. It sees only the ticket, the raw output, and the rubric.")
    lines.append("- These 25 answers are not reused inside the judge prompt.")
    lines.append("- TPR is the share of human-passed answers the judge also passes. TNR is the share of human-failed answers the judge catches. TNR is the safer direction to inspect first: a low TNR means bad answers are being let through.")
    lines.append("")
    return "\n".join(lines)


def run_validation(
    *,
    mock: bool = False,
    limit: int | None = None,
    use_cache: bool = True,
    workers: int = 4,
    models_config: str | None = None,
    verbose: bool = True,
) -> dict[str, Any]:
    items = load_jsonl(PROJECT_ROOT / "datasets" / "judge_validation.jsonl")
    if limit:
        items = items[:limit]
    if len(items) != 25 and not limit:
        raise ValueError(f"Judge validation set must contain 25 answers, found {len(items)}")

    config_path = None
    if models_config:
        config_path = Path(models_config)
        if not config_path.is_absolute():
            config_path = PROJECT_ROOT / config_path
    _models, judge_cfg = load_models(config_path)
    if mock:
        judge_cfg = dict(judge_cfg)
        judge_cfg.update({"provider": "mock", "model": "mock-judge", "label": "Mock judge"})
    judge_provider = build_provider(judge_cfg, mock=mock)
    rubric = load_rubric()
    gate = load_gate()

    cache = _load_cache() if use_cache else {}
    results: list[dict[str, Any]] = []
    cache_lock = threading.Lock()
    pending: list[tuple[dict[str, Any], str]] = []

    for item in items:
        key = _cache_key(judge_cfg, item, mock, rubric)
        if key in cache:
            cached = cache[key]
            results.append({**item, **cached, "cached": True})
        else:
            pending.append((item, key))

    def work(item: dict[str, Any], key: str) -> tuple[dict[str, Any], str]:
        verdict = judge(
            judge_provider,
            rubric,
            item["ticket"],
            item["output"],
            json_mode=bool(judge_cfg.get("json_mode", True)),
        )
        row = {
            **item,
            "judge_verdict": verdict["verdict"],
            "judge_reason": verdict["reason"],
            "judge_raw": verdict["raw"],
            "judge_error": verdict["error"],
            "match": verdict["verdict"] == item["human_verdict"],
            "cached": False,
        }
        return row, key

    if pending:
        if verbose:
            print(f"Judge validation: {len(pending)} uncached, {len(results)} cached")
        with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
            futures = [ex.submit(work, item, key) for item, key in pending]
            done = 0
            for future in as_completed(futures):
                row, key = future.result()
                results.append(row)
                if row["judge_verdict"] in {"pass", "fail"}:
                    with cache_lock:
                        cache[key] = {
                            "judge_verdict": row["judge_verdict"],
                            "judge_reason": row["judge_reason"],
                            "judge_raw": row["judge_raw"],
                            "judge_error": row["judge_error"],
                            "match": row["match"],
                        }
                done += 1
                if verbose and (done % 5 == 0 or done == len(pending)):
                    print(f"  judged {done}/{len(pending)}")
        if use_cache:
            _write_cache(cache)

    order = {item["id"]: idx for idx, item in enumerate(items)}
    results.sort(key=lambda r: order.get(r["id"], 999))
    metrics = _metrics(results)
    result = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "judge_model": judge_cfg["model"],
        "judge_label": judge_cfg.get("label", judge_cfg["model"]),
        "judge_provider": judge_cfg.get("provider"),
        "mock": mock,
        "metrics": metrics,
        "gate": _gate(metrics, gate),
        "items": results,
    }

    OUTPUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_JSON.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    OUTPUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_MD.write_text(_render_markdown(result), encoding="utf-8")

    if verbose:
        print(f"Judge agreement: {metrics['agreement']:.1%}  TPR: {metrics['tpr']:.1%}  TNR: {metrics['tnr']:.1%}")
        print(f"Gate: {'PASS' if result['gate']['all_passed'] else 'FAIL'}")
        print(f"Wrote {OUTPUT_MD} and {OUTPUT_JSON}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Check the AI judge against 25 human marks.")
    parser.add_argument("--mock", action="store_true", help="Use the deterministic mock provider.")
    parser.add_argument("--limit", type=int, default=None, help="Only validate the first N items (debug).")
    parser.add_argument("--no-cache", action="store_true", help="Ignore the judge validation cache.")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--models-config", default=None, help="Alternative model YAML, e.g. configs/models.groq.yaml.")
    args = parser.parse_args()
    run_validation(
        mock=args.mock,
        limit=args.limit,
        use_cache=not args.no_cache,
        workers=args.workers,
        models_config=args.models_config,
    )


if __name__ == "__main__":
    main()
