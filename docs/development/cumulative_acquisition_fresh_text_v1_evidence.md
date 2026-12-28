# Three-generation fresh-source text-procedure pilot v1

**Status:** completed CPU-only pilot. Freshly acquired procedures and fresh
targets were evaluated through three generations. Cumulative history changed
strategy selection in generation 1 but did not improve qualification or
held-out accuracy over static history; it increased candidate work there.
This is a null result for cumulative acquisition efficiency, with a
generation-1 negative-transfer signal.

## Scope and evidence checks

The target family was `text-procedure-v1`. The run used 18 source tasks, 18
strategy-seed tasks, and 18 fresh target tasks, with six targets in each of
three generations. The source stage produced 18 qualified procedures. Seven
matched conditions were scored: no-library no-history, no-library
static-history, no-library cumulative-history, ordinary exposure,
library no-history, library static-history, and library cumulative-history.

The frozen protocol digest is
`sha256:2da5e3dde2c7e9ac0cea96c066c7d20d3689e338891e7f82571cdf404ea74821`.
The target and seed cohort digests are
`sha256:ee8bece022b210fde9ae1e6a79a550726b308c0eb8810e93ae2f733fc16dd121`
and
`sha256:4f6cc57fb8bbc07b51a3276338ddde9f9563e2eceaea99cabf1929137112a278`.
The private freeze and audit file commitments are
`sha256:397fe096861e6b7afc5c72bd167cad723f286d97f84ebbad8555d649df754780`
and
`sha256:3f394e77f88a848d7b95b734e22062c4705354eb14b3237b68056c9647dabbed`.

The frozen 35-file implementation manifest is a digest-bound snapshot rather
than a single Git commit. It was reproduced from preserved source revisions
and matched all 35 recorded file digests. The signed source, seed, and three
generation closes verify under the recorded oracle key ID and
protocol/scorer digests. The close packets report complete held-out scoring,
no answer disclosure, and no authority. The independent audit records zero
source/seed/target task, input, or recurrence-context overlap.

All 3,799 checkpoint-bound process-cost receipts were revalidated. There were
no missing or extra receipts, no legacy unbound process calls, and the
recomputed totals match the lifecycle checkpoint. The private cohort, answer
material, keys, and raw receipts remain in private custody. The run used no
model inference, CUDA, or GPU.

## Finite-grammar task complexity

The preserved source, strategy-seed, and target rosters were audited with the
frozen text candidate minimum-depth verifier. The verifier and cohort
preparation implementation both match their recorded freeze digests. It
checks the declared finite text grammar using acquisition and qualification
rows only; held-out rows are not evaluated. All 54 tasks were verified as
minimum-depth candidates in that grammar. Each of the three rosters contains
six tasks at each depth: 1, 2, and 3. The verifier checked between 14 and
10,672 shorter candidates per task.

This establishes genuine depth variation under the declared grammar rather
than relying on nominal program length alone. It does not establish general
task difficulty or complexity outside that finite grammar.

The target generations progress by verified minimum depth: all six generation
0 targets are depth 1, all six generation 1 targets are depth 2, and all six
generation 2 targets are depth 3. The 12 history records eligible for the
generation-1 cumulative selection all came from depth-1 tasks. This identifies
the generation-1 comparison as a cost-transfer step from depth 1 to depth 2.

## Qualification, held-out accuracy, and candidate work

Each cell reports qualified target tasks out of six, exact held-out probes,
and candidate evaluations summed over the six tasks. Each condition had 18
held-out probes per generation.

