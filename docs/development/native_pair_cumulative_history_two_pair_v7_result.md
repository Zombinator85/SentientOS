# Native two-pair cumulative-history cycle: CPU pilot result

**Status:** completed, signed three-generation CPU pilot. The result demonstrates a narrow effect of retained, independently scored history on ordered-pair selection in one fixed library and target profile. It does not establish general transfer, acquisition of a novel procedure, or model learning.

## Frozen design and evidence

The protocol fixed one two-strategy ordered-pair inventory for text inputs and `sequence_text` outputs, under one target profile. Its signed seed bank contains four scored records: two for each strategy. The archive, pair inventory, seed bundle, and history scope bind to the same frozen profile and archive digests. Each of three generations had four tasks per arm, with static-history, cumulative-history, and history-withheld arms. Static history reused the same four-record seed; cumulative history appended only independently scored outcomes from its prior generation; the withheld arm used a signed empty bundle and exhaustive pair search.

The protocol specifies a fresh user, mount, PID, and network namespace for each task, one task packet visible per worker, and persistent history visible only as a signed bundle. It places the answer key and private signing key outside the runner chroot and specifies independent candidate replay by the scorer. The signed summary records no task inputs or answer values; no model inference, CUDA, or GPU was used.

Public evidence bindings:

- Protocol: `sha256:0177ec06044b73b6a6fdc4052bb0e89569d1f13127ac24253845905d29aac629`
- Task roster: `sha256:084dc86ec9a33eb3f3c62d67d77ed5a7325a82c23682fcb30577d7620f9c3298`
- Source archive: `sha256:5a644070fcd4318ee9afe0f98c376a30bf1803067be891cec543ca1e4a5522ec`
- Ordered-pair inventory: `sha256:8e9bd89c21c77feb406708f1b1e65e91c0448ebe4553a467ec9075b002ffff45`
- Target profile: `sha256:9c0f82bd59903a239dd236545e04ebc77a0a2cdfb223c8f860f5f5a375f5b647`
- Public cycle summary: `sha256:283fc0fc8d979ca46accae1534ba682cb3960a5f12f35d6aa1bdd3ba19f890c8`
- Pinned implementation commit: `41e5c3a66e036211c290c0023fdc866beb52bda5`

The audit recomputed the summary digest, verified all 17 detached signatures listed under the public evidence directory, verified all three generation score-receipt semantic digests and signatures, and confirmed all three cumulative-history bundle digests against the summary. All 30 protocol-pinned files matched their recorded digests: 26 frozen cohort files and four repository files at the pinned commit. On current `main`, three of those four repository files remain byte-identical; the fourth differs only by a later addition of Boolean to the allowed output types. The pilot uses `sequence_text` output, so that later allowlist change is outside its execution path.

Private keys, answer material, task packets, and raw worker responses remain outside Git. This report uses the saved signed evidence; it does not rerun the cohort or independently reproduce the scorer.

## Results

Every arm qualified all four target tasks and scored all 16 held-out items in every generation. The table reports the signed aggregate counts.

| Generation | Arm | Fallback tasks | Ordered-pair evaluations | Candidate-example evaluations |
| --- | --- | ---: | ---: | ---: |
| 0 | Cumulative history | 4/4 | 24 | 64 |
| 0 | Static history | 4/4 | 24 | 64 |
| 0 | History withheld | 0/4 | 16 | 64 |
| 1 | Cumulative history | 0/4 | 8 | 32 |
| 1 | Static history | 4/4 | 24 | 64 |
| 1 | History withheld | 0/4 | 16 | 64 |
| 2 | Cumulative history | 0/4 | 8 | 32 |
| 2 | Static history | 4/4 | 24 | 64 |
| 2 | History withheld | 0/4 | 16 | 64 |

The public comparison records that cumulative and static history selected different strategies on all four matched tasks in both generations 1 and 2. Cumulative history selected the precommitted target strategy on all four tasks in each later generation; static history selected it on none and invoked support-fit fallback on all four. In generation 0, both history arms invoked fallback on all four tasks. The cumulative arm then appended only its own scored outcomes.

Across generations 1 and 2, cumulative history used 64 candidate-example evaluations versus 128 for either static history or the history-withheld arm. The final qualification and held-out scores were equal across arms, so the observed gain is reduced candidate evaluation after history changed selection, not higher accuracy. Fallback kept the static arm's final scores intact.

## Source and seed setup receipts

