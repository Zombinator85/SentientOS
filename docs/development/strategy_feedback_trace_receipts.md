# Strategy feedback trace receipts

The experiment-only acquisition strategy outcome builder accepts a feedback
label count. A caller-supplied count alone does not show how many evaluator
labels a particular strategy replay received.

`work/strategy_feedback_trace_contract.py` adds an answer-free contract for
that accounting boundary. A runner can provide a per-replay event trace with
event digests, sequence indexes, event kinds, and occurrence flags. Occurring
`pair_evaluation`, `candidate_example_evaluation`, `source_feedback_label`,
and `selection_work_unit` rows produce their corresponding count metrics.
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
history inputs bound to their execution and evaluator receipts.
`build_support_fit_strategy_outcome_receipt_bundle` also replays the existing
support-fit strategy selection, checks the qualified procedure against that
selection, and constructs the next history record from the same receipt path.

This is an accounting contract, not a runner or experiment result. Fixture
tests show that the receipt rejects malformed or mismatched input; they do not
establish that a live runner emits complete traces, that a strategy learns,
or that acquisition cost has fallen. A real runner still must produce the
event and execution evidence and independently verify it; fixture verifiers
are not study evidence. The bundle measures strategy replay costs; lifecycle totals must
also include history construction, qualification, retrieval, correction,
failed candidates, and later acquisition through the existing lifecycle cost
ledger. Preserve and independently verify each cited source receipt.
