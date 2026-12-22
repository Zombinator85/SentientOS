# History-guided support-fit composition selection

The composition workbench can use verified acquisition outcomes to choose
among semantic programs that remain consistent with current support examples.
The selector aggregates outcomes by normalized executable behavior, then
returns one deterministic lineage from the current support-fit inventory.
Equivalent programs may share the history estimate; their source lineage,
qualification, and permission evidence stay distinct.

The adapter binds selection to the verified search digest, support-filter
digest, target recurrence context, task profile, procedure archive, and
lineage inventory. Before outcomes can influence selection, a required
permission-inventory verifier must bind each outcome's candidate-selection
receipt to the current permission inventory digest. A mismatch rejects the
selection. A supplied default lineage makes the empty-history choice explicit.
Selection itself does not qualify a program or grant transfer permission.

`qualify_history_selected_support_fit` replays the search and history
selection, then calls the existing exact-context qualification gate. The
qualification receipt binds both the search and candidate-selection digests.
`build_support_fit_strategy_outcome_record` can create an independently
scored qualified, failed, abstained, timed-out, or invalid outcome record for
a later history bank. Successful outcomes bind the exact qualified-procedure
digest; failed outcomes retain their selected-candidate binding without a
qualified procedure.

The focused CPU tests cover equivalent lineages, stable empty-history choice,
history-based disambiguation, exact-context qualification, outcome-record
creation and replay, rejection of unbound or changed evidence, and permission
inventory mismatch rejection. They use fixtures only. This workbench path has
not demonstrated real-cohort selection
gains, lower acquisition cost, resident-memory writeback, cross-context
transfer, or durable learning. No model inference is part of the adapter.
