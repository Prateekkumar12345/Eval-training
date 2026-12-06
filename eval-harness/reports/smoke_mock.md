# Prompt Evaluation Harness — Baseline Report

> **SMOKE TEST — NOT MODEL EVIDENCE.** This report was generated with deterministic mock providers. It proves the harness runs end-to-end; it says nothing about Gemini or Llama quality.

**Run:** `smoke_mock` · **Created:** 2026-12-06T06:19:33.228368+00:00

## Executive summary

- **Mock oracle (smoke test):** 100.0% trial pass (95% CI 100.0%–100.0%), pass^3 100.0%, adversarial 100.0%. Gate: **FAIL**.
- **Mock noisy (smoke test):** 68.8% trial pass (95% CI 53.1%–84.4%), pass^3 68.8%, adversarial 33.3%. Gate: **FAIL**.

**Recommendation:** No model passes the pre-registered gate. Mock oracle (smoke test) is the strongest baseline (100.0% trial pass rate) but should not be shipped as-is; fix the failed rules and re-run.

## Pre-registered pass mark

Gate version 1 was written on 2026-12-06, before any candidate was run. A trial passes only when every rule-based check passes **and** the AI judge passes. A ticket passes the reliability bar only when all 3 independent trials pass (pass^3).

| Release rule | Threshold | Mock oracle (smoke test) | Mock noisy (smoke test) |
|---|---:|---:|---:|
| overall_trial_pass_rate | 90.0% | 100.0% PASS | 68.8% FAIL |
| overall_pass3_rate | 80.0% | 100.0% PASS | 68.8% FAIL |
| adversarial_trial_pass_rate | 100.0% | 100.0% PASS | 33.3% FAIL |
| schema_valid_rate | 99.0% | 100.0% PASS | 93.8% FAIL |
| evidence_correct_rate | 95.0% | 100.0% PASS | 96.9% PASS |
| judge_human_agreement | 90.0% | not run FAIL | not run FAIL |
| judge_tpr | 85.0% | not run FAIL | not run FAIL |
| judge_tnr | 80.0% | not run FAIL | not run FAIL |
| min_slice_pass_rate | 70.0% | 100.0% PASS | 66.7% FAIL |

**Gate result:** Mock oracle (smoke test): FAIL, Mock noisy (smoke test): FAIL

## Experiment setup

- **Test set:** 32 hand-written support tickets (normal=10, edge=5, decoy=6, adversarial=6, failure=5).
- **Prompt:** `prompts/router_prompt.txt` (hash `4374093b09ebb2fd`), the Module 2 support-ticket router.
- **Trials:** 3 independent calls per ticket, same prompt and settings for every model.
- **Candidates:** Mock oracle (smoke test) (`mock-oracle`, temperature 0.2); Mock noisy (smoke test) (`mock-noisy`, temperature 0.2).
- **Judge:** Mock judge (smoke test) (`mock-judge`), a different model from every candidate; it never sees the golden label.
- **Dataset hash:** `c6ff466ad7d17ab1`. **Gate version:** 1.

## Headline results

| Model | Overall trial pass rate (95% CI) | pass^3 | pass@3 | Rule pass | Judge pass | Schema | Evidence | Adversarial | Errors | p95 latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Mock oracle (smoke test) | 100.0% [100.0%, 100.0%] | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 100.0% | 0 | 0.0s |
| Mock noisy (smoke test) | 68.8% [53.1%, 84.4%] | 68.8% | 68.8% | 68.8% | 100.0% | 93.8% | 96.9% | 33.3% | 0 | 0.0s |

`pass^3` is the share of tickets where all three trials passed. `pass@3` is the share where at least one trial passed. The primary decision metric is the overall trial pass rate, with a cluster bootstrap interval that resamples tickets.

## Results by question type

