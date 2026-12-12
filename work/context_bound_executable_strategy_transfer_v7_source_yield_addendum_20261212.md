# V7 source-cohort yield addendum — 2026-12-12

This post-hoc CPU diagnostic describes the source cohort used to identify candidate lessons for the V7 follow-up. It does not change the frozen V7 held-out result, establish a new treatment effect, or authorize target inference.

## Source outcomes

The source cohort contained 54 runs across 18 recurring task contexts, with 14 probes per run. The source-task statuses were 30 selective, 18 incorrect, and 6 invalid-answer runs. Across each of the three prompt conditions, 84 of 756 probe opportunities were unscorable because their source run had an invalid answer. The remaining outcomes were:

| Condition | Correct | Incorrect | Abstained | Input-copy errors among incorrect | Unscorable |
|---|---:|---:|---:|---:|---:|
| History present | 19 | 246 | 407 | 15 | 84 |
| History restored | 19 | 232 | 421 | 14 | 84 |
| History withheld | 24 | 412 | 236 | 29 | 84 |

These are descriptive aggregate counts. This diagnostic did not perform a preregistered paired condition test, so the raw count differences do not establish that withholding history improves performance. They do show that this source cohort produced little positive evidence overall and retained a substantial abstention/error burden.

## Candidate yield

The candidate audit required at least three distinct positive inputs to admit a lesson. Of 18 contexts, 14 had scorable source records: 11 had zero verified positive inputs, two had one, and one had 16. Four contexts were unscorable because source records were unavailable. Accordingly, the audit found one available matching candidate, no mismatches, 13 insufficient-support contexts, and four unscorable contexts.

This is too sparse to justify spending a broad held-out cohort on all 18 contexts. Future acquisition should first improve the yield of independently verified positive source examples, then build a focused held-out comparison for eligible lessons. Any such comparison still needs to test resident retrieval and preserve target-answer isolation; prompt-conditioned application alone is not evidence of cumulative resident learning.

## Reproduction and custody

The analyzer reproduced the aggregate from the preserved source scores and objective runs, then verified the final artifact with its `--verify-existing` path. Direct analysis now also requires the frozen target precommit's SHA-256 anchor for the exact candidate-audit file, plus matching audit, roster, and cohort-plan digests. The source-precommit digest is `sha256:16dbaf7e28ee1d7b36e7f84936c3083cd889da4ae4fb7b465024ffef0f3553b4`; the candidate-audit file SHA-256 is `0bcc8ad4df34abcb80d4ea7906b92ab56182a3c39598a0aac929111521756762`. The report digest is `sha256:ba1e4faecea979e637ccad7cdb7c03245f17ac2257f3bebf122ee636d13623ff`. The aggregate artifact is [`variable_mapping_v7_source_outcome_diagnostic_20261212.json`](../artifacts/experiments/variable_mapping_v7_source_outcome_diagnostic_20261212.json). It contains counts and digest commitments only; mappings, answers, prompts, and private paths remain in local custody. The diagnostic sets `authority`, `learning_established`, and `held_out_application_inference_performed` to false.
