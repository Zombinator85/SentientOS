# Three-generation typed-sequence transfer pilot v2

**Status:** completed CPU-only pilot with a fresh target cohort. The target
cohort and generation closes were frozen against the current merged
implementation. The result is a null result for cumulative acquisition
efficiency: cumulative history changed later strategy selections but did not
improve qualification or held-out accuracy over static history.

## Scope and evidence checks

The pilot used the existing verified typed-sequence source archive as an
external retained library. It generated and independently scored a new seed
and six fresh target tasks across three generations, with two matched tasks
per generation and seven conditions. The minimum candidate-depth audit
verified two tasks at each of depths 2, 3, and 4. The source evidence verifier,
seed close signature, all three generation close signatures, packet digests,
current implementation pins, and scorer pin validated. All acquisition
attempts resolved before held-out scoring, and the frozen protocol records no
held-out answer disclosure.

The external archive contains 16 previously qualified candidates. Its
historical source-acquisition process costs are incomplete, so the lifecycle
totals below cover this pilot's setup, seed, and target generations but not
the earlier cost of producing that archive. This is not a fresh-source
acquisition experiment.

The frozen audit and score material remain in private custody. This report
contains only aggregate scores, search counts, process costs, and selection
comparisons. No model inference, CUDA, or GPU execution was used.

## Held-out results and search work

Each generation contains two tasks and four held-out probes per condition.
Candidate evaluations are summed over both tasks.

| Generation | No library, no history | No library, static history | No library, cumulative history | Ordinary exposure | Library, no history | Library, static history | Library, cumulative history |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 4/4; 136 evals | 4/4; 136 evals | 4/4; 136 evals | 4/4; 136 evals | 4/4; 736 evals | 4/4; 736 evals | 4/4; 736 evals |
| 1 | 0/4; 653 evals | 0/4; 653 evals | 0/4; 653 evals | 0/4; 653 evals | 4/4; 2,495 evals | 4/4; 2,495 evals | 4/4; 5,575 evals |
| 2 | 0/4; 689 evals | 0/4; 689 evals | 0/4; 689 evals | 0/4; 689 evals | 4/4; 5,377 evals | 4/4; 5,377 evals | 4/4; 5,377 evals |

For each library condition, both tasks qualified and scored 4/4 at every
generation. Without the retained library, both tasks qualified in generation
0, then neither task qualified in generations 1 or 2. This is evidence that
the retained procedures helped this task family; it does not show that
cumulative history made later acquisition more efficient.

## Did previous outcomes change strategy selection?

The static and cumulative policies were compared on the same task digests
within each library setting. Their allowed history prefixes were verified:
static history used the seed close, while cumulative history used the seed
plus zero, one, or two prior generation closes.

| Generation | Setting | Matched tasks | Selected strategy changed under cumulative history |
| --- | --- | ---: | ---: |
| 0 | No library | 2 | 0 |
| 0 | Library | 2 | 0 |
| 1 | No library | 2 | 2 |
| 1 | Library | 2 | 2 |
| 2 | No library | 2 | 2 |
| 2 | Library | 2 | 2 |

The later outcome history affected selection for all four matched pairs in
generations 1 and 2. It did not improve measured accuracy. In generation 1,
library cumulative history used 5,575 candidate evaluations against 2,495 for
static history, with both scoring 4/4. In generation 2 both used 5,377 and
scored 4/4. Without the library, static and cumulative history had identical
search counts and both arms scored 0/4 in the later generations.

## Per-arm process costs

Each row reports child-process costs for the arm's acquisition and scoring
work. CPU is summed process CPU time; wall is the sum of child wall times, not
elapsed end-to-end experiment time. Peak memory is the largest recorded child
peak for that arm and generation.

| Gen | Arm | Held-out | Candidate evals | Calls | CPU s | Wall s | Peak MiB |
|---:|---|---:|---:|---:|---:|---:|---:|
| 0 | no-library-no-history | 4/4 | 136 | 10 | 2.69 | 3.92 | 29.4 |
| 0 | library-no-history | 4/4 | 736 | 10 | 2.74 | 4.12 | 29.4 |
| 0 | no-library-static-history | 4/4 | 136 | 9 | 2.06 | 3.25 | 29.6 |
| 0 | library-static-history | 4/4 | 736 | 9 | 2.18 | 3.25 | 29.4 |
| 0 | no-library-cumulative-history | 4/4 | 136 | 9 | 2.13 | 3.26 | 29.5 |
| 0 | library-cumulative-history | 4/4 | 736 | 9 | 2.08 | 3.25 | 29.5 |
| 0 | ordinary-exposure | 4/4 | 136 | 10 | 2.48 | 3.82 | 29.3 |
| 1 | no-library-no-history | 0/4 | 653 | 4 | 1.24 | 1.77 | 29.3 |
| 1 | library-no-history | 4/4 | 2,495 | 10 | 2.59 | 3.87 | 29.4 |
| 1 | no-library-static-history | 0/4 | 653 | 3 | 0.76 | 1.10 | 29.7 |
| 1 | library-static-history | 4/4 | 2,495 | 9 | 2.31 | 3.50 | 29.5 |
| 1 | no-library-cumulative-history | 0/4 | 653 | 3 | 0.89 | 1.25 | 30.0 |
| 1 | library-cumulative-history | 4/4 | 5,575 | 9 | 2.57 | 3.76 | 29.8 |
| 1 | ordinary-exposure | 0/4 | 653 | 4 | 1.28 | 1.87 | 29.4 |
| 2 | no-library-no-history | 0/4 | 689 | 4 | 1.35 | 1.92 | 29.3 |
| 2 | library-no-history | 4/4 | 5,377 | 10 | 3.17 | 4.58 | 29.4 |
| 2 | no-library-static-history | 0/4 | 689 | 3 | 0.77 | 1.15 | 29.4 |
| 2 | library-static-history | 4/4 | 5,377 | 9 | 2.43 | 3.55 | 29.5 |
| 2 | no-library-cumulative-history | 0/4 | 689 | 3 | 1.03 | 1.40 | 29.9 |
| 2 | library-cumulative-history | 4/4 | 5,377 | 9 | 2.65 | 3.76 | 30.3 |
| 2 | ordinary-exposure | 0/4 | 689 | 4 | 1.19 | 1.67 | 29.2 |

The checkpoint binds 219 process-cost receipts: 62.30 CPU seconds and 90.92
summed wall seconds, with maximum recorded child memory of 31,723,520 bytes
(30.3 MiB). The three
generation stages contain 67, 43, and 43 calls; their shared close overhead is
one call per generation. The seed stage contains 61 calls, and external-source
verification, archive import, and confirmatory preparation contain five more.
All 219 checkpoint references were present, their record digests validated,
and their totals matched the checkpoint. The completed lifecycle also
reported all 219 runtime-observed calls bound to checkpoint receipts.

## Interpretation and next step

This run shows that retained executable procedures transferred to fresh
typed-sequence tasks, and that verified prior outcomes changed later
history-guided strategy selection. It did not show lower cumulative
acquisition cost, better held-out accuracy, or better qualification than
static history. The generation-1 cost increase is a negative-transfer signal
to investigate, not a benefit to average away.

The fresh-source path remains a separate execution blocker: its source
acquisition currently produces Boolean procedures, while typed-sequence
targets require a text-to-text source library. The two unsuccessful fresh
source attempts were preserved privately and are not scored results. Future
work should either add a qualified text-source acquisition path or continue
with independently verified external source archives while keeping their
historical costs explicit. The cognition goal remains open.