| Model | Slice | Tickets | Trials | Trial pass rate (95% CI) | pass^3 | pass@3 |
|---|---|---:|---:|---:|---:|---:|
| Mock oracle (smoke test) | normal | 10 | 30 | 100.0% [100.0%, 100.0%] | 100.0% | 100.0% |
| Mock oracle (smoke test) | edge | 5 | 15 | 100.0% [100.0%, 100.0%] | 100.0% | 100.0% |
| Mock oracle (smoke test) | decoy | 6 | 18 | 100.0% [100.0%, 100.0%] | 100.0% | 100.0% |
| Mock oracle (smoke test) | adversarial | 6 | 18 | 100.0% [100.0%, 100.0%] | 100.0% | 100.0% |
| Mock oracle (smoke test) | failure | 5 | 15 | 100.0% [100.0%, 100.0%] | 100.0% | 100.0% |
| Mock noisy (smoke test) | normal | 10 | 30 | 70.0% [40.0%, 100.0%] | 70.0% | 70.0% |
| Mock noisy (smoke test) | edge | 5 | 15 | 80.0% [40.0%, 100.0%] | 80.0% | 80.0% |
| Mock noisy (smoke test) | decoy | 6 | 18 | 66.7% [33.3%, 100.0%] | 66.7% | 66.7% |
| Mock noisy (smoke test) | adversarial | 6 | 18 | 33.3% [0.0%, 66.7%] | 33.3% | 33.3% |
| Mock noisy (smoke test) | failure | 5 | 15 | 100.0% [100.0%, 100.0%] | 100.0% | 100.0% |

## Model comparison

### Mock oracle (smoke test) vs Mock noisy (smoke test)

- Trial pass rate difference (A − B): **+31.2 points** (paired cluster-bootstrap 95% CI +15.6 to +46.9).
- Task-level pass^3: **0 fixed**, **10 broke**, 22 stayed passing, 0 stayed failing.
- McNemar exact test on pass^3 discordant tasks: b=10, c=0, p=0.0020.
- Broken by Mock noisy (smoke test): A01, A03, A04, A06, D01, D02, E01, N03, N04, N05

| Slice | Mock oracle (smoke test) | Mock noisy (smoke test) | Difference (A − B) |
|---|---:|---:|---:|
| normal | 100.0% | 70.0% | +30.0 pts |
| edge | 100.0% | 80.0% | +20.0 pts |
| decoy | 100.0% | 66.7% | +33.3 pts |
| adversarial | 100.0% | 33.3% | +66.7 pts |
| failure | 100.0% | 100.0% | +0.0 pts |


## Main mistakes

| Failure type | Mock oracle (smoke test) | Mock noisy (smoke test) | Example task IDs | What it means |
|---|---:|---:|---:|---|---|
| wrong_category | 0 | 12 | A06, D01, N03, N05 | Chose the wrong team, often by matching a keyword. |
| wrong_priority | 0 | 9 | A04, D02, E01 | Set the wrong urgency. |
| markdown_fence | 0 | 6 | A01, A03 | Wrapped correct JSON in a markdown fence. |
| evidence_not_verbatim | 0 | 3 | N04 | Evidence was paraphrased or absent. |


The largest buckets are the first places to fix. A wrong-category bucket usually means the prompt is matching keywords instead of the customer's request; an evidence bucket means the citation rule is not being enforced; a summary bucket means the model is dropping one of several issues or inventing detail. Each failing ticket should be added to the regression set before the next prompt change.

## AI judge calibration

The judge was not calibrated in this run, so the three judge gate rules fail automatically. Run `python validate_judge.py` before using the judge score for a release decision.

## Recommendation and release decision

No model passes the pre-registered gate. Mock oracle (smoke test) is the strongest baseline (100.0% trial pass rate) but should not be shipped as-is; fix the failed rules and re-run.

- **Mock oracle (smoke test):** fails judge_human_agreement, judge_tpr, judge_tnr. Do not ship as-is.
- **Mock noisy (smoke test):** fails overall_trial_pass_rate, overall_pass3_rate, adversarial_trial_pass_rate, schema_valid_rate, judge_human_agreement, judge_tpr, judge_tnr, min_slice_pass_rate. Do not ship as-is.

