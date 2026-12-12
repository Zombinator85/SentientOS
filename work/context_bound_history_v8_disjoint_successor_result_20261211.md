# Disjoint successor history comparison result — 2026-12-11

## Result

The score-bound successor cohort completed and scored successfully. It tested
64 recurring tasks with 12 globally disjoint, previously unseen probes per
task (768 probes per arm). The 64 task pairs used the owner-verified history
lesson in the history-enabled arm and withheld it in the current-only arm.
Three context controls were prepared but not inferred.

| Measure | Current only | History enabled |
| --- | ---: | ---: |
| Correct | 0 / 768 | 565 / 768 |
| Wrong | 0 / 768 | 142 / 768 |
| Abstained | 768 / 768 | 61 / 768 |
| Answered | 0 / 768 | 707 / 768 |
| Wrong input copies | 0 | 85 |

At the preregistered task unit, history won on 50 tasks, lost on none, and tied
on 14. The one-sided exact sign test was `p = 8.881784197001252e-16` (50
non-tied tasks; alpha 0.025). Among history-enabled answers, 565 of 707 were
correct (79.9%). This is a large conditional effect for this one verified
lesson and owner context. The history prompt caused Hermes to answer where
current-only abstained, and it also produced 142 wrong answers, including 85
copies of probe inputs. That failure mode remains active.

## Evidence custody

- **Source identity correction (2026-12-11):** the frozen successor precommit binds 50 implementation files by SHA-256. The earlier report incorrectly identified commit `1315d3c1bdb7ee7a6812364c552fccc0701f9e55` as the exact executed source tree; 29 of those 50 hashes differ from that commit. A prior custody check found the matching files in a local working-tree snapshot at HEAD `42b99b6c8320216f50e4ac6ebe536bf06b6fea5e`, whose checkout was dirty. The result has file-fingerprint provenance, not clean commit-level source attribution. Commit `1315d3c` alone cannot reproduce the execution.
- **Current custody recheck (2026-12-11):** recomputing the 50 SHA-256 fingerprints from the private successor precommit against that snapshot checkout now finds 43 matches and 7 mismatches. Exact versions of five mismatched files were found in other registered worktrees. The pinned versions of `scripts/preflight_resident_historical_examples_pair.py` and `sentientos/resident_developmental_cognition.py` were not found in any of the 64 registered worktrees or their reachable/reflog file histories. This recheck used source filenames and hashes only; it did not open prompts, target outputs, or scoring keys. The complete 50-file source snapshot cannot currently be reconstructed from the inspected checkouts; the precommit preserves the expected fingerprints, but two source byte sequences remain unavailable there.
- **Local Git-ref object recheck (2026-12-11):** on checkout `9ac34c443af51cfa0d2dd87d9bc29a20d3872c00`, a read-only scan of file versions reachable through all local refs found 24 unique blobs across 26 revisions of `scripts/preflight_resident_historical_examples_pair.py` and 520 unique blobs across 537 revisions of `sentientos/resident_developmental_cognition.py`; neither pinned SHA-256 matched. This confirms those exact bytes are not recoverable from the scanned ref history. The scan did not examine unreachable Git objects or external backups, and did not read prompts, target outputs, or scoring keys.
- **Expanded local recovery check (2026-12-12):** the local repository's 493 unreachable Git blob objects were hashed and none matched either expected source SHA-256. A filename-only search under `/home/zombinator` found 282 copies of those two source filenames; hashing those files also found no match. The search covered the local WSL home and repository object database only. It did not inspect prompts, target outputs, or scoring keys, and did not search external backups. The two pinned source byte sequences therefore remain unavailable in the local sources inspected so far.
- Successor precommit digest: `sha256:7224585c5bf9aad9dc881c3bcbf74b3352de9723f2e7613f5b55463be5b39074`
- V8-compatible execution plan digest: `sha256:1f535f15a270b5396531e25998c62c667775f9e0b72ea87b0dfc2469dd99f056`
- Prompt-pair manifest digest: `sha256:20f7f7e3334ead9e566a20bd0ff72cf695dcfe340d1e0957ea7a996a4ae28cf2`
- Runner preflight digest: `sha256:494938bbe40ccaa2e316e9f8ba8f6a74c3aab3c4a8107271288b59a4c569d456`
- Score receipt digest: `sha256:46d4c9955ef290579db41a408908b9e9699774d919252fa45b216e51ded00edf`
- Score receipt file SHA-256: `596059eb079a86eab8aad738c29a80ef7b035fa414b6a6019d817d9407786aab`
- Prior V8 score file SHA-256 bound before successor target generation: `94bcc3e753f619e5d3d9f29fb5459b1e4784a71b838f4487e1b0ca15203111c2`

All 128 calls completed in four 32-call sessions with no retries. The scorer
validated the complete receipt roster before reading the 64 recurring task
keys. A separate arithmetic audit recomputed the score receipt digest,
aggregate invariants, task outcome counts, and exact sign-test probability.
The scorer was rerun from a source-hash-matching snapshot over the same four
execution receipts and completed target keys; it reproduced the score receipt
digest and complete file SHA-256. This was a deterministic replay with the same
scorer implementation, not an independent scoring implementation; no model
calls were made during the replay.
All 804 target probes were verified distinct across all 67 generated tasks;
the answer-free audit read no scoring keys or target outputs.

## Interpretation and limits

This supports that retained, owner-verified history can govern Hermes's
subsequent answers on fresh inputs in the matching context. It does not show
that Hermes learned or retained the lesson after the history was removed. It
does not establish generalization to another memory, task family, context, or
model, and the three mismatch controls were not inferred. No resident
integration or production authority was granted. This result alone does not
complete the SentientOS cognition goal.

The score receipt and private target material remain in the local
`rootless-experimental/context-bound-executable-strategy-transfer-20261211-v5`
custody tree. The published result contains aggregate synthetic metrics only.
