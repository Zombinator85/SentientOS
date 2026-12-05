# Declared-relation reapplication counterfactual — 3 December 2026

This is a post-hoc offline analysis of the completed response-v2 cohort in
[`positive_evidence_relation_rederivation_cohort_results_20261203.md`](positive_evidence_relation_rederivation_cohort_results_20261203.md).
For each already-recorded response, the analysis applied the model's
`inferred_relation` to the same twelve task inputs and scored that projected
vector against the private evaluator key. It made no additional model calls,
did not send projected answers back to Hermes, and did not change the frozen
cohort.

| Answer source | Check omitted | Positive-evidence check |
| --- | ---: | ---: |
| Returned answer list: correct probes | 62 / 216 | 51 / 216 |
| Counterfactual relation projection: correct probes | 144 / 216 | 132 / 216 |
| Additional correct slots in this replay | 82 | 81 |
| Pairs where all 12 projected answers were correct | 12 / 18 | 11 / 18 |

The declared rule was evaluator-correct in the same 12 control pairs and 11
treatment pairs. Most of the gap was therefore between the reported rule and
the answer list generated alongside it. This post-hoc computation shows a
potentially useful architecture direction: validate a proposed rule against
score-verified positive history examples, then project answers from that rule
only when the evidence gate passes.

This is not an observed intervention effect. The analysis did not implement a
runtime validator, test a support threshold, or establish that retained
examples will be sufficient or applicable in other task families. The
projected answers still depended on the model's relation report; an incorrect
report would produce incorrect projections. Any evidence-gated projection
must be frozen and evaluated as a separate study before it is considered for
runtime use.

The sanitized machine-readable counts are in
[`positive_evidence_declared_relation_reapplication_counterfactual_20261203.json`](positive_evidence_declared_relation_reapplication_counterfactual_20261203.json).

A stricter shadow replay then required the declared relation to fit all
score-verified positive history examples, with at least three distinct input
values; failure withheld all twelve answers. It passed on 12/18 control tasks
and 11/18 treatment tasks, with no incorrect projected slots in this same
cohort. Because this gate was also defined post hoc on a repeated, fixed
history evidence set, it is exploratory. The result motivates the
[fresh validation plan](positive_evidence_gated_relation_projection_validation_plan_20261203.md).