The [signed cycle summary](evidence/native_pair_cumulative_history_two_pair_v7_summary.json) and answer-free component receipts are preserved with their detached signatures and custodian public key. The summary marks source-material creation and historical seed-bank creation costs available. It allocates the shared source and seed setup equally across all three arms in generation 0: 452.922325 ms CPU and 374.840306 ms wall per arm, or 1.358767 CPU seconds and 1.124521 wall seconds across the three arms. Those allocations are already included in the cycle totals above.

| Measured component | CPU | Wall |
| --- | ---: | ---: |
| [Source-material creation and validation](evidence/native_pair_cumulative_history_two_pair_v7_source_material_cost.json) | 3.007 ms | 5.437 ms |
| [Seed roster generation](evidence/native_pair_cumulative_history_two_pair_v7_seed_roster_generation_cost.json) | 6.713 ms Python + 9.503 ms signing child | 14.575 ms |
| [Independent seed-bank scoring](evidence/native_pair_cumulative_history_two_pair_v7_seed_bank_cost.json) | 6.326 ms | 21.347 ms |

The three primitive programs were supplied to the archive builder. Their authoring cost is unavailable, so this setup accounting does not establish full-lifetime acquisition cost or an end-to-end learning-efficiency gain. The signed aggregate includes source-material creation, seed roster, seed runner, and seed-bank scoring setup; the individually published component receipts do not expose a separate seed-runner figure.

## Typed composition depth audit

The frozen archive contains three one-operation source procedures: `text_reverse` (`text` to `text`), `text_split_whitespace` (`text` to `sequence_text`), and `sequence_reverse` (`sequence_text` to `sequence_text`). Its two eligible pairs are `text_reverse` followed by `text_split_whitespace`, and `text_split_whitespace` followed by `sequence_reverse`.

In the current typed operator grammar, `text_split_whitespace` is the only one-operation primitive from `text` to `sequence_text`; `sequence_map_text` starts from `sequence_text`, so it is not a one-operation alternative for these inputs. The frozen archive likewise has only one single-operation procedure with the `text` to `sequence_text` signature: `text_split_whitespace`. The pinned executor ran both pair compositions and that one-operation procedure on a synthetic witness string outside the frozen cohort. For example, on `ab c`, the one-operation result is `[ab, c]`; the two pair results are `[c, ba]` and `[c, ab]`. Since the type-compatible one-operation set in this frozen library has only that member, neither pair is equivalent to a one-operation program in the declared grammar. This establishes two-operation functional depth for the frozen inventory; it does not establish irreducibility under a larger or different grammar.

## Accounted costs and limits

The signed summary reports the following per-arm accounted cycle costs, including measured runner and launch work and explicitly allocated shared costs. Values are milliseconds.

| Generation | Cumulative CPU / wall | Static CPU / wall | Withheld CPU / wall |
| --- | ---: | ---: | ---: |
| 0 | 2,013.485 / 1,686.558 | 1,996.641 / 1,658.313 | 2,016.619 / 1,676.742 |
| 1 | 1,533.599 / 1,284.616 | 1,546.477 / 1,285.838 | 1,537.200 / 1,271.699 |
| 2 | 1,619.947 / 1,354.493 | 1,555.566 / 1,289.839 | 1,549.879 / 1,285.266 |
| **Total** | **5,167.031 / 4,325.667** | **5,098.684 / 4,233.990** | **5,103.698 / 4,233.707** |

Cumulative history therefore did not reduce the reported cycle-accounted CPU or wall time: it was about 68 ms CPU and 92 ms wall above static history, and about 63 ms CPU and 92 ms wall above history withheld. The summary explicitly declines a full-lifetime-cost claim because primitive program authoring cost is unavailable. These data support a selector-work reduction, not an end-to-end efficiency improvement.

This result closes the specific exact-profile pair-coverage gap for the frozen two-strategy inventory: the seed bank has two independently scored observations per eligible strategy, and its archive, inventory, and target-profile bindings match the cycle protocol. It remains one fixed library and one profile, with four matched tasks per generation. The depth audit is scoped to the current typed operator grammar and this frozen inventory. The cycle does not establish transfer across profiles, acquisition of new procedures, or recursive improvement of the acquisition process.

The next useful study should keep the native typed composition path and test a distinct fresh target profile with exact pair coverage and complete authoring plus execution costs. It should preserve the same matched controls and report negative transfer separately from fallback recovery.
