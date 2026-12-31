# Native text-pair cross-profile correction cycle: e888 result

**Status:** completed, signed, CPU-only three-generation cycle. The custodian's
public cycle summary signature and canonical digest were verified. Its signed
aggregate reports independent held-out scoring. The selector preflight and
source-history bank bindings were also verified. No task inputs or answer
values are included in the published summaries.

## Design and scope

This cycle compared cumulative history, static history, and history withheld
under one fixed library setting. It used a fixed four-pair inventory, one e888
target profile, and four matched tasks per arm in each of three generations.
The starting history bank came from a distinct profile and contained two
independently scored outcomes for each of the same four exact ordered-pair
revisions. The signed preflight binds that bank to the same source archive and
target pair inventory. The cycle's signed seed contains the same eight history
record digests.

## Exact-pair selector preflight

Before target-task execution, the signed preflight replayed the selector on the
fixed inventory. With history, it matched all eight records, scanned eight
outcomes, selected one of two search candidates, used four ordered-pair
evaluations, and charged 12 selector work units. Inventory construction used
nine units. With history withheld, it scanned no records, searched four
candidates with nine ordered-pair evaluations, used zero selector work units,
and charged the same nine inventory units. The preflight confirms exact
coverage and a changed pre-enumeration choice for this inventory; it does not
show better target-task performance or lifecycle savings.

The source bank's independent scoring receipt was signed and bound into the
history bundle. Its record says held-out answers were accessed by the trusted
scorer, while no answer values were recorded in the bundle. The selector
preflight itself accessed no target held-out answers and generated no target
tasks.

## Selection and task outcomes

Every arm qualified 4/4 tasks and scored 16/16 held-out items in every
generation (12/12 qualified and 48/48 held-out across the cycle).

| Generation | Arm | Target pair selected | Fallback tasks | Ordered-pair evaluations | Candidate-example evaluations | History records scanned |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Cumulative history | 0/4 | 4/4 | 52 | 128 | 32 |
| 0 | Static history | 0/4 | 4/4 | 52 | 128 | 32 |
| 0 | History withheld | 0/4 | 0/4 | 36 | 128 | 0 |
| 1 | Cumulative history | 4/4 | 0/4 | 16 | 32 | 96 |
| 1 | Static history | 0/4 | 4/4 | 52 | 128 | 32 |
| 1 | History withheld | 0/4 | 0/4 | 36 | 128 | 0 |
| 2 | Cumulative history | 4/4 | 0/4 | 16 | 32 | 112 |
| 2 | Static history | 0/4 | 4/4 | 52 | 128 | 32 |
| 2 | History withheld | 0/4 | 0/4 | 36 | 128 | 0 |

After generation-zero outcomes were retained, cumulative history selected the
target pair on all four matched tasks in both later generations. Static history
selected it on none. The signed summary records that selection changed on all
four matched tasks in each later generation. All arms retained the same
qualification and held-out scores, so this is a selection and search-work
result rather than a measured competence gain.

Across all generations, cumulative history used 192 candidate-example
evaluations, compared with 384 for both static history and history withheld.
It used 84 ordered-pair evaluations, compared with 156 for static history and
108 for history withheld. Cumulative history required four fallback tasks,
versus twelve for static history and none for history withheld.

## Accounted cycle costs

| Arm | Accounted CPU seconds | Accounted wall seconds |
| --- | ---: | ---: |
| Cumulative history | 5.036 | 4.318 |
| Static history | 5.178 | 4.413 |
| History withheld | 5.106 | 4.348 |

These are the signed summary's accounted cycle lifecycle totals, including
explicit equal allocations of measured shared costs. The summary does not claim
full lifetime cost: source task generation, source-bank scoring, key setup,
archive authoring, primitive authoring, and historical seed-bank creation costs
are unavailable. The small cycle-cost difference therefore does not establish
that the full acquisition process is cheaper.

## Evidence and limits

The [signed public cycle summary](evidence/native_text_pair_cross_profile_correction_cycle_e888_summary.json)
and [signed selector preflight](evidence/native_text_pair_cross_profile_correction_cycle_e888_selector_preflight.json)
are published with their detached signatures and custodian public keys. The
cycle-summary digest is
`sha256:43b72e7785d50047dd213a74d158b36d40be736d70b7548b5465e870bec6cf28`;
the selector-preflight digest is
`sha256:c6f17d8a2e86fc6c2f044f6005f4cd41522ca72eebe4d271d4aa2e9efbe9645c`.
Their signatures and canonical digests verify. The preflight binds the signed
history bundle and independently scored source receipt; raw bank and score
receipt contents remain in local custody.

This result is limited to one four-pair library, two behavior classes, one
target profile, and four tasks per arm per generation. It does not establish
broad transfer, autonomous source discovery, lower total acquisition cost,
model learning, or general recursive improvement. Private task packets, answer
keys, raw worker outputs, detailed score receipts, and signing secrets remain
outside the repository. The summary records GPU, CUDA, and model inference as
false.
