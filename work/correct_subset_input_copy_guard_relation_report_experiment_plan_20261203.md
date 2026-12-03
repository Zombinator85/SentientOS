# Relation-report follow-up: distinguish rule inference from application

## Rationale

The response-v1 input-copy-guard cohort found that a one-sentence
application reminder shifted answers away from abstention but did not make
most answer vectors coherent with one affine mapping. That response format
did not ask the model to declare its inferred relation, so the result could
not distinguish incorrect rule inference from failure to apply a correct
rule. This separate study uses the structured response-v2 relation field in
both arms. It does not reuse or pool the completed v1 cohort.

## Conditions

- **Control:** the response-v2 task with the same selected, score-bound
  history records, current task, 12 probes, model, generation settings, and
  base instruction.
- **Guard:** the same prompt and response contract plus only the
  `CORRECT_SUBSET_RULE_APPLICATION_INSTRUCTION` sentence. It directs the
  model to apply and check the provisional relation, avoid copying an input
  unless the relation produces that value, and abstain when unable to verify.
- Both arms request `inferred_relation` and an answer vector, making the
  relation report and answer contract constant across conditions. A reported
  relation remains a model report; its match with the task oracle is an
  offline diagnostic, not evidence of private reasoning.

## Frozen cohort and analysis

- Prepare a new commitment-key-bound roster with fresh task seeds and 12
  held-out probes per task. Use the existing history allowlist and reject any
  exact historical overlap or repeated complete task vector before inference.
- Require both prompts to be reconstructed from the resident owner and differ
  only by the guard sentence. Require the response-v2 contract in both arms.
- Admit 18 pairs only after every roster member has passed all pre-inference
  checks. Freeze the admitted roster and execution checks before the first
  model call. Do not retry or replace any attempted task.
- Primary endpoint: correct answers per 12 probes and the paired difference.
- Mechanism diagnostics: answer-outcome counts; whether a relation was
  reported; whether the report matches the private task oracle; and how many
  answers are consistent with the reported relation. Preserve counts only;
  keep raw prompts, relation values, answers, and receipts private.
- Independently replay every completed score from its receipts. An incomplete
  or malformed attempt remains unscorable, with no imputation.

## Interpretation

This is a descriptive, task-family-specific mechanism study. A model-reported
relation is not proof of internal reasoning, and relation matching does not
establish durable learning. Do not combine results with the response-v1
input-copy-guard cohort or infer transfer to other families. If Hermes reports
the correct relation but answers inconsistently, that supports testing a
verified computation aid. If it reports the wrong relation, the next question
is rule identification and applicability. No production behavior, answer
authority, or learning claim follows from this experiment.
