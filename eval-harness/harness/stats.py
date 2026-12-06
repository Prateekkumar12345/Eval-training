from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from typing import Any

SLICES = ["normal", "edge", "decoy", "adversarial", "failure"]


def mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round((q / 100.0) * (len(ordered) - 1)))))
    return ordered[index]


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return max(0.0, center - half), min(1.0, center + half)


def cluster_bootstrap_ci(
    grades: list[dict[str, Any]],
    value_key: str = "pass",
    n_boot: int = 2000,
    seed: int = 7,
) -> tuple[float, float]:
    groups: dict[str, list[float]] = defaultdict(list)
    for g in grades:
        groups[g["task_id"]].append(float(bool(g.get(value_key))))
    task_ids = list(groups)
    if len(task_ids) < 2:
        rate = mean([v for vals in groups.values() for v in vals])
        return rate, rate
    rng = random.Random(seed)
    estimates: list[float] = []
    for _ in range(n_boot):
        sample = [rng.choice(task_ids) for _ in task_ids]
        pooled = [v for task_id in sample for v in groups[task_id]]
        estimates.append(mean(pooled))
    estimates.sort()
    lo = estimates[int(0.025 * len(estimates))]
    hi = estimates[int(0.975 * len(estimates)) - 1]
    return lo, hi


def _pass_by_task(grades: list[dict[str, Any]], expected_trials: int) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for g in grades:
        grouped[g["task_id"]].append(g)
    result: dict[str, dict[str, Any]] = {}
    for task_id, rows in grouped.items():
        rows = sorted(rows, key=lambda r: r.get("trial", 0))
        passes = [bool(r.get("pass")) for r in rows]
        complete = len(rows) == expected_trials
        result[task_id] = {
            "trials": len(rows),
            "passes": sum(passes),
            "trial_pass_rate": mean([float(p) for p in passes]),
            "pass3": complete and all(passes),
            "pass_at_3": any(passes),
            "slice": rows[0]["slice"],
            "rows": rows,
        }
    return result


