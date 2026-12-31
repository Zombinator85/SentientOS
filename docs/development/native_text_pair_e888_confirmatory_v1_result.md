# Native text-pair selector: fresh-roster confirmation

## Result

The frozen three-generation CPU cycle `native-text-pair-cross-profile-correction-cycle-e888-confirmatory-v1` reproduced a history-guided selection effect on a fresh, disjoint target roster. It reused the four-pair source library and target profile from e888, so this is a same-profile replication, not a new-profile transfer test.

All three arms qualified 12 of 12 tasks and answered all 48 held-out inputs correctly. In generations 1 and 2, cumulative history selected the target pair for 4 of 4 tasks in each generation. Static history selected it for 0 of 4; cumulative selection therefore changed all four matched choices in each later generation. The history-withheld arm also selected it for 0 of 4.

Cumulative history used 192 candidate-example evaluations over all three generations, versus 384 for static history and 384 for history-withheld. This is a 50% reduction in that search-work measure, with equal qualification and held-out accuracy.

## Measured lifecycle costs

| Arm | Candidate-example evaluations | CPU lifecycle (s) | Wall lifecycle (s) | Qualified | Held-out |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cumulative history | 192 | 5.2783 | 4.5496 | 12/12 | 48/48 |
| Static history | 384 | 5.7916 | 4.9051 | 12/12 | 48/48 |
| History withheld | 384 | 5.2995 | 4.5551 | 12/12 | 48/48 |

The cumulative arm was 8.9% lower in measured CPU lifecycle time and 7.3% lower in wall time than static history. Against history withheld, it was only 0.4% lower in CPU and 0.1% lower in wall time. Treat the latter as a near tie: the result demonstrates changed selection and reduced candidate work, not a meaningful end-to-end efficiency advantage over withholding history.

These are bounded cycle costs, not full-lifetime costs. The summary allocates measured generation-zero shared setup across arms and includes measured target roster, runner, scoring, orchestration, and cumulative history-extension work. Historical source-bank task generation, scoring, key setup, source archive authoring, and primitive authoring costs are unavailable. The source bank was reused; source acquisition was not repeated.

## Evidence and custody limits

The public summary, analysis plan, protocol, freeze record, roster preflight receipt, isolation postflight receipt, signatures, and custodian public key are in [`evidence/native_text_pair_e888_confirmatory_v1`](evidence/native_text_pair_e888_confirmatory_v1/). Detached signatures and semantic digests were checked against the included Ed25519 public key. The signed summary binds the protocol and roster digests; the protocol binds the analysis-plan digest. All three generation score receipts were independently signed and checked locally against the frozen protocol before this public-safe summary was prepared.

The roster preflight was completed before target-roster generation: 96 proposed inputs across 12 tasks were checked against 2,387 prior public inputs in 363 files, with unique inputs and no target tasks or answers written during preflight. The answer key and raw generation receipts remain private.

For isolation, the new cohort has a signed post-run canary receipt confirming the private paths, home path, and GPU device paths were absent during that canary. It explicitly records that this cohort had no pre-task canary. A prior signed pre-task preflight covered the byte-identical runner wrapper, but that is not a cohort-specific pre-task isolation receipt. The evidence should be read with that limitation; no stronger isolation claim is made here.

No model inference, CUDA, or GPU was used. The result does not establish model learning, general recursive improvement, or full-lifecycle acquisition efficiency. It is a small confirmatory result for one fixed library, one target profile, and four matched tasks per generation and arm.
