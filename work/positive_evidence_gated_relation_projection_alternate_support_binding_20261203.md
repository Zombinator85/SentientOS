# Alternate positive-support binding — pre-inference amendment

This amendment binds the private support set selected under
[`positive_evidence_gated_relation_projection_alternate_support_plan_20261203.md`](positive_evidence_gated_relation_projection_alternate_support_plan_20261203.md)
before any candidate task inference.

- Four source records met the preregistered selection criteria; the
  deterministic record-ID hash ordering selected one.
- The selected record contributes three score-verified positive examples on
  three distinct inputs, disjoint from the prior gate cohort's positive-input
  set.
- Private source-allowlist commitment:
  `sha256:55150e05367ab2346eff75e35ffd526be7fdc163dcb1beb4bb484a6e265b73df`.
- Positive-support commitment:
  `sha256:d64f6056ea3be31564dda4c80ce18fdae224af619d38d76d1ce2a4c0866b3018`.
- New task-commitment key commitment:
  `sha256:e25c7bef0e10a8c27ded5c27d97acab33f0529df50ba12423b79bfcd821ff680`.

At this amendment, the 48-candidate task roster is private and no candidate
has been passed to a model. Exact admitted task vectors and previews will be
frozen separately before inference. Record identifiers, example values,
relation parameters, and prompts remain private.
