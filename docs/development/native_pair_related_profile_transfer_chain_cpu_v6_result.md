# Native pair-history related-profile transfer: CPU v6

**Status:** completed, signed three-generation CPU pilot. It measures transfer from pre-existing procedure-history banks to one fresh related profile and measures retention of newly scored outcomes across generations. It does not show that those new outcomes changed selection or reduced full target-cycle cost.

## Protocol and custody

The pilot used one fixed inventory of two ordered text-pair procedures and 12 matched target tasks: four tasks in each of three generations. Each task had two support examples, two qualification inputs, and four held-out inputs. The same task packets were run in the cumulative-history, static-history, and history-withheld arms.

Before target generation, an answer-free preflight showed that the four-record static A bank selected one pair while the 20-record cumulative A+C bank selected the other, which was declared as the target pair. The target schedule therefore tests that bounded preflight-selected transfer. It is not an unbiased discovery test over arbitrary target procedures.

The protocol and roster were signed before target generation. A disposable rootless user, mount, PID, and network namespace preflight confirmed that the runner could not see the custodian home, signing key, answer key, or GPU devices. The isolated runner received only the current public task, fixed archive and inventory, and its arm's signed history bundle. Scoring and history extension ran in the custodian process outside the runner. The saved protocol, roster, and generation receipts verify with the included custodian public key.

Public evidence:

- Protocol digest: `sha256:1b177d465660a030999f8d456d6ebb75043d7393f7a928ed45083935602c71e1`
- Roster digest: `sha256:ab6ce24b6401bc68e34d441e3af10219b1e636e236d3ff92e8fdfde7bfc1accf`
- Signed cost and selection audit: `sha256:99d1f9d199d85aef7b30b8e84870c77e0cc8c42f5ad586dd87a0e0017782420c`
- [Audit JSON](evidence/native_pair_transfer_chain_cpu_v6_cost_audit.json) and [detached signature](evidence/native_pair_transfer_chain_cpu_v6_cost_audit.sig)

The public evidence contains no task inputs, answer values, raw worker responses, private keys, or machine-specific paths. The pilot used no model inference, CUDA, or GPU.

## Results

Every arm qualified all four tasks and scored all 16 held-out items correctly in every generation.

| Generation | Arm | Ordered-pair evaluations | Candidate-example evaluations | Fallback tasks | Qualification | Held-out |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Cumulative history | 8 | 32 | 0 | 4/4 | 16/16 |
| 0 | Static history | 24 | 64 | 4 | 4/4 | 16/16 |
| 0 | History withheld | 16 | 64 | 0 | 4/4 | 16/16 |
| 1 | Cumulative history | 8 | 32 | 0 | 4/4 | 16/16 |
| 1 | Static history | 24 | 64 | 4 | 4/4 | 16/16 |
| 1 | History withheld | 16 | 64 | 0 | 4/4 | 16/16 |
| 2 | Cumulative history | 8 | 32 | 0 | 4/4 | 16/16 |
| 2 | Static history | 24 | 64 | 4 | 4/4 | 16/16 |
| 2 | History withheld | 16 | 64 | 0 | 4/4 | 16/16 |

The cumulative bank selected the target pair on all four tasks in every generation without fallback. Static history selected the other pair and fell back on all four tasks. The no-history arm exhaustively evaluated both pairs. Relative to no history, cumulative history halved ordered-pair and candidate-example evaluations. The fallback preserved final scores for static history.

The cumulative arm appended four independently scored outcomes after each generation. Its retained history grew from 20 source records to 24, 28, then 32. Each later generation scanned the prior appended outcomes. However, the A+C source bank had already selected the target pair before target tasks existed; the pair selection remained unchanged in all three generations. This pilot therefore demonstrates retained and reused history, but does **not** show that newly acquired outcomes changed selection.

## Accounted target-cycle costs

Values are CPU seconds / wall seconds. The corrected audit allocates target-roster creation equally across arms in generation 0, includes per-arm runner and worker execution, scorer process and wrapper costs, and orchestration, and charges history extension only to the cumulative arm.

| Generation | Cumulative history | Static history | History withheld |
| --- | ---: | ---: | ---: |
| 0 | 1.517 / 1.262 | 1.505 / 1.245 | 1.502 / 1.241 |
| 1 | 1.509 / 1.265 | 1.498 / 1.243 | 1.507 / 1.245 |
| 2 | 1.507 / 1.263 | 1.501 / 1.248 | 1.493 / 1.234 |
| **Total** | **4.532 / 3.790** | **4.505 / 3.735** | **4.502 / 3.720** |

The cumulative arm's measured target-cycle cost was slightly higher than both controls despite using less pair and candidate work. Source A/A+C bank creation and primitive procedure-authoring costs are outside these totals, so they are not full-lifetime costs. The answer-free selection preflight cost (14.4 ms CPU / 44.6 ms wall) is reported separately and is not allocated to arms.

## Interpretation

This is a narrow positive result for cross-profile transfer of a qualified pair preference and for preserving independently scored outcomes across three custodian restarts. It also gives a null result on whether the new target-profile outcomes improve selection: the initial A+C bank already chose the target and later choices did not change. Search work fell, but measured target-cycle lifecycle cost did not.

The next experiment should keep this native grammar and matched controls while making the new outcomes consequential to a later selection decision, or test a fresh independently predeclared target where the initial bank does not already select the eventual target. It should retain the no-history and fallback controls and keep source-bank creation costs separate from target-cycle costs.
