# Three-generation typed-sequence transfer pilot v1

**Status:** historical frozen CPU pilot; saved score closes and policy
attestations were reverified without rerunning the cohort. The freeze pins an
older implementation: 10 of its 31 implementation-file digests differ from
the current branch, which now pins 35 files. Treat these outcomes as a
diagnostic record, not confirmation of the corrected selector or the current
protocol.

## Integrity and scope

The frozen external-source binding matches the source-evidence summary. The
seed close and all three generation closes have valid packet digests and
Ed25519 attestations bound to the frozen protocol, cohort, scorer, and key
identity. All 42 strategy-policy attestations verify, and each policy names
the history prefix required by its recorded condition. The eight-stage
lifecycle checkpoint is complete. All 219 checkpoint-bound process-cost
receipts are present and their totals match the checkpoint.

The frozen depth audit contains six target certificates at minimum candidate
depths 2, 3, and 4, with two tasks at each depth under the typed-sequence
grammar. Certificate digests and the audit digest check. Each generation
compares seven conditions on two matched tasks. The external retained source
summary covers eight source tasks and 16 candidate procedures; its historical
acquisition cost is incomplete. The source evidence records no CUDA or model
inference.

The audit used only the freeze, answer-free source summary, signed score
packets, strategy-policy attestations, checkpoint, and process-cost receipts.
It did not read the task cohort or answer keys. Raw receipts, task material,
and detailed digests remain in private custody. The historical implementation
pin mismatch and the repository's prior profile-scope audit mean the recorded
strategy differences cannot be attributed to prior-generation outcomes under
the corrected selector.

## Independently scored outcomes

Each cell reports correct held-out items out of four for two matched tasks.

| Generation | No library, no history | No library, static history | No library, cumulative history | Ordinary exposure | Library, no history | Library, static history | Library, cumulative history |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| 1 | 0/4 | 0/4 | 0/4 | 0/4 | 4/4 | 4/4 | 4/4 |
| 2 | 0/4 | 0/4 | 0/4 | 0/4 | 4/4 | 4/4 | 4/4 |

Under the frozen historical implementation, the retained procedure library
scored 4/4 on these sequence tasks across all three generations. With the
library, cumulative history matched static history at 4/4 in every generation.
Without the library, both history conditions fell to 0/4 in generations 1 and
2. These are preserved diagnostic outcomes; the implementation-pin mismatch
prevents using them as confirmation of transfer under the corrected selector.

## Did prior outcomes change selection?

The saved policies were compared by matched task profile within each library
setting. Their recorded cumulative arm names the seed plus zero, one, or two
closed-generation histories; the static arm names the seed only. Because the
frozen selector implementation is stale, differences below do not establish
that prior outcomes caused the selected-strategy changes.

| Generation | Setting | Task pairs | Selection changed under cumulative history | Static candidate evaluations | Cumulative candidate evaluations | Static held-out | Cumulative held-out |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | Library | 2 | 0 | 736 | 736 | 4/4 | 4/4 |
| 0 | No library | 2 | 0 | 136 | 136 | 4/4 | 4/4 |
| 1 | Library | 2 | 2 | 2,495 | 5,575 | 4/4 | 4/4 |
| 1 | No library | 2 | 2 | 653 | 653 | 0/4 | 0/4 |
| 2 | Library | 2 | 2 | 5,377 | 5,377 | 4/4 | 4/4 |
| 2 | No library | 2 | 2 | 689 | 689 | 0/4 | 0/4 |

The recorded selections differ on both matched tasks in generations 1 and 2,
in both library settings. The frozen close receipts do not resolve whether
the prior-generation outcome records were eligible for these task profiles
under that selector version. The score and search-work records still show no
accuracy advantage for cumulative over static history. In generation 1 with
the library, cumulative history has more than twice the candidate evaluations
of static history (5,575 versus 2,495). Generation 2 has equal candidate
counts. This historical result is a candidate-cost warning, not evidence of
learning-to-learn.

## Receipt-recorded process costs

The following are arm-specific child-process CPU seconds and summed wall
seconds from the complete bound receipt set. They exclude shared lifecycle
work, which is listed separately below.

| Arm | Gen 0 CPU / wall s | Gen 1 CPU / wall s | Gen 2 CPU / wall s |
| --- | ---: | ---: | ---: |
| Library, cumulative history | 0.44 / 0.895 | 0.70 / 1.144 | 0.63 / 1.096 |
| Library, no history | 0.44 / 0.895 | 0.50 / 0.996 | 0.63 / 1.095 |
| Library, static history | 0.45 / 0.895 | 0.50 / 0.995 | 0.66 / 1.146 |
| No library, cumulative history | 0.41 / 0.895 | 0.18 / 0.332 | 0.18 / 0.332 |
| No library, no history | 0.43 / 0.895 | 0.18 / 0.332 | 0.19 / 0.332 |
| No library, static history | 0.42 / 0.894 | 0.18 / 0.332 | 0.17 / 0.332 |
| Ordinary exposure | 0.41 / 0.895 | 0.18 / 0.331 | 0.18 / 0.332 |

| Shared stage | Child processes | CPU s | Wall s |
| --- | ---: | ---: | ---: |
| External source verification | 2 | 0.15 | 0.331 |
| External source archive publication | 2 | 0.11 | 0.281 |
| Confirmatory cohort preparation | 1 | 2.35 | 2.419 |
| Seed close, shared work | 25 | 9.50 | 12.803 |
| Generation 0 close, shared work | 25 | 9.59 | 12.961 |
| Generation 1 close, shared work | 17 | 6.64 | 8.726 |
| Generation 2 close, shared work | 17 | 7.00 | 9.080 |

Seed acquisition under the no-library/no-history condition adds 36 child
processes, 2.63 CPU seconds, and 5.462 wall seconds. Across all eight stages,
the checkpoint binds 219 child-process receipts totaling 46.03 CPU seconds
and 67.455 wall seconds, with 30,429,184 bytes maximum recorded child memory.
These are not total source-to-target lifecycle costs: the imported source's
historical acquisition cost is missing, and coordinator overhead is not
separately recorded. The reloaded checkpoint also lacks the supervisor's
in-memory runtime-observation reference list, so the audit verified receipt
integrity and checkpoint totals but could not repeat that runtime comparison.

## Interpretation

This historical pilot records apparent cross-generation procedure reuse and
selection differences, but the stale implementation pin prevents confirming
that either reflects the corrected selector. It shows no recorded competence
benefit from cumulative history and has no complete source-to-target cost
ledger. Do not reuse this cohort for confirmation. The next cycle must freeze
the corrected implementation, use fresh matched tasks, and preserve
coordinator/runtime cost observations. Stitch abstractions remain a separate
unqualified treatment and are not part of these results.
