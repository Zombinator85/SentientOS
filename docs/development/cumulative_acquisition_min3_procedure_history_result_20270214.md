# Three-generation procedure-history CPU pilot (minimum cohort)

## Result and scope

This completed CPU-only pilot exercised three acquisition generations with two
fresh target tasks per generation. It compared the matched no-history,
static-history, and cumulative-history conditions with and without the
retained procedure library, plus ordinary exposure and a separate primitive,
retained-static, and retained-cumulative procedure-history treatment. The
pilot ran against the implementation pinned at `0c788ad980d74c8644bc07d0f5bb73b0def0a9f0`.

All primary arms qualified 2/2 tasks in every generation. Held-out scores were
identical across arms: 16/16 in generation 0, then 8/16 in each of generations
1 and 2. The separate procedure-history treatment had the same qualification
and held-out scores. The small cohort and lower later-generation held-out
scores make this a bounded descriptive result, not evidence of general
competence or improved learning.

## Did cumulative outcomes change later selection?

For matched cumulative-versus-static conditions, neither the selected strategy
nor the selected program changed on either task in any generation. Cumulative
history received 1, 2, and 3 verified source closures in generations 0, 1,
and 2; static history remained restricted to the one seed closure. Thus the
additional outcomes were available to the selector, but they did not change
the choices relative to static history in this cohort.

Compared with no history, the selected strategy differed on both generation-2
tasks, while the selected program remained the same on both. In generations 0
and 1, strategy and program choices matched. This is evidence of a strategy
choice difference relative to withheld history in generation 2, not a change
to the acquired candidate or a demonstrated performance benefit.

## Candidate work and scored outcomes

The following candidate-example execution counts were the same with and
without the retained procedure library for the three primary history
conditions:

| Generation | No history | Static history | Cumulative history |
| ---: | ---: | ---: | ---: |
| 0 | 72 | 72 | 72 |
| 1 | 1,032 | 1,032 | 1,032 |
| 2 | 22,212 | 18,324 | 18,324 |
| Total | 23,316 | 19,428 | 19,428 |

Static and cumulative history each used 3,888 fewer candidate-example
executions than no history over the three generations (16.7%). Cumulative
history did not reduce candidate work relative to static history. All three
conditions had identical qualification and held-out results. Candidate work
is not lifecycle cost: selector, history processing, archive, shared setup,
scoring, and closure costs must also be considered.

In the separate procedure-history treatment, candidate-example executions by
generation were:

| Generation | Primitive | Retained static | Retained cumulative |
| ---: | ---: | ---: | ---: |
| 0 | 72 | 180 | 180 |
| 1 | 1,032 | 1,140 | 1,152 |
| 2 | 22,212 | 22,320 | 22,344 |

Each arm qualified 2/2 tasks per generation and matched the primary held-out
scores. The archive advanced by two qualified procedures each generation, but
retained-procedure search did not reduce candidate work against primitive-only
search in this pilot.

## Accounted process cost

The verified process-cost audit bound 1,438 process-cost receipts to the
checkpoint, with no missing or extra receipts. Across the complete recorded
lifecycle, the audit totaled 339.890 CPU seconds and 508.173 summed process
wall seconds. Shared lifecycle setup accounted for 137.500 CPU seconds and
152.756 summed process wall seconds across 187 processes. The remaining
process-cost decomposition reconciled as follows:

| Component | CPU seconds |
| --- | ---: |
| Primary arms, all generations | 184.750 |
| Procedure-history treatment arms | 14.840 |
| Archive material | 0.660 |
| Close operations | 2.140 |
| Shared lifecycle setup | 137.500 |
| Total | 339.890 |

Primary-arm CPU totals across all three generations were:

| Library setting | History condition | CPU seconds |
| --- | --- | ---: |
| No library | No history | 5.130 |
| No library | Static history | 4.570 |
| No library | Cumulative history | 5.320 |
| Library | No history | 53.680 |
| Library | Static history | 54.590 |
| Library | Cumulative history | 56.370 |

Cumulative history cost more CPU than static history in both settings: 0.750
additional seconds without the library and 1.780 with it. It also cost more
than no history in this small cohort. These are recorded process CPU totals;
the available consolidated audit did not expose a verified per-generation
CPU split, so no per-generation cost allocation is claimed. Its lifecycle
total includes ordinary exposure and other shared processes, which are not
broken out in the condition table above. These measurements do not show
lifecycle savings from cumulative history.

Per-task policy cost is already included in process costs; adding the
per-task policy summaries again would double-count it.

## Evidence and limits

The source, seed, and six relevant generation close packets were checked by
their expected digests and signatures using the pinned scorer implementation.
The lifecycle cost audit was complete and matched the checkpoint. Task and
answer values, keys, raw receipts, and machine-specific paths remain in
private custody and are not included here.

Public evidence bindings:

- Implementation pin: `0c788ad980d74c8644bc07d0f5bb73b0def0a9f0`
- Protocol: `sha256:9968c02a38bd7c147fe4caad39a53fa6b7b850307f160160b7ba7b5d7fc0c50c`
- Source close: `sha256:9a02ea13f02bc21823921fdd40d9f408857a7cdbcac0e4a6e124f358ce6afbf8`
- Seed close: `sha256:5600911c4d25d0018f0064a26f3c5d58ea85f1af23d9b0a4c2a56c3ccfb11df4`
- Checkpoint: `sha256:7f86a9a607f32b5c090a9165207e44696c2a5ef247efac5be51a1f2d20ea74a8`
- Process-cost audit: `sha256:25e963d91a0f28dd76fa3234ea024c7bf4f77dd3dc7a38b526614a6baa94f09a`
- Base close packets, generations 0–2: `sha256:9a7c65166a4b4097cf84f08c5266b6d0daf985793604b6ec07406eaef55409f0`, `sha256:7261907ec4677e54bb7ed8ccb4998e75fe61b106dfaba349c75654bf88255509`, `sha256:dedc02b528b5bf479f3f200bdc7a9858fce33700645631164419545a505b8383`
- Procedure-history close packets, generations 0–2: `sha256:335c1e91df94134e39c66725bc121931a3900795f6f91ebc658ff1e3da2fa204`, `sha256:fb5b17f2493dc2c20388d21f68f64aa98b30339d0175048f8b4f37b430007d94`, `sha256:49976ce30293b6513ff72c774189ee0c8c876ec5528a28a29ce0f7d055cc2831`

This two-task-per-generation pilot is a null result for cumulative-history
benefit and retained-procedure search savings. It does not establish durable
or transferable improvement, lower acquisition cost, or recursive learning.
No GPU, CUDA, or model inference was used.
