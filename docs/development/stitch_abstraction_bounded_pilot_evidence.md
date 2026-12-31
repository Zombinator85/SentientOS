# Bounded Stitch abstraction pilot results

**Status:** two completed CPU-only, three-generation pilots produced a bounded
negative result for the tested Stitch abstraction search. Neither protocol fed
prior treatment outcomes into the Stitch treatment, so these pilots do not test
cumulative history or history-guided selection.

## Protocol and evidence audit

Each run used two fresh text-to-Boolean target tasks per generation at nominal
depths 1, 2, and 3, with primitive, retained-procedure, and Stitch-abstraction
arms. The 4,096 run capped each Stitch attempt at 4,096 candidate evaluations;
the later run capped each attempt at 120,000. Both used the frozen
all-acquisitions-resolve-before-held-out-scoring gate.

The task rosters and source-archive digests differ between the runs. They are
not a matched budget comparison, and their outcome differences cannot be
attributed to the budget change.

The archived implementation snapshots reproduce each run's bound protocol
digest. The source and seed closes and all six treatment-generation close
attestations verify with their recorded public keys. The close records state
that answer values were not recorded or revealed. A read-only replay of the
checkpoint-bound process-cost audit validated all 1,526 receipts in each run,
with no missing, extra, or legacy-unbound records and matching checkpoint
cost totals. The source archive was acquired within each recorded lifecycle.

A later integration-workspace recheck independently reconfirmed the signed
score and process-cost receipts, but could not reconstruct either complete
frozen implementation snapshot: the available checkout matched 30 of 36
pinned files for the 4,096-cap cohort and 29 of 36 for the 120,000-cap cohort.
The earlier archived-snapshot verification is not contradicted, but it was
not reproduced from that workspace. Outcome and cost attestations remain
verified; full source-snapshot reproducibility remains an audit limitation.
See the [follow-up audit](../research/stitch-treatment-budget-pilot-audit.md)
for the pin details.

Private cohorts, score packets, process receipts, task values, signing keys,
and local paths remain outside this report.

## Independently scored outcomes

Each cell shows qualified tasks and held-out correctness. A dash means no
held-out score because the arm did not qualify its tasks.

| Run and arm | Generation 0 | Generation 1 | Generation 2 |
| --- | ---: | ---: | ---: |
| 4,096 — primitive | 2/2; 16/16 | 2/2; 8/16 | 2/2; 12/16 |
| 4,096 — retained procedure | 2/2; 16/16 | 2/2; 8/16 | 2/2; 12/16 |
| 4,096 — Stitch abstraction | 0/2; — | 2/2; 6/16 | 0/2; — |
| 120,000 — primitive | 2/2; 16/16 | 2/2; 8/16 | 2/2; 12/16 |
| 120,000 — retained procedure | 2/2; 16/16 | 2/2; 8/16 | 2/2; 12/16 |
| 120,000 — Stitch abstraction | 0/2; — | 2/2; 6/16 | 2/2; 10/16 |

The later 120,000 run qualified generation 2 Stitch candidates where the
4,096 run did not, but those were different tasks and source archives. Across
both small cohorts, Stitch did not match the controls' held-out scores on
qualified generations. This is evidence against a payoff for the tested
configuration on these tasks, not a general result about Stitch or executable
abstractions.

## Search and process costs

The 120,000 run's Stitch arm used 31,250, 24, and 25,558 candidate evaluations
in generations 0, 1, and 2, respectively. The corresponding candidate-example
evaluation counts were 93,750, 72, and 76,674. No comparable aggregate of
candidate evaluations was available in the corrected 4,096 score closes, so
those counts are omitted.

| Run | Bound child-process receipts | CPU seconds | Summed child wall seconds | Peak recorded memory |
| --- | ---: | ---: | ---: | ---: |
| 4,096 | 1,526 | 303.260 | 348.850 | 36.0 MiB |
| 120,000 | 1,526 | 313.920 | 408.518 | 35.8 MiB |

The wall column sums child-process wall time; it is not end-to-end elapsed
time. These totals cover the recorded source, seed, target, scoring, and close
processes for each fresh-source run. They do not include unmeasured host
orchestration delay.

## Interpretation

This result does not establish abstraction acquisition paying for itself,
compositional transfer, cumulative learning, or improvement of the acquisition
process. It gives a small, independently scored baseline: the tested Stitch
search sometimes failed to qualify tasks and had lower held-out accuracy than
both controls when it did qualify. The next step remains the native typed
composition and history-guided selector path, with matched inventories and
fresh independently scored tasks. Do not increase Stitch's budget without a
specific diagnosis and a predeclared test that can resolve it.

No GPU, CUDA, or model inference was used.
