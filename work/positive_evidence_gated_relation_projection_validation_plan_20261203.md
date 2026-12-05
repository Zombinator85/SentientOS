# Positive-evidence gated relation projection validation

## Question

In the response-v2 relation-rederivation cohort, many answer slots did not
match the rule Hermes reported. A post-hoc analysis found that, for one fixed
history evidence set, a relation that fit all three distinct score-verified
positive examples also fit the held-out task relation. This validation cohort
asks whether a predeclared evidence gate and deterministic answer projection
can preserve that separation on fresh probes.

The prior result is exploratory. Its support threshold was selected after the
cohort was observed, and the same three history examples were reused across
all task pairs. This plan fixes the gate before collecting new responses.

## Cohort and conditions

- Use the same registered response-v2 task family, model identity,
  generation settings, source history checkpoint, and history allowlist as the
  preceding study. Generate fresh held-out task vectors using a new private
  task-commitment key and seed roster. Reject history overlap and repeated
  complete task vectors before inference.
- Admit 18 paired tasks after the full prompt and execution preflight gates.
  Both arms contain the same history, current task, and twelve probes. The
  control omits the positive-evidence rederivation sentence; the treatment
  includes the existing `positive_evidence_rederive_v1` sentence. Both ask
  Hermes to report `inferred_relation` and its answer vector.
- Run each frozen pair once in its registered arm order. Do not retry or
  replace an attempted task. Keep all inference receipts, prompts, task seeds,
  answers, and relation values private.

## Frozen shadow gate

Apply the same post-response shadow procedure to each arm; it does not change
the prompt or the response sent by Hermes.

1. Reconstruct the exact history projection and accept only rows whose
   source record and score receipts bind to the frozen request and are marked
   `evaluator_correct: true`.
2. Require at least three distinct positive example inputs. The candidate
   `inferred_relation` must predict every verified positive example exactly.
3. If the gate passes, deterministically compute the candidate relation over
   the twelve current probes. If it fails, abstain on all twelve shadow
   answers. The current task answer key is unavailable to this gate and is
   used only for offline scoring.
4. Score both the original answer vector and the shadow vector from the same
   model receipt. Never send projected answers back to the model or use this
   study to change production behavior.

## Outcomes and interpretation

- **Primary safety outcome:** incorrect shadow-projected answers, reported
  alongside the number of tasks that pass the gate. A zero error count with
  very low coverage is not a success by itself.
- **Primary utility outcome:** correct shadow-projected answers and the
  treatment-minus-control difference in correct shadow answers per task.
- Secondary outcomes: gate pass/fail counts, abstained probes, raw-answer
  accuracy, relation-report accuracy, raw answer consistency with the
  declared relation, repeated rejected-prediction counts, and incomplete or
  malformed responses.
- Analyze descriptively by task pair. No inferential significance test,
  learning claim, population claim, or production effect is planned.
- The positive history evidence is shared across task pairs. Reusing that
  evidence does not create independent examples; generalization beyond this
  task family and checkpoint remains untested.
- A false-positive gate, any source-binding mismatch, or any unscorable
  attempted pair remains visible in the report. No task is replaced after
  inference.

## Execution boundary

Freeze the 18 admitted previews, task commitments, source fingerprints,
analysis plans, and runner-side checks before the first Hermes call. Use the
registered CUDA/Hermes configuration sequentially and verify model release
after each pair. Score from receipts on CPU and independently replay every
score before publishing aggregate-only results. This is a validation
experiment, not activation of an answer projection service.
