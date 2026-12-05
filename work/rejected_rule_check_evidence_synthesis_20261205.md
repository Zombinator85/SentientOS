# Rejected-rule check: current evidence and next experiment

## What has been measured

The direct rejected-affine-rule check is the sentence in `REJECTED_AFFINE_GUESS_CHECK` in `sentientos/resident_developmental_cognition.py`. The paired `vector_check_omitted` and `vector_check_present` conditions are intended to preserve the selected history and change the instruction only.

- The [five-pair outcome summary](../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_five_pair_answered_confidence_summary_20261201.json) reports 60 probes per arm. Control had 18 correct, 41 other errors, and no abstentions; treatment had 1 correct, 46 other errors, and 11 abstentions. The [counterbalanced recurrence summary](../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_five_pair_descriptive_counterbalance_20261201.json) reports one exact rejected-rule recurrence in control and two in treatment. Only one of the five control tasks met the preregistered recurrence-opportunity gate, so the recurrence comparison has a very small denominator.
- The separate [six-pair v1 follow-up](../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_v1_followup_six_pair_descriptive_summary_20261202.json) reports 72 probes per arm: control had 8 correct, 41 other errors, and 23 abstentions; treatment had 5 correct, 44 other errors, and 23 abstentions. Neither arm repeated the rejected rule, and no control task met the recurrence-opportunity gate. This cohort cannot estimate prevention of that error.
- The [frozen single-pair terminal record](../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_pair_terminal_status_20261201.json) reports 0/12 correct in both arms because both abstained on every probe.
- The [Dec. 1 negative-guidance pair](../artifacts/experiments/negative-guidance-rulecheck-20261201-seed768250526/result_summary.md) changed whether incorrect history examples were retained; it did not isolate the direct check sentence. Both arms scored 0/12 under a shared response-verification instruction.

These are separate descriptive cohorts with different task seeds and, in some cases, response contracts. Do not pool their counts. Across them, the direct check has not demonstrated an accuracy benefit or a reliable reduction in repeated rejected rules. The first cohort's treatment was substantially worse on accuracy and coverage; the later cohort had no recurrence events to prevent.

## Engineering posture

Keep the direct sentence in experimental ablations. Do not enable it as a general resident instruction on this evidence. The ordinary prompt already labels prior incorrect examples as errors and tells the model not to treat them as positive evidence; the direct comparison sentence remains an optional argument to the prompt builder.

## Next useful experiment

Before spending another GPU window, freeze a fresh, counterbalanced cohort in which the predeclared task stratum is chosen from prior observed rule-recurrence cases. Keep history, probes, model, generation settings, and response-v2 schema identical between arms; change only the direct check sentence. Use new task commitments and disjoint probes. Admit all tasks before inference, never select or replace a task based on the new control response, and retain every attempted slot. Report exact correctness, abstention, and exact rejected-rule recurrence separately. If the control arm again produces no recurrence opportunities, report that as inconclusive for prevention rather than as a successful intervention.

This is a proposed next study, not a frozen protocol or a model result. No GPU inference or production change was performed for this note.
