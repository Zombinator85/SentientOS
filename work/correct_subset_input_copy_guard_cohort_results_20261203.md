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

## Post-hoc answer-pattern audit

A receipt-replay extension compared answered vectors with integer-affine
relations without retaining relation parameters, probe values, or answers.
The 17 scored target tasks shared one evaluator relation. In the omitted arm,
one task's answered vector fit that evaluator relation, three had fewer than
three distinct answered inputs, and 13 fit no single integer-affine relation.
In the guard arm, one fit the evaluator relation, one fit a different
integer-affine relation, one had insufficient distinct answered inputs, and
14 fit no single integer-affine relation. These are answer-pattern
descriptions, not claims about private reasoning. The guard did not produce a
broad shift toward consistent rule application.

The versioned extension is
[`correct_subset_input_copy_guard_cohort_summary_v2_20261203.json`](correct_subset_input_copy_guard_cohort_summary_v2_20261203.json).

The post-hoc audit found one evaluator mapping across all 17 scored tasks.
Only one answer vector per arm fit that evaluator mapping. Most answer
vectors did not fit any single integer-affine relation, despite the stable
mapping across tasks. This points away from a simple repeated-wrong-rule
pattern, but it does not reveal the model's internal reasoning. The next
mechanism question is whether cognition can safely compute from retained,
verified positive examples when the relation's applicability to the current
task is established, and abstain when that gate fails.

## Follow-up completed — 3 December 2026

The registered response-v2 positive-evidence rederivation cohort has now been
run and scored. It did not improve the measured answer count: the check arm
had 51 correct probes versus 62 without the check, with no abstentions in
either arm. Relation reporting was correct in 11 of 18 treated pairs versus
12 of 18 controls. See the separate
[positive-evidence rederivation results](positive_evidence_relation_rederivation_cohort_results_20261203.md)
for the full aggregate and interpretation limits.
