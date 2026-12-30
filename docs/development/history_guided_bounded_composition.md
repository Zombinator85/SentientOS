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

The pair-inventory adapter supports Boolean results as well as integer, text,
and sequence-text results. This allows existing typed procedure composition to
end in a Boolean predicate when the archive contains a compatible, qualified
second procedure. The focused fixture verifies type compatibility, candidate
composition, and execution; it does not provide source procedures or exact-
profile outcome history for a real task family.

## Evidence compatibility boundary

The existing generation-three history result cannot by itself validate this
pre-search path. Its recorded outcomes refer to semantic candidates from a
post-search support-fit inventory. This workbench selects from a separately
bound ordered source-pair inventory and requires independently scored history
for every eligible pair. Reusing the generation-three records would require
an independently verified identity mapping and complete pair coverage; the
existing public result does not establish either. The later exact-profile
bank and matched evaluation below validate coverage and selector wiring for
one frozen inventory, but do not show improved qualification or complete
lifecycle savings.

The public multi-target generation-five result reports 142 independently
replayed candidate-outcome records in its history phase and 1,400 ordered-pair
evaluations shared by its paired evaluation arms. It does not publish or bind a
complete ordered source-pair identity roster for this selector, and its search
is shared rather than a comparison of pre-search enumeration strategies. It
therefore does not validate reduced pre-search enumeration here. The later
exact-profile bank and matched evaluation below provide relevant evidence for
one inventory; they do not establish a benefit across other archives or
profiles.


## Coverage audit for the pre-enumeration pair selector

A metadata-only aggregate check of saved history banks found 752 outcome
records across five banks with source archives. Those archives contain 53
eligible same-context ordered source pairs in total. None of the saved outcome
records used the selector's exact `pair_...` strategy identity, and every
record reported zero pair evaluations. The banks therefore provide no exact
ordered-pair coverage for the pre-enumeration selector. Gen 3 post-search
strategy outcomes and Gen 5 shared-search records remain distinct evidence.

This check counted saved archive and outcome metadata only. It did not
revalidate those records' score receipts, open private answers, or rerun any
cohort. It described the banks available before the later exact-profile pair
pilot.

The later [exact-profile bank preflight](native_pair_history_exact_profile_bank_cpu_preflight.md)
bound one frozen four-pair inventory to eight independently scored outcomes,
two for every eligible pair. This establishes complete coverage only for that
archive, inventory, and task profile. The separate
[matched evaluation](native_pair_history_exact_profile_matched_evaluation.md)
found 2/4 tasks qualified with history versus 4/4 with history withheld. The
history selector ranked the default pair from the bank evidence but did not
improve qualification. Worker costs were recorded; setup, bank scoring, and
other lifecycle costs remain incomplete. The support-fit fallback was not an
arm in that experiment, and the saved-response support diagnostic is not a
scored fallback result.

The old input pool has only five unused values. Any fresh matched evaluation
needs a disjoint pool and, if it changes the declared profile, a new
independently scored bank bound to that profile.

## Current scheduled-profile coverage check

The profile-scheduled source-preparation path binds
`double-conditional-modulo3` to task-profile digest
`sha256:cc6a0d9945b954e3091bc73bee65b2ffa44c75b1e49fe2910b82efb30f14aab7`.
The saved native-pair cycle inventories inspected for this audit are not
eligible coverage for that profile: the four-pair inventory used by the
Feb. 3 cumulative support-fallback cycles binds
`sha256:d6659dbfbd8d6c9c63cfc2366ad9b7aaace3f9f55631d057e10d7797bc135471`,
and the related-profile cycle inventory binds
`sha256:df3fd2881a0973bb13bf08d2e0a59047508b78c370e3d654836fc16ddcdf2059`.
The signed third-profile transfer summary also binds its target to
`sha256:b8eef7e685a20d63fc223dbbe189dc912f8ce99d72f869f2cbb6f16580ea92c8`;
its signature and canonical summary digest were reverified from the
answer-free summary. None equals the scheduled profile digest.

Therefore the currently audited saved pair banks do not establish exact
profile coverage for `double-conditional-modulo3`. Their pair identities and
revision bindings must not be relabeled for this profile. Before a larger
native trial uses this target profile, freeze a small eligible ordered-pair
inventory and build independently scored outcomes bound to that exact profile
and every pair revision. This is a coverage finding, not a claim about
qualification or transfer efficacy.

The gap also precedes history coverage: the current task is text-to-Boolean,
so a two-procedure inventory needs an eligible text-to-text first procedure
and text-to-Boolean second procedure. A metadata-only scan of 81 archive JSON
files in the audited cognition state verified 63 procedure archives; 18 files
were not procedure-archive manifests. The verified archives contain 791
procedures: 715 text-to-text procedures and no text-to-Boolean procedures.
The current inventory builder therefore produced no composable
text-to-Boolean pair, including when source context was ignored for the
type-chain check. The scan did not open task answers, response packets, or
private signing keys. It is limited to that saved cognition state and does
not rule out other archives. The next prerequisite is to acquire or locate a
qualified text-to-Boolean procedure compatible with an eligible text-to-text
procedure; then freeze that typed inventory and build its independently
scored pair-history bank.

## Support-fit fallback implementation

The ordered-pair pilot found two fresh tasks where complete history selected a
pair that failed the task's support gate. The opt-in
`search_compositions_with_support_fit_fallback` helper probes the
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
