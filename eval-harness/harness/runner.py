from __future__ import annotations

import hashlib
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from graders.ai_judge import judge, load_rubric
from graders.rule_based import error_grade, grade
from harness.config import ROOT, load_gate, load_models
from harness.dataset import composition, dataset_hash, load_dataset
from harness.stats import compare, gate_evaluation, recommend, summarize
from providers.factory import build_provider

SYSTEM_PROMPT = (
    "You are a support-ticket router. Follow the routing policy in the user message exactly. "
    "Return only the requested JSON object, with no markdown fences or extra text."
)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return rows


def _append_jsonl(path: Path, record: dict[str, Any], lock: threading.Lock) -> None:
    line = json.dumps(record, ensure_ascii=False)
    with lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")


def _dedupe(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_key: dict[tuple[str, int], dict[str, Any]] = {}
    for row in rows:
        try:
            key = (str(row["task_id"]), int(row["trial"]))
        except (KeyError, TypeError, ValueError):
            continue
        by_key[key] = row
    return list(by_key.values())


def _prompt_hash(template: str) -> str:
    return hashlib.sha256(template.encode("utf-8")).hexdigest()[:16]


def _select_models(args) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    config_path = None
    if getattr(args, "models_config", None):
        config_path = Path(args.models_config)
        if not config_path.is_absolute():
            config_path = ROOT / config_path
    models, judge_cfg = load_models(config_path)
    if args.mock:
        models = [
            {
                "id": "mock-oracle",
                "label": "Mock oracle (smoke test)",
                "provider": "mock",
                "model": "mock-oracle",
                "temperature": 0.2,
                "max_output_tokens": 512,
                "rpm": 0,
                "mock_mode": "oracle",
            },
            {
                "id": "mock-noisy",
                "label": "Mock noisy (smoke test)",
                "provider": "mock",
                "model": "mock-noisy",
                "temperature": 0.2,
                "max_output_tokens": 512,
                "rpm": 0,
                "mock_mode": "noisy",
            },
        ]
        judge_cfg = {
            "id": "mock-judge",
            "label": "Mock judge (smoke test)",
            "provider": "mock",
            "model": "mock-judge",
            "temperature": 0.0,
            "max_output_tokens": 400,
            "rpm": 0,
            "json_mode": True,
        }

    if args.models:
        wanted = {m.strip() for m in args.models.split(",") if m.strip()}
        models = [m for m in models if m["id"] in wanted]
        missing = wanted - {m["id"] for m in models}
        if missing:
            raise ValueError(f"Unknown model id(s): {sorted(missing)}")
    if not models:
        raise ValueError("No candidate models selected")

    if args.temperature is not None:
        models = [{**m, "temperature": args.temperature} for m in models]
    if args.judge_model:
        judge_cfg = {**judge_cfg, "model": args.judge_model}
    if getattr(args, "judge_provider", None):
        judge_cfg = {**judge_cfg, "provider": args.judge_provider}

    if not args.allow_self_judge:
        for model in models:
            if model.get("provider") == judge_cfg.get("provider") and model.get("model") == judge_cfg.get("model"):
                raise ValueError(
                    "The judge model is the same as a candidate model. "
                    "Use a different judge in configs/models.yaml or pass --allow-self-judge."
                )
    return models, judge_cfg


def run_evaluation(args) -> dict[str, Any]:
    started_at = datetime.now(timezone.utc)
    models, judge_cfg = _select_models(args)
    gate = load_gate()
    tasks = load_dataset()
    if args.limit:
        tasks = tasks[: args.limit]
    task_by_id = {t["id"]: t for t in tasks}
    prompt_template = (ROOT / "prompts" / "router_prompt.txt").read_text(encoding="utf-8")
    rubric = load_rubric()
    prompt_hash = _prompt_hash(prompt_template)

    run_name = args.run_name or started_at.strftime("run_%Y%m%d_%H%M%S")
    run_dir = ROOT / "results" / run_name
    if run_dir.exists() and any(run_dir.iterdir()) and not args.resume:
        raise RuntimeError(
            f"Run directory already exists: {run_dir}. "
            "Pass --resume to continue it, or choose a new --run-name."
        )
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "transcripts").mkdir(exist_ok=True)
    (run_dir / "grades").mkdir(exist_ok=True)

    manifest = {
        "run_name": run_name,
        "started_at": started_at.isoformat(),
        "dataset": str((ROOT / "datasets" / "golden.jsonl").relative_to(ROOT)),
        "dataset_hash": dataset_hash(tasks),
        "dataset_size": len(tasks),
        "dataset_composition": composition(tasks),
        "prompt_file": "prompts/router_prompt.txt",
        "prompt_hash": prompt_hash,
        "trials": args.trials,
        "temperature_override": args.temperature,
        "models": models,
        "judge": None if args.no_judge else judge_cfg,
        "gate_version": gate.get("version"),
        "gate_decided_at": gate.get("decided_at"),
        "models_config": getattr(args, "models_config", None) or "configs/models.yaml",
        "mock": bool(args.mock),
        "limit": args.limit,
    }
    manifest_path = run_dir / "manifest.json"
    if args.resume and manifest_path.exists():
        old = json.loads(manifest_path.read_text(encoding="utf-8"))
        for key in ["dataset_hash", "prompt_hash", "trials", "mock"]:
            if old.get(key) != manifest.get(key):
                raise RuntimeError(
                    f"Refusing to resume: {key} changed "
                    f"({old.get(key)!r} -> {manifest.get(key)!r})."
                )
        old_ids = [m.get("id") for m in old.get("models", [])]
        new_ids = [m.get("id") for m in models]
        if old_ids != new_ids:
            raise RuntimeError(f"Refusing to resume: model list changed ({old_ids} -> {new_ids}).")
    else:
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    providers = {m["id"]: build_provider(m, mock=args.mock) for m in models}
    judge_provider = None
    if not args.no_judge:
        judge_provider = build_provider(judge_cfg, mock=args.mock)

    print(f"Run: {run_name}")
    print(f"Dataset: {len(tasks)} tickets {composition(tasks)}")
    print(f"Models: {[m['id'] for m in models]}")
    print(f"Trials per ticket: {args.trials}; judge: {'off' if args.no_judge else judge_cfg['id']}")
    if args.mock:
        print("SMOKE TEST: using deterministic mock providers, not real API models.")

    jobs: list[tuple[dict[str, Any], dict[str, Any], int]] = []
    existing: dict[tuple[str, str, int], dict[str, Any]] = {}
    for model in models:
        grades_path = run_dir / "grades" / f"{model['id']}.jsonl"
        if args.resume:
            for row in _dedupe(_read_jsonl(grades_path)):
                existing[(model["id"], row["task_id"], int(row["trial"]))] = row
        for task in tasks:
            for trial in range(1, args.trials + 1):
                key = (model["id"], task["id"], trial)
                if key not in existing:
                    jobs.append((model, task, trial))

    total_jobs = len(models) * len(tasks) * args.trials
    print(f"Jobs: {len(jobs)} to run, {total_jobs - len(jobs)} already complete")

    write_lock = threading.Lock()
    progress_lock = threading.Lock()
    progress = {"done": 0, "passed": 0, "failed": 0}

    def work(job: tuple[dict[str, Any], dict[str, Any], int]) -> dict[str, Any]:
        model, task, trial = job
        provider = providers[model["id"]]
        user_prompt = prompt_template.replace("{{TICKET}}", task["input"])
        started = time.perf_counter()
        try:
            result = provider.complete(SYSTEM_PROMPT, user_prompt, json_mode=False)
            raw = result["text"]
            latency_s = result.get("latency_s", round(time.perf_counter() - started, 3))
            usage = result.get("usage", {})
            finish_reason = result.get("finish_reason")
            error = None
        except Exception as exc:  # noqa: BLE001 - a failed call is a failed trial, not a crash
            raw = ""
            latency_s = round(time.perf_counter() - started, 3)
            usage = {}
            finish_reason = None
            error = f"{type(exc).__name__}: {exc}"

        if error:
            rule_result = error_grade(error)
            judge_result = {
                "verdict": "unknown",
                "reason": "No candidate output to judge.",
                "raw": "",
                "error": error,
            }
        else:
            rule_result = grade(raw, task["input"], task["expected"])
            if judge_provider is not None:
                try:
                    judge_result = judge(
                        judge_provider,
                        rubric,
                        task["input"],
                        raw,
                        json_mode=bool(judge_cfg.get("json_mode", True)),
                    )
                except Exception as exc:  # noqa: BLE001 - judge failure is an unknown verdict
                    judge_result = {
                        "verdict": "unknown",
                        "reason": f"Judge call failed: {type(exc).__name__}: {exc}",
                        "raw": "",
                        "error": str(exc),
                    }
            else:
                judge_result = {"verdict": "skipped", "reason": "Judge disabled.", "raw": "", "error": None}

        judge_ok = judge_result.get("verdict") == "pass" if judge_provider is not None else True
        passed = bool(rule_result["pass"] and judge_ok)
        timestamp = datetime.now(timezone.utc).isoformat()
        base = {
            "run_name": run_name,
            "model_id": model["id"],
            "model_label": model.get("label", model["id"]),
            "model": model.get("model"),
            "task_id": task["id"],
            "slice": task["slice"],
            "trial": trial,
            "timestamp": timestamp,
            "ticket": task["input"],
            "raw": raw,
            "latency_s": latency_s,
            "usage": usage,
            "finish_reason": finish_reason,
            "error": error,
            "prompt_hash": prompt_hash,
        }
        transcript = dict(base)
        grade_record = {
            **base,
            "rule": rule_result,
            "judge": judge_result,
            "pass": passed,
        }
        _append_jsonl(
            run_dir / "transcripts" / f"{model['id']}.jsonl",
            transcript,
            write_lock,
        )
        _append_jsonl(
            run_dir / "grades" / f"{model['id']}.jsonl",
            grade_record,
            write_lock,
        )
        with progress_lock:
            progress["done"] += 1
            progress["passed" if passed else "failed"] += 1
            if progress["done"] % 10 == 0 or progress["done"] == len(jobs):
                print(
                    f"  {progress['done']}/{len(jobs)} jobs "
                    f"(pass {progress['passed']}, fail {progress['failed']})"
                )
        return grade_record

    if jobs:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as executor:
            futures = [executor.submit(work, job) for job in jobs]
            for future in as_completed(futures):
                future.result()

    # Load every grade from disk so resumed and new trials are treated identically.
    all_grades: dict[str, list[dict[str, Any]]] = {}
    for model in models:
        rows = _dedupe(_read_jsonl(run_dir / "grades" / f"{model['id']}.jsonl"))
        rows = [
            r for r in rows
            if r.get("task_id") in task_by_id and 1 <= int(r.get("trial", 0)) <= args.trials
        ]
        all_grades[model["id"]] = rows

    judge_validation = None
    if not args.no_judge:
        if args.validate_judge:
            from validate_judge import run_validation

            judge_validation = run_validation(
                mock=args.mock,
                use_cache=not args.no_cache,
                workers=args.workers,
                models_config=getattr(args, "models_config", None),
                verbose=True,
            )
        else:
            jv_path = ROOT / "results" / "judge_validation.json"
            if jv_path.exists():
                try:
                    judge_validation = json.loads(jv_path.read_text(encoding="utf-8"))
                except json.JSONDecodeError:
                    judge_validation = None
            if judge_validation:
                if bool(judge_validation.get("mock")) != bool(args.mock):
                    print("Ignoring judge calibration from a different mock/real mode.")
                    judge_validation = None
                elif not args.mock and judge_validation.get("judge_model") != judge_cfg.get("model"):
                    print(
                        "Ignoring judge calibration: it was produced by "
                        f"{judge_validation.get('judge_model')}, not {judge_cfg.get('model')}."
                    )
                    judge_validation = None

    summaries = []
    for model in models:
        rows = all_grades[model["id"]]
        summary = summarize(
            rows,
            model_id=model["id"],
            model_label=model.get("label", model["id"]),
            expected_trials=args.trials,
            metadata={
                "model": model.get("model"),
                "provider": model.get("provider"),
                "temperature": model.get("temperature"),
                "run_name": run_name,
            },
        )
        summaries.append(summary)
        (run_dir / f"summary_{model['id']}.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    gates = {
        s["model_id"]: gate_evaluation(s, judge_validation, gate)
        for s in summaries
    }
    comparisons = []
    if len(summaries) > 1:
        first = summaries[0]
        for other in summaries[1:]:
            comparisons.append(
                compare(
                    all_grades[first["model_id"]],
                    all_grades[other["model_id"]],
                    a_label=first["model_label"],
                    b_label=other["model_label"],
                    expected_trials=args.trials,
                )
            )
    recommendation = recommend(summaries, gates)

    judge_for_report = None
    if judge_validation:
        judge_for_report = {k: v for k, v in judge_validation.items() if k != "items"}

    summary_data = {
        "run_name": run_name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "manifest": manifest,
        "summaries": summaries,
        "gates": gates,
        "comparisons": comparisons,
        "recommendation": recommendation,
        "judge_validation": judge_for_report,
        "mock": bool(args.mock),
    }
    (run_dir / "summary.json").write_text(
        json.dumps(summary_data, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    if not args.no_report:
        from harness.report import write_report

        report_path = write_report(summary_data, run_dir)
        print(f"Report: {report_path}")

    print("\nOverall")
    for s in summaries:
        print(
            f"  {s['model_label']}: {s['trial_pass_rate']:.1%} trial pass "
            f"[{s['trial_ci_low']:.1%}, {s['trial_ci_high']:.1%}], "
            f"pass^3 {s['pass3_rate']:.1%}, schema {s['schema_valid_rate']:.1%}"
        )
    print(f"Recommendation: {recommendation['reason']}")
    return summary_data
