# Native cross-profile pair-history correction cycle: CPU result

**Status:** completed three-generation CPU pilot with signed generation score and process-cost receipts. It tests cross-profile transfer and correction in one fixed ordered-pair library. It does not establish general transfer, new procedure acquisition, or recursive improvement.

## Evidence audit

The source history bank came from a distinct frozen source profile and contained 12 independently scored outcomes: six for each of the two ordered pairs, with six qualified and six failed outcomes overall. A signed rebind mapped those records to the fixed target inventory. The target profile digest differs from the source profile digest. The protocol used four matched tasks per arm in each of three generations: cumulative history, static history, and history withheld.

The signed public summary contains no task inputs or answer values. No task packets, answer key, private signing key, raw worker responses, or machine-specific paths are included in this report or its evidence artifact. The protocol and summary record no model inference, CUDA, or GPU use.

Public evidence bindings:

- Protocol: `sha256:23cb6c84c15df3e5fef918e3f2b4691c40b8cbe1e97ff7f8462c2f4ef3c40c61`
- Roster: `sha256:45d155484bddf784421b38935ddc15cefb1281d05a83028c9df59dc89ce7cc26`
- Fixed target pair inventory: `sha256:f4fa09bdafa4a518e1dd64db864714247b753e573e80710c76add02db0842c8c`
- Source profile: `sha256:9c0f82bd59903a239dd236545e04ebc77a0a2cdfb223c8f860f5f5a375f5b647`
- Target profile: `sha256:b8eef7e685a20d63fc223dbbe189dc912f8ce99d72f869f2cbb6f16580ea92c8`
- Public cycle summary: `sha256:9221826c3b1103d84c3b9643812a6ffd0b32c9036fba0ba5375a6e95000e4874`
- Pinned implementation commit: `6188c415a915db3f180b6441799512b56ed985a4`

The audit verified all 35 detached signatures in the saved cycle, recomputed protocol, freeze, roster, and summary digests, and checked the three generation score-receipt digests and matched task bindings. The selection comparison was recomputed from the signed score receipts without printing task-specific values. All 50 protocol-pinned files matched their recorded digests; the implementation commit is an ancestor of current `main`. The signed public summary and its sidecar signature are preserved in [the evidence directory](evidence/native_pair_cross_profile_correction_cpu_v4_summary.json).

This audit verifies saved signed evidence and its bindings. It does not rerun the cohort or independently reproduce the scorer.

## Results

Every arm qualified all four target tasks and scored 16/16 held-out items in every generation. The table shows ordered-pair evaluations, candidate-example evaluations, and support-probe example evaluations from the signed summary.

| Generation | Arm | Pair evaluations | Candidate examples | Support-probe examples |
| --- | --- | ---: | ---: | ---: |
| 0 | Cumulative history | 24 | 64 | 8 |
| 0 | Static history | 24 | 64 | 8 |
| 0 | History withheld | 16 | 64 | 0 |
| 1 | Cumulative history | 8 | 32 | 8 |
| 1 | Static history | 24 | 64 | 8 |
| 1 | History withheld | 16 | 64 | 0 |
| 2 | Cumulative history | 8 | 32 | 8 |
| 2 | Static history | 24 | 64 | 8 |
| 2 | History withheld | 16 | 64 | 0 |

In generation 0, the source bank preferred the opposite strategy from the target. Cumulative and static history each selected off-target on all four tasks and invoked support-fit fallback on all four; the withheld arm performed exhaustive search without fallback. This is observed negative transfer from the source profile, recovered by fallback.

After generation 0, cumulative history appended only its own independently scored target outcomes. In generations 1 and 2, cumulative and static history selected different strategies on all four matched tasks. Cumulative history selected the target strategy on all four and did not fall back; static history selected it on none and fell back on all four. The withheld arm again found the target through exhaustive search. Final qualification and held-out scores remained equal across arms.

The cumulative arm used 32 candidate-example evaluations plus eight support-probe evaluations in each later generation. Static history used 64 plus eight, and history withheld used 64 plus none. Thus cumulative history reduced this search-work measure after correction, while fallback protected final scores under stale static history. These counts do not by themselves establish lower full-lifecycle cost.

## Accounted cycle costs

Values are seconds of accounted CPU time / wall time from the signed summary. Shared setup, source-bank origin, rebind, scoring, and orchestration allocations follow the frozen accounting protocol.

| Generation | Cumulative history | Static history | History withheld |
| --- | ---: | ---: | ---: |
| 0 | 2.191 / 1.839 | 2.231 / 1.861 | 2.257 / 1.889 |
| 1 | 1.493 / 1.245 | 1.502 / 1.242 | 1.494 / 1.232 |
| 2 | 1.497 / 1.246 | 1.498 / 1.232 | 1.529 / 1.264 |
| **Total** | **5.180 / 4.330** | **5.232 / 4.335** | **5.281 / 4.386** |

These small differences are descriptive for this four-task-per-generation pilot. The summary explicitly declines a full-lifetime-cost claim because primitive procedure authoring cost is unavailable. The source-bank origin cost uses the prior two-pair v7 cycle cumulative-arm generation-zero lifecycle allocation, not a bank-only marginal cost. The signed v7 summary and source/seed component receipts are now available in the [two-pair v7 cost evidence](evidence/native_pair_cumulative_history_two_pair_v7_summary.json): they expose source-material creation, seed roster generation and signing, seed-bank scoring, and the aggregate source/seed allocation already included in the cycle totals. Primitive-program authoring remains unavailable. Cross-profile bank-rebind cost was measured separately.

## Interpretation and next step

This pilot shows a narrow correction pattern: a source-profile preference initially transferred negatively, fallback recovered the target tasks, and cumulative target outcomes changed later selection while static history stayed stale. It does not demonstrate generalization beyond this fixed pair library and these two profiles, improved held-out accuracy, or a durable improvement to SentientOS's acquisition process.

A next study should keep the native pair grammar and controls, use a fresh target profile and matched tasks, and isolate source-bank marginal creation cost from rebind and execution cost. It should retain the fallback and history-withheld controls and report negative transfer separately from recovery.
