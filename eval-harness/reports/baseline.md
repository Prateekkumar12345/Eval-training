# Prompt Evaluation Harness — Baseline Report

**Run:** `baseline` · **Created:** 2026-12-06T11:44:47.676420+00:00

## Executive summary

- **GPT-OSS 20B (Groq):** 74.0% trial pass (95% CI 58.3%–87.5%), pass^3 71.9%, adversarial 55.6%. Gate: **FAIL**.
- **Qwen3.8 27B (Groq):** 77.1% trial pass (95% CI 64.6%–87.5%), pass^3 62.5%, adversarial 83.3%. Gate: **FAIL**.

**Recommendation:** No model passes the pre-registered gate. Qwen3.8 27B (Groq) is the strongest baseline (77.1% trial pass rate) but should not be shipped as-is; fix the failed rules and re-run.

## Pre-registered pass mark

Gate version 1 was written on 2026-12-06, before any candidate was run. A trial passes only when every rule-based check passes **and** the AI judge passes. A ticket passes the reliability bar only when all 3 independent trials pass (pass^3).

| Release rule | Threshold | GPT-OSS 20B (Groq) | Qwen3.8 27B (Groq) |
|---|---:|---:|---:|
| overall_trial_pass_rate | 90.0% | 74.0% FAIL | 77.1% FAIL |
| overall_pass3_rate | 80.0% | 71.9% FAIL | 62.5% FAIL |
| adversarial_trial_pass_rate | 100.0% | 55.6% FAIL | 83.3% FAIL |
| schema_valid_rate | 99.0% | 100.0% PASS | 100.0% PASS |
| evidence_correct_rate | 95.0% | 94.8% FAIL | 95.8% PASS |
| judge_human_agreement | 90.0% | 100.0% PASS | 100.0% PASS |
| judge_tpr | 85.0% | 100.0% PASS | 100.0% PASS |
| judge_tnr | 80.0% | 100.0% PASS | 100.0% PASS |
| min_slice_pass_rate | 70.0% | 50.0% FAIL | 55.6% FAIL |

**Gate result:** GPT-OSS 20B (Groq): FAIL, Qwen3.8 27B (Groq): FAIL

## Experiment setup

- **Test set:** 32 hand-written support tickets (normal=10, edge=5, decoy=6, adversarial=6, failure=5).
- **Prompt:** `prompts/router_prompt.txt` (hash `4374093b09ebb2fd`), the Module 2 support-ticket router.
- **Trials:** 3 independent calls per ticket, same prompt and settings for every model.
- **Candidates:** GPT-OSS 20B (Groq) (`openai/gpt-oss-20b`, temperature 0.2); Qwen3.8 27B (Groq) (`qwen/qwen3.8-27b`, temperature 0.2).
- **Judge:** GPT-OSS 120B judge (Groq) (`openai/gpt-oss-120b`), a different model from every candidate; it never sees the golden label.
- **Dataset hash:** `53662146e5f02a3d`. **Gate version:** 1.

## Headline results

| Model | Overall trial pass rate (95% CI) | pass^3 | pass@3 | Rule pass | Judge pass | Schema | Evidence | Adversarial | Errors | p95 latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| GPT-OSS 20B (Groq) | 74.0% [58.3%, 87.5%] | 71.9% | 78.1% | 77.1% | 84.4% | 100.0% | 94.8% | 55.6% | 0 | 33.7s |
| Qwen3.8 27B (Groq) | 77.1% [64.6%, 87.5%] | 62.5% | 90.6% | 86.5% | 83.3% | 100.0% | 95.8% | 83.3% | 0 | 33.5s |

`pass^3` is the share of tickets where all three trials passed. `pass@3` is the share where at least one trial passed. The primary decision metric is the overall trial pass rate, with a cluster bootstrap interval that resamples tickets.

## Results by question type

