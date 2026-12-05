# Relation-report cohort preflight status — 3 December 2026

The response-v2 follow-up plan was committed as
[`correct_subset_input_copy_guard_relation_report_experiment_plan_20261203.md`](correct_subset_input_copy_guard_relation_report_experiment_plan_20261203.md),
but its first candidate did not pass the resident-owner preflight. The
response-v2 prompt preview reported two provisional hypotheses, while the
existing application-instruction preview contract requires exactly one. The
owner correctly rejected the mismatch. The check also confirmed the source
model identity and one-field prompt difference.

The first attempt at the default 24,000-character budget failed before a
preview was written. A second CPU-only preflight used the source's registered
28,672-character maximum and reached the exact-one-hypothesis gate. Neither
attempt invoked Hermes, allocated an inference slot, or used the GPU. No pair
was admitted and the cohort was not frozen. The response-v2 follow-up remains
unrun; the preview gate was not weakened.

The next protocol uses the existing positive-evidence rederivation
intervention, whose preview contract can retain multiple candidate records,
and starts from a fresh task roster. It will preserve the same distinction
between a reported rule and demonstrated answer application.
