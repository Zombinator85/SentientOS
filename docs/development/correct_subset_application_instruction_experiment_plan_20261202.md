# Correct-subset application instruction: experiment plan

## Question

When SentientOS retrieves a score-derived `task_correct_subset` affine
hypothesis that matches the task's rule, does an explicit instruction to apply
that relation to every probe improve Hermes's answers over the current
hypothesis-present prompt?

This follows the 18-pair independent-key cohort. Retrieval and oracle alignment
were present in all 18 tasks, but correct-count differences were concentrated
in two positive tasks and one negative task. The next intervention should target
rule application rather than retrieval. The current cohort's fixed task-family
mapping makes it a mechanism probe, not a test of learning arbitrary mappings.

## Conditions

- **Current-prompt control:** same selected history and retrieved hypothesis,
  using the current wording and response contract.
- **Application-instruction treatment:** identical prompt inputs, history,
  hypothesis, model settings, and response contract, with only one added
  instruction: apply the candidate relation independently to each probe, check
  the arithmetic, then emit the requested answer vector.

Do not include a correct answer, oracle parameters, probe-specific outputs, or
new demonstrations in the treatment. Keep the hypothesis explicitly
provisional and preserve abstention as an allowed answer.

## Pairing and admission

- Use a new task-commitment key and fresh task instances; do not pool with prior
  cohorts.
- Use the same retained history record set and the same 12-probe task family.
- Bind both prompts to identical probes, model identity, generation settings,
  owner prompt budget, and response contract. Randomize arm order per pair.
- Before inference, reconstruct and verify both prompts, confirm the only
  intended difference is the application instruction, check prompt-budget
  headroom, and rerun the recursive history/probe overlap audit.
- Target 18 valid task pairs. Record every preflight exclusion and every
  post-inference unscorable pair; never silently replace an inferred pair.
- Run Hermes sequentially. Release the model after each pair and verify the
  local-model process/GPU state before starting the next pair.

## Outcomes

- **Primary:** correct answers per 12 probe slots, with abstentions not counted
  as correct. Report paired task-level differences and the full outcome
  transition table.
- **Secondary:** incorrect and abstained counts, answered-only correctness,
  confidence Brier score, and response-contract failures.
- Keep retrieval validity, hypothesis/oracle alignment, answer correctness,
  answerability, calibration, and learning claims separate. Report each task
  pair as well as aggregate totals; do not infer improvement from a pooled gain
  concentrated in a few tasks.

## Decision rule

Treat this as a descriptive mechanism check. Keep the application instruction
experimental until effects are directionally consistent across task instances
and a separate task family or variable-mapping cohort replicates them. If the
prompt check shows no exact one-field difference or exceeds the frozen budget,
do not run inference; revise and preregister a new protocol version first.
