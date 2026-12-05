# Alternate positive-support binding correction — pre-inference amendment

This versioned amendment supersedes the operational allowlist digest in
[`positive_evidence_gated_relation_projection_alternate_support_binding_20261203.md`](positive_evidence_gated_relation_projection_alternate_support_binding_20261203.md).
The first allowlist attempt used a basis label the resident owner did not
accept. Its preflight stopped before any model call or candidate admission;
that private failure record is preserved.

The corrected allowlist preserves the owner-accepted source basis and
contains two records: the preregistered hash-selected alternate support
record, plus the original context record that contributes one rejected
example but no positive support. This preserves the paired prompt contract's
single rejected-example binding. The shadow gate evaluates only
`evaluator_correct: true` rows from the alternate support record.

- Alternate support: three score-verified examples on three distinct inputs,
  disjoint from the prior positive support set.
- Corrected private source-allowlist commitment:
  `sha256:d2635d4335526aabb3e7154f6698b77b6fa17cb3f183e707c89c13a842322377`.
- Alternate positive-support commitment:
  `sha256:d64f6056ea3be31564dda4c80ce18fdae224af619d38d76d1ce2a4c0866b3018`.
- Fresh task-commitment key commitment:
  `sha256:c19d78cff8a33613f28cefb124200234ff1d0b54af530df48f7d87f49e2bd3ef`.

This correction is still pre-inference. The new 48-candidate roster is
private, and no candidate task has been shown to Hermes. Exact admitted task
vectors and runner checks will be frozen before inference.
