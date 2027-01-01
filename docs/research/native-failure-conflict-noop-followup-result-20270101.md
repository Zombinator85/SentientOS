# Native failure-conflict no-op follow-up result

## Frozen run and custody

This is a newly generated three-generation CPU cohort under the fixed
failure-conflict protocol, with four tasks per generation and a distinct
cohort digest. The updated exact no-op check was part of the pinned search
implementation. The primitive arm and failure-conflict arm shared each
generation's tasks, budgets, qualification gate, and independent close.

The protocol digest is
`sha256:6960790b4e50a75b0c3a8f752414868b530fe40aed1b296488f988dddca06100`;
the cohort digest is
`sha256:d7838ca4c920a553168d6164bab3c50a02e843e2b766b221909e95720852a014`.
All three oracle close attestations and their roster/protocol bindings
verified. Each close completed qualification before held-out scoring, and no
answer values were revealed. The generator uses fresh randomized tokenized
inputs. A custodian-side audit also verified the three signed closes for the
prior pilot and matched each roster through its close-bound cohort ID. It
compared SHA-256 digests of the probe input strings only: each roster had 156
unique inputs and the cross-run exact-input overlap count was zero. No task
programs or expected values were emitted or used in that audit.

The lifecycle checkpoint reconciled 101 process-cost receipts: 2 for cohort
freeze and 33 for each of the three generation closes. It recorded no legacy
unbound receipts. The checkpoint and lifecycle result agreed on receipt count,
CPU total, wall total, and checkpoint digest. No GPU, CUDA, or model inference
was used.

## Matched results

| Generation | Failure-conflict qualification and held-out | Primitive qualification and held-out | Candidate evaluations | Worker CPU / wall, failure-conflict | Worker CPU / wall, primitive | Shared close CPU / wall |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 0 | 4/4; 20/32 | 2/4; 12/16 | 1,982 vs 2,184 | 4.330 s / 7.222 s | 4.180 s / 7.377 s | 0.570 s / 1.421 s |
| 1 | 4/4; 20/32 | 2/4; 12/16 | 1,982 vs 2,184 | 5.050 s / 8.635 s | 4.210 s / 7.578 s | 0.540 s / 1.318 s |
| 2 | 4/4; 20/32 | 2/4; 12/16 | 1,982 vs 2,184 | 4.530 s / 7.526 s | 3.870 s / 6.973 s | 0.520 s / 1.218 s |

The qualification populations differ. On the two depth-1 and depth-2 tasks
qualified by both arms in each generation, held-out performance was equal at
12/16 per generation (36/48 overall). The two extra depth-3 tasks qualified
by failure-conflict scored 8/16 per generation (24/48 overall). The full
arm totals are not a matched accuracy comparison.

Across all generations, failure-conflict used 5,946 candidate evaluations
versus 6,552 for primitive search, 9.3% fewer. It derived 948 explanations,
ran 58,008 applicability checks, pruned 16,818 candidate programs, and made
59,592 partial operator applications. No explanation budget was exhausted.

Failure-conflict worker CPU totaled 13.91 seconds versus 12.26 seconds for
primitive search; worker wall time was 23.382 seconds versus 21.928 seconds.
Thus, the updated arm still cost 1.65 more CPU seconds and 1.454 more wall
seconds across the three generations despite evaluating fewer candidates.
Shared generation closes used 1.630 CPU seconds and 3.957 wall seconds.
Shared lifecycle setup used 113.65 CPU seconds and 104.623 wall seconds. The
complete lifecycle ledger totaled 141.45 CPU seconds and 153.891 wall
seconds.

Depth-level worker CPU differences were +0.50 seconds at depth 1, -0.03
seconds at depth 2, and +1.18 seconds at depth 3. The method only activates
on depth-3 compositions, so that is where most measured treatment overhead
appears. The depth-1 difference shows that these small process-time deltas
also include run-to-run noise; they do not isolate the cost of the no-op
helper.

## Interpretation

The standalone synthetic preflight in
[`native-failure-conflict-noop-check-preflight.md`](native-failure-conflict-noop-check-preflight.md)
measured a 25% lower median CPU time for the direct no-op decision on its
synthetic workload. This fresh matched run does not show a system-level
saving: failure-conflict remains more expensive than primitive search, and
the run has no same-cohort arm with the older no-op implementation. It
therefore cannot estimate the causal lifecycle effect of that helper.

The result is another negative lifecycle-cost result for this fixed
failure-conflict method. Keep the exact no-op helper as a local computation
optimization, but do not infer acquisition-cost improvement or transferable
learning from it. Further work on this method needs a measured cost
concentration that identifies a plausible route to lower complete cost before
another broader cohort is justified.
