# Native pair history transfer to a third profile: CPU pilot audit

## Result

A three-generation, CPU-only pilot tested whether signed history from profiles A and B could guide bounded procedure-pair selection on a fresh profile C. The learner ran in chrooted workers; the reference scorer ran in a separate custodian process outside their chroot and held the answer key outside that boundary. The disposable isolation preflight confirmed that private paths, `/home`, and GPU devices were absent from the worker.

All three arms qualified all 12 tasks and scored 48/48 held-out inputs. Cumulative history selected the target pair on all 12 tasks. Static A-only history selected the other pair on all 12 tasks, then the support-fit fallback recovered the target on all 12. Withheld history searched the full two-pair inventory and found the target on all 12.

This is evidence that prior cumulative procedure history transferred its selection preference to one fresh profile. It is not evidence of an accuracy gain: every arm reached 100% held-out accuracy. The four C outcomes added in each generation retained the cumulative arm's initial choice but did not change which pair it selected. The selection difference was already present at generation zero because cumulative began with A+B history and static began with A-only history.

## Matched design

The fixed library contained two eligible ordered procedure pairs. The target profile C used a distinct text vocabulary under the same declared task family and grammar. The arms ran the same 12 C tasks in three generations, four tasks per arm per generation:

- **Static history:** 12 independently scored A-profile outcomes, unchanged across C generations.
- **Cumulative history:** 28 independently scored A+B outcomes at the start, then append-only C outcomes.
- **History withheld:** an empty signed C-profile bank and exhaustive bounded search.

The sealed roster contained 96 fresh inputs across support, qualification, and held-out roles. It excluded the saved public inputs found during preparation. The answer-free audit verified signed score receipts, protocol and roster bindings, implementation pins, and cumulative bundle signatures. C history grew from 28 starting records to 32, 36, and 40 after the three generations.

## Per-generation results

| Generation | Arm | Qualified | Held out | Target pair selected | Fallback tasks | Pair evaluations | Candidate example evaluations |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | Cumulative history | 4/4 | 16/16 | 4/4 | 0 | 8 | 32 |
| 0 | Static history | 4/4 | 16/16 | 0/4 | 4 | 24 | 64 |
| 0 | Withheld history | 4/4 | 16/16 | 0/4* | 0 | 16 | 64 |
| 1 | Cumulative history | 4/4 | 16/16 | 4/4 | 0 | 8 | 32 |
| 1 | Static history | 4/4 | 16/16 | 0/4 | 4 | 24 | 64 |
| 1 | Withheld history | 4/4 | 16/16 | 0/4* | 0 | 16 | 64 |
| 2 | Cumulative history | 4/4 | 16/16 | 4/4 | 0 | 8 | 32 |
| 2 | Static history | 4/4 | 16/16 | 0/4 | 4 | 24 | 64 |
| 2 | Withheld history | 4/4 | 16/16 | 0/4* | 0 | 16 | 64 |

\* The withheld arm performs exhaustive search, so it has no pre-search history selection. Its exhaustive search found the target candidate for all four tasks.

Across the pilot, cumulative history used 96 candidate example evaluations, compared with 192 for either control. Its bounded pair search used 24 evaluations, compared with 72 for static history including fallback and 48 for withheld history. These are acquisition-stage counts; the lifecycle totals below include prior history costs and measured setup, scoring, and orchestration.

## Accounted lifecycle costs

| Arm | CPU seconds | Wall seconds |
| --- | ---: | ---: |
| Static history | 6.798 | 5.412 |
| Cumulative history | 9.961 | 8.090 |
| History withheld | 4.764 | 3.710 |

The cumulative arm's total includes the measured lifecycle of the earlier A+B cumulative arm plus its C-profile bank rebind. Static includes the measured A-source arm lifecycle plus its C-profile rebind. Withheld includes empty-bank setup. All arms include roster generation, worker execution, scoring, history extension where applicable, and orchestration allocations. Primitive procedure authoring was not measured, so these are accounted lifecycle costs, not full-lifetime costs. The target-stage evaluation savings did not pay back the larger inherited cumulative-history cost in this pilot.

## Audit note

The frozen cycle reducer stopped at a generation-zero assertion that static and cumulative selection must match. That assumption conflicts with this protocol, which intentionally starts those arms with different A-only and A+B banks. The reducer did not emit its public cycle summary. The signed per-generation scorer receipts and cumulative bundles remain intact; this report was produced by a separate answer-free audit of those receipts without changing the frozen reducer or cohort.

The signed audit summary digest is `sha256:6dd7e207aeca6f004dfd462735f60f07937c7b7f4b4fc12ce652accf61235a5e`. It contains no task inputs or answer values.

## Limits and next test

This pilot uses one two-pair library, one fresh target profile, and four matched tasks per arm per generation. It shows a history-guided selection and candidate-evaluation difference on this task family, not broad transfer, improved held-out accuracy, recursive improvement of acquisition, or model learning. New C outcomes did not alter the selected pair during this run.

The next implementation task is to correct the reducer's generation-zero assumption under a new frozen analysis version, while keeping the completed cohort and its receipts unchanged. Follow-up transfer tests should vary the target profile and library and increase the matched task count only after lifecycle accounting is preregistered for distinct arm-specific history origins.

## Reproducibility bindings

- Implementation: `a3057fa71219396431bb01c8638137c237d963ab`
- Frozen protocol: `sha256:ec3c7fee0958cdd0896bb09bcdffad9cf0bc4370be442ea84ad9613dc0e13692`
- Frozen roster: `sha256:19c07e7b11955920f97e54c708e60f414a033381923d081c142f4d013d325606`
- Cumulative history after generation 3: `sha256:d98a1e44e831f7f6cc16ab073022a3abaf9cbb35cecb15b265d92a77e8f73762`
- Model inference, CUDA, and GPU: not used
