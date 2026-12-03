# Input-copy guard cohort results — 3 December 2026

## Design and custody

This is the frozen 18-pair, matched-prompt experiment specified in
[`correct_subset_input_copy_guard_experiment_plan_20261203.md`](correct_subset_input_copy_guard_experiment_plan_20261203.md).
Both arms used the same retained history, task inputs, model, and response
contract. The treatment added only the instruction to derive and verify each
answer rather than copying an input, and to abstain if it could not verify.
The cohort commitment digest is
`sha256:61a2a3544a699237c6a35a4f5ab0b77a6f7ed6670cecac8f6eaa27d4b2744708`.

There were 18 admitted pairs. Seventeen produced complete, receipt-bound
scores; one attempted pair ended incomplete and unscorable. That attempt was
not retried or replaced. All 17 completed score receipts were independently
replayed before aggregation. Raw outputs remain in private experiment custody.

## Aggregate outcomes

Each scored arm had 204 probe slots (17 pairs × 12 probes).

| Outcome | Guard omitted | Guard present |
| --- | ---: | ---: |
| Correct | 53 | 60 |
| Incorrect | 118 | 133 |
| Abstained | 33 | 11 |
| Answered-only accuracy | 30.99% | 31.09% |
| Normalized answered-only Brier score | 0.6900 | 0.6891 |

The guard condition had a net gain of 7 correct slots, 15 additional wrong
answers, and 22 fewer abstentions. At the pair level, the correct-count
difference was positive in 3 pairs, negative in 1, and tied in 13 (range −5 to
9). For individual outcomes, 9 abstentions became correct and 13 became
incorrect; 5 previously correct answers became incorrect and 3 incorrect
answers became correct.

The predeclared wrong-answer-equals-input diagnostic counted one such slot in
each arm. Neither arm copied all twelve inputs in any scored pair. This
post-hoc pattern count does not indicate the model's private reasoning.

## Interpretation

The added instruction shifted the model toward answering. The net correct
gain was accompanied by more wrong answers, and the paired result was tied in
most tasks. These results are descriptive for this task family and this
registered model configuration. They do not establish learning, a general
improvement, or transfer to other task families.

The sanitized machine-readable aggregate is
[`correct_subset_input_copy_guard_cohort_summary_20261203.json`](correct_subset_input_copy_guard_cohort_summary_20261203.json).
