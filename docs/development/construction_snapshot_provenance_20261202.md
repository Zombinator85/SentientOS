# Construction snapshot provenance — 2026-12-02

This branch is a sanitized source snapshot of SentientOS cognition and adjacent development work.

- Snapshot source repository: `Zombinator85/SentientOS`.
- Source branch at capture: `codex/synthetic-conflict-execution-plan-v1-20261129`.
- Source HEAD at capture: `9ea6bce32dff1186cb462e408fba1e3f77fd5f9b`.
- Construction branch base: `origin/codex/synthetic-conflict-execution-plan-v1-20261129` at `641ea780ee3828cfcc004efd45d50ac303a80ddf`.
- Capture includes the source worktree state, including its uncommitted tracked changes, plus selected runner/scorer code, the experiment plan, and a sanitized partial-series summary.
- The source worktree was 342 commits ahead of the branch base. Its raw experiment history is intentionally not copied into this branch because it includes task-bound probe/input records and other private artifacts. This snapshot preserves source code and reviewable evidence without publishing those raw records.
- The published partial-series summary records 11 valid pairs (132 probe slots per arm), two pre-inference overlap exclusions, one unscorable post-inference attempt, and an unfinished 18-pair target. It is descriptive only; it makes no learning or general-improvement claim.
- GPU testing is paused at the operator's request. Seed 768250634 has only an unbound CPU preflight; there was no model invocation.
- The partial summary's own digest is `sha256:4f4bcbe533c2ec733d507d5cb3e62be6aa5baca4ac6f8d1eb82a24a28e60b4cb`.

The isolated experiment worktree, allowlists, raw preflights, prompt/probe arrays, model outputs, and receipt-bound private run inputs are not part of this snapshot. This provenance note does not claim that the planned cohort is complete or that tests were run for this snapshot.

## Post-capture CPU analysis

The answer-free `scripts/analyze_correct_subset_application_series.py` recount verifies the partial summary's self-digest and reconciles pair transitions, task directions, arm totals, and response coverage. It records 10 abstention-to-correct transitions, one abstention-to-incorrect transition, three error-to-correct transitions, and three correct-to-incorrect regressions. Its saved report digest is `sha256:7165fc19f6cbba58e3c81db5c74b1d1ce80a22d1d2c217ca0319e7657d1b3138`.

A separate CPU-only `work/verify_correct_subset_application_receipt_cohort.py` replayed every completed pair from its frozen plan and privately stored governed receipts. All 11 saved v1 score cores reproduced exactly, with zero mismatches, and rebuilding the interim summary reproduced its digest. The post-hoc answer comparison found 67 probe pairs that were incorrect in both arms: 28 returned the same wrong answer and 39 returned different wrong answers. This answer equality does not show that either answer repeated the rejected rule. The [receipt replay report](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_application_receipt_replay_verification_20261202.json) contains aggregate counts and digest commitments only; prompts, probe values, raw outputs, per-answer values, and private paths remain excluded. Seven ready pairs remain unrun, and the 18-pair cohort is incomplete.

## Task-family retrieval-basis disclosure

Specialized task-family history packets now carry one per-record label identifying the owner selection path: family ranking, contrast reservation, anchor reservation, or spare-capacity recency fill. Exact-allowlist paths prefix the same labels to disclose the restricted candidate set. Packet validation requires complete, disjoint coverage of selected records, and prompt guidance says these labels describe selection procedure rather than relevance, correctness, or evidential support. This does not change candidate ranking or selection order, but it does add prompt text and may change which packets fit the existing character budget. No Hermes evaluation or test suite was run for this change; GPU inference remains paused.

The latest-exercise query path can create an exact one-record allowlist internally. Its final selection policy and packet labels now reflect that effective allowlist, while retaining the separate latest-exercise retrieval-policy identity. This correction changes provenance disclosure only; it does not change which record is selected.

The CPU-only `work/rebind_history_allowlist_for_task.py` helper was added to the sanitized construction branch. It verifies the allowlist self-digest and every selected record through the read-only history store before rebinding a task digest; output is kept outside the source cycle and contains only the new allowlist digest and record count. No allowlist, source record, receipt, or model output was copied. The utility was syntax-checked but not run against private cycle custody.

The retrieval-basis vocabulary is now defined once in `sentientos/cognition_retrieval.py` and shared by packet validation and prompt disclosure. This prevents the accepted packet labels from drifting away from the labels that cause the resident prompt to explain their meaning. This is a consistency refactor; it does not alter selection or prompt wording. The three changed modules were syntax-checked and `git diff --check` passed; no test suite or model inference was run.

Both frozen single-pair scorers now emit a count-only split for probes that were incorrect in both arms: whether the numeric answer stayed the same or changed. Each report schema advances to v2; neither stores probe or answer values, and both require the new counts to reconcile with the existing incorrect-to-incorrect outcome cell. Both retain descriptive-only status without a learning claim. This permits later CPU-only rescoring of already-recorded receipts; no model invocation is required. The scorer changes were syntax-checked and `git diff --check` passed; private receipts were not opened or copied.

The tracked source-worktree draft `work/ordinary_chat_independent_transfer_protocol_draft.md` was missing from the construction snapshot and is now included. It specifies an unexecuted four-arm, immediate-versus-later ordinary-chat study and preserves its explicit prerequisite: three independent cycles with authenticated score-bound support. The local scan report and raw cycle data remain excluded; the draft's direct link to that report and one history-record identifier were removed. The source draft before those two privacy edits had digest `sha256:ab07867165cb15b9cf210f4ed7aa086f7f62377ce21f70dbf1f6b349808e7674`. The excluded local scan's digest is `sha256:a1838df2bc5893bf667d8c342af5514e732128acc7c9b0b5f52f753dda7ea37d`. The study remains design-only and does not authorize model inference.

The transfer-support collector CLI now writes the claim bundle to an exclusive mode-0600 file outside every source cycle and scratch root, and prints only its claim count and digest. It requires POSIX mode custody and rejects native Windows execution. Scratch paths may not overlap source cycles or traverse symlinks. This keeps score-verified support examples out of terminal transcripts and logs while preserving the existing internal collection API. Syntax and CLI-help checks passed; the collector was not run against private source cycles.
