# Gated relation projection with alternate positive support

## Question

The first fresh-probe validation reused one three-point positive history set.
The gate passed 10/18 control tasks and 8/18 treatment tasks, and every
projected answer was correct, but that does not show the gate works with
different positive evidence. This cohort repeats the frozen gate with an
alternate, input-disjoint support record from the same task family.

## Private support selection

Before any candidate task is generated, enumerate the source history records
using the same compact task-family projection and active model identity as
the resident owner. Admit a support record only if:

1. it contains at least three distinct inputs from examples marked
   `evaluator_correct: true` in the source record;
2. all those positive examples agree on one exact integer-affine relation;
3. its positive-example inputs are disjoint from the support inputs used in
   the prior gated-projection validation.

Sort eligible record IDs by SHA-256 digest and select the first record. Bind
that exact record and digest into a new private historical-record allowlist.
Use the one-record allowlist unchanged across all tasks and both prompt arms.
Publish only its allowlist commitment and aggregate support counts, never the
record ID, examples, relation, or inputs.

## Cohort and shadow gate

- Use the same response-v2 task family, model identity, source history
  checkpoint, generation settings, and twelve-probe task shape as the prior
  validation, with a new task-commitment key and seed roster. Reject any
  full-vector overlap with history or prior same-family task plans.
- Admit 18 paired tasks after owner reconstruction and runner checks. The
  control omits the positive-evidence rederivation sentence; the treatment
  includes `positive_evidence_rederive_v1`. Both request the answer vector
  and `inferred_relation`.
- Run each frozen pair once in registered arm order. No retry or replacement
  follows an attempted task.
- Apply the already-fixed shadow gate to both responses: require at least
  three distinct verified positive inputs and exact fit to every positive
  example; project the reported relation over the twelve task probes only on
  a pass, otherwise abstain on all twelve. The current task answer key is
  used only for scoring.
- The new resident relation-fit diagnostic may be collected as a separate
  source-bound observation. It must not influence the response, gate, or
  score; the frozen gate remains the rule above.

## Outcomes and limits

- Primary safety outcome: incorrect projected slots among gate-passed
  responses, alongside gate pass rate and answer coverage.
- Primary utility outcome: correct projected probes and task-paired
  treatment-minus-control differences.
- Secondary outcomes: raw answer accuracy, relation reports and their fit to
  the alternate positive support, raw answer consistency, abstentions,
  repeated rejected predictions, and malformed/incomplete responses.
- Report descriptively. No population, causal, learning, or production
  claim is planned. The alternate record is independent of the prior
  support inputs, but still belongs to the same source checkpoint and task
  family.
- Keep all raw data private; score and independently replay receipts on CPU.
  Do not activate answer projection in the resident or production runtime.
