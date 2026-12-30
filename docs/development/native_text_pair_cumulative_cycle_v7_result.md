# Native text pair cumulative history cycle: v7 result

**Status:** completed, signed CPU-only three-generation cycle. The cohort was
not rerun. This is evidence of history-guided pair selection on one fixed
text-to-sequence library; it is not evidence of broad transfer, model
learning, or general recursive improvement.

## Design and source bank

The cycle used one fixed archive with three externally supplied source
procedures and two eligible ordered-pair strategies. Both the cumulative and
static arms started from the same signed four-record source bank: two
independently replayed outcomes for each pair, one pair qualified on both
outcomes and the other failed on both. The history-withheld arm used a signed
empty inventory and exhaustive search.

The target profile and source-bank profile were identical. The target pair
was precommitted as the lexicographically second eligible strategy. Each arm
ran four matched tasks in each of three generations. The static arm reused
the same seed history each generation; cumulative history appended its own
independently scored earlier outcomes. The history threshold was two
observations per pair. The source bank used two tasks and 16 fresh inputs.

The signed protocol, freeze, seed bundle, and all three cumulative bundles
were verified. The signed cycle summary and the source-material, seed-bank,
and seed-roster cost ledgers also verify against the included Ed25519 public
key. The summary excludes task inputs and answers. The target pair's
composition depth is covered by the repository's [focused grammar audit](https://github.com/Zombinator85/SentientOS/pull/4177): depth two is established for this frozen inventory under the current grammar; broader irreducibility is not claimed.

## Outcomes

Every arm qualified 4/4 tasks and scored 16/16 held-out items in every
generation. Across the cycle, each arm qualified 12/12 and scored 48/48.
There was no accuracy difference.

| Generation | Arm | Target pair selected | Fallback tasks | Pair evaluations | Candidate-example evaluations | History records scanned |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Cumulative history | 0/4 | 4/4 | 24 | 64 | 16 |
| 0 | Static history | 0/4 | 4/4 | 24 | 64 | 16 |
| 0 | History withheld | 0/4 | 0/4 | 16 | 64 | 0 |
| 1 | Cumulative history | 4/4 | 0/4 | 8 | 32 | 48 |
| 1 | Static history | 0/4 | 4/4 | 24 | 64 | 16 |
| 1 | History withheld | 0/4 | 0/4 | 16 | 64 | 0 |
| 2 | Cumulative history | 4/4 | 0/4 | 8 | 32 | 64 |
| 2 | Static history | 0/4 | 4/4 | 24 | 64 | 16 |
| 2 | History withheld | 0/4 | 0/4 | 16 | 64 | 0 |

The history arms began identically and chose the same non-target pair in
generation 0. After the scored generation-zero outcomes were retained,
cumulative history selected the target on all four generation-one and all
four generation-two tasks. Static history selected it on none. The cumulative
history bank grew from four seed records to 12 after generation 0, 16 after
generation 1, and 20 after generation 2. This is direct evidence that newly
retained same-profile outcomes changed later pre-enumeration pair selection
in this fixed library.

Cumulative history used 128 candidate-example evaluations across all three
generations, versus 192 for static history and 192 for history withheld. Its
pair evaluations totaled 40, versus 72 for static history and 48 for history
withheld. This reduced search work while preserving the same perfect
qualification and held-out score.

## Lifecycle cost

| Arm | Accounted CPU seconds | Accounted wall seconds |
| --- | ---: | ---: |
| Cumulative history | 5.167 | 4.326 |
| Static history | 5.099 | 4.234 |
| History withheld | 5.104 | 4.234 |

The lifecycle ledger includes equal thirds of shared source-material,
seed-roster, seed-runner, and seed-bank scoring costs, plus roster generation,
all isolated target-runner launches, scoring, orchestration, and cumulative
history extension. Primitive program authoring cost is unavailable, so this
is not a full-lifetime cost result. Despite the candidate-work reduction,
cumulative history cost about 1.3% more CPU than static history and about
2.2% more wall time. The pilot demonstrates selection change and lower search
work, not a lifecycle efficiency gain.

## Limits and next evidence

This cycle used one two-pair library, one exact task profile, four matched
tasks per arm per generation, and an experimenter-precommitted target pair.
The three primitive procedures were externally supplied. All arms were
already perfect on the held-out set, so no competence gain was measured.
The result does not establish transfer to a different library or profile,
autonomous source discovery, broad grammar irreducibility, resident-memory
learning, or model learning.

The next confirmatory cycle should preserve this matched starting-history
design on a fresh independently qualified pair library or target profile.
It should retain the history-withheld exhaustive control and separate
qualification from held-out scoring, meter all source and search costs, and
count null selection and lifecycle results as valid outcomes.

The public signed summary and source-cost records are in the
[evidence directory](evidence/native_text_pair_cumulative_cycle_v7_summary.json).
The canonical summary digest is
`sha256:283fc0fc8d979ca46accae1534ba682cb3960a5f12f35d6aa1bdd3ba19f890c8`.
Private task data, answer keys, raw responses, and signing secrets remain
outside the repository.
