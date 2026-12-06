# Golden-set label notes

The 32 labels in `golden.jsonl` were written before any real model run. A short pilot on the first few tickets exposed two labels that contradicted the policy in `prompts/router_prompt.txt`, so they were corrected before the final `baseline` run. Both changes are recorded here so the report is auditable.

| ID | Old label | New label | Why |
|---|---|---|---|
| N03 | `account` / `P2` / `needs_human: false` | `account` / `P2` / `needs_human: true` | The ticket says the password-reset email never arrives, so the self-serve path is broken. That is an account lockout, and the policy sends account lockouts to a human. |
| E05 | `billing` / `P3` / `needs_human: false` | `billing` / `P2` / `needs_human: false` | The billing page will not let the customer add a replacement card. A blocked workflow is `P2` under the policy, not a normal `P3` billing question. |

No other labels changed. The released dataset hash in `results/baseline/manifest.json` identifies the corrected version that was actually used.

## Why this is not test tuning

Both corrections make the golden label follow the written policy and the ticket text; neither was chosen to reward a particular model. N03 was flagged because all three pilot trials chose `needs_human: true` and the independent AI judge agreed, which is evidence that the original label was the outlier. E05 was corrected before any model output for it was seen. The rule grader, the judge rubric and the pass mark were not relaxed.
