# Native Pair Target Drift and Correction CPU Pilot

## Result

This pilot tested whether cumulative outcome history can recover after a target procedure changes. It used the existing native ordered-pair composition and history selector, one fixed two-pair library, one exact task profile, and a frozen three-generation target schedule: pair B, then pair A, then pair A. Each generation had four matched tasks in each of three arms:

- **Static history:** the same four-record seed bank in every generation.
- **Cumulative history:** the seed bank plus only independently scored outcomes from earlier cumulative-arm generations.
- **History withheld:** a signed empty history bank and exhaustive search.

All arms qualified the target on 4/4 tasks and scored 16/16 held-out items in every generation. This was true after each arm's allowed fallback or exhaustive search; primary selection was not always correct.

| Generation | Target | Static history chose target | Cumulative history chose target | Cumulative fallback tasks | Cumulative vs static selections changed |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | B | 0/4 | 0/4 | 4/4 | Seed behavior matched by design |
| 1 | A | 4/4 | 0/4 | 4/4 | 4/4 |
| 2 | A | 4/4 | 4/4 | 0/4 | 0/4 |

The target change caused negative transfer in generation 1: cumulative history selected the previous target pair on every task, while the static seed selected the new target pair. Fallback recovered all four tasks. After generation 1's independently scored outcomes were appended, cumulative history selected the target directly on all four generation 2 tasks. Thus, the history affected selection and corrected after a target return, while also showing that stale evidence can temporarily hurt.

## Search and lifecycle costs

Candidate-example evaluations were 160 for cumulative history, 128 for static history, and 192 for history withheld across the three generations. Ordered-pair evaluations were 56, 40, and 48, respectively. The extra cumulative work in generation 1 came from selecting the stale pair and falling back; by generation 2 cumulative search matched static history's 32 candidate-example evaluations and 8 ordered-pair evaluations.

The reducer accounts for measured source-material creation, seed-roster and seed-runner work, seed-bank scoring, task-roster creation, each arm's isolated workers and launch overhead, shared scoring and orchestration, and cumulative-history extension work. Shared costs are allocated equally across arms; extension work is charged to cumulative history.

| Arm | Lifecycle CPU time | Lifecycle wall time |
| --- | ---: | ---: |
| Cumulative history | 5.187 s | 4.325 s |
| Static history | 5.015 s | 4.176 s |
| History withheld | 5.078 s | 4.197 s |

These totals do not show a lifecycle cost advantage for cumulative history in this small pilot. Primitive-program authoring cost is unavailable, so this is not a full lifetime-cost result. The cumulative arm uses fewer candidate evaluations than the no-history arm overall, but its correction and history-maintenance costs erase that apparent advantage here.

## Evidence and execution integrity

The confirmatory protocol and roster were signed before task generation and answer-key creation. The task roster was disjoint from the recorded prior public inputs. The independent scorer retained access to held-out answers; answer values and task inputs are not included in the public summary. The learner workers had no answer-key, home, GPU-device, or signing-key access. No model inference, CUDA, or GPU was used.

During execution, the original private directory contained pre-existing signatures for future cumulative bundles without the corresponding bundle files. Generation 0 produced a signed score receipt and history extension before the pinned scorer stopped at that conflict; generation 1's static-history arm had also completed. Those original artifacts were preserved. A separate recovery copy kept the signed protocol, roster, task packets, seed materials, and completed response packets byte-identical; it removed only the conflicting, unreferenced future signatures and incomplete derived generation-0 outputs in that copy. The pinned coordinator reused the saved generation-0 responses for scoring, validated the saved generation-1 static responses, and ran only the remaining generation-1 and generation-2 arms. It did not regenerate tasks or rerun completed workers.

All 21 signatures covering the protocol, freeze, roster, history bundles, generation score receipts, launch journals, launch-cost receipts, custody-cost receipts, and public summary verified against the frozen custodian public key. Recovery changed no files in the original private directory; its initial partial artifacts remain preserved. Raw receipts, task material, answer key, and recovery copy remain private.

Public evidence bindings:

- Protocol: `sha256:2b30b61189276c28fde4d501765c67941f35f255db1e369583591bdb868830a0`
- Protocol freeze: `sha256:184ff2cd2b27452986e7c495790172525732e6cb86b7e92b8fd5eb64e8325114`
- Roster: `sha256:b5d35ad52cc1f3bf6111df6e41f386562c4ac043d9cc1ddd1bd9b9d925f7c7ed`
- Reduced public summary: `sha256:eb963b63eb50329befd20ca02a56616929aa7d91297988173a19a8a64dd65c0b`
- Pinned SentientOS implementation commit: `6188c415a915db3f180b6441799512b56ed985a4`

## Scope

This is evidence of history-guided procedure selection and correction within one fixed, two-pair library and one exact profile. It does not establish model learning, general recursive improvement, transfer to new profiles, or a lifetime acquisition-cost reduction. The sample is four matched tasks per arm per generation, and the target was selected from the fixed library. Larger or more varied tests should follow only if they preserve these separation and cost-accounting guarantees.
