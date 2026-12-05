# Alternate-support relation-check follow-up results

This report covers the fresh follow-up cohort frozen in
[`positive_evidence_gated_relation_projection_digest_binding_followup_cohort_freeze_20261203.md`](positive_evidence_gated_relation_projection_digest_binding_followup_cohort_freeze_20261203.md).
The two earlier one-shot attempts are documented separately and are not
included in these results.

## Raw model answers

The control omitted the positive-evidence rederivation instruction. The
treatment included it. Each arm returned a relation report for all 18 tasks.
Across 216 probes per arm:

| Outcome | Control | Instruction present |
| --- | ---: | ---: |
| Correct | 97 | 86 |
| Other error | 97 | 108 |
| Abstained | 22 | 22 |
| Repeated rejected prediction | 0 | 0 |

The instruction arm had 11 fewer correct probes overall. The paired
treatment-minus-control correct-count distribution was −12 probes in one
pair, unchanged in 16 pairs, and +1 in one pair. It did not reduce repeated
rejected predictions; there were none in either arm, so this cohort had no
observed repetition to prevent.

## Alternate-support fit and shadow gate

The shared positive history contained three score-verified examples on three
distinct inputs. Independent CPU replay found that the model-reported relation
fit all three examples in 14/18 control responses and 13/18 instruction
responses; the other responses fit none of the three.

Applying the frozen shadow gate produced:

| Shadow-gate outcome | Control | Instruction present |
| --- | ---: | ---: |
| Tasks passed | 14/18 | 13/18 |
| Probes answered | 168/216 | 156/216 |
| Correct projected probes | 168 | 156 |
| Incorrect projected probes | 0 | 0 |
| Probes withheld after gate failure | 48 | 60 |

The instruction arm answered 12 fewer probes through the gate. Its
treatment-minus-control projected-correct distribution was −12 in one pair
and zero in 17. Gate transitions were pass-to-pass in 13 pairs,
control-pass-to-treatment-fail in one, and fail-to-fail in four; there were no
control-fail-to-treatment-pass transitions.

## Replay and limits

All 18 pair scores independently replayed on CPU. All 18 pair attempts
completed, with no retry or replacement. Ollama reported no model loaded after
each pair, and the GPU was idle after the cohort.

The owner-computed relation-fit value was not retained in the cycle's saved
JSON or JSONL artifacts. The relation-fit counts above were independently
recomputed from the score-bound history rows and invocation receipts; they
are not presented as a persisted owner diagnostic.

This is a descriptive result for 18 fresh task pairs from one source
checkpoint and one alternate support set. No inferential test was planned.
The results do not establish a population effect, causality, learning, or
production readiness. The gate remained shadow-only and was not activated in
the resident runtime.

The sanitized machine-readable summary is
[`positive_evidence_gated_relation_projection_alternate_support_followup_summary_20261203.json`](positive_evidence_gated_relation_projection_alternate_support_followup_summary_20261203.json).

## Probe range coverage

The 216 frozen probe slots covered 70 inputs below, 111 within, and 35 above the three-example support range. The shadow gate projected 168 control slots (52 below, 90 within, 26 above) and 156 instruction-present slots (46 below, 88 within, 22 above). The saved aggregate scored all 324 projected slots correct. The range audit reports coverage by region; it does not provide a separate correctness table for each region.

The CPU audit reads the frozen task plans by their stored digests. The current checkout does not reproduce the older v4 preflight source fingerprints, so the audit did not rebuild prompts. Its sanitized, digest-bound counts are in [`positive_evidence_gated_relation_projection_alternate_support_range_audit_20261203.json`](positive_evidence_gated_relation_projection_alternate_support_range_audit_20261203.json). The audit is descriptive and does not establish that a relation matching finite support applies outside that support range; see [`positive_evidence_gate_applicability_boundary_20261204.md`](positive_evidence_gate_applicability_boundary_20261204.md).
