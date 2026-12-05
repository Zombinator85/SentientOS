# Runtime-fix follow-up cohort freeze — pre-inference amendment

This amendment binds the cohort registered in
[`positive_evidence_gated_relation_projection_alternate_support_runtime_fix_followup_plan_20261203.md`](positive_evidence_gated_relation_projection_alternate_support_runtime_fix_followup_plan_20261203.md).
The earlier incomplete cohort remains closed and is not reused.

- Candidate outcomes at freeze: 18 passed owner preflight, 12 were excluded
  before inference, and 18 later roster entries were not evaluated after the
  cohort was filled.
- Frozen cohort: 18 pairs with 12 fresh probes per arm.
- Full vectors: unique within this cohort and disjoint from all 197 previously
  observed unique vectors among 217 scanned same-family plans. This scan
  includes the closed cohort's attempted task.
- CPU runner checks: 18/18 passed; no model inference had started at freeze.
- Private cohort commitment:
  `sha256:b4f9a116913d8ce8fef16c001d1ceba57cfcfaa69696149397a6c5c99cd1b319`.
- Private candidate-selection commitment:
  `sha256:5bd73011da71f250d63e86608c69f6bd43670f8c82f1f6da10fa6d7676030736`.
- Private CPU execution-check commitment:
  `sha256:2ab2688d97cc0cdcfd6312351d8a5ae034b8663734ae0f2f3288a1057149d431`.

Seeds, vectors, history identifiers, prompts, receipts, and raw preflight
artifacts remain private. The fixed gate and scoring plan are unchanged.
Inference remains one-shot, shadow-only, and non-authoritative.
