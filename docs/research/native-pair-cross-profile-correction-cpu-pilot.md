# Native pair cross-profile correction pilot

## Scope

This CPU-only pilot tested whether native ordered-pair history can transfer between two text vocabularies, detect negative transfer, and improve later selection after target-profile outcomes are retained. The ordered-pair archive and strategy revisions stayed fixed across three generations. Each generation used four fresh matched tasks in three arms: static source history, cumulative history, and history withheld.

The source bank contained 12 independently scored outcomes, six for each ordered pair, from source profile A. It preferred pair P2. The target profile used a disjoint vocabulary and all target tasks required pair P1. Support, qualification, and held-out inputs were disjoint. The sealed roster contained 12 tasks and 96 generated inputs; saved public task inputs were excluded. The runner had no answer-key or custodian-key access. The execution used CPU only, with model inference, CUDA, and GPU disabled.

## Results

| Generation | Arm | Target pair selected | Support fallback | Qualified tasks | Held-out correct |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | Static source history | 0/4 | 4/4 | 4/4 | 16/16 |
| 0 | Cumulative history | 0/4 | 4/4 | 4/4 | 16/16 |
| 0 | History withheld | 0/4 | 0/4 | 4/4 | 16/16 |
| 1 | Static source history | 0/4 | 4/4 | 4/4 | 16/16 |
| 1 | Cumulative history | 4/4 | 0/4 | 4/4 | 16/16 |
| 1 | History withheld | 0/4 | 0/4 | 4/4 | 16/16 |
| 2 | Static source history | 0/4 | 4/4 | 4/4 | 16/16 |
| 2 | Cumulative history | 4/4 | 0/4 | 4/4 | 16/16 |
| 2 | History withheld | 0/4 | 0/4 | 4/4 | 16/16 |

At generation 0, source-profile history preferred the wrong pair in both history arms on all eight tasks; support fallback recovered the target pair. After generation 0, the cumulative arm appended eight independently scored target-profile outcomes. Its target-pair choice then changed on all four generation 1 tasks and all four generation 2 tasks. Static history continued to choose the source-preferred pair and fall back on every task. The history-withheld arm used exhaustive search.

Cumulative history reduced candidate-example evaluations from 192 to 128 across the three generations (one third fewer). Measured lifecycle costs, including equal allocations for shared setup, roster generation, scoring, and orchestration, were:

| Arm | CPU seconds | Wall seconds | Candidate-example evaluations |
| --- | ---: | ---: | ---: |
| Cumulative history | 5.180 | 4.330 | 128 |
| Static source history | 5.232 | 4.335 | 192 |
| History withheld | 5.281 | 4.386 | 192 |

The small lifecycle differences are descriptive only: this pilot had four tasks per generation and arm. Source-bank origin cost is inherited from the measured generation-0 cumulative-arm lifecycle of its source cohort, not a bank-only marginal measurement. Cross-profile rebinding measured 6.301 ms CPU and 24.535 ms wall time. Primitive procedure authoring cost was not measured, so these totals do not support a full-lifetime cost claim.

## Interpretation and limits

This is evidence that the existing native selector can transfer a qualified pair-history bank, incur and recover from negative transfer through support fallback, and change later selection after target-profile outcomes are retained. It does not establish broad transfer, model learning, or recursively improved acquisition. The experiment used one fixed two-pair library, one source profile, one target profile, four tasks per generation, and a fixed target strategy schedule.

## Evidence binding

The private custodian retained task packets, answer key, raw runner outputs, and signed receipts outside Git. The public-safe reducer summary contains no task inputs or answer values.

- Protocol digest: `sha256:23cb6c84c15df3e5fef918e3f2b4691c40b8cbe1e97ff7f8462c2f4ef3c40c61`
- Freeze digest: `sha256:c738b8be4b85b5d1c305da0821cd90c06c752d3676227e63f942d3b664ea30e2`
- Roster digest: `sha256:45d155484bddf784421b38935ddc15cefb1281d05a83028c9df59dc89ce7cc26`
- Signed reducer summary digest: `sha256:9221826c3b1103d84c3b9643812a6ffd0b32c9036fba0ba5375a6e95000e4874`
- Implementation commit: `6188c415a915db3f180b6441799512b56ed985a4`

## Independent answer-free audit

The canonical digests and custodian signatures were rechecked for the
protocol, freeze, roster, transferred source history and summary, target seed
and empty bundles, all three generation score receipts, all three cumulative
history bundles, the transfer-bank rebind cost, and the reducer summary. All
15 checked artifacts passed both checks. All 46 cohort-file pins and four
repository-file pins in the target freeze matched; its implementation commit
is an ancestor of current `main`.

The transferred source bank is digest-identical to the signed generation-1
cumulative bundle from the v7 source cycle. That source bundle contains 12
independently scored outcomes, six for each of the same two ordered-pair
revisions, all from the source profile and the same procedure archive. The
source cycle's 26 cohort-file pins and four repository-file pins match its
recorded implementation commit. Three source modules remain byte-identical
on current `main`; the fourth differs only because a later change allows
Boolean pair outputs in the inventory builder. That allowlist change does not
affect this text-to-sequence experiment.
