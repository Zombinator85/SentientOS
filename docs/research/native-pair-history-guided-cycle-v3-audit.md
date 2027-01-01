# Native pair history-guided cycle v3: CPU audit

## Result

This three-generation CPU pilot compared static history, cumulative history, and withheld history while selecting ordered pairs from one fixed four-pair library. Each arm received the same four tasks per generation. The target schedule included both preflight behavior classes. The runner had access only to its signed history bundle and current task packet; the independent custodian retained the answer key and signing key outside the worker boundary.

All three arms qualified 12/12 tasks and scored 48/48 held-out inputs. Static and cumulative history selected the same ordered pair on every task in all three generations. That choice matched the target in generations 0 and 1. In generation 2 the target changed; both history arms missed in primary selection and invoked support-fit fallback on all four tasks. The history-withheld arm exhaustively searched and required no fallback.

Earlier cumulative outcomes did **not** change the selected pair relative to static history. Cumulative history and static history also had identical aggregate candidate-evaluation counts. The result therefore shows no incremental selection benefit from accumulating target outcomes in this cohort. History-guided selection did reduce candidate work relative to exhaustive search in generations 0 and 1, but that effect was shared by the static and cumulative banks. The changed target in generation 2 exposed negative transfer and erased that candidate-work reduction through fallback.

## Answer-free selector replay after generation 2

After the scored cycle closed, the pinned selector was replayed against the signed static seed and final cumulative history bundle without running target tasks or accessing held-out answers. Both bundles had complete coverage of the frozen ordered-pair inventory. The static bundle contained 8 records and selected the source-favored pair. The cumulative bundle contained 32 records but still selected that pair: its estimate was 10/14 qualified, compared with 4/6 for the pair class targeted in generation 2. Their mean pair and candidate-example costs were equal, so the selector's qualification-rate-first objective kept the earlier choice. Generation 2 fallback feedback therefore had not changed the next selector choice. This is an answer-free selector replay, not a new scored generation or evidence of adaptation on fresh tasks.

## Matched outcomes and work

| Generation | Arm | Qualified | Held out | Fallback tasks | Ordered-pair evaluations | Candidate-example evaluations | History records scanned |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | Static history | 4/4 | 16/16 | 0 | 16 | 32 | 32 |
| 0 | Cumulative history | 4/4 | 16/16 | 0 | 16 | 32 | 32 |
| 0 | History withheld | 4/4 | 16/16 | 0 | 36 | 128 | 0 |
| 1 | Static history | 4/4 | 16/16 | 0 | 16 | 32 | 32 |
| 1 | Cumulative history | 4/4 | 16/16 | 0 | 16 | 32 | 48 |
| 1 | History withheld | 4/4 | 16/16 | 0 | 36 | 128 | 0 |
| 2 | Static history | 4/4 | 16/16 | 4 | 52 | 128 | 32 |
| 2 | Cumulative history | 4/4 | 16/16 | 4 | 52 | 128 | 64 |
| 2 | History withheld | 4/4 | 16/16 | 0 | 36 | 128 | 0 |

Across all generations, static and cumulative history each used 84 ordered-pair evaluations and 192 candidate-example evaluations. The withheld arm used 108 ordered-pair evaluations and 384 candidate-example evaluations. Static history scanned 96 records; cumulative history scanned 144. Cumulative history grew append-only from 8 records to 12, 16, and 32. The larger final increment followed generation 2's four fallbacks and their independently scored candidate outcomes.

## Fixed-grammar complexity

The v3 archive digest and its four ordered source-procedure pairs match the candidate set in the existing [fixed-grammar complexity audit](../development/native_text_pair_cumulative_cycle_v4_complexity_audit.md). That post-result audit found minimum executable depth two for these compositions under the declared single-`text_replace_after_token` primitive grammar: each composition changes two distinct target-token classes on a witness and differs from every single archived procedure. It does not establish global irreducibility or autonomous procedure discovery. This cycle therefore measures history-guided selection among previously qualified two-leaf procedures, not acquisition of a new procedure.

## Accounted lifecycle cost