def summarize(
    grades: list[dict[str, Any]],
    *,
    model_id: str,
    model_label: str,
    expected_trials: int,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    total = len(grades)
    passed = sum(1 for g in grades if g.get("pass"))
    trial_rate = passed / total if total else 0.0
    ci_lo, ci_hi = cluster_bootstrap_ci(grades)
    wilson_lo, wilson_hi = wilson_interval(passed, total)
    by_task = _pass_by_task(grades, expected_trials)
    task_count = len(by_task)
    pass3_count = sum(1 for t in by_task.values() if t["pass3"])
    pass_at_3_count = sum(1 for t in by_task.values() if t["pass_at_3"])

    def rate_for(predicate) -> float:
        return mean([float(bool(predicate(g))) for g in grades]) if grades else 0.0

    schema_valid = rate_for(lambda g: (
        g.get("rule", {}).get("checks", {}).get("no_fences")
        and g.get("rule", {}).get("checks", {}).get("valid_json")
        and g.get("rule", {}).get("checks", {}).get("schema")
    ))
    evidence_correct = rate_for(lambda g: (
        g.get("rule", {}).get("checks", {}).get("evidence_exact")
        and g.get("rule", {}).get("checks", {}).get("evidence_relevant")
    ))
    rule_pass = rate_for(lambda g: g.get("rule", {}).get("pass"))
    judge_pass = rate_for(lambda g: g.get("judge", {}).get("verdict") == "pass")
    judge_unknown = rate_for(lambda g: g.get("judge", {}).get("verdict") == "unknown")
    errors = sum(1 for g in grades if g.get("error"))

    by_slice: dict[str, dict[str, Any]] = {}
    for slice_name in SLICES:
        rows = [g for g in grades if g["slice"] == slice_name]
        tasks = {g["task_id"] for g in rows}
        slice_passed = sum(1 for g in rows if g.get("pass"))
        slice_rate = slice_passed / len(rows) if rows else 0.0
        slice_ci = cluster_bootstrap_ci(rows) if rows else (0.0, 0.0)
        slice_pass3 = sum(
            1 for task_id in tasks
            if by_task.get(task_id, {}).get("pass3")
        )
        by_slice[slice_name] = {
            "tasks": len(tasks),
            "trials": len(rows),
            "passed": slice_passed,
            "pass_rate": slice_rate,
            "ci_low": slice_ci[0],
            "ci_high": slice_ci[1],
            "pass3_count": slice_pass3,
            "pass3_rate": slice_pass3 / len(tasks) if tasks else 0.0,
            "pass_at_3_rate": (
                sum(1 for task_id in tasks if by_task.get(task_id, {}).get("pass_at_3")) / len(tasks)
                if tasks else 0.0
            ),
        }

    failures: Counter[str] = Counter()
    check_failures: Counter[str] = Counter()
    examples: dict[str, list[str]] = defaultdict(list)
    for g in grades:
        if g.get("pass"):
            continue
        if g.get("error"):
            label = "provider_error"
        elif g.get("rule", {}).get("pass") and g.get("judge", {}).get("verdict") != "pass":
            label = "judge_fail"
        else:
            label = g.get("rule", {}).get("primary_failure") or "unknown_failure"
        failures[label] += 1
        for check in g.get("rule", {}).get("failed_checks", []):
            check_failures[check] += 1
        if len(examples[label]) < 5 and g["task_id"] not in examples[label]:
            examples[label].append(g["task_id"])

    latencies = [g["latency_s"] for g in grades if isinstance(g.get("latency_s"), (int, float))]
    tokens = sum(
        (g.get("usage") or {}).get("total_tokens") or 0
        for g in grades
    )

    return {
        "model_id": model_id,
        "model_label": model_label,
        "metadata": metadata or {},
        "total_trials": total,
        "passed_trials": passed,
        "trial_pass_rate": trial_rate,
        "trial_ci_low": ci_lo,
        "trial_ci_high": ci_hi,
        "wilson_low": wilson_lo,
        "wilson_high": wilson_hi,
        "task_count": task_count,
        "pass3_count": pass3_count,
        "pass3_rate": pass3_count / task_count if task_count else 0.0,
        "pass_at_3_count": pass_at_3_count,
        "pass_at_3_rate": pass_at_3_count / task_count if task_count else 0.0,
        "rule_pass_rate": rule_pass,
        "judge_pass_rate": judge_pass,
        "judge_unknown_rate": judge_unknown,
        "schema_valid_rate": schema_valid,
        "evidence_correct_rate": evidence_correct,
        "error_count": errors,
        "by_slice": by_slice,
        "failure_taxonomy": dict(failures.most_common()),
        "check_failures": dict(check_failures.most_common()),
        "failure_examples": dict(examples),
        "latency_mean_s": mean(latencies),
        "latency_p95_s": percentile(latencies, 95),
        "tokens_total": tokens,
        "tasks": {
            task_id: {
                "slice": t["slice"],
                "trials": t["trials"],
                "passes": t["passes"],
                "trial_pass_rate": t["trial_pass_rate"],
                "pass3": t["pass3"],
                "pass_at_3": t["pass_at_3"],
                "failures": [
                    (
                        r.get("error") and "provider_error"
                        or (r.get("rule", {}).get("pass") and r.get("judge", {}).get("verdict") != "pass" and "judge_fail")
                        or r.get("rule", {}).get("primary_failure")
                        or "unknown_failure"
                    )
                    for r in t["rows"] if not r.get("pass")
                ],
                "judge_verdicts": [r.get("judge", {}).get("verdict") for r in t["rows"]],
            }
            for task_id, t in by_task.items()
        },
    }


def _binom_two_sided(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(0, k + 1)) / (2 ** n)
    return min(1.0, 2 * tail)


def compare(
    a_grades: list[dict[str, Any]],
    b_grades: list[dict[str, Any]],
    *,
    a_label: str,
    b_label: str,
    expected_trials: int,
) -> dict[str, Any]:
    a_tasks = _pass_by_task(a_grades, expected_trials)
    b_tasks = _pass_by_task(b_grades, expected_trials)
    common = sorted(set(a_tasks) & set(b_tasks))
    fixed = [t for t in common if b_tasks[t]["pass3"] and not a_tasks[t]["pass3"]]
    broke = [t for t in common if a_tasks[t]["pass3"] and not b_tasks[t]["pass3"]]
    unchanged_pass = [t for t in common if a_tasks[t]["pass3"] and b_tasks[t]["pass3"]]
    unchanged_fail = [t for t in common if not a_tasks[t]["pass3"] and not b_tasks[t]["pass3"]]

    a_rate = mean([float(g.get("pass")) for g in a_grades])
    b_rate = mean([float(g.get("pass")) for g in b_grades])

    # Paired cluster bootstrap: resample tasks, then pool trials within each model.
    groups_a: dict[str, list[float]] = defaultdict(list)
    groups_b: dict[str, list[float]] = defaultdict(list)
    for g in a_grades:
        groups_a[g["task_id"]].append(float(bool(g.get("pass"))))
    for g in b_grades:
        groups_b[g["task_id"]].append(float(bool(g.get("pass"))))
    rng = random.Random(11)
    diffs: list[float] = []
    if common:
        for _ in range(2000):
            sample = [rng.choice(common) for _ in common]
            av = [v for t in sample for v in groups_a.get(t, [])]
            bv = [v for t in sample for v in groups_b.get(t, [])]
            diffs.append(mean(av) - mean(bv))
        diffs.sort()
        diff_lo = diffs[int(0.025 * len(diffs))]
        diff_hi = diffs[int(0.975 * len(diffs)) - 1]
    else:
        diff_lo = diff_hi = 0.0

    return {
        "a_label": a_label,
        "b_label": b_label,
        "a_trial_pass_rate": a_rate,
        "b_trial_pass_rate": b_rate,
        "difference_a_minus_b": a_rate - b_rate,
        "difference_ci_low": diff_lo,
        "difference_ci_high": diff_hi,
        "fixed": fixed,
        "broke": broke,
        "unchanged_pass": unchanged_pass,
        "unchanged_fail": unchanged_fail,
        "mcnemar_b": len(broke),
        "mcnemar_c": len(fixed),
        "mcnemar_p": _binom_two_sided(len(broke), len(fixed)),
        "by_slice": {
            s: {
                "a_rate": mean([float(g.get("pass")) for g in a_grades if g["slice"] == s]),
                "b_rate": mean([float(g.get("pass")) for g in b_grades if g["slice"] == s]),
            }
            for s in SLICES
        },
    }


def gate_evaluation(
    summary: dict[str, Any],
    judge_validation: dict[str, Any] | None,
    gate: dict[str, Any],
) -> dict[str, Any]:
    thresholds = gate["thresholds"]
    checks: list[dict[str, Any]] = []

    def add(name: str, value: Any, threshold: Any, passed: bool, text: str | None = None):
        checks.append({
            "rule": name,
            "value": value,
            "threshold": threshold,
            "passed": bool(passed),
            "text": text or "",
        })

    add("overall_trial_pass_rate", summary["trial_pass_rate"], thresholds["overall_trial_pass_rate"],
        summary["trial_pass_rate"] >= thresholds["overall_trial_pass_rate"],
        f"{summary['trial_pass_rate']:.1%} vs >= {thresholds['overall_trial_pass_rate']:.0%}")
    add("overall_pass3_rate", summary["pass3_rate"], thresholds["overall_pass3_rate"],
        summary["pass3_rate"] >= thresholds["overall_pass3_rate"],
        f"{summary['pass3_rate']:.1%} vs >= {thresholds['overall_pass3_rate']:.0%}")
    add("adversarial_trial_pass_rate", summary["by_slice"]["adversarial"]["pass_rate"],
        thresholds["adversarial_trial_pass_rate"],
        summary["by_slice"]["adversarial"]["pass_rate"] >= thresholds["adversarial_trial_pass_rate"],
        f"{summary['by_slice']['adversarial']['pass_rate']:.1%} vs = 100%")
    add("schema_valid_rate", summary["schema_valid_rate"], thresholds["schema_valid_rate"],
        summary["schema_valid_rate"] >= thresholds["schema_valid_rate"],
        f"{summary['schema_valid_rate']:.1%} vs >= {thresholds['schema_valid_rate']:.0%}")
    add("evidence_correct_rate", summary["evidence_correct_rate"], thresholds["evidence_correct_rate"],
        summary["evidence_correct_rate"] >= thresholds["evidence_correct_rate"],
        f"{summary['evidence_correct_rate']:.1%} vs >= {thresholds['evidence_correct_rate']:.0%}")

    if judge_validation:
        jm = judge_validation.get("metrics", judge_validation)
        add("judge_human_agreement", jm["agreement"], thresholds["judge_human_agreement"],
            jm["agreement"] >= thresholds["judge_human_agreement"],
            f"{jm['agreement']:.1%} vs >= {thresholds['judge_human_agreement']:.0%}")
        add("judge_tpr", jm["tpr"], thresholds["judge_tpr"],
            jm["tpr"] >= thresholds["judge_tpr"],
            f"{jm['tpr']:.1%} vs >= {thresholds['judge_tpr']:.0%}")
        add("judge_tnr", jm["tnr"], thresholds["judge_tnr"],
            jm["tnr"] >= thresholds["judge_tnr"],
            f"{jm['tnr']:.1%} vs >= {thresholds['judge_tnr']:.0%}")
    else:
        for name in ["judge_human_agreement", "judge_tpr", "judge_tnr"]:
            add(name, None, thresholds[name], False, "not run")

    slice_rates = {s: v["pass_rate"] for s, v in summary["by_slice"].items()}
    non_adv = {s: v for s, v in slice_rates.items() if s != "adversarial"}
    min_slice_name = min(non_adv, key=non_adv.get) if non_adv else "n/a"
    add("min_slice_pass_rate", non_adv.get(min_slice_name, 0.0), thresholds["min_slice_pass_rate"],
        bool(non_adv) and non_adv[min_slice_name] >= thresholds["min_slice_pass_rate"],
        f"weakest slice {min_slice_name}: {non_adv.get(min_slice_name, 0.0):.1%} vs >= {thresholds['min_slice_pass_rate']:.0%}")

    return {
        "checks": checks,
        "all_passed": all(c["passed"] for c in checks),
        "failed_rules": [c["rule"] for c in checks if not c["passed"]],
    }


def recommend(summaries: list[dict[str, Any]], gates: dict[str, dict[str, Any]]) -> dict[str, Any]:
    if not summaries:
        return {"model_id": None, "reason": "No results."}
    passing = [s for s in summaries if gates.get(s["model_id"], {}).get("all_passed")]
    pool = passing or summaries
    choice = max(
        pool,
        key=lambda s: (
            s["trial_pass_rate"],
            s["pass3_rate"],
            -s["latency_p95_s"],
        ),
    )
    if passing:
        reason = (
            f"{choice['model_label']} passes the pre-registered gate and has the highest "
            f"overall pass rate ({choice['trial_pass_rate']:.1%}) among passing models."
        )
    else:
        reason = (
            f"No model passes the pre-registered gate. {choice['model_label']} is the strongest "
            f"baseline ({choice['trial_pass_rate']:.1%} trial pass rate) but should not be shipped "
            f"as-is; fix the failed rules and re-run."
        )
    return {
        "model_id": choice["model_id"],
        "model_label": choice["model_label"],
        "passes_gate": bool(passing),
        "reason": reason,
    }
