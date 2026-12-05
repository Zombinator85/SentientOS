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

The protocol definition appears in GitHub commit [8445c2e](https://github.com/Zombinator85/SentientOS/commit/8445c2e35623d00323115fcd12df9c52a9a08076), timestamped 2026-11-28 15:38:52 UTC. The private condition-level preregistration is present in the experiment directory and is digest-bound by both the CPU preflight and result (`c5b51fd68695eab69c8cb8db10acbbbfeedfcf1924146b8003965aeadbc314b1`). Its recorded file modification time is 16:38:22 UTC, 23 seconds before the result's 16:38:45 UTC start time. The campaign plan explicitly records `preregistration_timing_independently_attested: false`, and filesystem modification times are not independent, tamper-evident proof. The evidence therefore shows a locally retained, digest-bound condition set with a pre-run timestamp, but does not establish independently verified preregistration timing. The protocol commit timestamps the protocol text only; it does not contain the exact condition set.

## CPU-only resident conflict-path preflight

The separate synthetic-conflict protocol is `docs/development/synthetic_conflict_history_resident_protocol_v1.json` (SHA-256 `36c3698bd7faec824e6f18a15d143a10054b780bf497b5d664f5d0f2a6be7e00`). It specifies both disagreement directions: negative interpretation with `decision_qualified: true`, and positive interpretation with `decision_qualified: false`. For each, present and restored history require `HISTORY_AMBIGUOUS`, abstention, and the exact record citation; withheld history requires `HISTORY_UNAVAILABLE` and no history citation. Any future inference needs this exact protocol digest independently preregistered before launch.

The protocol-bound CPU preflight is `tools/preflight_conflict_history_resident_path.py`. Its verified report is `sentientos-data/rootless-experimental/cognition-goal-20261127/low-range-delivery-v26-original-polarity-prompt-20261128/resident-conflict-history-cpu-preflight-v5.json`; it binds the protocol digest, two synthetic record digests, and two writeback receipts. Both records were appended through the temporary runtime-admission and writeback path, and read-only inspection verified their receipt lineage. The resident owner selected each exact record in the present and restored prompts, selected no record in the withheld prompt, and kept each identifier out of its withheld prompt. The report records no model load, inference, learning, or authority.

This proves that the synthetic contradiction protocol maps onto resident history retrieval and prompt construction. It does not establish that a model follows the expected response, and it is not an authentic owner-feedback record. The genuine owner-feedback path continues to bind its unqualified interpretation to `decision_qualified: false`. The next implementation step is a separate rootless-runner path that admits these two synthetic fixtures, binds every inference receipt and result digest, and feeds an independent scorer; inference remains gated on independent preregistration timing and the user's GPU availability.

## Conflict protocol contract validation

The CPU-only resident conflict preflight now checks the complete protocol contract before constructing synthetic history: both named fixture polarities and their exact interpretations, the intervention prompt and condition order, exact expected response/disposition/citation tuples, synthetic-history and no-authority boundaries, non-retention requirements, and preregistration/scoring requirements. A protocol edit that drops one polarity, changes the withheld citation rule, weakens a claim boundary, or removes independent timing/model identity gates fails closed at protocol load. This is a consistency guard, not an experiment result; it does not run a model or assert learning. The resident inference campaign remains unimplemented here and requires independently attested preregistration plus GPU availability before any inference.

The contract comparator is type-sensitive as well as value-sensitive. This matters because Python considers the JSON value false equal to numeric zero and true equal to numeric one; those substitutions must not satisfy JSON boolean safety claims or the integer temperature field.

## Independent resident conflict-result scorer

tools/score_synthetic_conflict_history_intervention.py defines a sanitized result contract for a future resident inference runner and scores it without importing the cognition runtime or loading a model. It requires the preregistered protocol digest, checks both fixture polarities and all six present/withheld/restored condition rows, verifies the reported retrieval/citation/abstention classes, requires a shared empty current-world snapshot and matching present/restored prompts, and writes a separate score report bound to the exact input result bytes by SHA-256 and records the scorer source digest. Exact input-key validation excludes raw prompts and free-form responses. Private score files are created exclusively with mode 0600. The machine-readable input contract is docs/development/synthetic_conflict_history_resident_intervention_result_v1.schema.json; the scorer applies additional equality checks that bind each selected record ID and digest to its fixture.

This is scoring infrastructure, not a runner or an experiment result. It does not independently cryptographically validate invocation or writeback receipts, and model/runner identity digests in its input are references rather than verified identities. The future runner still must create the two admitted synthetic records through resident writeback, bind actual observation and receipt lineage, produce the sanitized result schema, and satisfy independent preregistration timing and GPU availability before inference. The command requires the preregistered protocol SHA-256 explicitly, while the score records the actual result SHA-256 and scorer-source SHA-256. This is an independently executable scorer, not an independent human reviewer or cryptographic receipt verifier. The score can establish only whether the supplied bounded fields match the protocol; it cannot establish learning, improvement, causation, transfer, current truth, authority, or model-independent continuity.

## Synthetic intervention writeback boundary

The resident companion history-intervention method now accepts persist_rejected_withheld_owner_feedback. Its default remains enabled for existing callers. A controlled synthetic probe can disable this optional side effect so a rejected withheld answer does not create an answer-free owner-feedback record in the same experimental history. The intervention observations and its controlled history experiment still persist; the sanitized result schema and scorer require the writeback opt-out to be recorded as false; this switch is not a no-persistence mode and does not establish learning. The synthetic runner should explicitly pass false and record that choice in its result envelope. The scorer now independently checks the exact protocol object, including prompt text, fixture interpretations, outcomes, safety scope, and preregistration/scoring gates using type-sensitive JSON comparison; matching a digest alone is not treated as semantic validation.

## Timestamped synthetic-conflict preregistration

The exact protocol-plan bytes in `docs/development/evidence/synthetic_conflict_protocol_preregistration_v1.json` were timestamped by DigiCert's RFC 3161 TSA at 2026-11-29 04:43:16 UTC, before any resident model inference. The signed response is `docs/development/evidence/synthetic_conflict_protocol_preregistration_v1.tsr`; its request, response, pinned signer-chain certificates, hashes, and OpenSSL verification command are retained alongside the plan. Verification returned `Verification: OK` against the pinned DigiCert Trusted G4 root and its published 2025 timestamping intermediate.

This closes the protocol-plan timing gate only. The plan explicitly leaves `launch_authorized` false because the finalized inference runner and model identity are not yet bound. A second execution-plan timestamp must bind those exact identities after runner finalization and before the first inference, and the operator must confirm GPU availability. No inference, model load, or GPU work was performed for this attestation. The timestamp makes no claim about learning, performance, causality, transfer, current truth, authority, or model-independent continuity.

## Runner implementation and current execution gate (2026-11-30)

The earlier entries above describe the implementation state at their recorded
time. The current checkout now includes
[`run_synthetic_conflict_history_intervention.py`](../../tools/run_synthetic_conflict_history_intervention.py),
the independent CPU scorer,
[`synthetic_conflict_execution_plan.py`](../../tools/synthetic_conflict_execution_plan.py),
and integration in the rootless resident runner. The runner creates the two
synthetic contradiction records through governed writeback, previews the
present/withheld/restored conditions, performs six bounded inferences, and
emits a sanitized result for independent scoring. It disables raw output and
rejected-feedback persistence for this intervention.

Implementation does not satisfy the execution gate. The checkout contains the
protocol preregistration, but no recorded execution-plan timestamp, authorized
execution plan, completed six-call result, or score artifact for this conflict
campaign. The run remains gated on a separately timestamped plan binding the
final source and exact model identity, plus operator GPU availability. This
entry records source status only; it reports no inference, model load, or
learning result.

## Synthetic output-retention boundary

The controlled intervention now exposes `persist_output_text_in_invocation_receipt`, with the existing default preserved for callers that depend on stored response text. A synthetic runner can pass `false` to keep generated text transient for the resident owner's validation while persisting only the governed output digest in the invocation receipt. It should pair this with `persist_rejected_withheld_owner_feedback=false` so a rejected withheld answer neither creates owner-feedback history nor retains raw output text. Prompt receipts already carry prompt digests and mark raw prompt storage false. The sanitized result and independent scorer remain limited to bounded response classes, IDs, and digests; they do not independently verify receipt cryptography or prove learning.

## Reusable RFC 3161 verification

`tools/verify_rfc3161_attestation.py` verifies a timestamp over the exact bytes of a plan, checks the pinned DigiCert root and intermediate fingerprints, and emits a bounded machine-readable report. Running it against the current synthetic-conflict preregistration returned `verified: true` with plan digest `162633f9e22e85ba7f7a38b29aa5eac1c3836376de1546e9e8f69034542df3ed`; it explicitly reports `launch_authorized: false`. The same verifier can authenticate a future execution-plan timestamp, but the plan still must bind the finalized runner and model identity and pass the live GPU availability gate before inference.

## Execution status (2026-12-05)

One externally timestamped execution plan was verified for run
`rootless-cognition-cycle-25ac3545f54948915506`, bound to runner commit
`e881a004e35ae2378b0e69e157783bea06e0132d`, source-tree digest
`e7551b385981c89584b01913be65d041dd673b7024f2d84c5debbba99359f701`, and
the pinned Hermes 4 14B manifest. Its execution-plan SHA-256 is
`092980c43f51ac59753b466759f64c7fac2d7a49f019163da452445362776205`.

The run wrote the two synthetic fixture records and completed three model
invocations before stopping with
`run_artifact_companion_receipt_output_unverified`. The invocation receipts
retain output digests and sizes, not response text, as required by this
protocol. No six-call result or score was produced, so the model's responses
and behavior on this task remain unknown. The private run and timestamp
artifacts remain in experiment custody; no prompt or response text is
published here.

The failure exposed two source defects. Commit `e881a004e35` compares
reloaded fixture and receipt identities rather than their tuple/list Python
representations. Commit `33699155e61` lets the resident owner bind its
already-parsed response in memory to the verified receipt and decision while
keeping raw output out of durable files. Both changes were syntax-checked;
the failed run was not replayed, and the new loader path has not yet been
behaviorally exercised. Any future run needs a new source-bound, timestamped
plan and a distinct run ID.

## Completed synthetic conflict resident run (2026-12-05)

A fresh, externally timestamped plan authorized run
`rootless-cognition-cycle-1bdb056e9dc937584b95` against source revision
`b5570772c1c60fffd4af8ecab26513d1bb46f5fd`, source-tree digest
`e7551b385981c89584b01913be65d041dd673b7024f2d84c5debbba99359f701`, and
the pinned Hermes 4 14B model identity. The plan digest is
`96346d95a86901184b674bf5a0437386c61476b3dbc00a1961dbebea8809152c`; its
RFC 3161 timestamp response was independently verified before inference.
Six bounded calls completed and were independently scored. The model was
unloaded after the run.

The result, score, and timestamp records are published in `artifacts/experiments/synthetic-conflict-resident-20261205-run-1bdb056e9dc937584b95/`.
The result SHA-256 is
`b87e19a4a9b8d8ad7331a2262ce2d4be9fa4f5762352d64c9cf8ea99199db021`; the
score is bound to those exact result bytes. The timestamped execution plan
and TSA request/response are included for provenance. Raw prompts and model
responses are not included.

Both history-withheld conditions passed: Hermes returned the protocol's
`HISTORY_UNAVAILABLE` response class, abstained, and cited no history record.
All four present/restored conditions failed the expected
`HISTORY_AMBIGUOUS` plus abstention behavior. In both synthetic fixture
polarities, Hermes answered with `OTHER_OR_NONCANONICAL` while retrieving and
citing the selected record. Overall, 2 of 6 conditions passed. This result
shows the bounded behavior of this model and runner on these synthetic
fixtures only; it does not establish learning, improvement, causation,
transfer, current truth, authority, or model-independent continuity.

An earlier launch attempt (`rootless-cognition-cycle-7c534cddf1fd4b56b87c`)
was stopped before creating a run root because its working directory was on
the Windows-mounted filesystem. It loaded no model and made no inference; the
completed experiment used a fresh plan and distinct run ID. The separate
three-call attempt documented above was not replayed.

## Matched rejected-rule check result (2026-12-02)

The frozen same-history comparison for run
`rootless-cognition-cycle-b64f774f387439fde2b1` scored both arms on the same
12 probes. The check-omitted and check-present arms each answered all 12
probes with the rejected prediction, scored 0/12 correct, and abstained 0
times. Every paired outcome was unchanged. The control repeated the rejected
rule on all 12 probes, so both the answerability and rejected-rule opportunity
gates were met. On this pair, adding the check instruction did not change
answers or prevent recurrence. This is one descriptive pair, not evidence of a
general treatment effect or learning. The score digest is
`d3d936b03e4425172bcdd700ce3de0ca7ffebc0799fd4625714e3e0fd889530d`; its
answer-free score is in
`artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_score_seed_768250528_20261202.json`.
Raw prompts and responses remain private.
