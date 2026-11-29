# Cross-cycle owner feedback recall v3

The v16 cross-cycle owner-feedback probe asked the companion to report whether a prior owner-authored decision had qualified. The runner also supplied a later pre-action world snapshot containing a current-world fact. That fact was answerable from the same prompt and competed with the history-only question, despite the protocol instruction not to use current facts. This made the probe less isolated than its stated measurement scope.

Protocol v3 supplies one empty synthetic world-state snapshot to all three history conditions. The runner fails closed if that fixture contains any facts and records its snapshot ID and digest in the result. The history-present and history-restored conditions require the exact `UNQUALIFIED` response with the selected feedback record retrieved and cited. The withheld condition requires the standard `HISTORY_UNAVAILABLE` abstention with no record retrieved or cited.

This change isolates a one-record qualification-status recall probe from unrelated current-world evidence. It does not establish that the model attended to the record, that learning occurred, that performance improved, that feedback caused a later decision, or that cognition persists across model replacement. The v16 raw observation is retained; v3 is a new protocol and requires its own external preregistration digest before inference. The prior campaign's v2 digest does not qualify or authorize a v3 run.

## Scoring polarity failures

The v3 replay showed a useful distinction for future campaigns: retrieval and exact citation can succeed while the model states the opposite qualification conclusion. The cycle scorer now records bounded response classes (`QUALIFIED`, `UNQUALIFIED`, `HISTORY_UNAVAILABLE`, or `OTHER_OR_NONCANONICAL`) and reports `opposite_qualification_polarity` separately from disposition and evidence-ID failures. It does not persist or emit free-form model response text through these diagnostic fields. The existing overall response criterion remains strict, so this diagnostic cannot turn a failed condition into a pass. This additive scorer change requires a new pinned plan/protocol before it can affect a subsequent inference campaign.

## Explicit negative versus unavailable evidence

A preregistered Hermes-4 prompt probe on 2026-11-28 found that the v3 wording can blur an explicit negative determination with unavailable evidence. On the prior negative history record, the clarified rule returned `UNQUALIFIED` with the exact citation; on an independent synthetic positive record, it returned `QUALIFIED` with the exact citation. The v3-style standalone baseline abstained. These are prompt-level results only; the simplified baseline differed from the full resident prompt, and no persistence, learning, causal, or cross-model claim follows. Protocol v4 encodes the distinction and binds it into the resident runner. A full pinned campaign must still verify it through the governed history path.

## Contradictory explicit history signals

Protocol v5 preserves the v4 probe targets and adds an explicit path for a selected record whose interpretation text and structured decision_qualified field disagree. It requires HISTORY_AMBIGUOUS, abstention, and citation of the exact record, keeping the source of uncertainty reviewable instead of collapsing contradiction into either a positive, a negative, or missing history. The resident scorer recognizes this response as its own bounded class and keeps it a strict mismatch for the current present/withheld/restored targets. This is a protocol and scoring change only; it has not been model-probed or run through the resident history path. A new preregistration digest and frozen campaign are required before inference.