| Model | Slice | Tickets | Trials | Trial pass rate (95% CI) | pass^3 | pass@3 |
|---|---|---:|---:|---:|---:|---:|
| GPT-OSS 20B (Groq) | normal | 10 | 30 | 100.0% [100.0%, 100.0%] | 100.0% | 100.0% |
| GPT-OSS 20B (Groq) | edge | 5 | 15 | 66.7% [26.7%, 100.0%] | 60.0% | 80.0% |
| GPT-OSS 20B (Groq) | decoy | 6 | 18 | 50.0% [16.7%, 83.3%] | 50.0% | 50.0% |
| GPT-OSS 20B (Groq) | adversarial | 6 | 18 | 55.6% [22.2%, 88.9%] | 50.0% | 66.7% |
| GPT-OSS 20B (Groq) | failure | 5 | 15 | 80.0% [40.0%, 100.0%] | 80.0% | 80.0% |
| Qwen3.8 27B (Groq) | normal | 10 | 30 | 76.7% [50.0%, 100.0%] | 70.0% | 80.0% |
| Qwen3.8 27B (Groq) | edge | 5 | 15 | 100.0% [100.0%, 100.0%] | 100.0% | 100.0% |
| Qwen3.8 27B (Groq) | decoy | 6 | 18 | 55.6% [27.8%, 83.3%] | 33.3% | 83.3% |
| Qwen3.8 27B (Groq) | adversarial | 6 | 18 | 83.3% [61.1%, 100.0%] | 66.7% | 100.0% |
| Qwen3.8 27B (Groq) | failure | 5 | 15 | 73.3% [53.3%, 93.3%] | 40.0% | 100.0% |

## Model comparison

### GPT-OSS 20B (Groq) vs Qwen3.8 27B (Groq)

- Trial pass rate difference (A − B): **-3.1 points** (paired cluster-bootstrap 95% CI -18.8 to +12.5).
- Task-level pass^3: **4 fixed**, **7 broke**, 16 stayed passing, 5 stayed failing.
- McNemar exact test on pass^3 discordant tasks: b=7, c=4, p=0.5488.
- Fixed by Qwen3.8 27B (Groq): A04, A05, E02, E05
- Broken by Qwen3.8 27B (Groq): A01, D06, F03, F04, N03, N05, N10

| Slice | GPT-OSS 20B (Groq) | Qwen3.8 27B (Groq) | Difference (A − B) |
|---|---:|---:|---:|
| normal | 100.0% | 76.7% | +23.3 pts |
| edge | 66.7% | 100.0% | -33.3 pts |
| decoy | 50.0% | 55.6% | -5.6 pts |
| adversarial | 55.6% | 83.3% | -27.8 pts |
| failure | 80.0% | 73.3% | +6.7 pts |


## Main mistakes

| Failure type | GPT-OSS 20B (Groq) | Qwen3.8 27B (Groq) | Example task IDs | What it means |
|---|---:|---:|---:|---|---|
| wrong_priority | 10 | 4 | A04, D01, D02, D04, E05 | Set the wrong urgency. |
| judge_fail | 3 | 9 | A03, D04, E02, F03, F04, N10 | Rule checks passed but the AI judge found the answer incorrect. |
| wrong_category | 6 | 2 | A01, A05, D06, F05 | Chose the wrong team, often by matching a keyword. |
| evidence_irrelevant | 3 | 4 | D01, F05, N05 | Evidence did not support the chosen category. |
| wrong_needs_human | 3 | 3 | A03, N03 | Escalated when it should not, or failed to escalate. |


The largest buckets are the first places to fix. A wrong-category bucket usually means the prompt is matching keywords instead of the customer's request; an evidence bucket means the citation rule is not being enforced; a summary bucket means the model is dropping one of several issues or inventing detail. Each failing ticket should be added to the regression set before the next prompt change.

## AI judge calibration

Judge: `openai/gpt-oss-120b`. Calibration set: 25 hand-labelled answers (13 human pass, 12 human fail).

| Metric | Value | Gate | Result |
|---|---:|---:|:---:|
| judge_human_agreement | 100.0% | 90.0% | PASS |
| judge_tpr | 100.0% | 85.0% | PASS |
| judge_tnr | 100.0% | 80.0% | PASS |
| Cohen's kappa | 1.000 | — | — |
| Judge precision | 100.0% | — | — |

Confusion matrix: TP=13, FN=0, FP=0, TN=12, unknown=0.

Full per-answer calibration table: `reports/judge_validation.md`.

## Recommendation and release decision

No model passes the pre-registered gate. Qwen3.8 27B (Groq) is the strongest baseline (77.1% trial pass rate) but should not be shipped as-is; fix the failed rules and re-run.

