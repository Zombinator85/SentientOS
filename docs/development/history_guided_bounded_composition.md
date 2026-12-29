# History-guided bounded composition

The existing composition history selector sees candidates only after the full
composition search. This workbench path applies receipt-verified acquisition
outcomes before composition enumeration. It freezes an ordered-pair inventory
from a verified procedure archive, binds each strategy revision to the source
skill digests and task profile, and asks the existing acquisition-history
selector to rank those pair strategies.

The path narrows the source archive only when every eligible pair has the
minimum required number of matching, independently scored outcomes. Missing,
thin, or mismatched history falls back to the ordinary exhaustive bounded
search. The history inventory verifier must attest that the supplied outcome
roster is complete. A selected composition remains provisional and still needs
separate support, context-transfer, qualification, and held-out score gates.

The returned receipt keeps history-record scans, selector work, pair-inventory
construction, and ordered pair evaluations as separate counts. Experiment
accounting must include the cost of building the history bank and pair
inventory in both arms. The fixture tests verify selection, fallback, replay,
and candidate lineage; they do not establish lower acquisition cost, transfer,
or developmental learning. The existing experimental archive implementation
is unchanged, preserving its frozen implementation pins.

## Evidence compatibility boundary

The existing generation-three history result cannot by itself validate this
pre-search path. Its recorded outcomes refer to semantic candidates from a
post-search support-fit inventory. This workbench selects from a separately
bound ordered source-pair inventory and requires independently scored history
for every eligible pair. Reusing the generation-three records would require
an independently verified identity mapping and complete pair coverage; the
existing public result does not establish either. Until those conditions are
met, the generation-three result supports only its reported selection result,
not reduced work from this pre-search mechanism.

The public multi-target generation-five result reports 142 independently
replayed candidate-outcome records in its history phase and 1,400 ordered-pair
evaluations shared by its paired evaluation arms. It does not publish or bind a
complete ordered source-pair identity roster for this selector, and its search
is shared rather than a comparison of pre-search enumeration strategies. It
therefore does not validate reduced pre-search enumeration here. This path
remains fixture-verified infrastructure until a result binds complete pair
coverage and measures the full inventory and history-bank costs against an
appropriate control.


## Coverage audit for the pre-enumeration pair selector

A metadata-only aggregate check of saved history banks found 752 outcome
records across five banks with source archives. Those archives contain 53
eligible same-context ordered source pairs in total. None of the saved outcome
records used the selector's exact `pair_...` strategy identity, and every
record reported zero pair evaluations. The banks therefore provide no exact
ordered-pair coverage for the pre-enumeration selector. Gen 3 post-search
strategy outcomes and Gen 5 shared-search records remain distinct evidence.

This check counted saved archive and outcome metadata only. It did not
revalidate the records' score receipts, open private answers, or rerun any
cohort. A first bounded CPU trial now binds a frozen four-pair roster to
eight independently scored outcomes and compares history-on with
history-withheld on four fresh matched tasks. The signed aggregate and cost
limits are documented in [ordered-pair history selection](ordered_pair_history_selection_cpu_v1_result.md).
It establishes exact coverage for that trial's four-pair inventory, not
coverage for other archives. The result found two task-mismatched selections,
no reduction in ordered-pair evaluations, and higher measured evaluation
process time with history enabled.

## Support-fit fallback implementation

The ordered-pair pilot found two fresh tasks where complete history selected a
pair that failed the task's support gate. The opt-in
`search_compositions_with_support_fit_fallback` helper now probes the
history-selected candidate on the authorized support examples and performs an
exhaustive search over the same frozen archive and pair inventory if that
candidate does not fit. It binds the support packet digest, primary search,
fallback search, and total pair-evaluation count in its replayable result.
The caller supplies both the per-search cap and an explicit total pair budget;
the helper rejects a budget that cannot cover both the primary search and a
full bounded fallback.

This helper does not qualify candidates or access held-out answers. The
history-selected probe and any fallback search are separately counted; a
caller must charge both. Fixture tests cover matching, task-mismatched, and
incomplete-history paths. They validate the policy wiring only. A fresh
independently scored roster is still required to measure whether the fallback
restores the two observed negative-transfer cases and whether its costs are
worth the additional search.
