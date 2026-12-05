# Positive-evidence projection: applicability boundary

## Evidence incorporated

The 3 December alternate-support cohort tested the frozen gate on a second,
input-disjoint support record in the same integer-affine task family. Its 216
task probe slots covered 70 inputs below, 111 within, and 35 above the support
range. The gate projected 168 control and 156 treatment slots; the saved
aggregate scored all 324 projected slots correct. This is useful evidence for
that task family and checkpoint. The canonical sanitized cohort report and
range audit are linked from the construction branch work directory.

## What the gate establishes

The frozen gate admits a reported relation when at least three distinct
positive history inputs are available and the relation fits every verified
positive example. It then projects the relation over the current probe vector.
It does not inspect the current task's answer key or independently establish
that the relation still applies to that task.

For any finite support set, a shifted or piecewise task can agree with an
affine rule on every support point and diverge beyond a change point. The
candidate relation still passes the support-fit gate, while its projection is
wrong on the changed region. The v4 cohort does not test that case: all tasks
were generated as members of the same stationary integer-affine family.

An exact task-family ID helps keep unrelated history out of retrieval, but the
label alone cannot detect an unmodeled regime change within a broad family.
Therefore, the v4 zero-error count is scoped to its declared generator and
source checkpoint; it is not a general safety guarantee for projection.

## Next falsification study

The detailed follow-up is specified in
[`positive_evidence_current_task_applicability_falsification_design_20261204.md`](positive_evidence_current_task_applicability_falsification_design_20261204.md).
It distinguishes detectable shifts, where task-local anchors cross the
change point, from anchor-invisible shifts, where held-out queries cross it
but all available evidence remains in the original regime. The latter is a
required blind-spot condition, not an implementation defect the gate can
resolve without additional evidence.

Keep this separate from the completed v4 cohort and test three controlled
conditions with aggregate-only reporting:

1. **Stable positive control:** same-family tasks whose generator keeps the
   support relation throughout the probe range.
2. **Support/query shift:** task probes cross a predeclared change point while
   every retained support example remains on the original side. Measure
   whether a current-evidence applicability check blocks projection. If the
   model reports a relation that fits the original support, the existing
   support-fit-only rule will pass it and expose that rule's limit.
3. **Insufficient or conflicting support:** fewer than three distinct positive
   inputs, or enough verified inputs that no single relation fits all of them.
   The gate should fail and withhold every projected slot.

Score any failure as a possible false-positive gate, not an answer-format
problem. Preserve raw model outputs privately, never send projected answers
back to the model, and keep answer keys unavailable to the gate. Report raw
accuracy, gate coverage, projected correctness by probe region, and paired
differences separately. Do not pool these cases with the affine cohorts or
claim that a passing gate learned a globally valid rule.

## Execution status

This note is a design boundary, not a completed experiment. No task vectors
were generated and no inference was performed. Before the next model window,
rebuild preflights against the current source and freeze the task-family
definitions, support allowlists, change-point regions, scoring script, and
source fingerprints. The current checkout does not reproduce the older v4
preflight source fingerprints, so the v4 range analysis read the frozen task
plans by digest and did not rebuild its prompts.