Measured runner and worker cost, shared scoring and orchestration, cumulative-history extension, and target-roster generation are included. Shared per-generation and roster costs are allocated equally across arms; history-extension cost is charged to cumulative history. The worker CPU measurement is nested in each launch child and is not added a second time. Each Generation 0 row includes the equally allocated roster-generation cost (103.156318 ms CPU and 102.180673 ms wall per arm). An earlier rendering omitted that allocation from the Generation 0 rows while retaining it in the overall totals; the rows are corrected here and now reconcile with those totals within displayed rounding.

| Generation | Static CPU / wall seconds | Cumulative CPU / wall seconds | Withheld CPU / wall seconds |
| --- | ---: | ---: | ---: |
| 0 | 1.814 / 1.793 | 1.792 / 1.776 | 1.824 / 1.793 |
| 1 | 1.627 / 1.574 | 1.669 / 1.636 | 1.701 / 1.646 |
| 2 | 1.776 / 1.801 | 2.206 / 2.237 | 1.889 / 1.882 |

The one-time target-roster generation took 0.309 CPU seconds and 0.307 wall seconds, allocated as 0.103 CPU seconds and 0.102 wall seconds per arm below.

| Arm | CPU seconds | Wall seconds |
| --- | ---: | ---: |
| Static history | 5.218 | 5.169 |
| Cumulative history | 5.668 | 5.650 |
| History withheld | 5.414 | 5.321 |

Cumulative history cost 0.450 more CPU seconds and 0.481 more wall seconds than static history. It also cost more than the history-withheld arm. The candidate-work reduction in generations 0 and 1 did not produce a measured lifecycle saving after history scans, generation-2 fallback, and shared execution costs were counted.

These are accounted cycle totals, not full-lifetime costs. Historical source-bank creation, primitive procedure authoring, and protocol/code authoring costs are unavailable and excluded. The result is not evidence that SentientOS learned new procedures or improved its acquisition process.

## Audit and limits

The answer-free audit verified the frozen protocol, freeze record, roster and roster-generation cost signatures and digests; all three score, custody-cost, launch-cost, and launch-journal signatures and bindings; and the signed cumulative bundles' append-only bindings. The roster contained 96 fresh inputs and recorded 2,867 prior public inputs excluded. Score receipts recorded no GPU, CUDA, or model inference. The custodian accessed held-out answers for independent scoring; answer values were not recorded in the score receipts or this report.

The frozen cohort remains unchanged. Its bundled reducer expects two older preflight filenames absent from v3, so this report uses a separate receipt-based calculation. No task or answer material is included here.

This is one bounded profile, one four-pair library, and four matched tasks per generation. It does not establish general transfer, durable learning, or recursive improvement. The useful next test should change one diagnosed factor at a time and preserve the distinction between archive growth and history-guided strategy effects.

## Reproducibility bindings

- Implementation pin: `d9fe97bcb08fe8c80e0c6f3e1efccb205ab4d7f6`
- Protocol: `sha256:59a8e78edad90f525a9ddb23c9ab60c00d688878d1cfb110f7c675d501f91968`
- Protocol freeze: `sha256:a9da53c684c9335bb28289a603a0a888f72ba165d45eb776b92055bb2608f007`
- Target roster: `sha256:1500c9a0df4fe8243deee7fbc2f22963ccb587f62863315046d17cf6818275ab`
- Generation score receipts: `sha256:7759eb39d27b757a9ff1211f5bab7dc65c6eeb00924ed1a9bea5c8e060888e56`, `sha256:8e8e1fdc34a758b5802eaf09d03a6c0a99606d616a8db5d9310503fedee13cc3`, `sha256:e09aacf4fc6b5ba184f24f77d0490db37037c0cef4c4c43399d9ecf6ecfb5f1c`
- Source archive: `sha256:567296ba479008fad905e15fd3e108dcf8396a2cc07d5ec4141f9f64db5bbcc2`
- Ordered-pair inventory: `sha256:e0fc1ef0129d9ae2e45b3391c96b2d94c46e75441aeb9bf02eeccfcd423c78f8`

No GPU, CUDA, or model inference was used.