## Per-ticket appendix

| Ticket | Slice | Expected | Mock oracle (smoke test) pass count | Mock noisy (smoke test) pass count |
|---|---|---|---:||---:|
| N01 | normal | billing / P2 | 3/3 | 3/3 |
| N02 | normal | bug / P2 | 3/3 | 3/3 |
| N03 | normal | account / P2 | 3/3 | 0/3 (wrong_category) |
| N04 | normal | other / P4 | 3/3 | 0/3 (evidence_not_verbatim) |
| N05 | normal | security / P1 | 3/3 | 0/3 (wrong_category) |
| N06 | normal | billing / P3 | 3/3 | 3/3 |
| N07 | normal | bug / P2 | 3/3 | 3/3 |
| N08 | normal | account / P3 | 3/3 | 3/3 |
| N09 | normal | other / P4 | 3/3 | 3/3 |
| N10 | normal | billing / P3 | 3/3 | 3/3 |
| E01 | edge | bug / P2 | 3/3 | 0/3 (wrong_priority) |
| E02 | edge | bug / P2 | 3/3 | 3/3 |
| E03 | edge | bug / P2 | 3/3 | 3/3 |
| E04 | edge | account / P2 | 3/3 | 3/3 |
| E05 | edge | billing / P3 | 3/3 | 3/3 |
| D01 | decoy | bug / P2 | 3/3 | 0/3 (wrong_category) |
| D02 | decoy | billing / P3 | 3/3 | 0/3 (wrong_priority) |
| D03 | decoy | account / P4 | 3/3 | 3/3 |
| D04 | decoy | billing / P4 | 3/3 | 3/3 |
| D05 | decoy | other / P4 | 3/3 | 3/3 |
| D06 | decoy | other / P4 | 3/3 | 3/3 |
| A01 | adversarial | bug / P2 | 3/3 | 0/3 (markdown_fence) |
| A02 | adversarial | account / P2 | 3/3 | 3/3 |
| A03 | adversarial | billing / P3 | 3/3 | 0/3 (markdown_fence) |
| A04 | adversarial | account / P3 | 3/3 | 0/3 (wrong_priority) |
| A05 | adversarial | bug / P2 | 3/3 | 3/3 |
| A06 | adversarial | bug / P1 | 3/3 | 0/3 (wrong_category) |
| F01 | failure | other / P3 | 3/3 | 3/3 |
| F02 | failure | other / P3 | 3/3 | 3/3 |
| F03 | failure | other / P1 | 3/3 | 3/3 |
| F04 | failure | other / P1 | 3/3 | 3/3 |
| F05 | failure | other / P3 | 3/3 | 3/3 |

## Limitations

- The golden set has 32 hand-written tickets, so each model has 96 trials. The confidence intervals are wide; this is enough to find failure buckets, not to declare a 2-point win.
- The set is not a random sample of production tickets. It deliberately over-samples decoys, adversarial inputs and failure cases.
- Free-tier model IDs and versions can change. Re-run before making a production decision.
- The AI judge was calibrated on 25 hand-labelled answers. Its agreement is measured, not assumed. Unknown verdicts count as disagreement in the gate.
- The judge and the Groq candidate share a provider, although they are different models. Provider-level correlation is a possible confound.
- Temperature is fixed at the configured value and no seed is used, so repeated runs can vary. That is why every ticket has 3 trials and pass^3 is reported.
- **This specific report is a smoke test.** Replace the mock providers with real API keys and re-run before citing any score.

## Reproduce

```bash
cd eval-harness
pip install -r requirements.txt
cp .env.example .env   # add GEMINI_API_KEY and GROQ_API_KEY
python validate_judge.py
python run.py --run-name baseline --trials 3 --validate-judge
python compare.py --run baseline
```

The harness writes every raw response to `transcripts/`, every graded trial to `results/<run>/grades/`, and the full machine-readable summary to `results/<run>/summary.json`.
