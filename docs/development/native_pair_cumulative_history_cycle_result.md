# Ordered-pair cumulative-history cycle: CPU pilot result

**Status:** completed, signed, small bounded pilot. This is a history-guided selector result in one fixed procedural library, not a general learning or model-improvement claim.

## Question

Does scorer-backed history from earlier acquisitions change later ordered-pair procedure selection on fresh inputs, and does that reduce the full cost of the cycle?

The pilot used the same four-pair procedure inventory, archive, task profile, and 18-pair maximum budget in all three arms:

- **Static history:** the same signed eight-record seed bank in every generation, with support-fit fallback.
- **Cumulative history:** the seed bank in Generation 0, then an append-only bank of independently scored outcomes from the cumulative arm, with support-fit fallback.
- **History withheld:** a signed empty bank and exhaustive search.

Every generation reused the same four matched task packets across arms. Each task had two labeled support examples, two qualification inputs, and four held-out inputs. The 96 task inputs were disjoint across the three generations and from previously released public task inputs. Each generation targeted the same precommitted non-default pair strategy; this is a controlled distribution-shift stress on one library, not a broad transfer sample.

The runner received only the archive, pair inventory, signed history bundle, support labels, and unlabeled qualification/held-out inputs. A rootless user, mount, PID, and network namespace with a chroot was used for each worker. The disposable preflight found no custodian key, answer key, home tree, or GPU device path inside that boundary. A separate custodian process held the answer key, scored responses, and signed receipts and history extensions. The scorer independently replayed reported candidate programs from the pinned archive. Hermes, model inference, CUDA, and GPU were not used.

Protocol digest: `sha256:297f075a2df8491643f1352d5d0eaaf5aa86fc6907b7ad6e3ddc6d6b6ce75e66`

Public summary digest: `sha256:08de8e6814a56974d20d466d17be65ecd79ecd6ce23a576437c23d5eebec7bb0`

Pinned implementation: `a4112efe45f232f5ef56a81ad81773674a47298e`

The summary has a custodian signature. Task inputs, answer values, raw worker responses, private keys, and scorer receipts remain outside the repository.

## Scored outcomes

All three arms qualified the target on **4/4 tasks** and scored **16/16 held-out items** in each generation.

| Generation | Arm | Target selected before fallback | Fallback tasks | Pair evaluations | Candidate example evaluations |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | Static history | 0/4 | 4/4 | 20 | 128 |
| 0 | Cumulative history | 0/4 | 4/4 | 20 | 128 |
| 0 | History withheld | N/A | N/A | 16 | 128 |
| 1 | Static history | 0/4 | 4/4 | 20 | 128 |
| 1 | Cumulative history | 4/4 | 0/4 | 16 | 32 |
| 1 | History withheld | N/A | N/A | 16 | 128 |
| 2 | Static history | 0/4 | 4/4 | 20 | 128 |
| 2 | Cumulative history | 4/4 | 0/4 | 16 | 32 |
| 2 | History withheld | N/A | N/A | 16 | 128 |

“Candidate example evaluations” counts support, qualification, and held-out predictions for every candidate the worker evaluated, including candidates that later failed qualification. Held-out correctness was scored only for qualified candidates.

In Generation 0, cumulative and static history used the same seed and selected the same procedure. After the cumulative arm's Generation 0 outcomes were scored and retained, its selector chose the target on all four Generation 1 tasks and again on all four Generation 2 tasks. Static history chose it on none. The matched cumulative and static selections differed on **4/4 tasks in both later generations**. The cumulative bank grew from 8 seed records to 24, then 28, then 32 records.

The selection change reduced candidate example evaluations from 128 to 32 per generation in the cumulative arm in Generations 1 and 2. Support fallback preserved accuracy in the static arm, but it ran on all four of its tasks in every generation. The no-history arm exhaustively searched the four-pair inventory each time.

This demonstrates that retained, independently scored outcomes changed later selector behavior across fresh worker processes. The pilot found no held-out accuracy difference: all arms were perfect on this small target set. Because the static arm retained fallback, this does not measure the accuracy impact of history without recovery.

## Lifecycle cost

Lifecycle costs include each arm's isolated worker and launch, task-roster generation, shared scoring, cumulative history extension, and measured orchestration overhead. Shared roster, scorer, and orchestration costs are allocated equally across the three arms. History extension is charged to the cumulative arm. Times below are rounded to milliseconds.

| Generation | Arm | Accounted CPU seconds | Accounted wall seconds |
| --- | --- | ---: | ---: |
| 0 | Static history | 5.137 | 4.249 |
| 0 | Cumulative history | 4.963 | 4.107 |
| 0 | History withheld | 5.032 | 4.100 |
| 1 | Static history | 5.045 | 4.056 |
| 1 | Cumulative history | 5.024 | 4.061 |
| 1 | History withheld | 5.491 | 4.451 |
| 2 | Static history | 5.076 | 4.245 |
| 2 | Cumulative history | 5.628 | 4.854 |
| 2 | History withheld | 5.361 | 4.550 |
| **Total** | **Static history** | **15.258** | **12.549** |
| **Total** | **Cumulative history** | **15.615** | **13.022** |
| **Total** | **History withheld** | **15.884** | **13.100** |

Cumulative history used fewer candidate example evaluations than either comparison in Generations 1 and 2, but its accounted total remained about **2.3% higher in CPU** and **3.8% higher in wall time** than static history. It was slightly below the exhaustive arm in this run, by about **1.7% CPU** and **0.6% wall time**. These small four-task batches do not establish a general lifecycle saving. History verification and extension are included in the accounting; historical seed-bank and source-archive acquisition costs are unavailable.

## Interpretation and limits

