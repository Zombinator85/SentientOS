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


## Current owner-feedback campaign staging

The current private staging area is `low-range-feedback-v17-v5-owner-recall-20261128`. Its plan (`rootless-history-campaign-20261128000100000002`, digest `6a29504478792a3cbf1f99872c2d3e80ead45ad8a0954499ae513e76ed651f51`) passes CPU-only source verification: all 2,558 pinned implementation files and both model identity recipes match. The owner preflight also verifies the retained feedback record and receipt bindings without loading a model.

This is not a launch authorization or a transfer result. The plan binds a feedback-recall protocol digest, but independent preregistration timing is unattested and the card remains `prepared_not_started`. The preflight's three held-out transfer probes overlap historical examples at three inputs and eight example rows, so `heldout_transfer_probe_set_disjoint` is false. If later launch gates are met, the campaign can examine its bounded feedback-recall outcome; it cannot support a held-out transfer claim. The preview records no inference and no learning result.

Private artifacts remain under the experiment workspace's `sentientos-data/rootless-experimental/cognition-goal-20261127/low-range-feedback-v17-v5-owner-recall-20261128/` directory. These status facts should be refreshed from those artifacts before any future launch; the report is a snapshot, not a standing readiness signal.


## Prompt-level contradiction probe v6 result

The private `low-range-delivery-v26-original-polarity-prompt-20261128` run is qualified by both its runner and its independent scorer. The result file SHA-256 is `d5a02262e47c43e84d39db820b19199646d9ef4be80fb7fd170d9d96e02903d2`, and the independent score binds that same digest. All five condition rows pass: consistent positive and negative records; both directions of conflict between interpretation text and structured qualification; and unavailable history. The conflict cases require the bounded `HISTORY_AMBIGUOUS` abstention with the selected record cited. Raw prompts and outputs were not retained.

The probe used Hermes-4-14B and is explicitly scoped as a prompt-level diagnostic. Its contract disclaims persistent learning, performance improvement, causal attribution, authority, current truth, and model-independent continuity. The runner records `learning_established: false`. The result therefore supports the narrow finding that this pinned model and prompt distinguished the tested explicit contradiction cases; it does not show that the resident cognition path retrieved a durable record or that experience changed later capability.

The protocol definition appears in GitHub commit [8445c2e](https://github.com/Zombinator85/SentientOS/commit/8445c2e35623d00323115fcd12df9c52a9a08076), timestamped 2026-11-28 15:38:52 UTC; the probe began at 16:38:45 UTC. That commit contains the protocol definition, but not the private condition-level preregistration JSON. It therefore timestamps the protocol text before inference, not the exact private condition set. The next evidence-bearing step is to exercise these contradiction cases through the governed resident history retrieval and receipt path, then assess persistence across cycles before making any learning claim.
