# Context-bound resident-history transfer, response v3 — 2026-12-12

## Result

The history-enabled prompt produced higher task-level accuracy than the paired current-only prompt on fresh probes in the lesson’s matching owner context. Across 64 paired tasks, history won on 46, lost on none, and tied on 18. The preregistered one-sided exact sign test gives p = 1.4210854715202004e-14 (alpha = 0.025).

| Measure | Current only | History enabled |
| --- | ---: | ---: |
| Correct | 0 / 768 | 496 / 768 |
| Wrong | 0 / 768 | 188 / 768 |
| Abstained | 768 / 768 | 84 / 768 |
| Answered | 0 / 768 | 684 / 768 |
| Wrong probe-input copies | 0 | 109 |

The result supports a conditional benefit from supplying this retained lesson to the same owner context. It does not show that Hermes retains the lesson after history is removed, generalizes across memories or contexts, or accumulates developmental improvement through resident writeback. The three prepared context controls were not inferred.

## Evidence custody

The 128 planned calls completed in four original 32-call sessions. Their execution receipt digests, the score receipt digest, and all aggregate metrics are recorded in the [aggregate artifact](../artifacts/experiments/context_bound_history_v8_response_v3_result_20261212.json). The score digest recomputes, and its receipt roster matches the four completed sessions. Prompts, scoring keys, and per-task outputs remain private.

After finding those four complete sessions, a duplicate shard was mistakenly started. It stopped at 24 attempted calls, with 23 completed; its receipt is excluded from the score and it did not read scoring keys. Its partial outputs remain isolated in private custody.

The original source-score file bound before target generation remains preserved with its exact raw SHA-256. The execution source archive’s 48 pinned files match the clean source checkout recorded in the aggregate artifact. No model or GPU calls were made during scoring verification.

This is meaningful evidence that retained experience can guide subsequent behavior on new probes within one owner context. It does not complete the broader SentientOS cognition goal.
