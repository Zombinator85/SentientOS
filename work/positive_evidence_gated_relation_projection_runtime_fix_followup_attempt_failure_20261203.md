# Runtime-fix follow-up attempt failure

The new cohort registered in
[`positive_evidence_gated_relation_projection_alternate_support_runtime_fix_followup_plan_20261203.md`](positive_evidence_gated_relation_projection_alternate_support_runtime_fix_followup_plan_20261203.md)
is closed without a scorable pair. Its first one-shot attempt invoked the
local model, then the resident owner raised
`task_family_positive_example_fit_binding_invalid`. The arm and pair were
incomplete, no answer score was computed, and the runner stopped. The other
17 pairs were not run. There was no retry or replacement.

The first fix corrected the receipt output-digest format but did not correct a
second mismatch in the same binding check. The history projection stores its
governed prompt digest in the raw 64-character form emitted by
`digest_payload`; the diagnostic compared it with the resident helper's
`sha256:`-prefixed form. Inspection of private receipt metadata confirmed the
projection and request carry the same raw prompt digest. The diagnostic now
compares using the matching `digest_payload` representation and validates the
output digest in its raw receipt representation.

The response remains private and unscored. Ollama reported no loaded model
after the attempt and the GPU returned to idle. This cohort is closed; any
further inference needs a new frozen cohort and new task vectors.
