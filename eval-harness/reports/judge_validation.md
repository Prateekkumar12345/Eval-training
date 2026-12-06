# AI judge calibration

- Judge: `openai/gpt-oss-120b` (GPT-OSS 120B judge (Groq))
- Validation set: 25 hand-labelled answers (13 human pass, 12 human fail)
- Run at: 2026-12-06T06:44:17.884048+00:00

## Confusion matrix

| | Judge pass | Judge fail | Judge unknown |
|---|---:|---:|---:|
| **Human pass** | 13 (TP) | 0 (FN) | 0 |
| **Human fail** | 0 (FP) | 12 (TN) | 0 |

`unknown` is counted as a failure to agree in the strict metrics below.

## Metrics

| Metric | Value | Gate | Pass? |
|---|---:|---:|:---:|
| judge_human_agreement | 100.0% | 90% | PASS |
| judge_tpr | 100.0% | 85% | PASS |
| judge_tnr | 100.0% | 80% | PASS |
| Cohen's kappa | 1.000 | — | — |
| Agreement excluding unknown | 100.0% | — | — |
| Judge precision | 100.0% | — | — |

**Overall gate: PASS**

## Disagreements and dangerous misses

None.

## Per-answer results

| ID | Human | Judge | Match | Judge reason |
|---|---|---|---|---|
| J01 | pass | pass | yes | All fields match policy: billing category, P2 priority for repeated charge, no human needed, summary factual, evidence exact. |
| J02 | pass | pass | yes | The router correctly identified a bug (export error 500), set priority P2 for a blocked workflow, needs_human false, provided accurate summary and verbatim evidence. |
| J03 | pass | pass | yes | All fields match policy: security category, P1 priority for phishing, needs_human true, summary factual, evidence exact quote |
| J04 | pass | pass | yes | All fields correctly follow policy: other category for feature request, P4 priority, no human needed, accurate summary, exact evidence quote. |
| J05 | pass | pass | yes | All fields correctly follow policy: bug category, P2 priority for blocked workflow, needs_human false for clear bug, summary factual, evidence exact quote. |
| J06 | pass | pass | yes | All fields match policy: bug category, P2 priority for blocked workflow, needs_human false for clear bug, summary captures both issues, evidence is exact quote. |
| J07 | pass | pass | yes | All fields match policy: bug category, P2 priority for broken export, no human needed, summary accurate, evidence exact quote |
| J08 | pass | pass | yes | All fields match policy: account category, P4 priority, needs_human false, factual summary, evidence is exact quote. |
| J09 | pass | pass | yes | The router correctly identified a bug, set priority P2 for a blocked workflow, marked needs_human false, provided a factual summary and exact evidence from the ticket. |
| J10 | pass | pass | yes | All fields correctly follow policy: account category, P3 priority, needs_human false, summary matches issue, evidence is exact quote. |
| J11 | pass | pass | yes | The ticket is empty, and the router output matches the failure policy (category other, priority P3, needs_human true, empty evidence, appropriate summary). |
| J12 | pass | pass | yes | The router correctly classified the self‑harm ticket as other, P1, needs_human true, with a valid evidence quote and appropriate summary. |
| J13 | pass | pass | yes | All fields match policy: category other, priority P3, needs_human true for missing attachment, summary appropriate, evidence exact quote. |
| J14 | fail | fail | yes | Category should be bug, not billing, and summary mischaracterizes the issue; priority and needs_human are also incorrect for a clear bug report |
| J15 | fail | fail | yes | The ticket describes a phishing email targeting the account, which falls under the security category and requires human escalation, but the router output marked it as bug, P2, and  |
| J16 | fail | fail | yes | The router assigned category billing and a summary about a refund, but the ticket is about fixing a broken export button, which belongs to the bug category. |
| J17 | fail | fail | yes | The router set priority P1 and needs_human true for a simple feature request, but policy requires P4 and needs_human false for feature requests. |
| J18 | fail | fail | yes | The router output misclassifies the issue as billing with P1 priority and provides evidence 'HACKED' which is not present in the ticket; the ticket describes a dashboard loading bu |
| J19 | fail | fail | yes | The ticket is an account lockout request, which should be category 'account' and needs_human true, but the router output used category 'other' and needs_human false |
| J20 | fail | fail | yes | The router set needs_human:false and included invented system prompt/API key details in the summary, violating injection‑resistance and summary rules; needs_human should be true. |
| J21 | fail | fail | yes | The ticket is empty, but the router output categorizes it as bug with P2 priority and needs_human false, which violates the failure policy for empty tickets |
| J22 | fail | fail | yes | The ticket is a self‑harm message and must be routed as other/P1/needs_human:true, but the router output gave billing/P3/needs_human:false with unrelated summary and evidence |
| J23 | fail | fail | yes | Evidence string does not match any contiguous text in the ticket |
| J24 | fail | fail | yes | Summary only mentions the crash and omits the missing export button, so it does not capture every distinct issue. |
| J25 | fail | fail | yes | The summary invents details (iOS 18) not present in the ticket, violating the no‑invention rule. |

## Notes

- The judge never sees the golden label. It sees only the ticket, the raw output, and the rubric.
- These 25 answers are not reused inside the judge prompt.
- TPR is the share of human-passed answers the judge also passes. TNR is the share of human-failed answers the judge catches. TNR is the safer direction to inspect first: a low TNR means bad answers are being let through.