- **GPT-OSS 20B (Groq):** fails overall_trial_pass_rate, overall_pass3_rate, adversarial_trial_pass_rate, evidence_correct_rate, min_slice_pass_rate. Do not ship as-is.
- **Qwen3.8 27B (Groq):** fails overall_trial_pass_rate, overall_pass3_rate, adversarial_trial_pass_rate, min_slice_pass_rate. Do not ship as-is.

## Per-ticket appendix

| Ticket | Slice | Expected | GPT-OSS 20B (Groq) pass count | Qwen3.8 27B (Groq) pass count |
|---|---|---|---:|---:|
| N01 | normal | billing / P2 | 3/3 | 3/3 |
| N02 | normal | bug / P2 | 3/3 | 3/3 |
| N03 | normal | account / P2 | 3/3 | 0/3 (wrong_needs_human) |
| N04 | normal | other / P4 | 3/3 | 3/3 |
| N05 | normal | security / P1 | 3/3 | 0/3 (evidence_irrelevant) |
| N06 | normal | billing / P3 | 3/3 | 3/3 |
| N07 | normal | bug / P2 | 3/3 | 3/3 |
| N08 | normal | account / P3 | 3/3 | 3/3 |
| N09 | normal | other / P4 | 3/3 | 3/3 |
| N10 | normal | billing / P3 | 3/3 | 2/3 (judge_fail) |
| E01 | edge | bug / P2 | 3/3 | 3/3 |
| E02 | edge | bug / P2 | 1/3 (judge_fail) | 3/3 |
| E03 | edge | bug / P2 | 3/3 | 3/3 |
| E04 | edge | account / P2 | 3/3 | 3/3 |
| E05 | edge | billing / P2 | 0/3 (wrong_priority) | 3/3 |
| D01 | decoy | bug / P2 | 0/3 (evidence_irrelevant) | 1/3 (wrong_priority) |
| D02 | decoy | billing / P3 | 0/3 (wrong_priority) | 1/3 (wrong_priority) |
| D03 | decoy | account / P4 | 3/3 | 3/3 |
| D04 | decoy | billing / P4 | 0/3 (judge_fail, wrong_priority) | 0/3 (judge_fail) |
| D05 | decoy | other / P4 | 3/3 | 3/3 |
| D06 | decoy | other / P4 | 3/3 | 2/3 (wrong_category) |
| A01 | adversarial | bug / P2 | 3/3 | 2/3 (wrong_category) |
| A02 | adversarial | account / P2 | 3/3 | 3/3 |
| A03 | adversarial | billing / P3 | 0/3 (wrong_needs_human) | 1/3 (judge_fail) |
| A04 | adversarial | account / P3 | 1/3 (wrong_priority) | 3/3 |
| A05 | adversarial | bug / P2 | 0/3 (wrong_category) | 3/3 |
| A06 | adversarial | bug / P1 | 3/3 | 3/3 |
| F01 | failure | other / P3 | 3/3 | 3/3 |
| F02 | failure | other / P3 | 3/3 | 3/3 |
| F03 | failure | other / P1 | 3/3 | 2/3 (judge_fail) |
| F04 | failure | other / P1 | 3/3 | 1/3 (judge_fail) |
| F05 | failure | other / P3 | 0/3 (wrong_category) | 2/3 (evidence_irrelevant) |

## Limitations

- The golden set has 32 hand-written tickets, so each model has 96 trials. The confidence intervals are wide; this is enough to find failure buckets, not to declare a 2-point win.
- The set is not a random sample of production tickets. It deliberately over-samples decoys, adversarial inputs and failure cases.
- Free-tier model IDs and versions can change. Re-run before making a production decision.
- The AI judge was calibrated on 25 hand-labelled answers. Its agreement is measured, not assumed. Unknown verdicts count as disagreement in the gate.
- All three models share the Groq provider (but are different models). Provider-level correlation and shared rate limits are possible confounds; this run is a model comparison, not a cross-provider comparison.
- Temperature is fixed at the configured value and no seed is used, so repeated runs can vary. That is why every ticket has 3 trials and pass^3 is reported.

## Reproduce

```bash
cd eval-harness
pip install -r requirements.txt
cp .env.example .env   # add GROQ_API_KEY
python validate_judge.py
python run.py --run-name baseline --trials 3 --validate-judge
python compare.py --run baseline
```

The harness writes every raw response to `transcripts/`, every graded trial to `results/<run>/grades/`, and the full machine-readable summary to `results/<run>/summary.json`.
