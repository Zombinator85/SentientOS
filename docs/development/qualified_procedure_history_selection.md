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

See the [qualified procedure workbench overview](qualified_procedure_workbench.md)
for the surrounding experimental components.
