# Related-profile ordered-pair support-fallback replication v3

## Scope

This is a fresh four-target CPU replication of the native ordered-pair selector and support-fit fallback. It uses the same four-pair inventory as the earlier related-profile pilot and a fresh target roster. It measures cross-profile history selection, negative transfer, and fallback on this small roster. It does not test novel composition, new procedure acquisition, archive growth, or cumulative improvement of the acquisition process.

The signed target profile was `sha256:df3fd2881a0973bb13bf08d2e0a59047508b78c370e3d654836fc16ddcdf2059`. The history bundle contains 24 independently scored outcomes from source profile `sha256:d6659dbfbd8d6c9c63cfc2366ad9b7aaace3f9f55631d057e10d7797bc135471`, six for each of the four exact pair revisions. The signed adapter binds that source history to the exact target inventory. All three arms used the same archive, inventory, target tasks, and qualification and held-out gates; the history-withheld arm used an empty bundle.

## Results

| Arm | Target found | Qualified | Held-out correct | Fallback tasks | Ordered-pair evaluations | Candidate-example evaluations | Support-probe evaluations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| History only | 2/4 | 2/4 | 8/8 | 0/4 | 4 | 32 | 0 |
| Support fallback | 4/4 | 4/4 | 16/16 | 2/4 | 12 | 80 | 8 |
| History withheld | 4/4 | 4/4 | 16/16 | 0/4 | 16 | 128 | 0 |

History-only selection chose one pair per task and missed two targets. Support probes detected both mismatches; exhaustive fallback over the same frozen inventory recovered both targets and matched the history-withheld arm's qualification and held-out scores. This is a bounded negative-transfer and fallback result for four tasks, not an estimate of a general failure or recovery rate.

## Cost accounting

Each arm ran four isolated worker invocations. Worker measurements exclude the namespace and Python startup work included in the wrapper and child-process totals. These overlapping measurements are reported separately and must not be added together.

| Arm | Worker CPU | Worker wall | Isolation-wrapper wall sum | Child-process CPU sum |
| --- | ---: | ---: | ---: | ---: |
| History only | 14.90 ms | 25.68 ms | 4.232 s | 5.222 s |
| Support fallback | 18.38 ms | 28.98 ms | 4.186 s | 5.143 s |
| History withheld | 12.05 ms | 23.19 ms | 4.147 s | 5.118 s |

Shared target generation cost was 59.41 ms wall and 61.75 ms Python CPU, plus 3.34 ms signing-child CPU. Independent scoring took 8.73 ms wall and 6.31 ms CPU. Although history-only used 75% fewer ordered-pair evaluations and 75% fewer candidate-example evaluations than exhaustive search, it did not reduce measured worker or wrapper cost on this small run. The reused history bank's full creation and scoring costs are incomplete, so no all-in lifecycle saving is established.

## Custody and evidence

The signed public post-score audit reports that all 12 responses were independently rescored, target inputs were fresh and disjoint, exact pair coverage and revisions were validated, runner costs were bound to responses, and the answer key was never mounted in the runner. The protocol, freeze, roster, history bundle, score receipt, audit, and analysis-plan signatures were verified. The disposable support-fallback isolation canary signature was verified separately. No model inference, CUDA, or GPU execution was used. Two earlier setup attempts were not scored and are excluded from this v3 result.

The public audit JSON and detached Ed25519 signature are preserved in [`evidence/native_pair_related_profile_support_fallback_cpu_v3_audit.json`](evidence/native_pair_related_profile_support_fallback_cpu_v3_audit.json) and its adjacent `.sig` and `.pub` files. The audit's canonical digest is `sha256:fe51122f722319d8d56db04936504588d3fd858bc6b5d6af1eb7dc5fefbb806f`.

- Protocol: `sha256:5db24b21df774414cefbdd935a0913f975f830f77d8b7a6356b7f3e0719f25dd`
- Freeze: `sha256:0f2d82ce1237783c810c9bcc52da41b8cb6faf4b1fbb691bc4bcbc20b590fefa`
- Roster: `sha256:934b70f2879ae0bb49e1b6e2742816ca724687dd66acaa469e3c6ba80ea695e1`
- Pair inventory: `sha256:22b36345d983f1236fbb63a340c6e15e6b8f6a17d9826a24bf92d14b72397bbb`
- History bundle: `sha256:2df375d54265bf00f177c1c4cc6493e2552729f5f15ee6082a182a97d94b3a8f`
- Independent score receipt: `sha256:a035189734994972f7c5a8f0ced0e5d7a3a0c87b01a4f0fa72ccf7fed7f6a8e4`
- Signed post-score audit: `sha256:fe51122f722319d8d56db04936504588d3fd858bc6b5d6af1eb7dc5fefbb806f`

Private answer material, raw runner outputs, and raw cost receipts remain in their original custody and are not included in Git.
