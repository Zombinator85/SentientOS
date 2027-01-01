# Native failure conflict pilot

This CPU only pilot compares the existing native primitive search with the
bounded `failure_conflict` search on a fresh matched text cohort. Both arms
receive the same released task examples and have no retained procedure library
or strategy history. The failure conflict arm uses the existing execution
semantics, released per candidate feedback, applicability checks, and bounded
partial operator applications.

The custodian freezes three generations of four tasks with depths 1, 2, 3,
and 3 in each generation. Acquisition and held out evaluation remain behind
the existing runner and independent scorer boundary. Private rosters and
answers stay custodian side. The public freeze binds an explicit empty
procedure archive and has no source close stage because this comparison uses
no learned source procedure.

The comparison must report qualification and held out performance alongside
candidate executions, candidate example evaluations, derived explanations,
applicability checks, pruned candidates, partial operator applications,
exact no-op cache entries, hits, misses, capacity bypasses and capacity,
process costs, and generation close costs. Cache hits reduce repeated exact
checks but do not erase the applicability-check work; cache misses and
capacity bypasses remain visible for validation. It must not treat pruning
alone as a computational saving. The pilot does not estimate cross task
transfer, query value, recursive improvement, or benefit from a retained
explanation library; those require separate matched experiments.

A positive result requires distinct unevaluated compositions to be removed
under sound applicability conditions, with qualification and held out
performance preserved and lower complete accounted cost. A null or negative
result is a valid outcome. The freeze and this protocol describe the
preregistered comparison; the completed cohort's answer-free outcome is
reported in [the pilot result](development/native_failure_conflict_pilot_result_20270101.md).

## Lifecycle entry point

The fixed pilot can be run through the same root-only lifecycle supervisor as
the other cognition cycles. Provision the WSL boundary first, then select a
new isolated run namespace and invoke:

```sh
SENTIENT_CYCLE_RUN_ID=failure-conflict-v3-<unique-id> \
  python -m tools.cognition_cycle_lifecycle_supervisor --run \
  --failure-conflict-pilot
```

The option uses this document's fixed three-by-four roster and rejects the
general lifecycle's cohort overrides. It runs the disposable WSL isolation
preflight, asks the custodian to freeze the matched cohort, and then uses the
existing v3 treatment acquisition and signed generation-close paths. The
checkpoint is bound to the protocol digest in that run namespace, so another
run ID is required for a new cohort. The public result contains per-arm
qualification, held-out scores, candidate and failure-control work, process
costs, and close costs; private task programs and answers remain in custody.
