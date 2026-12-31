# Native failure-conflict pilot: public result

## Frozen run

This result is from the fixed, independently scored CPU pilot defined in
[`NATIVE_FAILURE_CONFLICT_PILOT.md`](NATIVE_FAILURE_CONFLICT_PILOT.md). The
three generations contained four matched tasks each, with target depths 1, 2,
3, and 3. The protocol digest is
`sha256:99bec785ea983bfc9d1f40b25038c3f975a4461d9f846e2684a4b016167bf6ec`;
the cohort digest is
`sha256:387e0d93ce612d76dcaf4a749e3312b947d897b94df563ce323a5d075f6ef2a2`.
The close packets reported no answer disclosure or authority. No model
inference or GPU was used.

The custodian independently closed each generation. A post-run audit found
101 process-cost receipts bound to the lifecycle checkpoint, with no missing
or extra receipts; their totals matched the checkpoint. The complete lifecycle
ledger accounts for 129.80 CPU seconds and 140.98 wall seconds. Shared setup
accounts for 105.47 CPU seconds and 97.38 wall seconds, mainly due to frozen
cohort setup. Treatment and close costs are shown separately below.

## Matched results and costs

Each cell lists qualified tasks, held-out correct/total among qualified tasks,
candidate evaluations, treatment CPU seconds, and treatment wall seconds.

| Generation | Primitive | Failure-conflict | Shared close CPU / wall |
| --- | --- | --- | --- |
| 0 | 2/4; 12/16; 2,184; 3.64 s; 6.52 s | 4/4; 20/32; 1,982; 3.97 s; 6.83 s | 0.46 s / 1.17 s |
| 1 | 2/4; 12/16; 2,184; 3.65 s; 6.47 s | 4/4; 20/32; 1,982; 4.07 s; 6.98 s | 0.47 s / 1.17 s |
| 2 | 2/4; 12/16; 2,184; 3.67 s; 6.53 s | 4/4; 20/32; 1,982; 3.94 s; 6.78 s | 0.46 s / 1.17 s |

The matched-task audit used only aggregate scorer outcomes. In every
 generation, two tasks were qualified by both arms. On this common qualified
 subset, both arms scored 12/16 held-out cases. The two additional tasks
 qualified by failure-conflict contributed 8/16 held-out cases. Therefore the
 all-qualified totals (20/32 versus 12/16) have different task populations and
 do not establish a matched held-out accuracy difference.

Across the three generations, failure-conflict performed 5,946 candidate
evaluations versus 6,552 for primitive search, 9.3% fewer. It derived 316
failure explanations, ran 19,336 applicability checks, pruned 5,606 candidate
programs, and performed 19,864 partial operator applications. No task
exhausted the explanation budget. Treatment CPU totaled 11.98 seconds for
failure-conflict and 10.96 seconds for primitive search; treatment wall time
totaled 20.58 and 19.52 seconds respectively. Generation-close processing adds
1.39 CPU seconds and 3.51 wall seconds across the three matched closes.

## Interpretation

This pilot shows that the fixed failure-conflict method pruned many candidates
and qualified more tasks under the fixed budget. It did not show net
computational savings: explanation derivation, applicability checks, and
partial applications outweighed the reduction in candidate evaluations in
both CPU and wall time. Held-out accuracy was equal on the six task pairs
qualified by both arms, but the failure-conflict-only qualified tasks scored
8/16, so this small result does not establish generalization preservation
across the full cohort. The pilot supports neither transferable explanation
learning nor cumulative improvement of explanation discovery; the method was
fixed in advance and no history effect was tested.

The next experiment should diagnose cost concentration before changing the
method. Preserve this cohort and its receipts. Any optimization or history
condition needs a fresh matched cohort and complete accounting of explanation,
applicability, pruning, fallback, and close costs.
