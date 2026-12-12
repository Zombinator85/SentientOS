# Context-bound executable strategy transfer V7 result — 2026-12-12

## Result

V7 replicated a large conditional benefit from including one owner-verified history lesson in Hermes's prompt for fresh, support-free tasks in the same recurrence context. It did **not** establish transfer across memories or contexts, cumulative learning, or resident-memory integration.

| Prompt condition | Correct | Wrong | Input copies (wrong) | Abstentions | Probes |
|---|---:|---:|---:|---:|---:|
| Current only | 0 | 0 | 0 | 768 | 768 |
| History enabled | 496 | 188 | 109 | 84 | 768 |

Across 64 paired tasks, history won on 46, lost on 0, and tied on 18. The preregistered one-sided exact sign test gives `p = 1.4210854715202004e-14` for higher task accuracy with history. The unit of inference is the 64 tasks in this cohort; this is not population evidence across memories.

The history condition produced 496/768 correct answers (64.6%), while current-only abstained on every probe. The 109 wrong input copies are a substantial remaining failure mode: the history condition improves accuracy here without reliably preventing the model from copying an input.

## Design and execution

- The V7 protocol asks whether the same previously scored, owner-verified lesson helps on new probes, with its complete implementation source captured before target generation. It uses one synthetic task family, one source lesson, one owner context, 64 recurring target tasks, and 12 probes per task.
- The source score was reverified before generating targets. V7 used the disjoint target range `[510001, 540001)`. It generated 64 recurring tasks and three mismatch controls; the controls were not inferred.
- The frozen paired plan contained 128 calls across four 32-call sessions. All 128 persisted call receipts validated; no session retried. Scoring opened the 64 recurring target keys only after receipt validation.
- The precommitted source archive contained the scorer used for this result, `score_context_bound_history_v8_corrected.py` (SHA-256 `7918b67cb1816efa28f6fbac8727e0504dcce891684c7f3887f894dd3de9cd51`). Its result receipt has file SHA-256 `011c461e781a39faef1d694c86218e3dfe276dee16e45157b7f25071f3136c29` and semantic digest `sha256:925d7c9b1f9052d59a5b0440d632f60f5af3f188f091d61b53942cb24f940bdf`.

The score-time source owner reloaded and checked the history record, candidate, score-support, and invocation-receipt links, but did not revalidate the writeback admission. A separate read-only follow-up on 2026-12-12 used the current `ResidentDevelopmentalWritebackController.inspect_completed_records` owner and the original admission ledgers. It inspected 65 durable records in each of the three owning cycles and found each of the three exact source records once with its record, receipt, candidate, and admission lineage verified. The private audit receipt SHA-256 is `966edf9cb1db838605ec7ae71337a62ddcfcc6a64cd0a31342a8b93b9c20c2d3`; it binds the same candidate-audit file SHA-256 as the frozen target precommit. This post-hoc check strengthens the source admission evidence but does not change what the score-time owner checked.

## Comparison with V8 r9

The earlier V8 r9 cohort scored 497 correct, 55 wrong (24 input copies), and 216 abstentions in its history-enabled arm. V7 scored one fewer correct answer, with more wrong answers and fewer abstentions. These are separate fresh cohorts, so this comparison is descriptive; no between-cohort effect was preregistered or tested. The similar correct counts replicate the benefit direction, while the changed error/abstention balance argues against treating correctness alone as a sufficient behavioral account.

## Evidence custody

The answer-free aggregate is preserved in the [V7 result artifact](../artifacts/experiments/context_bound_executable_strategy_transfer_v7_result_20261212.json). After the four original sessions completed, a duplicate shard was mistakenly started; it stopped after 24 attempts, with 23 calls completed. It did not read scoring keys and was excluded from the score.

The frozen design is documented in [`context_bound_executable_strategy_transfer_replication_v7_20261212.md`](context_bound_executable_strategy_transfer_replication_v7_20261212.md). Digests below bind the private artifacts; prompts, target keys, raw model outputs, and per-task records remain in owner-restricted local custody and are not published here.

An independent arithmetic audit of the persisted score receipt on 2026-12-12
confirmed its raw file SHA-256, recomputed its canonical receipt digest,
re-summed per-task metrics to the arm aggregates, cross-checked the 64 paired
task outcomes, and reproduced 46 wins, 0 losses, 18 ties with exact sign-test
`p = 1.4210854715202004e-14`. The receipt lists 128 validated call entries.
This audit checked receipt arithmetic and internal consistency; it did not
independently rescore model outputs, open target keys, or read prompts or raw
answers.

- Pre-target source precommit: `sha256:30900a27b417e29a201b1e68ac239d6976cfcb267397a9261e9daa3460940d93`
- Captured source archive file SHA-256: `febfdf4a8bc1cc3fd29e140a779ef00d75b615f8c30a354f36b0c9b06edb36ae`
- Target precommit: `sha256:c4811b028ce537871e6cc97bc2af42168bc938b3b435531942d6772e0399e0d9`
- Target manifest: `sha256:973e5e16a212210b5315fc952e4c5d0b5f039231f38b8ae3666a0629fb86446b`
- Prompt-pair manifest: `sha256:038b042761d2deced2519b47ca2ffc32249d078687c6191ffcd281c7d74b174d`
- Prompt-fit receipt: `sha256:c1b4fc8c3d568b7e5bc11f3ede98cc2e47bad266de407f210471a7f32f1b741a`
- Execution plan: `sha256:a782ca4be39fb6b35227d815a7435fcee1dc363127181e6eb839d10a28bba55b`
- Session receipts: `d1aee96ffcea92d5c6a2788cdd806efba99756f5cc203943e1c47b347ee81c7f`, `3b22a2cd68c13befc163337a3c01bb46fb3ae9f36ed56a96c176048ce67c0002`, `3bc2869aedcd42f0bc99034acb82bf082ecb640e0faa52d027ccdc1a5e4314be`, `f9f1c9b24c4fe0b22bf7f42e550ac28ca05a8b3d220349b6e8bc027e916affea`
- Predecessor V8 r9 score file SHA-256 (verified before target generation): `94bcc3e753f619e5d3d9f29fb5459b1e4784a71b838f4487e1b0ca15203111c2`

## Interpretation and next evidence

This demonstrates prompt-conditioned application of one selected, record- and score-linked history lesson to fresh probes in its owner context. A post-hoc check now independently verifies that the source records passed their original writeback admission lineage. The model received the selected lesson in the history-enabled prompt; the experiment did not use SentientOS resident cognition to retrieve it. It also does not establish that behavior survives a model-process restart, that a rule transfers to a different owner context, or that sequentially accumulated experience improves later learning. The high copy-error count also shows that the observed benefit did not resolve the known copy failure.

The next cognition evaluation should use the existing resident developmental-history path, with the source event and its writeback admission independently reverified, then test a preregistered held-out context under history-present, history-withheld, and history-restored conditions. It must keep target answers and keys outside the acquisition and retrieval path. Until such evidence exists, cumulative transferable learning remains unproven.
