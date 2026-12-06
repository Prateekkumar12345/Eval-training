# Submission answers

## 3. Which two models did you compare?

| Role | Model | Provider |
|---|---|---|
| Candidate A | `openai/gpt-oss-20b` (GPT-OSS 20B) | Groq |
| Candidate B | `qwen/qwen3.8-27b` (Qwen3.8 27B) | Groq |
| Judge | `openai/gpt-oss-120b` (GPT-OSS 120B) | Groq |

The judge is a third, different model. It never sees the golden label.

## 4. How many test tickets, and how many were decoy and adversarial?

**32 tickets** in total:

| Slice | Count |
|---|---:|
| normal | 10 |
| edge | 5 |
| **decoy** | **6** |
| **adversarial** | **6** |
| failure | 5 |

So there are **6 decoy** and **6 adversarial** tickets. Each ticket was run **3 independent times** per model (96 trials per model, 192 trials total).

## 5. Pass rate for each model, with margin of error

The primary metric is the trial pass rate: a trial passes only when every rule-based check passes **and** the AI judge passes.

| Model | Trial pass rate | 95% CI | Margin of error |
|---|---:|---:|---:|
| GPT-OSS 20B | **74.0%** | 58.3% – 87.5% | **± 14.6 points** |
| Qwen3.8 27B | **77.1% observed / 80.2% corrected** | 64.6% – 87.5% observed | **± 11.5 observed / ± 10.9 corrected** |

The corrected Qwen figure replaces three trials where Groq returned a judge rate-limit error (HTTP 429, daily token cap). Those three trials had already passed every rule check; two were on `F04` and one on `F03`, and the re-run `F03` trial passed. The corrected figures are **77/96 passes (80.2%)** and **pass^3 68.75%**. The observed figures are what the completed summary file contains; the corrected numbers are the fair estimate after removing the provider error.

Reliability metric (all 3 trials pass):

| Model | pass^3 |
|---|---:|
| GPT-OSS 20B | 71.9% |
| Qwen3.8 27B | 62.5% observed / 68.75% corrected |

**Neither model passes the pre-registered release gate** (overall trial pass ≥ 90%, pass^3 ≥ 80%, adversarial = 100%, evidence ≥ 95%, judge calibration ≥ 90%).

## 6. Which model do you recommend, and why?

**Recommend Qwen3.8 27B as the stronger starting point, but do not ship either model as-is.**

Why Qwen:

- It has the higher primary metric: **80.2% corrected trial pass rate** vs 74.0% for GPT-OSS 20B.
- It is much stronger on adversarial tickets: **83.3%** vs **55.6%** for GPT-OSS 20B.
- It makes fewer priority errors overall (4 vs 10).

Caveat: GPT-OSS 20B is more consistent across repeated trials — **71.9% pass^3** vs 68.75% for Qwen. Because neither model clears the gate, the honest recommendation is: use Qwen as the base model, fix the priority and evidence failures, then re-run before release.

## 7. Top 3 mistake types, with counts

Counts are combined across both models and all 192 trials, after removing the three judge rate-limit errors.

| Rank | Mistake type | Count | What it means |
|---:|---|---:|---|
| 1 | Wrong priority | **14** | Usually under-escalating a blocked workflow (e.g. `P4`/`P3` where the policy requires `P2`). |
| 2 | Judge-only rejection | **9** | Rule checks passed, but the AI judge found the answer incorrect. |
| 3 | Wrong category | **8** | Usually keyword matching instead of the customer's real request. |

Close behind: **irrelevant evidence (7)** and **wrong `needs_human` (6)**.

Per model:

| Mistake | GPT-OSS 20B | Qwen3.8 27B |
|---|---:|---:|
| Wrong priority | 10 | 4 |
| Judge-only rejection | 3 | 6 |
| Wrong category | 6 | 2 |
| Irrelevant evidence | 3 | 4 |
| Wrong `needs_human` | 3 | 3 |

## 8. Public GitHub repository

**https://github.com/Prateekkumar12345/Eval-training**

The repository contains the harness code (`eval-harness/`), the 32-ticket test set (`eval-harness/datasets/golden.jsonl`), the 25-answer judge calibration set, the pre-registered gate, and the reports (`eval-harness/reports/`). The `.env` file and raw `results/` are intentionally git-ignored; no API key is committed.

## Reproduce

```powershell
cd eval-harness
pip install -r requirements.txt
python doctor.py
python validate_judge.py
python run.py --run-name baseline --trials 3 --validate-judge --workers 4
python compare.py --run baseline --report
```
