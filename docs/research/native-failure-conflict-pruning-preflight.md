# Native Failure Conflict Pruning Preflight

## Question

Can a failed support execution justify skipping later, distinct native
compositions without removing a support-fitting candidate?

## Current mechanism

`propose_next_cycle_candidate` has an opt-in
`enable_failure_conflict_pruning` control. It is limited to text candidates
with the `double_conditional_rewrite` strategy. After a candidate fails, the
search examines a support example where the fixed final predicate, applied to
the state after the first rewrite, disagrees with that example's released
label. It then runs each later suffix on that same intermediate state. The
search skips a suffix composition only when the native interpreter confirms
that the suffix leaves the state unchanged. That unchanged state preserves
the same counterexample, so the composition cannot fit the released support.

The control checks future suffixes individually. A suffix that changes the
intermediate state remains eligible and can compensate for the apparent
failure. This is within-task conflict reuse; no conclusion or explanation is
transferred to another task. Extra work is reported separately as explanation
count, suffix applicability checks, pruned candidate count, and partial
operator applications. A separate cap bounds partial operator applications;
when the next complete explanation check would exceed the cap, explanation
checks stop and search continues without adding new exclusions. Already proven
no-op suffixes remain safe to skip. The option is disabled by default and
rejects non-text input.

## Synthetic preflight

On 12 synthetic support inputs over the full default candidate order, baseline
search evaluated 285 candidates and the opt-in search evaluated 211. It
derived 21 scoped explanations, checked 113 later suffixes, and skipped 74
distinct completions. Both returned the same first support-fitting candidate.
Every skipped completion was re-evaluated against all support inputs after
timing and failed support. Seven-trial median in-process CPU time over 500
repeats was 3.391 s for baseline and 2.547 s for the opt-in search.

The synthetic task was constructed around a representable target. These
measurements are a mechanism preflight only: task generation, process
isolation, qualification, held-out performance, and independent custody were
not measured. They do not establish developmental learning or transfer.

## Next evidence gate

Before a confirmatory cohort, bind this implementation in an experimental
runner path while leaving default search unchanged. Freeze a fresh matched
cohort and score through the existing independent oracle. Compare fail-fast
and explanation-enabled search under identical budgets. Include negative,
inapplicable, and compensating suffix cases, and account for explanation,
applicability, fallback, candidate execution, process, qualification, and
held-out costs.
