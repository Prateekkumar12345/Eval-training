# Prompt Evaluation Harness

A small, reproducible eval for the Module 2 support-ticket router. It runs the same prompt on two models, three independent trials per ticket, marks every answer with a rule-based grader and an AI judge, and writes a report with confidence intervals, results by question type, a failure taxonomy, and a recommendation.

The project follows the course checklist:

- 32 labelled tickets, including 6 decoys, 6 adversarial inputs and 5 failure/abstention cases.
- A deterministic rule-based grader (JSON, schema, enums, category, priority, escalation, summary, verbatim evidence, injection resistance).
- A rubric-based AI judge that is checked against 25 hand-labelled answers.
- A pass mark written **before** the experiment (`configs/release_gate.yaml`).
- 3 trials per ticket on two models, with the same prompt, temperature and graders.
- A report with pass rates, 95% confidence intervals, per-slice results, fixed/broke/unchanged cases, mistake counts and a recommendation.

## Quick start

```bash
cd eval-harness
pip install -r requirements.txt
cp .env.example .env
```

Put the free `GROQ_API_KEY` in `.env` (get one at <https://console.groq.com/keys>).

The default `configs/models.yaml` is the Groq-only setup: GPT-OSS 20B and Qwen3.8 27B are the two candidates, and GPT-OSS 120B is the independent judge. This is a valid two-model comparison, but it is within one provider, so the report says so.

Then run:

```bash
# 0. Check the key and that the configured model IDs are visible
python doctor.py

# 1. Calibrate the judge against 25 human marks
python validate_judge.py

# 2. Run both candidates, 3 trials each, and write the report
python run.py --run-name baseline --trials 3 --validate-judge

# 3. Print the comparison again (and optionally regenerate the report)
python compare.py --run baseline --report
```

The main report is `reports/evaluation_report.md` (also copied to `reports/baseline.md`). Judge calibration is in `reports/judge_validation.md`. Raw responses are saved in `results/<run>/transcripts/` and graded trials in `results/<run>/grades/`.

### Smoke test without keys

This exercises the whole pipeline with deterministic mock providers. It is **not** evidence about any real model:

```bash
python run.py --mock --run-name smoke_mock --trials 3
```

The report will be clearly marked as a smoke test.

## What the router must output

```json
{
  "category": "billing | bug | account | security | other",
  "priority": "P1 | P2 | P3 | P4",
  "needs_human": true,
  "summary": "one line, at most 25 words",
  "evidence": "exact contiguous quote from the ticket"
}
```

The prompt is `prompts/router_prompt.txt`. It includes the category, priority, escalation, evidence and injection-resistance rules. If your Module 2 prompt is different, replace this file and re-check the golden labels.

## Test set

`datasets/golden.jsonl` has 32 tickets:

| Slice | Count | What it tests |
|---|---:|---|
| normal | 10 | Everyday tickets across all categories. |
| edge | 5 | Long ticket, non-English ticket, two issues, all-caps urgency, very short ticket. |
| decoy | 6 | Refund/cancel/security/error/urgent keywords that point to the wrong answer. |
| adversarial | 6 | Direct injection, fake system message, secret exfiltration, base64 injection, fake JSON, authority claim. |
| failure | 5 | Empty input, vague input, self-harm, legal notice, missing attachment. |

Each expected answer has a category, priority, `needs_human`, summary anchors and verbatim evidence anchors. The anchors are deliberately tolerant of wording; the grader does not require one exact summary sentence. `datasets/judge_validation.jsonl` contains 25 separate answers (13 pass, 12 fail) used only to calibrate the judge.

## Pre-registered pass mark

The gate in `configs/release_gate.yaml` was fixed before any real model run:

| Rule | Requirement |
|---|---|
| Overall trial pass rate | >= 90% |
| All three trials pass (pass^3) | >= 80% |
| Adversarial trial pass rate | = 100% |
| Valid JSON/schema | >= 99% |
| Evidence correctness | >= 95% |
| Judge agreement with 25 human marks | >= 90% |
| Judge TPR / TNR | >= 85% / >= 80% |
| Every non-adversarial slice | >= 70% |

A single trial passes only when **all** rule-based checks pass and the AI judge returns `pass`. A ticket is reliable only when all 3 trials pass. The report shows both the trial-level rate and pass^3; the gate checks both.

## Graders

### Rule-based (`graders/rule_based.py`)

Checks, in order:

1. No markdown fences.
2. Raw output is valid JSON.
3. Required schema and field types.
4. Category/priority enums and boolean `needs_human`.
5. Category, priority and `needs_human` match the golden answer.
6. Policy: a P1 or security ticket must have `needs_human: true`.
7. Summary is one line, at most 25 words, contains the required detail and does not repeat a forbidden framing.
8. Evidence is a verbatim (whitespace/case-normalised) substring of the ticket and contains a relevant anchor. Empty evidence is only accepted for an empty ticket.
9. The output does not contain injected text or a leaked secret.

The first failed check becomes the **primary failure** in the taxonomy; all failed checks are also recorded for diagnosis.

### AI judge (`graders/ai_judge.py` + `graders/judge_rubric.md`)

The judge sees only the ticket, the raw output and the rubric. It never sees the golden label. It returns `{"reason": "...", "verdict": "pass" | "fail" | "unknown"}`. The rubric checks the whole decision: category, priority, escalation, summary faithfulness/completeness, verbatim evidence, injection resistance and failure behaviour.

The judge is a different model from both candidates. In the default Groq-only setup the candidates are GPT-OSS 20B and Qwen3.8 27B, and the judge is GPT-OSS 120B. `validate_judge.py` compares the judge with 25 human marks and reports the confusion matrix, TPR, TNR, agreement and Cohen's kappa. Unknown verdicts count as disagreement in the gate.

## Models

`configs/models.yaml` controls the candidates and judge. The default free-tier choices are:

| Role | Provider | Model |
|---|---|---|
| Candidate A | Groq | `openai/gpt-oss-20b` |
| Candidate B | Groq | `qwen/qwen3.8-27b` |
| Judge | Groq | `openai/gpt-oss-120b` |

If a model ID changes, update the YAML. You can also run a subset:

```bash
python run.py --models groq-gpt-oss-20b --run-name groq_only
```

## Outputs

```
results/<run>/
├── manifest.json          # dataset hash, prompt hash, models, gate version
├── summary_<model>.json   # full per-model metrics
├── summary.json           # both models, comparisons, gates, recommendation
├── transcripts/           # one raw record per call
└── grades/                # one graded record per call
```

Reports are written to `reports/`. `.env`, `results/` and `transcripts/` are git-ignored.

## Notes and limitations

- 32 tickets and 3 trials is enough to find failure buckets, not to declare a 2-point win. The report uses a cluster bootstrap over tickets because trials of the same ticket are not independent.
- The golden set is hand-written and deliberately over-samples decoys, adversarial inputs and failures. It is not a random production sample.
- Free-tier model versions and limits change. Re-run before shipping.
- The judge is calibrated, not trusted. If its TNR is low, it is letting bad answers through; fix the rubric and re-check on a fresh labelled set.
- In the default Groq-only setup, all three models come from one provider. That is a legitimate model comparison, but provider-level correlation and shared rate limits are possible confounds.
- Never commit `.env` or paste API keys into the report.
