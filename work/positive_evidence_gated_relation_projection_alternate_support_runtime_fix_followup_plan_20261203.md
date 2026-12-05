# Alternate-support runtime-fix follow-up — pre-inference plan

This plan follows the incomplete attempt documented in
[`positive_evidence_gated_relation_projection_alternate_support_attempt_failure_20261203.md`](positive_evidence_gated_relation_projection_alternate_support_attempt_failure_20261203.md).
That cohort is closed. Its attempted task will not be retried or replaced.

The resident relation-fit diagnostic now accepts the exact 64-character
lowercase hexadecimal `output_digest` emitted by the governed invocation
receipt. The follow-up uses a new private task-commitment key, candidate seed
roster, arm-order assignments, and task vectors. It does not reuse any task
from the closed cohort.

## Fixed procedure

- Preserve the same source checkpoint, active model identity, alternate
  positive-support allowlist, response-v2 task family, 12-probe task shape,
  generation settings, paired instruction contrast, and shadow gate.
- Examine candidates in the committed roster order. Reject candidates that
  fail owner preflight or whose full probe vector overlaps any prior
  same-family plan, including vectors in the closed cohort. Continue until 18
  eligible pairs are frozen or the roster is exhausted.
- Freeze the 18-pair cohort and run all owner runner checks on CPU before any
  model call. Publish sanitized counts and private commitments before
  inference.
- Run each frozen pair once in registered arm order. An incomplete attempt
  closes the cohort; no retry or replacement follows an attempted task.
- Record the source-bound positive-relation fit diagnostic as an observation
  only. The unchanged gate requires at least three distinct verified positive
  inputs and exact relation fit to every verified positive example; gate
  failure shadows an abstention on all probes. The current task answer key
  remains scoring-only.
- Score and independently replay receipts on CPU. Keep raw prompts, responses,
  seeds, identifiers, probe inputs, relations, and receipts private. The work
  remains shadow-only and non-authoritative.

This follow-up can establish only descriptive results for its frozen tasks.
It does not support population, causal, learning, or production claims.