| Generation | Condition | Qualified | Held-out | Candidate evaluations |
| ---: | --- | ---: | ---: | ---: |
| 0 | No library, no history | 6/6 | 18/18 | 72 |
| 0 | No library, static history | 6/6 | 18/18 | 106 |
| 0 | No library, cumulative history | 6/6 | 18/18 | 106 |
| 0 | Ordinary exposure | 6/6 | 18/18 | 72 |
| 0 | Library, no history | 6/6 | 18/18 | 72 |
| 0 | Library, static history | 6/6 | 18/18 | 106 |
| 0 | Library, cumulative history | 6/6 | 18/18 | 106 |
| 1 | No library, no history | 6/6 | 18/18 | 966 |
| 1 | No library, static history | 6/6 | 18/18 | 72 |
| 1 | No library, cumulative history | 6/6 | 18/18 | 966 |
| 1 | Ordinary exposure | 6/6 | 18/18 | 966 |
| 1 | Library, no history | 6/6 | 18/18 | 960 |
| 1 | Library, static history | 6/6 | 18/18 | 72 |
| 1 | Library, cumulative history | 6/6 | 18/18 | 960 |
| 2 | No library, no history | 6/6 | 17/18 | 13,634 |
| 2 | No library, static history | 6/6 | 17/18 | 14,026 |
| 2 | No library, cumulative history | 6/6 | 17/18 | 14,026 |
| 2 | Ordinary exposure | 6/6 | 17/18 | 13,634 |
| 2 | Library, no history | 6/6 | 17/18 | 13,625 |
| 2 | Library, static history | 6/6 | 17/18 | 14,017 |
| 2 | Library, cumulative history | 6/6 | 17/18 | 14,017 |

All conditions qualified every target. Held-out accuracy was identical across
conditions within each generation. This run therefore does not show that the
retained library improved target competence on this task family.

## Did earlier outcomes change selection?

The selected strategy was recomputed from the close packets for matched tasks
in the static and cumulative conditions.

| Generation | Setting | Matched tasks | Changed under cumulative history |
| ---: | --- | ---: | ---: |
| 0 | No library | 6 | 0 |
| 0 | Library | 6 | 0 |
| 1 | No library | 6 | 6 |
| 1 | Library | 6 | 6 |
| 2 | No library | 6 | 0 |
| 2 | Library | 6 | 0 |

Prior outcomes changed the selected strategy for every matched task in
generation 1, then cumulative and static history selected the same strategies
in generation 2. Generation-1 cumulative search used 966 candidate
evaluations versus 72 under static history without the library, and 960
versus 72 with the library. Both conditions had the same 18/18 held-out
score. In generation 2, cumulative and static history had identical candidate
work and identical held-out scores. Selection was responsive to prior
outcomes, but the observed response did not improve acquisition efficiency.

## Process costs

Arm costs below are child-process totals. CPU time is summed process CPU time;
wall time is the sum of child wall times, not elapsed experiment time; peak
memory is the largest child peak for that arm and generation. Shared
generation-close calls are reported in the lifecycle table below and are not
duplicated in arm rows.

| Gen | Condition | Calls | CPU s | Summed wall s | Peak MiB |
| ---: | --- | ---: | ---: | ---: | ---: |
| 0 | No library, no history | 30 | 5.59 | 12.581 | 29.66 |
| 0 | No library, static history | 25 | 4.15 | 8.988 | 30.04 |
| 0 | No library, cumulative history | 25 | 4.19 | 8.987 | 29.75 |
| 0 | Ordinary exposure | 30 | 5.57 | 12.236 | 29.66 |
| 0 | Library, no history | 354 | 64.63 | 140.596 | 29.78 |
| 0 | Library, static history | 349 | 63.80 | 139.229 | 29.92 |
| 0 | Library, cumulative history | 349 | 64.05 | 140.273 | 29.81 |
| 1 | No library, no history | 30 | 5.59 | 12.439 | 29.67 |
| 1 | No library, static history | 25 | 4.42 | 9.751 | 29.71 |
| 1 | No library, cumulative history | 25 | 4.66 | 10.104 | 31.07 |
| 1 | Ordinary exposure | 30 | 6.17 | 13.202 | 29.75 |
| 1 | Library, no history | 354 | 65.74 | 145.342 | 29.72 |
| 1 | Library, static history | 349 | 68.30 | 148.971 | 29.79 |
| 1 | Library, cumulative history | 349 | 67.96 | 147.406 | 30.93 |
| 2 | No library, no history | 42 | 9.19 | 18.762 | 29.70 |
| 2 | No library, static history | 37 | 7.75 | 15.873 | 29.72 |
| 2 | No library, cumulative history | 37 | 8.10 | 15.414 | 32.12 |
| 2 | Ordinary exposure | 42 | 9.35 | 19.531 | 29.71 |
| 2 | Library, no history | 366 | 70.50 | 153.191 | 29.71 |
| 2 | Library, static history | 361 | 70.34 | 151.894 | 29.95 |
| 2 | Library, cumulative history | 361 | 70.69 | 150.594 | 31.95 |

