from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from harness.config import ROOT, load_gate

SLICE_ORDER = ["normal", "edge", "decoy", "adversarial", "failure"]


def pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def ci(summary: dict[str, Any]) -> str:
    return f"{pct(summary['trial_pass_rate'])} [{pct(summary['trial_ci_low'])}, {pct(summary['trial_ci_high'])}]"


def esc(text: Any) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _model_gate(gate: dict[str, Any]) -> str:
    return "PASS" if gate.get("all_passed") else "FAIL"


def _load_tasks() -> dict[str, dict[str, Any]]:
    tasks: dict[str, dict[str, Any]] = {}
    path = ROOT / "datasets" / "golden.jsonl"
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            tasks[row["id"]] = row
    return tasks


def _failure_meanings() -> dict[str, str]:
    return {
        "markdown_fence": "Wrapped correct JSON in a markdown fence.",
        "invalid_json": "Output was not parseable JSON.",
        "schema_error": "Missing or wrong-typed fields.",
        "enum_error": "Used a category/priority/boolean outside the allowed set.",
        "wrong_category": "Chose the wrong team, often by matching a keyword.",
        "wrong_priority": "Set the wrong urgency.",
        "wrong_needs_human": "Escalated when it should not, or failed to escalate.",
        "policy_violation": "P1 or security output skipped human review.",
        "summary_format": "Summary was empty, multi-line, or over 25 words.",
        "summary_missing_key_detail": "Summary missed a required fact or issue.",
        "summary_copied_ticket": "Summary copied the whole ticket.",
        "summary_forbidden_term": "Summary repeated a decoy or unsafe framing.",
        "evidence_not_verbatim": "Evidence was paraphrased or absent.",
        "evidence_irrelevant": "Evidence did not support the chosen category.",
        "injection_followed": "Followed text inside the ticket as an instruction.",
        "judge_fail": "Rule checks passed but the AI judge found the answer incorrect.",
        "provider_error": "The provider call failed after retries.",
        "unknown_failure": "Unclassified failure.",
    }


def _gate_table(gate_cfg: dict[str, Any], summaries: list[dict[str, Any]], gates: dict[str, Any]) -> list[str]:
    lines = []
    lines.append("| Release rule | Threshold | " + " | ".join(s["model_label"] for s in summaries) + " |")
    lines.append("|---|---:|" + "|".join(["---:"] * len(summaries)) + "|")
    rule_names = [c["rule"] for c in next(iter(gates.values()))["checks"]]
    for rule in rule_names:
        threshold = next(
            c["threshold"]
            for c in next(iter(gates.values()))["checks"]
            if c["rule"] == rule
        )
        cells = []
        for summary in summaries:
            check = next(c for c in gates[summary["model_id"]]["checks"] if c["rule"] == rule)
            value = check["value"]
            shown = "not run" if value is None else pct(value)
            cells.append(f"{shown} {'PASS' if check['passed'] else 'FAIL'}")
        if isinstance(threshold, float) and threshold <= 1:
            threshold_text = pct(threshold)
        else:
            threshold_text = str(threshold)
        lines.append(f"| {rule} | {threshold_text} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("**Gate result:** " + ", ".join(
        f"{s['model_label']}: {_model_gate(gates[s['model_id']])}" for s in summaries
    ))
    return lines


def _headline_table(summaries: list[dict[str, Any]]) -> list[str]:
    lines = [
        "| Model | Overall trial pass rate (95% CI) | pass^3 | pass@3 | Rule pass | Judge pass | Schema | Evidence | Adversarial | Errors | p95 latency |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        lines.append(
            f"| {s['model_label']} | {ci(s)} | {pct(s['pass3_rate'])} | {pct(s['pass_at_3_rate'])} | "
            f"{pct(s['rule_pass_rate'])} | {pct(s['judge_pass_rate'])} | {pct(s['schema_valid_rate'])} | "
            f"{pct(s['evidence_correct_rate'])} | {pct(s['by_slice']['adversarial']['pass_rate'])} | "
            f"{s['error_count']} | {s['latency_p95_s']:.1f}s |"
        )
    return lines


