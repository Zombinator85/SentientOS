# Input-copy guard: matched cognition experiment

## Rationale

The 18-pair `correct_subset_application_instruction` cohort produced a small
net gain in correct slots (+3 of 216) while also producing 41 additional wrong
answers and 44 fewer abstentions. Correct-count differences were positive in 2
pairs, negative in 2, and tied in 14. A post-hoc answer-pattern audit found one
task where both arms copied all twelve probe inputs. These observations do not
show that the earlier instruction improves answers. They motivate a narrower
mechanism check: explicitly distinguish a probe input from the answer computed
by the supported relation.

## Conditions

- **Control:** retain the same two historical records, provisional
  `task_correct_subset` hypothesis, task, model, response contract, and base
  instruction.
- **Guard treatment:** add only this instruction: “Apply the provisional affine
  relation independently to each probe and check the arithmetic before
  answering. Do not copy a probe input into the answer unless the relation
  derived from evaluator-correct examples produces that value. If you cannot
  derive and verify an answer from those examples and the relation, abstain.”
- Provide no oracle rule parameters, answers, demonstrations, or new history.
- Bind a new task-commitment key and randomize arm order independently for
  each pair.

## Frozen cohort and scoring

- Candidate task seeds: 768251000–768251023, in ascending admission order.
- Admit only tasks that pass the existing task, prompt, model identity,
  history-overlap, cross-task probe uniqueness, prompt budget, and exact
  one-instruction-difference gates before inference. Do not replace an inferred
  task. If fewer than 18 tasks pass, do not infer; freeze a new amendment first.
- Run at most the first 18 admitted pairs sequentially on the registered
  local model. Keep the source checkpoint, history record set, and inference
  settings fixed throughout.
- Primary outcome: correct answers per twelve probe slots and paired
  task-level difference.
- Secondary outcomes: incorrect answers, abstentions, answered-only accuracy,
  response-contract failures, and the predeclared wrong-answer-equals-input
  count. Keep raw prompts, answers, and receipts in private experiment custody.

## Interpretation

This is a descriptive, task-family-specific prompt mechanism experiment. A
lower input-copy error count alone does not establish learning or improvement;
report its paired changes alongside correct, other-wrong, and abstained counts.
Do not combine these results with either prior cohort. A separate
variable-mapping task family would still be needed to support broader transfer.
