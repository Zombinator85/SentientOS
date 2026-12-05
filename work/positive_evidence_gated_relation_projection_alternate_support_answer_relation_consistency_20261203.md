# Answer-to-relation consistency appendix

This CPU-only appendix extends the preregistered raw answer-consistency
outcome in
[`positive_evidence_gated_relation_projection_alternate_support_followup_results_20261203.md`](positive_evidence_gated_relation_projection_alternate_support_followup_results_20261203.md).
It compares each answer slot with the model's reported relation for that
probe. No raw response or relation value is published.

On tasks where the reported relation passed the three-example support gate,
the relation projection was correct on every probe. The raw answer vector
matched that relation on 97/168 control probes (57.7%) and 86/156 instruction
probes (55.1%). Every match was a correct answer. The remaining 71 control
slots and 70 instruction slots were wrong raw answers that disagreed with the
model's own reported relation.

All raw correct answers in this cohort occurred on gate-passed tasks. The
gate-failed tasks had zero correct raw probes in either arm; shadow abstention
would have withheld those errors and abstentions. Across the passing tasks,
the fixed shadow projection would have converted 71 control and 70 instruction
answer slots to correct values, with zero incorrect projected slots.

These are descriptive, task-conditional counts. The instruction did not
improve answer-to-relation consistency in this cohort. The result shows that
for this model and task set, a reported relation that fits retained examples
can still disagree with many entries in the answer vector. It does not
establish a general cognition mechanism or production safety.

The sanitized machine-readable appendix is
[`positive_evidence_gated_relation_projection_alternate_support_answer_relation_consistency_summary_20261203.json`](positive_evidence_gated_relation_projection_alternate_support_answer_relation_consistency_summary_20261203.json).
