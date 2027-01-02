# Native failure-conflict cache ablation: V6 CPU pilot

## Frozen run and custody

This three-generation CPU pilot compared primitive search, native failure-conflict search with its exact no-op applicability cache enabled, and the same failure-conflict search with the cache disabled. It used one separately frozen matched cohort of four target tasks per generation at depths 1, 2, 3, and 3. All three arms used the same released examples, budgets, qualification gate, and held-out gate. Each arm had isolated worker state.

The source was pinned to `a22589e148f9e40a02178262312838330b5397b5`. The custodian froze a fresh cohort, and the independent oracle completed and signed each generation close. The lifecycle reducer verified the close bindings. Qualification completed before held-out scoring. No answer values were revealed; no model inference, CUDA, or GPU was used.

- Protocol digest: `sha256:085bfab5f0a6effa932cd476a765bab804eddb174347c5521dce04e8dbd81064`
- Cohort digest: `sha256:cf615703bc8a6433206165509bb0be1dcb1b44d06dfa0489fa188ef01dcfd6d7`
- Checkpoint digest: `sha256:2be51010406235c9bc97a6192624fb0280be46a2995e0d62b971c7b21389eba1`
- Generation-close digests: `sha256:b03dd1a7045da754a70afd071f2b9c420b0bd86a28db14e59035a211c3c6a406`, `sha256:8b8cac2c16b553cc4762be8ee487b9bb61fdcc3c2b8dc22afffd2ed328349256`, and `sha256:1e60607f9035b8adf9eeeb88174eecdc50f20b6d40a4a2a635bec346e60d87d0`.

This is a separately frozen run. Exact-input overlap with earlier failure-conflict cohorts was not audited, so it is not claimed as a disjoint-input replication.

## Matched outcomes and per-generation treatment costs

CPU and process-wall figures below sum arm-associated process measurements, including treatment-runner calls and per-target oracle scoring, for that arm and generation. Generation-close process costs are shown separately. Held-out denominators cover only qualified tasks.

| Generation | Arm | Qualified | Held-out correct | Candidate evaluations | Arm-associated CPU | Summed process wall |
| ---: | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Primitive | 2/4 | 12/16 | 2,184 | 2.53 s | 3.059 s |
| 0 | Failure-conflict cached | 4/4 | 20/32 | 1,982 | 2.82 s | 3.359 s |
| 0 | Failure-conflict uncached | 4/4 | 20/32 | 1,982 | 2.91 s | 3.363 s |
| 1 | Primitive | 2/4 | 12/16 | 2,184 | 2.57 s | 3.112 s |
| 1 | Failure-conflict cached | 4/4 | 20/32 | 1,982 | 2.81 s | 3.364 s |
| 1 | Failure-conflict uncached | 4/4 | 20/32 | 1,982 | 2.85 s | 3.410 s |
| 2 | Primitive | 2/4 | 12/16 | 2,184 | 2.52 s | 3.065 s |
| 2 | Failure-conflict cached | 4/4 | 20/32 | 1,982 | 2.80 s | 3.361 s |
| 2 | Failure-conflict uncached | 4/4 | 20/32 | 1,982 | 2.82 s | 3.415 s |

Across the three generations, primitive qualified 6/12 tasks and scored 36/48 held-out outputs correctly. Both failure-conflict arms qualified 12/12 and scored 60/96 correctly. On the six lower-depth tasks qualified by all arms, the failure-conflict arms matched primitive at 36/48. The extra six depth-3 tasks qualified by failure-conflict scored 24/48. The larger total denominator is added coverage, not a matched accuracy improvement.

## Cache effect and search work

Cached and uncached failure-conflict arms had identical candidate counts, qualification outcomes, and held-out scores in every generation. Each arm evaluated 5,946 candidates over the cohort, compared with 6,552 for primitive search, a 9.25% reduction attributable to the failure-conflict search path rather than the cache.

The cached arm recorded 18,600 cache hits and 736 misses/entries per generation, with zero capacity bypasses. Across the three generations it derived 948 explanations, performed 58,008 applicability checks and 59,592 partial-operator applications, and pruned 16,818 candidates. Those work counts were the same in the uncached arm except for cache counters.

