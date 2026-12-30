# Native pair-history coverage on a fresh related profile

## Scope

This CPU-only, answer-free preflight replays the existing ordered-pair selector on a fresh related target profile. It generated no target tasks and performed no acquisition, qualification, or held-out scoring. It checks whether the saved history covers the exact eligible pair inventory and whether the existing pre-enumeration selector can consume that history.

The signed preflight binds the target profile to `sha256:ad2c10709324197787425c6bb97d8dd89a9d498efb3585a7b17782bdb70cad0c` and the target ordered-pair inventory to `sha256:aa2e9d8657e84b67578fe203bffeac5e76eb9c53db63429cfdb57bb9e58150f3`. It declares four eligible ordered pairs, a fresh input domain disjoint from saved public inputs and the frozen Gen 1 domain, and one distinct source profile.

## Selector coverage

| Condition | History records | Complete pair coverage | Search mode | Candidate count | Ordered-pair evaluations | Selector work units |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| Static seed | 8 | Yes | History-guided pair | 1 | 1 | 12 |
| Cumulative history | 24 | Yes | History-guided pair | 1 | 1 | 28 |
| History withheld | 0 | No | Exhaustive without complete history | 4 | 4 | 0 |

The static and cumulative arms selected the same pair; cumulative history did not alter selection relative to the static seed. Both history arms reduced pre-enumeration search to one pair candidate in this replay. Cumulative selection also scanned more history and used more selector work than static selection. These are preflight search counts, not measured target-task savings or lifecycle costs.

The preflight closes the exact ordered-pair history-coverage question for this frozen related-profile inventory. It does not establish that the selected pair transfers, that history improves qualification, or that the selector reduces full lifecycle cost. The signed summary contains no target outcomes because no target tasks were generated.

This is not the exact-scope preflight for the later [fresh related-profile matched evaluation](native_pair_history_exact_profile_matched_evaluation.md). That evaluation uses target-profile digest `sha256:df3fd2881a0973bb13bf08d2e0a59047508b78c370e3d654836fc16ddcdf2059` and inventory digest `sha256:22b36345d983f1236fbb63a340c6e15e6b8f6a17d9826a24bf92d14b72397bbb`, which differ from this preflight's bindings. The later evaluation's signed adapters bind its 8-record static and 24-record cumulative banks to its final inventory at run time; that evidence is reported separately.

## Evidence and limits

The [custodian-signed answer-free preflight](evidence/native_pair_related_profile_selector_preflight_v2.json) and detached signature are preserved in the evidence directory. Its canonical digest is `sha256:520f4671be8c59a26f3717c2b83f5c4710a51dd53177f95bbbe2c8846e268f9b`. The signature verifies against the already published [custodian public key](evidence/native_pair_related_profile_support_fallback_replication_20270202_audit.pub); the signature covers the exact saved JSON bytes.

The signed preflight does not bind a repository commit or code-tree digest. A separate local selector-validation record names an implementation commit that is not present in the current checkout, so that record is not used here as proof of the current implementation. For another confirmatory run, freeze the implementation and protocol digests against that run's exact inventory before generating a disjoint matched roster. Preserve the source bank and all prior cohorts unchanged.

No GPU, CUDA, or model inference was used. This preflight is not evidence of durable learning or goal completion.
