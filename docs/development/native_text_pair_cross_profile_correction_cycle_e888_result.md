# Native text-pair cross-profile correction cycle: e888 result

**Status:** completed, signed, CPU-only three-generation cycle. The custodian's
public summary signature and canonical digest were verified. The signed
aggregate reports independent held-out scoring. No task inputs or answer values
are included in the published summary.

## Design and scope

This cycle compared cumulative history, static history, and history withheld
under one fixed library setting. It used a fixed four-pair inventory, one target
profile, and four matched tasks per arm in each of three generations. The
cumulative and static arms exposed different history behavior to the selector,
while the withheld arm searched without history. The signed public summary
records the arm outcomes and matched selection comparison; private protocol
and task materials remain outside Git.

The custodian summary reports one target profile and one fixed pair inventory.
It is a bounded test of history-guided selection on this library, not evidence
of broad transfer, model learning, or recursive improvement.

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

The signed public summary, detached signature, and custodian public key are in
the [evidence directory](evidence/native_text_pair_cross_profile_correction_cycle_e888_summary.json).
The summary digest is
`sha256:43b72e7785d50047dd213a74d158b36d40be736d70b7548b5465e870bec6cf28`.
Its signature and canonical digest were verified against the included public
key. The summary records GPU, CUDA, and model inference as false.

The result is limited to one four-pair library, two behavior classes, one
target profile, and four tasks per arm per generation. It does not establish
broad transfer, autonomous source discovery, lower total acquisition cost,
model learning, or general recursive improvement. Private task packets, answer
keys, raw worker outputs, detailed score receipts, and signing secrets remain
outside the repository.
