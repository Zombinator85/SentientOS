# Context-bound resident-history transfer, response v3 — V8 cohort result

## Correction

The previous artifact at this path reported 496 correct answers and carried execution-plan digest `sha256:a782ca4be39fb6b35227d815a7435fcee1dc363127181e6eb839d10a28bba55b` and score-receipt file SHA-256 `011c461e781a39faef1d694c86218e3dfe276dee16e45157b7f25071f3136c29`. Those bindings match the separate V7 result, not this V8 response-v3 cohort. The V7 aggregate is preserved in the [V7 result artifact](../artifacts/experiments/context_bound_executable_strategy_transfer_v7_result_20261212.json).

This corrected V8 result is bound to execution plan `sha256:a9dc1d964cd96e4ce064a68470b01794b2e022080aa4d1b8773f4f82edfc8fb1` and score-receipt file SHA-256 `e35d1085c42b355f88f3651600fa12a9aa1fdd2539b94c96ea4d01aab84b2c30`. The receipt’s semantic digest is `sha256:4d66ee9d7b631a70a05b80deed92c1091b452b2b816118b51f1932aa82ac6eed`.

## Result

Across 64 paired tasks, the history-enabled prompt won on 41, lost on none, and tied on 23. The preregistered one-sided exact sign test gives `p = 4.547473508864641e-13` (alpha = 0.025).

| Measure | Current only | History enabled |
| --- | ---: | ---: |
| Correct | 0 / 768 | 465 / 768 |
| Wrong | 0 / 768 | 171 / 768 |
| Abstained | 768 / 768 | 132 / 768 |
| Answered | 0 / 768 | 636 / 768 |
| Wrong probe-input copies | 0 | 144 |

This is evidence that supplying the selected lesson changed subsequent answers and raised task-level accuracy in its matching owner context. All 144 input copies were wrong. The current-only arm abstained on every probe, so this cohort does not establish a general competence gain over a non-abstaining baseline.

## Design and execution

The frozen V8 response-v3 cohort used one candidate lesson and one owner context, with 64 recurring target tasks and 12 probes per task. Three prepared context controls were not inferred. All 128 planned calls completed in four 32-call shards without retry. The answer keys were read only after all four shards had been validated.

The score was produced by a derived scorer bound to the saved receipts. Its audit records corrections to model-authority ID validation, per-shard paired-task count validation, and reading history-selection status from the prompt-pair manifest. The pinned original scorer was left unchanged. The corrected scorer SHA-256 is `b3a41f35a2569a22761dd2731bb5030b544503fde22691ffc824fa61ac7b4469`; the aggregate audit digest is `sha256:f461efa933a2e2258b89d77ceddf9f8122f87483d1f1a6aafe2117daa93ee849`.

## Probe-overlap qualification

A post-hoc, answer-free comparison found 29 exact probe-input values shared with the separate V7 cohort, affecting 22 V8 tasks and 23 V7 tasks. No task digests or complete task probe sets overlapped. The V8 result is a separate cohort, but it is not fully input-disjoint from V7 and should not be described as a wholly independent probe replication. Future held-out cohorts should exclude both evaluated input sets.

## Limits and custody

This result is conditional on one synthetic rule, one selected lesson, one owner context, and the pinned Hermes model/runtime. It does not establish persistence after removing the lesson, transfer across memories or contexts, cumulative learning, or resident-memory integration. The result artifact is aggregate-only; prompts, scoring keys, probe values, and per-task outputs remain private.

The source archive contains 48 pinned implementation files and matches the clean runner checkout at `8fee657e61119e08518eb9e23465dd8101aa8d75`. The corrected aggregate artifact records the target precommit, target manifest, execution plan, prompt-pair manifest, score receipt, scorer provenance, and overlap-audit bindings.

This remains evidence of conditional history-guided behavior, not completion of the broader SentientOS cognition goal.
