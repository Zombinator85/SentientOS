# Native failure-conflict cached lifecycle: CPU pilot result

## Frozen run

This new three-generation CPU pilot compared primitive search with the
current native `failure_conflict` treatment on a separately frozen cohort of
four matched tasks per generation at declared depths 1, 2, 3, and 3. Both
arms received the same released examples and candidate budget. The treatment
uses task-local failure explanations and the exact no-op cache; it does not
transfer explanations or history between tasks or generations.

The implementation was pinned to `4e7006bc48ff9cda9f0f92127f97fa59d37ebd7d`.
Qualification and held-out outputs were independently scored. The trusted
oracle signature was reverified for each of the three generation-close
packets before reducing the answer-free result. No answer values were
revealed, and no model inference, CUDA, or GPU was used.

Protocol digest: `sha256:ee5ef3ee5117c88f65d90f55df089afd62b225b1677ec9924eb870b090430087`.
Frozen cohort digest: `sha256:85959b9b3c590b611054b8e21bf98460e2e297b1ff7c342ab11bdf33cb930a23`.
Exact input overlap with the earlier failure-conflict cohorts was not audited,
so this is a separate frozen-run replication, not a proven disjoint-input
confirmation.

## Matched outcomes

| Generation | Primitive qualified | Primitive held-out | Primitive candidate evaluations | Primitive CPU / wall | Failure-conflict qualified | Failure-conflict held-out | Failure-conflict candidate evaluations | Failure-conflict CPU / wall | Shared close CPU / wall |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2/4 | 12/16 | 2,184 | 2.57 s / 3.056 s | 4/4 | 20/32 | 1,982 | 2.82 s / 3.355 s | 0.27 s / 0.266 s |
| 1 | 2/4 | 12/16 | 2,184 | 2.56 s / 3.055 s | 4/4 | 20/32 | 1,982 | 2.83 s / 3.355 s | 0.27 s / 0.266 s |
| 2 | 2/4 | 12/16 | 2,184 | 2.57 s / 3.055 s | 4/4 | 20/32 | 1,982 | 2.79 s / 3.356 s | 0.28 s / 0.266 s |

Primitive search qualified the single depth-1 and single depth-2 task in
each generation, and exhausted its candidate budget on both depth-3 tasks.
Failure-conflict qualified all four tasks in each generation. On the six
common qualified depth-1 and depth-2 tasks, the arms had identical held-out
results: 36/48. The six additional depth-3 tasks qualified by failure-conflict
scored 24/48 held-out outputs. The different all-qualified denominators
therefore reflect added coverage, not a matched accuracy difference.

Across generations, primitive qualified 6/12 tasks and scored 36/48 held-out
outputs correctly. Failure-conflict qualified 12/12 and scored 60/96
correctly. Conditional accuracy across each arm's own qualified population
was 75.0% for primitive and 62.5% for failure-conflict.

## Search work and costs

| Measure | Primitive | Failure-conflict |
| --- | ---: | ---: |
| Candidate evaluations | 6,552 | 5,946 |
| Candidate-example evaluations | 19,656 | 17,838 |
| Treatment process CPU | 7.70 s | 8.44 s |
| Treatment process wall | 9.166 s | 10.066 s |
| Correct held-out outputs per treatment CPU second | 4.68 | 7.11 |

Failure-conflict used 606 fewer candidate evaluations (9.25%) and 1.24 more
arm CPU seconds. Its correct-answer yield per measured treatment CPU second
was 52.0% higher, driven by the additional depth-3 tasks it qualified. That
yield excludes shared setup and close costs and is not an all-in lifecycle
saving.

The failure-conflict arm derived 948 explanations, performed 58,008
applicability checks and 59,592 partial operator applications, and pruned
16,818 syntactically distinct, previously unevaluated compositions. Its
no-op cache recorded 55,800 hits and 2,208 misses/entries, with no capacity
bypasses. The pruning is task-local; these counts do not establish semantic
inequivalence among all pruned programs or transfer of an explanation method
between tasks.

Shared lifecycle setup used 81.400 CPU seconds and 73.905 wall seconds.
Generation closes used 0.820 CPU seconds and 0.798 wall seconds. The complete
recorded lifecycle ledger totaled 98.360 CPU seconds, 93.935 wall seconds,
and 101 processes, with peak measured memory of 49,856,512 bytes. Shared
costs are reported separately because this comparison does not assign setup
or close costs to either arm. Treatment-only CPU was higher for
failure-conflict, so this run did not show net computation savings.

An offline receipt audit matched all 101 checkpoint-bound process-cost
receipt files, with zero missing receipts, zero unbound extras, and totals
equal to the checkpoint. The audit digest is
`sha256:17aee3e31e0e65389c3dee14d065799bbe188bca47afe8e9b59b1f262a451c82`.
The supervisor reducer's `complete_process_costs_validated` field remains
false; this report does not claim runtime-observed-call reconciliation or
validation of every lifecycle cost dimension.

## Interpretation and next gate

This separately frozen cohort reproduces the earlier bounded pattern:
failure-conflict increases qualification coverage and correct held-out yield
per treatment CPU second while costing more treatment CPU and producing lower
conditional accuracy across its larger qualified population. The evidence
supports a coverage-aware utility signal, not a lifecycle cost reduction.

The run compares the current cached failure-conflict treatment with primitive
search. It does not isolate the cache's causal contribution because there is
no matched uncached failure-conflict arm. The earlier no-op cache timing
preflight remains acquisition-only. A fresh matched cached-versus-uncached
comparison is the next narrow test if the existing search path can expose an
uncached control without changing candidate semantics. Count setup, close,
applicability checks, explanation derivation, fallback, and all process
receipts; preserve the primitive arm and independent qualification and
held-out gates.

This fixed, task-local mechanism is not evidence that experience improves
future acquisition. The result does not establish transferable explanation
knowledge, cumulative learning, or recursive improvement.

Public evidence bindings:

- Implementation pin: `4e7006bc48ff9cda9f0f92127f97fa59d37ebd7d`
- Protocol: `sha256:ee5ef3ee5117c88f65d90f55df089afd62b225b1677ec9924eb870b090430087`
- Cohort: `sha256:85959b9b3c590b611054b8e21bf98460e2e297b1ff7c342ab11bdf33cb930a23`
- Checkpoint: `sha256:248a601e1d96113ed272c2c151a865a01b82793cc45f8882b3dd73d9b91418c2`
- Generation closes: `sha256:57b3e9df4285988496f7908aab7f3ddb98853669cc7ae67a7a1f63c58498b1f9`, `sha256:08302a6a61ba1b3803913e763cb5958c5ad0b0757d10ce40168d8bda465aa347`, `sha256:835b5aeb39155f4ec82948d883291bab708660da96bf1d12e23da3b335f227e2`
- Process-cost receipt audit: `sha256:17aee3e31e0e65389c3dee14d065799bbe188bca47afe8e9b59b1f262a451c82`
