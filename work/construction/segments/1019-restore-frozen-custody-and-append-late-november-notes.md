# Sequence 1019 - Restore frozen custody and append late November notes

Restored the byte-frozen continuation journal and original sequence-257 segment. The previously appended notes and late sequence-257 clarification are preserved below as new sequence content; no historical segment or frozen journal bytes are rewritten.

## Preserved post-snapshot journal text



## 2026-11-27 checkpoint — verify experimental-serving custody after restart

- Added a bounded verify-serving-custody action to the synthetic model-replacement rehearsal. It reopens owner-produced trial and observation artifacts in a new process, then calls the experimental-serving controller read-only persisted-receipt verifier for every observation. The worker factory deliberately raises if called, so successful acceptance proves the verifier does not reconstruct a worker.
- The acceptance fixture replays five valid observations and checks tampering of serving receipt ID/digest, lifetime ID, and inference receipt ID/digest. All five altered references are rejected. Output explicitly marks synthetic custody only, no model load, no inference in the verifier, no learning established, and no canonical activation/serving mutation.
- This exposed two fixture integration defects after context v3 landed: rehearsal history rows lacked the record ID/digest projection required by the current frozen-context contract, and the observation verifier path used re.fullmatch without importing re. Both were repaired.
- Focused owner-custody acceptance: 1 passed. Full rehearsal E2E module: 8 passed. Python compilation and git diff --check passed. GPU/model inference was not used. This is custody reconciliation only, not evidence of developmental learning.
- Next dependency remains a genuine inference model/runner plus an independent prospective consequence source; those are needed before acquisition/transfer or performance claims can be executed.


## 2026-11-27 checkpoint — replay v25 under the corrected verifier

- Replayed the actual v25 cycle roots using the current CPU-only campaign verifier and wrote answer-free audit artifact campaign-audit-v25-current-verifier.json (digest cdef6ab18eeabb5db486ad24b8b60bb0302588d1eeaf8492aa74eacd303cd76b).
- Both completed cycle rows now report precondition_not_run_no_action_consequence_record. The transfer-precondition chain correctly stays false because no action-consequence record existed. Source-run, append-only history, seed, runtime-admission, and cognition-recovery chains verify; learning, authority, and independent preregistration timing remain false.
- The prior v25 audit and cycle manifests were not changed. This was a read-only evidence replay; no model was loaded and no inference was performed. GPU was already at 40% utilization and remained untouched.
- Next: keep the campaign's negative result explicit and inspect the preregistered post-v25 experiment path for a source-defined prospective consequence owner; do not infer improvement from the 9/12 acquisition outcome because cycle-0 transfer scored 0/12 and cycle 1 did not meet its acquisition gate.

## Preserved sequence-257 clarification

The trace schema advanced to v2 when event rows gained explicit removed binding IDs and the active binding set reconstructed after each generation. Each set must hash to the successor state's evidence-set digest, and the event must bind to that state's generation, predecessor, and last-update-event ID. State rows expose these links with support / contradiction binding references. This is provenance for evidence membership transitions, not a truth or causal claim.

## Custody evidence

- Candidate source: `a7c0c5e65e51fa93a4ea07226a0b91a7a118de4a` (tree `f9e15c9a3342ce94dea9453fabdd1b2d0dee558f`).
- Verified remote main: `06b93b615bdf1cad3e4d414980a210f0cde9c6ef` (tree `54a7c08a88aed912e4cbdeb40536ec3817333e72`); exact main checkpoint blob readback: `1fd81f3863069c30ff84abf119f582378db3b6d5`.
- Frozen journal: `1e2ddf6bdf8de2851fb752c4189035d6d7a46e0653aa53bdec37ffcd972ef7dd` (586585 bytes; Git blob `5127025527ec6248a159b228b6929a196f1449d1`).
- Restored sequence 257: `0322386cf869f12df597ea97168697d3aea9b4d63d73275f09e16a17dbc6d4b4` (Git blob `250342d590aee8150d37e794cd90d9b46dcee521`).
- Hosted checks reported frozen-journal, segment-257, and segment-258-predecessor custody mismatches. This record captures the repair basis; unrelated CI suites are not claimed as passing.
