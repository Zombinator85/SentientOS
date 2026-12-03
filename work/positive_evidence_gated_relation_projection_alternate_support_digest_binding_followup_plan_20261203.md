# Digest-binding follow-up cohort — pre-inference plan

This is a new cohort after the two closed one-shot attempts recorded in
[`positive_evidence_gated_relation_projection_alternate_support_attempt_failure_20261203.md`](positive_evidence_gated_relation_projection_alternate_support_attempt_failure_20261203.md)
and
[`positive_evidence_gated_relation_projection_runtime_fix_followup_attempt_failure_20261203.md`](positive_evidence_gated_relation_projection_runtime_fix_followup_attempt_failure_20261203.md).
Neither attempted task will be reused, and neither response will be scored.

The resident relation-fit diagnostic now compares both governed prompt and
receipt output digests using the raw 64-character lowercase hexadecimal
representation emitted by their producers. The prompt projection and request
must bind to the same exact prompt; the output digest must bind to the
governed invocation receipt.

## Procedure

- Use a new private task-commitment key, seed roster, arm-order assignments,
  and task vectors. Keep the same source checkpoint, model identity,
  alternate-positive support allowlist, response-v2 task family,
  generation configuration, paired instruction contrast, and fixed shadow
  gate.
- Examine candidates in committed roster order. Reject any candidate that
  fails owner preflight or has a full probe vector overlapping a prior
  same-family plan, including either closed cohort. Continue until 18 eligible
  pairs are frozen or the roster is exhausted.
- Run the CPU owner checks over the frozen cohort before inference. Publish
  sanitized cohort and check commitments before model use.
- Run each pair once in registered arm order. Any incomplete attempt closes
  the cohort; no retry or replacement follows an attempted task.
- Record the owner-computed positive-relation fit as a source-bound diagnostic
  only. Keep the unchanged gate: at least three distinct verified positive
  inputs and exact fit to all verified positive examples are required to
  project; otherwise shadow-abstain on every probe. The current answer key is
  scoring-only.
- Score and independently replay receipts on CPU. Keep raw prompts, outputs,
  task seeds, history identifiers, input vectors, relations, and receipts
  private. The study is descriptive, shadow-only, and non-authoritative.

The two earlier incomplete attempts establish no behavioral result. This
cohort can establish only descriptive outcomes on its fresh frozen tasks; no
population, causal, learning, or production claim is planned.
