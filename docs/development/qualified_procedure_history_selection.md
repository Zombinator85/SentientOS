# Qualified procedure history selection

## Mechanism

The experimental selector uses independently scored prior acquisition outcomes
to rank a frozen set of qualified procedure sources. Eligibility is bound to a
permission inventory. Outcome history is scoped to the same task profile and
procedure archive, and a source can be selected only if it is in the supplied
eligible set. Thin or empty history keeps the declared default.

The outcome ledger retains qualification failures and records feedback labels,
search work, elapsed time, and peak memory separately. The selector currently
ranks by qualification rate, pair evaluations, candidate-example evaluations,
and feedback labels; its own history scan and estimation work are counted in
`selection_work_units`.

## Evidence boundary

The CPU fixture tests exercise evidence binding, history scoping, default
fallback, and replay against the exact eligible set. They do not show that
retained history improves acquisition or lowers whole-lifecycle cost. The
mechanism does not write resident memory or grant execution authority.

A confirmatory acquisition-efficiency comparison needs identical code,
procedure libraries, eligible sources, and fresh evaluation tasks in both arms.
Only access to prior outcome records should differ. Independent scoring and
strategy-selection cost must be included. This document reports implementation
scope, not an empirical learning result.

## Confirmatory comparison protocol (planned, not run)

### Freeze and arms

Freeze the acquisition and selector revisions, procedure archive digest, task
profile digest, eligible source roster, permission inventory, task roster,
budgets, and scoring code before either arm sees evaluation feedback. Each
evaluation task must use a fresh recurrence context. Support, qualification,
and held-out inputs must be disjoint, and held-out answers must remain with an
independent scorer until acquisition and qualification decisions are complete.

Both arms use the same frozen code, archive, source roster, task profile,
feedback rules, search bounds, and qualification criteria. The history arm may
read only earlier independently scored outcome records bound to that exact
profile and archive. The no-history arm receives a verified empty history
inventory and follows the same selector's declared default. Both arms still
receive the evaluator feedback required for their current acquisition; only
retention and use of earlier outcome records differ.

Use matched sibling tasks with distinct contexts and disjoint probe values.
Complete both members of a pair before adding either outcome to later history.
For sequential waves, only independently scored completed outcomes from prior
waves may enter the history arm. Keep failed, abstained, and timed-out attempts
in the outcome inventory and denominator. Do not let one arm consume the
other arm's labels or results.

Before freezing, determine and publish the planned pair count and per-task
label and search limits from answer-free feasibility checks. Do not inspect
held-out answers or change sample size, budgets, source eligibility, or task
assignments after evaluation starts. If fresh-context eligibility or independent
custody cannot be established, preserve the preflight and do not run the
cohort.

### Measure selection and acquisition cost separately

For every task, report at least:

- Evaluator labels, candidate-example executions, pair evaluations, and
  primitive executions used for acquisition and qualification.
- Qualification status and independently scored held-out exact accuracy.
- Source-history records scanned, outcome receipts reverified, inventory
  verification, selection work units, selection elapsed time, and peak memory.
- Archive and outcome-history preparation costs, reported separately and
  included in any whole-lifecycle comparison.

Do not treat `selection_work_units` as elapsed time. Keep counts, wall time,
and memory as separate measures. Report failures and abstentions at the
predeclared budget rather than excluding them from cost summaries.

### Analysis and claim limits

Report every matched pair's treatment-minus-control cost and held-out score,
the per-arm qualification rates, and totals for each cost dimension. Treat
uncompleted pairs as outcomes, not missing data. Any efficiency claim requires
lower acquisition cost in the history arm while preserving independently
scored qualification and held-out performance. State the observed cohort size
and limitations; one synthetic task family cannot establish population-wide
benefit or general cognition.

This protocol is preparation only. No new cohort has been frozen or run, no
independent score is reported here, and the fixture results above are not
evidence that retained history improves acquisition.

See the [qualified procedure workbench overview](qualified_procedure_workbench.md)
for the surrounding experimental components.
