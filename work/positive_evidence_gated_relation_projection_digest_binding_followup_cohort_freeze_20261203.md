# Digest-binding follow-up cohort freeze — pre-inference amendment

This amendment binds the cohort registered in
[`positive_evidence_gated_relation_projection_alternate_support_digest_binding_followup_plan_20261203.md`](positive_evidence_gated_relation_projection_alternate_support_digest_binding_followup_plan_20261203.md).
The two earlier incomplete cohorts remain closed and neither attempted task
is reused.

- Candidate outcomes at freeze: 18 passed owner preflight, 10 were excluded
  before inference, and 20 later roster entries were not evaluated after the
  cohort was filled.
- Frozen cohort: 18 pairs with 12 fresh probes per arm.
- Full vectors: unique within this cohort and disjoint from all 215 previously
  observed unique vectors among 235 scanned same-family plans, including both
  closed cohorts.
- CPU runner checks: 18/18 passed; no model inference had started at freeze.
- Private cohort commitment:
  `sha256:30a06ef51f7a39cfabc4027e0cf72223e59e9dd64f5648dd1bedfc013b402cc7`.
- Private candidate-selection commitment:
  `sha256:8594be41e579b695fbecb175c2f9711cbbc9dc8d09ac2f4ce409c3ee416fbb13`.
- Private CPU execution-check commitment:
  `sha256:97d42e92ea631dc77e51dce520f7436d300a30e943021bbb5a7f5dd64a2080bd`.

Seeds, vectors, history identifiers, prompts, receipts, and raw preflight
artifacts remain private. The gate and scoring plan are unchanged. Inference
is one-shot, shadow-only, and non-authoritative.
