# Balanced native pair support-fallback CPU result

**Status:** completed, independently scored four-task CPU pilot. It tests selection and support fallback over a previously qualified procedure bank. It does not test new acquisition or recursive learning.

## Frozen protocol and custody

The protocol fixed one fresh task for each of the four eligible ordered pairs in the existing integer-affine archive. All three arms received the same four answer-free task packets, with two support examples, two qualification inputs, and four held-out inputs per task:

- **History only:** select and execute the pair chosen from the cumulative history bank, without fallback.
- **Support fallback:** use that same history selection, check its predictions against the two authorized support examples, and search the same inventory when the selected pair does not fit.
- **History withheld:** use the signed empty-history bundle and search the same inventory.

The existing cumulative bank contains six independently scored records for each exact pair. Its signature, archive binding, and inventory binding verified. The four new targets were generated only after the protocol was signed. All 32 task inputs were unique and disjoint from 328 inputs in prior public task packets.

The learner ran in rootless user, mount, PID, and network namespaces with a chroot containing only pinned code, the archive, inventory, signed history bundle, and answer-free task packet. A disposable preflight found no custodian paths, `/home`, or GPU device nodes in the runner. The sealed answer key was scored outside that boundary after all 12 responses were produced. Protocol, freeze, roster, history-bank, score-receipt, and postscore-audit signatures verified.

Evidence bindings:

- Protocol: `sha256:33e0fa1caad92c232dd8680db55eb95ef7b7e4f9a04a0ca4aedfa81dedc662f7`
- Freeze: `sha256:edd47e43a5ae4156cf784b18d81c80f1c3c6281de56867d6d4e64b6f8654639d`
- Roster: `sha256:b412575c12caa71a4b29a344a9a809244a87d145e0b44c364100fa899392bcf0`
- Independent score receipt: `sha256:7c4c190ceb646b4b75334ae635cdf4fc5ef319923e017970eb89af294bc59291`
- Postscore audit: `sha256:c27ba1c5d29d8b90f2ad4e1a870921042bd2f3d337ee0c18432882f43bd3ba6f`
- Cumulative history bank: `sha256:2df375d54265bf00f177c1c4cc6493e2552729f5f15ee6082a182a97d94b3a8f`
- Pair inventory: `sha256:22b36345d983f1236fbb63a340c6e15e6b8f6a17d9826a24bf92d14b72397bbb`

No model inference, CUDA, or GPU use occurred. Raw receipts, task packets, answer material, private keys, and machine-specific paths remain in private study custody. A public-safe aggregate and signed postscore audit are available in [the published evidence](evidence/native_pair_balanced_support_fallback_cpu_v1/summary.json).

## Results

| Measure | History only | Support fallback | History withheld |
| --- | ---: | ---: | ---: |
| Matched tasks | 4 | 4 | 4 |
| Target candidates found | 1/4 | 4/4 | 4/4 |
| Target qualified | 1/4 | 4/4 | 4/4 |
| Target held-out items correct | 4/4 | 16/16 | 16/16 |
| Tasks triggering fallback | 0/4 | 3/4 | 0/4 |
| Primary ordered-pair evaluations | 4 | 4 | 16 |
| Fallback ordered-pair evaluations | 0 | 12 | 0 |
| Total ordered-pair evaluations | 4 | 16 | 16 |
| Candidate-example evaluations | 32 | 104 | 128 |
| Separate support-probe evaluations | 0 | 8 | 0 |

History-only selected the target pair for one task and missed the other three. Support fallback triggered on those three, found the correct targets, and passed all their qualification and held-out checks. History withheld also found and qualified all four targets through exhaustive search.

Fallback used 18.75% fewer candidate-example evaluations than exhaustive search. Counting its separate support probes, it used 112 versus 128 example executions. It still performed the same 16 ordered-pair evaluations as exhaustive search.

## Measured process cost

| Measured cost | History only | Support fallback | History withheld |
| --- | ---: | ---: | ---: |
| Worker CPU time | 15.077 ms | 22.082 ms | 12.420 ms |
| Worker wall time | 25.771 ms | 32.447 ms | 22.094 ms |
| Isolation-wrapper wall time | 4.272 s | 4.385 s | 4.306 s |
| Child-process CPU time | 5.109 s | 5.230 s | 5.148 s |
| Maximum worker memory | 23.970 MB | 23.966 MB | 23.986 MB |

Fresh target generation took 58.581 ms wall time and 60.639 ms Python CPU time, with 3.305 ms signing-child CPU time. Independent scoring took 10.355 ms wall time and 6.702 ms CPU time. These measurements cover the fresh target stage. Historical source-bank generation and independent scoring costs remain incomplete, so this is not an all-in lifecycle cost comparison.

## Recovered history-bank costs

The 24-record cumulative bundle is traceable to eight seed outcomes and sixteen later outcomes. The sixteen later records map to four tasks in the history-withheld exhaustive arm, with four ordered-pair outcomes per task.

| Source records | Tasks and outcomes | Candidate-example evaluations | Worker CPU / wall | Task generation (unsigned local cost record) | Scoring process (signed) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Eight seed outcomes | 2 tasks, 8 pair outcomes | 32 | 3.466 ms / 3.121 ms | Not recorded | Not recorded |
| Sixteen later outcomes | 4 tasks, 16 pair outcomes | 128 | 10.307 ms / 19.057 ms | 11.870 ms Python CPU, 16.535 ms wall, 5.700 ms signing-child CPU | 3.925 ms CPU, 6.455 ms wall for the full three-arm scoring process |

The signed seed-bank score receipt records 24.035 MB as the maximum worker memory across its two source tasks. It preserves those worker costs and the eight scored outcomes, but the frozen source protocol did not retain task-generation or independent-scoring process costs.

The score receipt for the later sixteen outcomes binds their four-task source cohort, candidate counts, worker CPU and wall measurements, and independent-scoring process cost. The associated task-generation and launcher/child process measurements are in private files carrying protocol and roster digests, but those files have no detached signatures in the preserved public evidence. Treat those values as custodian-recorded measurements, not independently attested cost evidence. Cross-profile adapter preparation time is likewise not included in the signed summary. The missing seed-bank setup costs prevent a complete all-in cost for creating the cumulative bank.

## Interpretation

The balanced roster confirms the specific failure mode: one history-selected pair cannot serve three other pair targets. Support-fit fallback restored qualification and held-out results on those tasks, while preserving the same exhaustive ordered-pair count as the no-history arm. The candidate-example reduction did not become a measured process-time saving: support fallback had higher worker CPU and wall time than exhaustive search in this small run.

This is evidence for fallback as a reliability path over this frozen archive and history bank. It does not show that cumulative history improves on static history, because static history was not an arm here. The prior four-task static-versus-cumulative pilot found no difference on its roster. Neither result establishes a general transfer advantage, lower full lifecycle cost, or improvement in the acquisition process itself.