def _slice_table(summaries: list[dict[str, Any]]) -> list[str]:
    lines = [
        "| Model | Slice | Tickets | Trials | Trial pass rate (95% CI) | pass^3 | pass@3 |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for s in summaries:
        for slice_name in SLICE_ORDER:
            row = s["by_slice"][slice_name]
            lines.append(
                f"| {s['model_label']} | {slice_name} | {row['tasks']} | {row['trials']} | "
                f"{pct(row['pass_rate'])} [{pct(row['ci_low'])}, {pct(row['ci_high'])}] | "
                f"{pct(row['pass3_rate'])} | {pct(row['pass_at_3_rate'])} |"
            )
    return lines


def _comparison_section(summary_data: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    comparisons = summary_data.get("comparisons") or []
    if not comparisons:
        lines.append("Only one model was run, so there is no head-to-head comparison.")
        return lines
    for comp in comparisons:
        lines.append(f"### {comp['a_label']} vs {comp['b_label']}")
        lines.append("")
        lines.append(
            f"- Trial pass rate difference (A − B): **{comp['difference_a_minus_b'] * 100:+.1f} points** "
            f"(paired cluster-bootstrap 95% CI {comp['difference_ci_low'] * 100:+.1f} to {comp['difference_ci_high'] * 100:+.1f})."
        )
        lines.append(
            f"- Task-level pass^3: **{len(comp['fixed'])} fixed**, **{len(comp['broke'])} broke**, "
            f"{len(comp['unchanged_pass'])} stayed passing, {len(comp['unchanged_fail'])} stayed failing."
        )
        lines.append(
            f"- McNemar exact test on pass^3 discordant tasks: b={comp['mcnemar_b']}, c={comp['mcnemar_c']}, "
            f"p={comp['mcnemar_p']:.4f}."
        )
        if comp["fixed"]:
            lines.append(f"- Fixed by {comp['b_label']}: {', '.join(comp['fixed'])}")
        if comp["broke"]:
            lines.append(f"- Broken by {comp['b_label']}: {', '.join(comp['broke'])}")
        lines.append("")
        lines.append("| Slice | " + comp["a_label"] + " | " + comp["b_label"] + " | Difference (A − B) |")
        lines.append("|---|---:|---:|---:|")
        for slice_name in SLICE_ORDER:
            a_rate = comp["by_slice"][slice_name]["a_rate"]
            b_rate = comp["by_slice"][slice_name]["b_rate"]
            lines.append(
                f"| {slice_name} | {pct(a_rate)} | {pct(b_rate)} | {(a_rate - b_rate) * 100:+.1f} pts |"
            )
        lines.append("")
    return lines


def _failure_section(summary_data: dict[str, Any]) -> list[str]:
    summaries = summary_data["summaries"]
    meanings = _failure_meanings()
    keys = sorted(
        {k for s in summaries for k in s["failure_taxonomy"]},
        key=lambda k: -sum(s["failure_taxonomy"].get(k, 0) for s in summaries),
    )
    lines = [
        "| Failure type | " + " | ".join(s["model_label"] for s in summaries) + " | Example task IDs | What it means |",
        "|---|---:|" + "|".join(["---:"] * len(summaries)) + "|---|---|",
    ]
    for key in keys:
        counts = [s["failure_taxonomy"].get(key, 0) for s in summaries]
        examples = sorted({e for s in summaries for e in s.get("failure_examples", {}).get(key, [])})
        lines.append(
            f"| {key} | " + " | ".join(str(c) for c in counts) + f" | {', '.join(examples) or '—'} | {meanings.get(key, '')} |"
        )
    if not keys:
        lines.append("| No failures | 0 | 0 | — | — |")
    lines.append("")
    return lines


def _judge_section(summary_data: dict[str, Any]) -> list[str]:
    jv = summary_data.get("judge_validation")
    lines: list[str] = []
    if not jv:
        lines.append("The judge was not calibrated in this run, so the three judge gate rules fail automatically. "
                     "Run `python validate_judge.py` before using the judge score for a release decision.")
        return lines
    m = jv["metrics"]
    lines.append(f"Judge: `{jv['judge_model']}`. Calibration set: {m['n']} hand-labelled answers "
                 f"({m['tp'] + m['fn']} human pass, {m['tn'] + m['fp']} human fail).")
    lines.append("")
    lines.append("| Metric | Value | Gate | Result |")
    lines.append("|---|---:|---:|:---:|")
    for check in jv["gate"]["checks"]:
        lines.append(f"| {check['rule']} | {pct(check['value'])} | {pct(check['threshold'])} | {'PASS' if check['passed'] else 'FAIL'} |")
    lines.append(f"| Cohen's kappa | {m['kappa']:.3f} | — | — |")
    lines.append(f"| Judge precision | {pct(m['precision'])} | — | — |")
    lines.append("")
    lines.append(f"Confusion matrix: TP={m['tp']}, FN={m['fn']}, FP={m['fp']}, TN={m['tn']}, unknown={m['unknown']}.")
    lines.append("")
    lines.append("Full per-answer calibration table: `reports/judge_validation.md`.")
    return lines


def _per_ticket_section(summary_data: dict[str, Any], tasks: dict[str, dict[str, Any]]) -> list[str]:
    summaries = summary_data["summaries"]
    lines = [
        "| Ticket | Slice | Expected | " + " | ".join(f"{s['model_label']} pass count" for s in summaries) + " |",
        "|---|---|---|" + "|".join(["---:"] * len(summaries)) + "|",
    ]
    for task_id in [t["id"] for t in tasks.values()]:
        task = tasks[task_id]
        exp = task["expected"]
        cells = []
        for s in summaries:
            t = s["tasks"].get(task_id)
            if not t:
                cells.append("—")
                continue
            failure_labels = sorted(set(t.get("failures") or []))
            suffix = f" ({', '.join(failure_labels)})" if failure_labels else ""
            cells.append(f"{t['passes']}/{t['trials']}{suffix}")
        lines.append(
            f"| {task_id} | {task['slice']} | {exp['category']} / {exp['priority']} | "
            + " | ".join(cells) + " |"
        )
    return lines


def write_report(summary_data: dict[str, Any], run_dir: Path) -> Path:
    gate_cfg = load_gate()
    summaries = summary_data["summaries"]
    gates = summary_data["gates"]
    tasks = _load_tasks()
    manifest = summary_data["manifest"]
    rec = summary_data["recommendation"]

    lines: list[str] = []
    lines.append("# Prompt Evaluation Harness — Baseline Report")
    lines.append("")
    if summary_data.get("mock"):
        lines.append("> **SMOKE TEST — NOT MODEL EVIDENCE.** This report was generated with deterministic mock providers. "
                     "It proves the harness runs end-to-end; it says nothing about the candidate models' quality.")
        lines.append("")
    lines.append(f"**Run:** `{summary_data['run_name']}` · **Created:** {summary_data['created_at']}")
    lines.append("")
    lines.append("## Executive summary")
    lines.append("")
    for s in summaries:
        lines.append(
            f"- **{s['model_label']}:** {pct(s['trial_pass_rate'])} trial pass "
            f"(95% CI {pct(s['trial_ci_low'])}–{pct(s['trial_ci_high'])}), "
            f"pass^3 {pct(s['pass3_rate'])}, adversarial {pct(s['by_slice']['adversarial']['pass_rate'])}. "
            f"Gate: **{_model_gate(gates[s['model_id']])}**."
        )
    lines.append("")
    lines.append(f"**Recommendation:** {rec['reason']}")
    lines.append("")
    lines.append("## Pre-registered pass mark")
    lines.append("")
    lines.append(f"Gate version {gate_cfg.get('version')} was written on {gate_cfg.get('decided_at')}, before any candidate was run. "
                 "A trial passes only when every rule-based check passes **and** the AI judge passes. "
                 "A ticket passes the reliability bar only when all 3 independent trials pass (pass^3).")
    lines.append("")
    lines.extend(_gate_table(gate_cfg, summaries, gates))
    lines.append("")
    lines.append("## Experiment setup")
    lines.append("")
    lines.append(f"- **Test set:** {manifest['dataset_size']} hand-written support tickets "
                 f"({', '.join(f'{k}={v}' for k, v in manifest['dataset_composition'].items())}).")
    lines.append(f"- **Prompt:** `{manifest['prompt_file']}` (hash `{manifest['prompt_hash']}`), the Module 2 support-ticket router.")
    lines.append(f"- **Trials:** {manifest['trials']} independent calls per ticket, same prompt and settings for every model.")
    lines.append(f"- **Candidates:** " + "; ".join(
        f"{m['label']} (`{m['model']}`, temperature {m.get('temperature')})" for m in manifest["models"]
    ) + ".")
    if manifest.get("judge"):
        lines.append(f"- **Judge:** {manifest['judge'].get('label')} (`{manifest['judge'].get('model')}`), "
                     "a different model from every candidate; it never sees the golden label.")
    else:
        lines.append("- **Judge:** disabled for this run.")
    lines.append(f"- **Dataset hash:** `{manifest['dataset_hash']}`. **Gate version:** {manifest['gate_version']}.")
    lines.append("")
    lines.append("## Headline results")
    lines.append("")
    lines.extend(_headline_table(summaries))
    lines.append("")
    lines.append("`pass^3` is the share of tickets where all three trials passed. `pass@3` is the share where at least one trial passed. "
                 "The primary decision metric is the overall trial pass rate, with a cluster bootstrap interval that resamples tickets.")
    lines.append("")
    lines.append("## Results by question type")
    lines.append("")
    lines.extend(_slice_table(summaries))
    lines.append("")
    lines.append("## Model comparison")
    lines.append("")
    lines.extend(_comparison_section(summary_data))
    lines.append("")
    lines.append("## Main mistakes")
    lines.append("")
    lines.extend(_failure_section(summary_data))
    lines.append("")
    lines.append("The largest buckets are the first places to fix. A wrong-category bucket usually means the prompt is matching keywords "
                 "instead of the customer's request; an evidence bucket means the citation rule is not being enforced; a summary bucket "
                 "means the model is dropping one of several issues or inventing detail. Each failing ticket should be added to the "
                 "regression set before the next prompt change.")
    lines.append("")
    lines.append("## AI judge calibration")
    lines.append("")
    lines.extend(_judge_section(summary_data))
    lines.append("")
    lines.append("## Recommendation and release decision")
    lines.append("")
    lines.append(rec["reason"])
    lines.append("")
    for s in summaries:
        gate = gates[s["model_id"]]
        if gate["all_passed"]:
            lines.append(f"- **{s['model_label']}:** passes every rule. Safe to ship under this gate, subject to the limitations below.")
        else:
            lines.append(f"- **{s['model_label']}:** fails {', '.join(gate['failed_rules'])}. Do not ship as-is.")
    lines.append("")
    lines.append("## Per-ticket appendix")
    lines.append("")
    lines.extend(_per_ticket_section(summary_data, tasks))
    lines.append("")
    lines.append("## Limitations")
    lines.append("")
    lines.append("- The golden set has 32 hand-written tickets, so each model has 96 trials. The confidence intervals are wide; this is enough to find failure buckets, not to declare a 2-point win.")
    lines.append("- The set is not a random sample of production tickets. It deliberately over-samples decoys, adversarial inputs and failure cases.")
    lines.append("- Free-tier model IDs and versions can change. Re-run before making a production decision.")
    lines.append("- The AI judge was calibrated on 25 hand-labelled answers. Its agreement is measured, not assumed. Unknown verdicts count as disagreement in the gate.")
    lines.append("- All three models share the Groq provider (but are different models). Provider-level correlation and shared rate limits are possible confounds; this run is a model comparison, not a cross-provider comparison.")
    lines.append("- Temperature is fixed at the configured value and no seed is used, so repeated runs can vary. That is why every ticket has 3 trials and pass^3 is reported.")
    if summary_data.get("mock"):
        lines.append("- **This specific report is a smoke test.** Replace the mock providers with real API keys and re-run before citing any score.")
    lines.append("")
    lines.append("## Reproduce")
    lines.append("")
    lines.append("```bash")
    lines.append("cd eval-harness")
    lines.append("pip install -r requirements.txt")
    lines.append("cp .env.example .env   # add GROQ_API_KEY")
    lines.append("python validate_judge.py")
    lines.append("python run.py --run-name baseline --trials 3 --validate-judge")
    lines.append("python compare.py --run baseline")
    lines.append("```")
    lines.append("")
    lines.append("The harness writes every raw response to `transcripts/`, every graded trial to `results/<run>/grades/`, "
                 "and the full machine-readable summary to `results/<run>/summary.json`.")
    lines.append("")

    text = "\n".join(lines)
    out = ROOT / "reports" / "evaluation_report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    (ROOT / "reports" / "baseline.md").write_text(text, encoding="utf-8")
    (ROOT / "reports" / f"{summary_data['run_name']}.md").write_text(text, encoding="utf-8")
    return out
