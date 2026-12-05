# Positive-evidence gated relation projection validation — 3 December 2026

## Design and custody

This is the fresh-probe validation specified by
[`positive_evidence_gated_relation_projection_validation_plan_20261203.md`](positive_evidence_gated_relation_projection_validation_plan_20261203.md).
It admitted 18 paired tasks with new commitment material and full probe
vectors not present in 171 prior task-family plans. The same score-verified
positive history evidence was used throughout; it contained three distinct
input values. Both response arms produced a relation and answer vector, and
the fixed gate was applied afterward in a shadow analysis.

All 18 pairs completed once. All 36 score reports were independently
replayed. Ollama released the model after every pair and was unloaded when
scoring began. No raw task inputs, answers, relation values, seeds, prompts,
or per-task scores are included here.

The frozen pre-inference cohort commitment is
`sha256:3aa921e82a0880d3abb1ea9cdfeb4b4dbd2646e2681294c666424352ab279c93`;
the execution-check commitment is
`sha256:e367ae5d8ad5681c2913a4f9bf49eca5191d385326d703e35f626a303cf77e64`.

## Raw model responses

Each arm had 216 probes (18 task pairs × 12 probes).

| Outcome | Check omitted | Positive-evidence check |
| --- | ---: | ---: |
| Correct | 22 | 22 |
| Repeated rejected prediction | 24 | 1 |
| Other incorrect answer | 170 | 193 |
| Abstained | 0 | 0 |

The instruction changed the kind of wrong answer without changing the correct
count: repeated rejected predictions fell by 23, while other errors rose by
23. Raw treatment-minus-control correct-count differences were −2 in one
pair, 0 in sixteen, and +2 in one. There were no raw abstentions.

## Frozen shadow gate

The gate required at least three distinct inputs among the retrieved,
score-verified positive examples and an exact fit of the declared relation to
every such example. It used no current-task answer key. A passing relation was
projected over the twelve task probes; a failing gate withheld all twelve
answers.

| Shadow outcome | Check omitted | Positive-evidence check |
| --- | ---: | ---: |
| Gate passed | 10 / 18 tasks | 8 / 18 tasks |
| Projected answers | 120 | 96 |
| Projected answers correct | 120 | 96 |
| Projected answers incorrect | 0 | 0 |
| Probes withheld after gate failure | 96 | 120 |

Across this cohort the gate produced no incorrect projected slots, with
coverage of 120/216 probes (55.6%) in control and 96/216 (44.4%) in treatment.
The gate passed in both arms for seven pairs, in neither arm for seven, only
in control for three, and only in treatment for one. The shadow
treatment-minus-control difference in correct projected answers was −12 in
three pairs, zero in fourteen, and +12 in one.

## Interpretation

Fresh probes reproduced the earlier gate's separation in this task family:
relations that fit the same three verified examples yielded correct
projections in this cohort, while failed gates abstained. This supports
continuing work on an evidence-gated projection as a bounded experimental
mechanism. It does not establish general safety: one fixed evidence set and
one task family were reused, and the gate has not been activated in runtime.

The prompt check again left the correct count unchanged. It reduced the
specific rejected-rule error count but replaced those errors with other wrong
answers. The lower treatment gate coverage also shows that verbal feedback
can change whether the shadow mechanism has usable support without improving
the answer count.

These are descriptive results, not a population or learning claim. Projected
answers were computed offline after the model calls; they were not sent to
Hermes or used by production behavior. No inference test or production
activation was performed.

The aggregate-only machine-readable result is
[`positive_evidence_gated_relation_projection_validation_summary_20261203.json`](positive_evidence_gated_relation_projection_validation_summary_20261203.json).