The useful result is specific: in one fixed four-pair library and one exact task profile, scorer-backed outcomes changed the next generation's selector choice and reduced the number of candidates evaluated while preserving qualification and held-out accuracy.

The full lifecycle-cost result is null relative to static history. The trial also uses one target strategy across all generations, four matched tasks per generation, and the same finite candidate inventory. It does not test cross-profile transfer, discovery of a previously absent procedure, composition-library growth, correction of obsolete knowledge, model learning, or recursive improvement of acquisition itself.

The next experiment should keep the native typed composition path and isolate where history verification and extension costs arise. It should use a larger fresh matched roster only if the cost decomposition supports a clear testable reason. This pilot does not justify expanding the grammar or claiming general developmental improvement.

## Batched-runtime follow-up on a fresh roster

A separate three-generation CPU cohort tested a specific measurement issue in the preceding pilot: per-task rootfs provisioning and launcher setup could dominate the selector's candidate-work savings. The protocol and runner implementation were frozen before generating a new 12-task roster. Each arm-generation provisioned one read-only runtime, then exposed one task packet at a time to a fresh rootless namespace and worker process; the packet and output were removed before the next task. The custodian and answer key remained outside the worker boundary. A disposable canary first reproduced all 12 prior Generation 1 response digests exactly. The confirmatory cohort used fresh inputs. No model inference, CUDA, or GPU was used.

Protocol digest: `sha256:63fc934959aa525f1a91885eac9cc1ae04ae4f12b971263a78230331a39249ef`

Roster digest: `sha256:e698aefc7fc6da3759fd3e15fb2c2f6d9129af633a5b47506956e74c4a04c151`

Public summary digest: `sha256:53400e95fdd42c7e65d82d25f6fa6b3b92d6757495aa03404a600ab22ab12a89`

The custodian signature and all generation score, launch, and arm-journal signatures verified after reduction. Public task packets contained no answers. As in the earlier pilot, the three arms received matched tasks and the same four-pair inventory; cumulative history alone received its own prior scored outcomes.

| Generation | Arm | Target selected | Qualified | Held out correct | Candidate example evaluations | Fallback tasks |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Static history | 0/4 | 4/4 | 16/16 | 128 | 4/4 |
| 0 | Cumulative history | 0/4 | 4/4 | 16/16 | 128 | 4/4 |
| 0 | History withheld | N/A | 4/4 | 16/16 | 128 | 0/4 |
| 1 | Static history | 0/4 | 4/4 | 16/16 | 128 | 4/4 |
| 1 | Cumulative history | 4/4 | 4/4 | 16/16 | 32 | 0/4 |
| 1 | History withheld | N/A | 4/4 | 16/16 | 128 | 0/4 |
| 2 | Static history | 0/4 | 4/4 | 16/16 | 128 | 4/4 |
| 2 | Cumulative history | 4/4 | 4/4 | 16/16 | 32 | 0/4 |
| 2 | History withheld | N/A | 4/4 | 16/16 | 128 | 0/4 |

The cumulative and static selectors differed on all four matched tasks in both later generations. Cumulative history cut candidate-example evaluations from 128 to 32 in each later generation. Qualification and held-out results were perfect in all arms, so this cohort again demonstrates changed selection and search work, not an accuracy gain.

| Generation | Static CPU / wall seconds | Cumulative CPU / wall seconds | Withheld CPU / wall seconds |
| --- | ---: | ---: | ---: |
| 0 | 1.507 / 1.200 | 1.476 / 1.181 | 1.474 / 1.164 |
| 1 | 1.513 / 1.222 | 1.466 / 1.197 | 1.472 / 1.179 |
| 2 | 1.472 / 1.144 | 1.490 / 1.173 | 1.467 / 1.145 |
| **Total** | **4.492 / 3.566** | **4.432 / 3.551** | **4.413 / 3.488** |

With batched runtime setup, cumulative history's measured lifecycle total was about **1.3% lower in CPU** and **0.4% lower in wall time** than static history, and about **0.4% higher in CPU** and **1.8% higher in wall time** than history withheld. These small differences are near parity, not evidence of a reliable lifecycle saving. The earlier per-task setup obscured the selector's work reduction; batching makes that reduction visible, but does not turn it into a meaningful end-to-end advantage here. Historical seed-bank and source-archive acquisition costs remain unavailable, so the signed summary explicitly makes no full-lifetime-cost claim.

This independent fresh-roster replication strengthens the narrow claim that retained scored history changes native pre-enumeration pair selection and reduces candidate evaluations for this fixed profile. It does not establish a general acquisition-cost curve, transfer to other profiles or libraries, protection from negative transfer, or recursive improvement. The next step remains a small, predeclared pair roster with complete cost coverage if a new cohort can test a concrete missing dimension; increasing the search budget or widening the grammar is not justified by these results.


## Effective task complexity under the primitive grammar

A read-only semantic audit checked the runner's pair assembly against the primitive operation language. Both archived source procedures are single integer-affine operations, and their composition remains in that same operation family. Each of the four ordered-pair candidates is therefore exactly equivalent to one allowed integer-affine primitive across the full declared input domain. The finite-domain check covered every input, not only the acquisition or held-out examples.

This does not invalidate the history-selection result: the selector still chose a different one of four archived ordered-pair candidates after cumulative outcomes, and that choice reduced candidate evaluations. It does narrow what the tasks demonstrate. Their functional complexity is one primitive operation, even though the selected candidate has a two-procedure lineage. The cohort measures history-guided selection among known pair candidates; it does not demonstrate acquiring an irreducible multi-operation behavior.

A stronger complexity baseline should use qualified native procedures whose composition cannot be represented by one allowed primitive, and should verify that irreducibility against the declared operation grammar before freezing tasks.
