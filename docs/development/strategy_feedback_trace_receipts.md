# Strategy feedback trace receipts

The experiment-only acquisition strategy outcome builder accepts a feedback
label count. A caller-supplied count alone does not show how many evaluator
labels a particular strategy replay received.

`work/strategy_feedback_trace_contract.py` adds an answer-free contract for
that accounting boundary. A runner can provide a per-replay event trace with
event digests, sequence indexes, event kinds, and occurrence flags. Occurring
`pair_evaluation`, `candidate_example_evaluation`, `source_feedback_label`,
and `selection_work_unit` rows produce their corresponding count metrics.
For the durable history-enabled runner, a stored-prefix recheck event also
binds the exact prefix digest, number of reverified bundles, and time spent
loading and rechecking those bundles. The lifecycle adapter projects the
bundle count as evidence-receipt rechecks and the duration as a separate
`history_retrieval_ns` cost; neither is folded into the selector's history
scan count.
The contract rejects duplicate event digests, malformed event order, unknown
event kinds, and rows with extra fields that could carry answers. It binds the
trace to strategy, revision, task, profile, procedure archive, and replay
identifiers.

The trace evidence verifier must independently check the event digest and
counts against the runner's saved trace. A separate execution receipt binds
elapsed time and peak memory to the same replay and trace digest. The bundle
builder derives all six strategy outcome cost fields from these two receipts,
then asks the outcome evidence verifier to bind the resulting values to its
scored receipt. Verification rebuilds the bundle and checks each component.
`select_strategy_from_verified_receipt_bundles` rechecks each source bundle
before passing its outcome record to the existing history selector, keeping
history inputs bound to their execution and evaluator receipts. It accepts
only outcome schema v1, which omits candidate-selection and qualified-procedure
digests; records carrying those target-specific identifiers are rejected before
receipt verification or strategy-history selection.
`build_support_fit_strategy_outcome_receipt_bundle` also replays the existing
support-fit strategy selection, checks the qualified procedure against that
selection, and constructs the next history record from the same receipt path.

`DurableDevelopmentalLearningProtocolStore` now has a separate procedural
strategy envelope for deterministic composition outcomes. It binds the
condition and task to the frozen protocol, re-verifies the trace, execution,
and independent outcome receipts, and persists and reloads the envelope through
the existing immutable run store. Its identity is stable per protocol,
condition, and task, so a different second receipt for that slot is rejected
by immutable publication. This path does not require or synthesize a model
invocation outcome. Its history loader reconstructs only a complete
condition-scoped prefix of the precommitted task sequence, re-verifies every
bundle, and rejects gaps or receipts from later tasks before returning records
to the existing verified-history selector.

`run_history_selected_support_fit_attempt` connects the existing bounded
source search, history selector, sealed qualification callback, and event
capture. It returns a digest-bound execution measurement with elapsed time and
Python allocation peak explicitly labeled. This is a workbench runner and
accounting contract, not a production custody path or experiment result.
`build_history_selected_support_fit_attempt_receipt_bundle` turns that
completed attempt into the existing feedback, execution, and outcome receipt
bundle. It takes cost counts from captured loop events and resource values
from the digest-bound attempt measurement, then requires independent verifiers
to bind those values to persisted runner and evaluator evidence.
`DurableDevelopmentalLearningProtocolStore.persist_procedural_strategy_attempt`
accepts that measured attempt, builds the bundle, and persists it through the
existing frozen protocol, condition, task, verifier, and immutable-store checks
without requiring a model invocation outcome.
`strategy_attempt_cost_observations_from_receipt_bundle` projects a reverified
bundle into per-attempt lifecycle cells for feedback, search, history,
qualification, elapsed nanoseconds, and peak bytes. A v3 bundle includes a
separate independently verified score receipt binding the probe commitment
and correct, wrong, and abstained counts, so failed qualification attempts can
contribute their probe cost without being represented as qualified procedures.
It covers only that stage; source acquisition, persistence/restore, correction,
and held-out evaluation still need their own complete evidence before a
lifecycle total is complete.
Fixture tests show that the runner and receipts reject malformed or mismatched
input; they do not establish that production callbacks provide independent
evaluator evidence, that a strategy learns, or that acquisition cost has
fallen. An owner-backed runner must persist and independently verify the event,
execution, and outcome evidence; fixture verifiers are not study evidence. The
bundle measures strategy replay costs; lifecycle totals must also include
history construction, qualification, retrieval, correction, failed candidates,
and later acquisition through the existing lifecycle cost ledger. Preserve and
independently verify each cited source receipt.