The prune counter increments for each enumerated three-part candidate skipped by the task-local conflict set before candidate evaluation. It counts skip events across tasks; it is not an itemized list of candidates that the primitive arm would have reached under its own budget, and the same syntax may recur across tasks. It is not a semantic-equivalence or cross-task reuse count. Across the cohort, the direct arm-level difference was 606 fewer candidate evaluations and 1,818 fewer candidate-example evaluations than primitive search. Because candidate ordering, qualification, early success, and budget exhaustion differ, these aggregate deltas do not map one-to-one to individual prune events.

Treatment CPU totals were 7.62 seconds for primitive, 8.43 seconds for cached failure-conflict, and 8.58 seconds for uncached failure-conflict. Summed treatment-process wall totals were 9.235, 10.083, and 10.188 seconds, respectively. Thus caching was associated with 0.15 fewer CPU seconds (about 1.7%) and 0.105 fewer summed process-wall seconds (about 1.0%) than uncached search across this cohort. The cache did not reduce candidate evaluations or operator applications. This small single-cohort timing difference does not establish a robust computational saving. Both failure-conflict arms also used more treatment CPU than primitive search while qualifying additional tasks.

## Lifecycle accounting and limits

The reducer reported 149 process measurements: 106.50 seconds of child-process CPU, 108.556 seconds of summed child-process wall time, and a maximum measured per-process memory of 50,159,616 bytes. Shared setup accounted for 81.00 CPU seconds and 78.100 summed process-wall seconds. The three generation closes accounted for 0.87 CPU seconds and 0.951 summed process-wall seconds. The separate operational progress channel recorded about 146 seconds from lifecycle start through completion.

The checkpoint stage totals clarify the scale of shared setup:

| Lifecycle stage | Processes | CPU | Summed process wall |
| --- | ---: | ---: | ---: |
| Cohort freeze and shared setup | 2 | 81.00 s | 78.100 s |
| Generation 0, all arms and close | 49 | 8.55 s | 10.097 s |
| Generation 1, all arms and close | 49 | 8.51 s | 10.203 s |
| Generation 2, all arms and close | 49 | 8.44 s | 10.157 s |
| Total | 149 | 106.50 s | 108.556 s |

The two setup processes were one custodian cohort-freeze action (80.92 CPU seconds, 77.983 summed process-wall seconds) and one oracle key-identity check (0.08 CPU seconds, 0.116 seconds). The custodian action generates, audits, and freezes the target and seed rosters; its cost is part of the experiment and is not subtracted as infrastructure overhead.

Across the whole lifecycle, the oracle role accounted for 75 processes and 17.71 CPU seconds, including per-target scoring and the three generation closes. The treatment-runner role accounted for 24 worker processes per arm: primitive 2.03 CPU seconds, cached 2.81 seconds, and uncached 2.95 seconds. Per-target oracle scoring is included in each arm-associated table above; generation-close costs are separately identified, so the role totals must not be added again to the lifecycle stage totals.

An answer-free receipt audit found all 149 checkpoint-referenced receipts, zero missing receipts, zero unbound extras, matching checkpoint totals, and matching runtime-observed request and record digests. Audit digest: `sha256:0b44dc0f31f800bb792e02de44e96a28714e93d74956b3facfd5a37c3fdccc25`. The audit's `complete_process_costs_validated` field remains false. Receipt binding and total reconciliation do not validate every economic dimension.

The experiment does not separately attribute retrieval, validation, serialization, or filesystem I/O to arms. The reported lifecycle totals include measured process costs and shared setup; they do not support subtracting environmental overhead or assigning unmeasured I/O to a treatment.

## Interpretation

This pilot finds no material cache-driven change in search work, selection outcome, qualification, or held-out performance. It shows a small measured CPU and wall-time difference in favor of caching, but the one-cohort result is too small to establish a reliable break-even. Failure-conflict search reduced candidate evaluations and increased qualification coverage, while costing more treatment CPU than primitive search.

The result concerns a fixed, task-local failure-conflict mechanism. It does not demonstrate transferable explanation knowledge, cumulative developmental learning, or improvement of the acquisition process from prior generations.

A source-pinned, disposable in-memory profile of the shared custodian setup cost is documented in [cognition cycle observability and cost decomposition](cognition-cycle-observability-and-cost-decomposition.md).
