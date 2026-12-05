# Positive-evidence relation rederivation cohort results — 3 December 2026

## Design and custody

This report records the frozen response-v2 cohort in
[`positive_evidence_relation_rederivation_experiment_plan_20261203.md`](positive_evidence_relation_rederivation_experiment_plan_20261203.md).
Both arms used the same retained history, model configuration, task, and twelve
held-out probes. The treatment added only the registered
`positive_evidence_rederive_v1` instruction. The response contract required a
model-declared relation in both arms.

All 18 admitted pairs completed. Each pair ran once in its frozen arm order;
none was retried or replaced. Ollama released the model after every pair. All
36 receipts were scored from the private answer key, and every score report
was independently replayed against its receipts and frozen plan before
aggregation. Probe values, answers, prompts, relation parameters, raw
receipts, per-task scores, and candidate seeds remain in private custody.

The published bindings are the pre-inference cohort commitment
`sha256:37ae819c52977fe166dc4d423f61b763aaaa5ced11dcafa360ad58a301f2ac33`
and execution-check commitment
`sha256:31a2faed85d777d8da380255aabde1dd132cf57694abd7e7ebc312404c137367`.

## Aggregate outcomes

Each arm had 216 probe slots (18 pairs × 12 probes).

| Outcome | Check omitted | Positive-evidence check |
| --- | ---: | ---: |
| Correct | 62 | 51 |
| Repeated rejected prediction | 25 | 25 |
| Other incorrect answer | 129 | 140 |
| Abstained | 0 | 0 |

The treatment arm had 11 fewer correct answers across the 216 probes, with
the same number of repeated rejected predictions and 11 more other errors.
At the pair level, the treatment-minus-control difference in correct answers
was −11 in one pair, −1 in one, 0 in fifteen, and +1 in one. The aggregate
decline was concentrated in one pair; most pairs tied. There were no
abstentions in either arm.

## Relation reporting and answer consistency

The evaluator-correct relation was reported in 12 of 18 control responses and
11 of 18 treatment responses. A different relation was reported in the other
6 control and 7 treatment responses; neither arm omitted the relation.

| Model-declared relation outcome | Check omitted | Positive-evidence check |
| --- | ---: | ---: |
| Matches evaluator | 12 | 11 |
| Different from evaluator | 6 | 7 |
| Missing | 0 | 0 |

The model's answer vector matched its own declared relation on 73 of 216
control probes and 64 of 216 treatment probes. This measures consistency
between two parts of the returned response; it does not reveal private
reasoning. The treatment instruction did not improve either the measured
answer count or declared-relation accuracy in this cohort.

## Interpretation limits

These results are descriptive for one registered task family and model
configuration. Most task pairs had no change in correct count, and one pair
accounts for the large negative difference. Relation declarations are
observable response fields, not evidence of internal understanding. The
cohort does not establish learning, general transfer, or a production effect.
It grants no answer authority and changes no production behavior.

The sanitized machine-readable aggregate is
[`positive_evidence_relation_rederivation_cohort_summary_20261203.json`](positive_evidence_relation_rederivation_cohort_summary_20261203.json).

## Post-hoc relation reapplication

A separate offline counterfactual applied each recorded model-declared
relation to the same task inputs. This would yield 144 correct probes in the
control arm and 132 in the check arm, compared with 62 and 51 in the returned
answer lists. The projected answers were never sent to Hermes or used as an
observed intervention. See the
[post-hoc counterfactual report](positive_evidence_declared_relation_reapplication_counterfactual_20261203.md)
for the full counts and limits.

The post-hoc evidence-gated projection analysis and its strict limits are
reported separately in
[the gate counterfactual](positive_evidence_gated_relation_projection_counterfactual_20261203.md).
A fresh validation protocol with the threshold fixed before inference is
[preregistered here](positive_evidence_gated_relation_projection_validation_plan_20261203.md).
