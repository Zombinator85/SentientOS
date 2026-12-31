# Native pair selector cost replay: CPU v1

**Status:** signed, answer-free post-hoc diagnostic; descriptive only. This replay does not establish a learning effect or a full-lifecycle cost benefit.

The replay re-used the signed selector bundles from the [native pair related-profile transfer-chain CPU v6 pilot](native_pair_related_profile_transfer_chain_cpu_v6_result.md). It did not open the task roster, task inputs, answers, or raw worker responses. The implementation was pinned to `1bba475729bb8ae577a38e1adbf9d7744c674ebb`.

Each condition had 31 timed calls; one warmup was excluded. The timer covered Python process CPU time around the history selector and bounded pair search. Bundle JSON loading and signature verification occurred before timing.

| Condition | History records | Pair evaluations per replay | Median CPU | p90 CPU |
| --- | ---: | ---: | ---: | ---: |
| Empty history | 0 | 4 | 1.326 ms | 1.846 ms |
| Static A | 4 | 2 | 1.711 ms | 2.149 ms |
| Cumulative A+C | 20 | 2 | 2.179 ms | 2.799 ms |
| Cumulative A+C+D | 24 | 2 | 2.113 ms | 2.780 ms |
| Cumulative A+C+D | 28 | 2 | 2.347 ms | 2.875 ms |

The receipt's numeric `pair_evaluations` counter is two for each history condition and four for empty history. Its human-readable interpretation describes the search as narrowing from four candidate pairs to one selected pair; those counters describe different stages.

For this fixed, small inventory, history reduced the recorded pair evaluations from four to two, but every history-guided condition had higher median selector CPU than the empty-history exhaustive baseline. This is consistent with history qualification and receipt checks costing more than the avoided pair work at this scale. The replay did not measure the amortized cost of creating source banks or consolidating verified history.

The result does not replace the pilot's per-arm lifecycle receipts. In the v6 target cycle, the cumulative arm's total measured CPU was 4.532 s versus 4.502 s with history withheld. The replay isolates selector work and cannot be used to claim a lifecycle saving.

The aggregate receipt digest is sha256:29823b4de6681506003ba3dccbb25c4aecc2792a814fd6e1d2142f7d0cb6f337. It is detached-signed and contains no task material or machine-specific paths: [audit JSON](evidence/native_pair_selector_cost_replay_cpu_v1.json), [signature](evidence/native_pair_selector_cost_replay_cpu_v1.sig), and [custodian public key](evidence/native_pair_selector_cost_replay_cpu_v1_custodian.pub). The receipt marks this replay non-confirmatory and records that no GPU, CUDA, or model inference was used.