| Lifecycle stage | Calls | CPU s | Summed wall s | Peak MiB |
| --- | ---: | ---: | ---: | ---: |
| Source cohort preparation | 2 | 0.73 | 1.285 | 28.45 |
| Source cohort scoring and close | 109 | 23.55 | 46.543 | 29.23 |
| Source archive publication | 2 | 0.54 | 1.036 | 28.92 |
| Confirmatory cohort preparation | 1 | 1.93 | 2.322 | 29.40 |
| Strategy-seed acquisition and close | 112 | 24.38 | 47.456 | 29.92 |
| Generation 0, including shared close | 1,163 | 212.57 | 463.758 | 30.65 |
| Generation 1, including shared close | 1,163 | 223.46 | 488.084 | 31.07 |
| Generation 2, including shared close | 1,247 | 246.61 | 526.228 | 32.12 |
| **Total lifecycle** | **3,799** | **733.77** | **1,576.712** | **32.12** |

The three shared close calls account for one call in each generation. Source
acquisition, source scoring, archive publication, seed acquisition, cohort
preparation, and close costs are included in the lifecycle total; no historical
source cost is omitted.

## Interpretation and next step

This fresh-source run is a useful baseline for the text-procedure family, not
evidence that the system has become a better learner. No-history, static, and
cumulative conditions all reached the same qualification and held-out
outcomes. Cumulative outcome history demonstrably changed generation-1
choices, but those choices sharply increased candidate work relative to
static history without improving accuracy.

A read-only replay of the frozen generation-1 selector, using the preserved
seed and generation-0 close evidence, explains the choice. In both cumulative
arms the replay found the same 12 eligible observations. All
three strategies had 100% qualification and zero mean pair evaluations.
`text_literal_predicate` had two observations and mean candidate-example work
of 36; `single_conditional_rewrite` had eight observations and mean work of
46.5; `double_conditional_rewrite` had two observations and mean work of 69.
The selector's minimum-observation rule was met, so its cost ordering selected
`text_literal_predicate` for every generation-1 target in both cumulative
arms. The sparse estimate did not transfer to the fresh targets: the frozen
results show 966 candidate evaluations without the library and 960 with it,
versus 72 in each static-history arm, at the same held-out accuracy. This
replay reads existing receipts only; it did not alter or rerun the cohort.

The close receipts also give the directly comparable
`candidate_example_evaluations` measure used by the selector. The selected
strategy's depth-1 history mean of 36 implied 216 evaluations across six
targets if it transferred. Generation 1 instead used 2,898 without the
library and 2,880 with it; both static-history arms used 216. The two prior
depth-1 observations for `text_literal_predicate` were each 36. Thus the
observed miss is across the verified depth increase, not merely a comparison
between different work metrics. This single cohort does not identify a
general remedy; a fresh confirmatory cohort must test any depth-aware or
transfer-aware selection change against the current and static-history
controls.

The result identifies a concrete calibration problem for future work: a
small number of successful low-cost observations can dominate selection even
when their cost estimate does not predict fresh-target search work. The
current evidence does not establish a remedy. A confirmatory test of any
uncertainty-aware or transfer-aware selection change needs a new frozen cohort
and must retain the existing matched controls.

This result does not test typed-sequence transfer, Stitch abstractions, or
cross-family competence. The typed-sequence pilot remains separately
documented in [v2 transfer evidence](cumulative_acquisition_transfer_v2_evidence.md),
and still reports incomplete historical costs for its reused external source
archive. The broader cognition goal remains open.
