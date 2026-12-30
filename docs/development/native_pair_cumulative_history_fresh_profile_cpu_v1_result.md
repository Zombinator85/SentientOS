# Fresh related-profile cumulative-history comparison

## Status and scope

This is a completed, CPU-only, independently scored matched target evaluation on one frozen four-pair inventory. It compares cumulative history, static history, and history withheld across the same four fresh target tasks. The cumulative and static arms reuse saved scored history; this trial does not acquire a new source procedure or demonstrate recursive learning.

The target profile is bound to digest `sha256:df3fd2881a0973bb13bf08d2e0a59047508b78c370e3d654836fc16ddcdf2059`. The frozen source archive digest is `sha256:388cd2f16fc45e18ab319e1c24f1698835e5ba6b383bf168bb9c307217badad1`, and the exact ordered-pair inventory digest is `sha256:22b36345d983f1236fbb63a340c6e15e6b8f6a17d9826a24bf92d14b72397bbb`. These identify the study's specific profile, archive, and eligible pair revisions. They do not generalize coverage to a changed profile, archive, or inventory.

The signed postscore audit reports that all 12 isolated runs completed, runner responses were answer-free, target answers were outside the runner boundary, the matched roster was generated after the freeze, and the saved responses were independently scored. It also records that the inputs were disjoint from 232 prior public inputs and from the earlier Gen 1 domain. The audit discloses a failed initial scorer attempt whose process cost was not recorded.

## Results

| Condition | Qualified | Held-out correct after qualification | Ordered-pair evaluations | Candidate-example evaluations | Selector work units |
| --- | ---: | ---: | ---: | ---: | ---: |
| Cumulative history | 2/4 | 8/8 | 4 | 32 | 112 |
| Static history | 2/4 | 8/8 | 4 | 32 | 48 |
| History withheld | 4/4 | 16/16 | 16 | 128 | 0 |

The cumulative arm used 24 saved, independently scored history records; the static arm used its 8-record seed; the withheld arm used an empty bundle. Both history arms missed two tasks that exhaustive history-withheld search found and qualified. Cumulative and static history had the same qualification, held-out, and candidate-search totals despite their different histories. The public summary does not expose selected pair identities, so this result does not establish whether cumulative outcomes changed the pair selected relative to static history.

The result is a bounded negative-transfer finding for this four-task roster. It does not establish a general transfer rate, a statistical result, or an advantage from cumulative history. A separate [fresh support-fallback replication](native_pair_related_profile_support_fallback_replication_20270202.md) tested a fallback on a distinct target roster using the same scored bank; its outcomes and costs are reported separately.

## Cost limits

| Condition | Worker CPU | Worker wall | Child-process CPU | Isolation-wrapper summed wall |
| --- | ---: | ---: | ---: | ---: |
| Cumulative history | 13.455 ms | 22.638 ms | 4.430 s | 3.621 s |
| Static history | 10.766 ms | 19.836 ms | 4.443 s | 3.622 s |
| History withheld | 12.274 ms | 21.121 ms | 4.540 s | 3.717 s |

Worker, child-process, and isolation-wrapper measurements are distinct scopes; do not add them together. Target task generation took 50.487 ms CPU and 49.166 ms wall. Target profile, inventory, and bank-adapter preparation took 11.486 ms CPU and 28.511 ms wall. Independent scoring took 4.899 ms CPU and 9.497 ms wall.

The generation and independent-scoring costs of the historical source bank are incomplete. The failed initial scorer attempt also has no process-cost receipt. These results therefore do not provide full-lifecycle costs or an all-in acquisition-efficiency comparison.

## Evidence

The public summary and signed postscore audit are included alongside this report. The audit signature verifies against the already published [custodian public key](evidence/native_pair_related_profile_support_fallback_cpu_v3_audit.pub). Canonical digests and signatures for the protocol, freeze, roster, score receipt, three history bundles, scoring correction note, and postscore audit were rechecked; all verified. All five frozen study-code digests matched their saved files. The recorded implementation commit `d415c086cc229c38f296df75ee6041ebf45d1307` is in repository history; the result is scoped to that pinned implementation.

- Protocol: `sha256:4d5c8025f68cd51e4698073678d750e6622e3062326fa7092f355725cd0d9416`
- Freeze: `sha256:6fc8f45cf5eacbe0f22ba33eddf611d6405e0997ead7332da0f47114d77d1bbf`
- Roster: `sha256:4a0c6255474b288f6baa51fdb198fedaa0befdad4ab1187d34a6e67c0595d14a`
- Score receipt: `sha256:46e269d97412474f69499c6c8051dead1b007c55c06d8bd7abae988843a79b94`

No private answer material, raw runner response, or private key is included. No cohort was rerun or modified. No GPU, CUDA, or model inference was used.
