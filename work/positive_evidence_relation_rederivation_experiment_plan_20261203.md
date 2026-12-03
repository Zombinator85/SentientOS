# Positive-evidence relation rederivation cohort

## Question

The response-v1 input-copy guard reduced abstentions but added wrong answers,
and most answer vectors did not form one affine relation. A response-v2
relation field can show whether Hermes reports the target relation accurately
even when its individual answers are inconsistent. This fresh cohort tests
SentientOS's existing positive-evidence rederivation instruction with that
structured response contract.

## Conditions

- **Control:** response-v2 task, selected score-bound history, current task,
  12 held-out probes, model and generation settings, with no vector-check
  sentence.
- **Treatment:** the same context and response contract plus the registered
  `positive_evidence_rederive_v1` sentence: independently derive the relation
  from evaluator-correct examples, check every answer against the examples
  and current task, do not use patterns from prior errors as evidence, and
  recompute or abstain when support is insufficient.
- The model reports `inferred_relation` in both arms. A reported rule's
  agreement with the task oracle is scored offline and does not establish
  private reasoning.

## Frozen roster and scoring

- Use a new task-commitment key, a fresh seed roster, and fresh held-out task
  vectors. The source history allowlist is identical across every task and
  both arms. Reject any exact history overlap or repeated full task vector
  before inference.
- Require both owner-reconstructed prompts to use response-v2 and differ
  only by the positive-evidence check sentence. Use the source-bound maximum
  owner budget strictly below the source model's registered input cap. Freeze
  18 admitted pairs and execution checks before model
  inference; do not retry or replace attempted tasks.
- Primary endpoint: correct answers per twelve probes and the paired
  treatment-minus-control difference.
- Mechanism outcomes: correct/incorrect/abstained counts; relation reported,
  relation match with the private task oracle, and answer consistency with
  the reported relation; response failures; and repeated-rejected-rule
  counts. Publish aggregate counts and digest bindings only. Keep relation
  parameters, answers, probes, prompts, and raw receipts private.
- Independently replay completed scores from their receipts. Preserve
  incomplete attempts as unscorable.

## Interpretation limits

This is a descriptive experiment for one registered task family and model.
Relation reports do not establish internal reasoning; a single task family
does not establish general transfer or learning. Keep this cohort separate
from the response-v1 copy-guard result and the unrun relation-report plan.
The experiment does not grant answer authority or change production behavior.
