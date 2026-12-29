# Novel related-profile three-generation acquisition pilot

**Status:** completed small CPU pilot with independently signed generation closes. The result is a null for cumulative-history advantage over static history. The roster has only two target tasks per condition in each generation, and complete lifecycle costs were not measured.

## Frozen scope and audit

The pilot used the current three-generation lifecycle on two related, fresh target profiles:

- Generation 0 used `conditional-modulo3` at declared minimum depth 2.
- Generations 1 and 2 used `double-conditional-modulo3` at declared minimum depth 3.

Each generation contained two tasks in each of seven conditions: library with cumulative history, static history, or no history; the same three history conditions without the procedure library; and ordinary exposure. The source archive was built inside this pilot. No task packets, answer values, nonces, private keys, raw receipts, or machine-specific paths are published here.

The frozen protocol digest is `sha256:030f9ffbceb3124f53e1f85a249d48f330ed2d2be1e3bc7946dc1c8f47c4e172`; the source archive digest is `sha256:347319ec8da4c2bf0854c559f1a5d26fd35d5aea04234d0edd08c251a6ca5c7e`. All 36 implementation-file digests bound by the freeze matched the current-main implementation tree at `9782c735741bb495445fae95444d650a6db2a568`.

The three generation-close digests recomputed correctly, and all three Ed25519 close attestations verified using their embedded public keys. Each close bound 14 condition-task score cells, declared complete held-out scoring and resolved acquisition attempts, and recorded that answer values were neither recorded nor revealed. The close receipts show that every condition qualified 2/2 tasks and scored 8/16 aggregate held-out probes in every generation. Thus qualification and held-out performance were equal across all conditions in this small pilot.

## History selection and search work

The answer-free, saved strategy-policy packets show that the leading strategy in the order passed to candidate search changed with the available history. The candidate-search implementation consumes that order. In generation 0 every condition led with `text_literal_predicate`. In generation 1, both cumulative-history conditions led with `double_conditional_rewrite`; static-history, no-history, and ordinary-exposure conditions kept the default leader. In generation 2, both cumulative-history conditions led with `single_conditional_rewrite`, both static-history conditions led with `double_conditional_rewrite`, and no-history and ordinary-exposure conditions kept the default leader.

This shows that history changed search ordering. It did not produce an observed performance difference. Search work across the two target tasks in each condition was:

| Generation | Condition | Candidate-example evaluations |
| --- | --- | ---: |
| 0 | All seven conditions | 1,044 each |
| 1 | Cumulative history, with or without library | 18,360 each |
| 1 | Static history, no history, and ordinary exposure, with or without library | 22,248 each |
| 2 | Cumulative history, with or without library | 22,248 each |
| 2 | Static history, with or without library | 18,360 each |
| 2 | No history and ordinary exposure, with or without library | 22,248 each |

Across all generations, cumulative and static history each used 41,652 candidate-example evaluations per library setting. Each was below the 45,540 evaluations in the corresponding no-history conditions, while ordinary exposure also used 45,540. The cumulative arm therefore did not improve on static history: the same aggregate reduction relative to no history appears with static and cumulative history. The cumulative/static difference in generations 1 and 2 cancels in total, so this pilot does not show an added cumulative benefit. These are search-work counts, not a complete cost result.

## Process costs

The table reports saved runner plus target-query oracle process measurements for each condition and generation. Each cell covers the two target tasks in that condition. Shared setup, source acquisition and archive publication, seed creation, cohort generation, and coordinator-internal work are not allocated to these arms.

| Generation | Condition | CPU seconds | Summed process wall seconds |
| --- | --- | ---: | ---: |
| 0 | Library cumulative | 20.890 | 36.919 |
| 0 | Library static | 20.880 | 37.168 |
| 0 | Library no history | 21.110 | 37.433 |
| 0 | No-library cumulative | 1.690 | 2.905 |
| 0 | No-library static | 1.690 | 2.856 |
| 0 | No-library no history | 1.820 | 3.222 |
| 0 | Ordinary exposure | 1.850 | 3.273 |
| 1 | Library cumulative | 21.290 | 37.166 |
| 1 | Library static | 21.120 | 36.712 |
| 1 | Library no history | 21.360 | 37.383 |
| 1 | No-library cumulative | 2.090 | 3.205 |
| 1 | No-library static | 1.980 | 3.205 |
| 1 | No-library no history | 2.150 | 3.523 |
| 1 | Ordinary exposure | 2.150 | 3.524 |
| 2 | Library cumulative | 21.620 | 37.220 |
| 2 | Library static | 21.100 | 36.427 |
| 2 | Library no history | 21.300 | 37.501 |
| 2 | No-library cumulative | 2.470 | 3.606 |
| 2 | No-library static | 1.920 | 3.055 |
| 2 | No-library no history | 2.140 | 3.472 |
| 2 | Ordinary exposure | 2.110 | 3.372 |

Across the three generations, library cumulative history totaled 63.800 CPU seconds and 111.305 summed process wall seconds; library static history totaled 63.100 and 110.307; library no history totaled 63.770 and 112.317. Without a library, cumulative history totaled 6.250 CPU seconds and 9.716 wall seconds; static history totaled 5.590 and 9.116; no history totaled 6.110 and 10.217; ordinary exposure totaled 6.110 and 10.169. These small, generation-scoped measurements do not show a cumulative cost advantage over static history.

The saved ledger has 1,360 receipt files bound to 1,360 checkpoint references. Recomputed request and record digests matched, with no missing, duplicate, extra, or mismatched receipts; the summed totals matched the checkpoint at 373.670 CPU seconds, 551.506 summed process wall seconds, and 46,678,016 bytes peak per-process memory. The lifecycle auditor explicitly does not validate complete process costs, and the coordinator-inclusive lifecycle costs above remain unavailable. Do not describe these measurements as total acquisition cost or claim a full-lifecycle saving.

## Interpretation

This small pilot demonstrates that retained outcomes changed the strategy order used in later searches. It does not demonstrate that cumulative history improved qualification, held-out competence, or total search work compared with static history. The same aggregate candidate-example reduction appears with static and cumulative history compared with no history, while the process-cost measurements show no overall cumulative efficiency gain. No condition-level accuracy penalty was observed in aggregate; these two-task cells do not rule out task-level negative transfer or support generalization.

Keep the result as a bounded null. A follow-up should only grow the native composition comparison if a prespecified, fresh cohort can make the cumulative-versus-static contrast and full lifecycle cost measurable. This pilot is not evidence of model learning, durable developmental improvement, or completion of the broader cognition goal.

No GPU, CUDA, or model inference was used.
