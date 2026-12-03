# Alternate-support validation attempt failure

The frozen cohort in
[`positive_evidence_gated_relation_projection_alternate_support_cohort_freeze_20261203.md`](positive_evidence_gated_relation_projection_alternate_support_cohort_freeze_20261203.md)
did not produce a scorable pair. The first one-shot attempt invoked the local
model, then the resident owner raised
`task_family_positive_example_fit_binding_invalid` while attaching the new
positive-support diagnostic to the response. The arm and pair were therefore
incomplete and no answer score was computed. The runner stopped immediately;
the remaining pairs were not run, and the attempt was not retried or replaced.

The failure was in digest-format validation, not in Hermes's answer. The
receipt producer stores `output_digest` as 64 lowercase hexadecimal
characters. The newly activated relation-fit path incorrectly required a
`sha256:` prefix. The resident check now validates the format the receipt
actually uses. The raw receipt and any response text remain private.

After the failed attempt, Ollama reported no loaded model, GPU utilization was
0%, and only baseline device memory remained. This cohort is closed and has no
behavioral result. Any follow-up inference requires a newly frozen cohort;
this attempt and its task will not be repeated.
