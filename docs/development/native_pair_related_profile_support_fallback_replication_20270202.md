# Fresh related-profile ordered-pair support-fallback replication

## Status and scope

This is a fresh-input, CPU-only replication of the native ordered-pair selector and support-fit fallback. It tests history-conditioned selection and fallback on one frozen four-pair inventory. It does not test source discovery, archive growth, recursive learning, or durable resident memory.

The three matched arms used the same qualified source archive, ordered-pair inventory, four target packets, candidate budget, and qualification and held-out gates:

- **History only** selected one pair from the cumulative outcome bank and did not fall back.
- **Support fallback** probed the selected pair on the authorized support examples and exhaustively searched the same inventory only after a support mismatch.
- **History withheld** used the signed empty bundle and exhaustively searched the same inventory.

The frozen bank contained 24 independently scored outcomes: six for each of the four eligible pair IDs. Every outcome matched the exact strategy revision in the inventory. The history source profile differs from the target profile; the signed bundle cross-profile adapter binds those records to the exact target inventory and profile. The target profile and pair-inventory profile matched.

The signed protocol preceded target generation. Two generation attempts stopped after writing private answer material and four answer-free packets each because the signed freeze lacked a self-digest field required by the generator; neither produced a signed roster or runner responses. Both partial attempts remain preserved and unscored. A separate recovery directory kept the protocol, analysis plan, source archive, inventory, bank, grammar, budgets, and arms unchanged, added the missing canonical freeze self-digest in a newly signed freeze copy, and generated a fresh signed roster. The new roster excluded 392 previously public input values and used 32 fresh inputs. The learner boundary received no answer key or signing key. A disposable rootless isolation preflight confirmed those paths and GPU devices were absent.

All 12 isolated runner invocations completed. A separate custodian scorer verified the complete matched response set, recomputed qualification and held-out outcomes, and wrote the private score receipt. No model inference, CUDA, or GPU execution was used.

## Results

| Arm | Target found | Qualified | Held-out after qualification | Fallback tasks | Ordered-pair evaluations | Candidate-example evaluations | Support-probe evaluations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| History only | 2/4 | 2/4 | 8/8 | 0/4 | 4 | 32 | 0 |
| Support fallback | 4/4 | 4/4 | 16/16 | 2/4 | 12 | 80 | 8 |
| History withheld | 4/4 | 4/4 | 16/16 | 0/4 | 16 | 128 | 0 |

History-only selection missed two tasks whose targets used another eligible pair. Those two support mismatches triggered exhaustive fallback, which recovered both targets and matched the withheld arm qualification and held-out results. This is a bounded negative-transfer result for one-pair selection and a successful fallback check on four fresh tasks. It does not establish a general fallback rate.

The search-count reduction did not translate into lower measured worker time. Fallback used fewer ordered-pair and candidate-example evaluations than exhaustive search, but its measured worker CPU and wall time were higher.

## Cost ledger

Worker measurements are distinct from isolation-wrapper and child-process measurements; the latter include runtime and namespace setup and overlap the worker costs. They must not be added together.

| Arm | Worker CPU | Worker wall | Worker peak memory | Wrapper summed wall | Child-process CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| History only | 15.343 ms | 27.689 ms | 22.87 MiB | 4.183 s | 5.013 s |
| Support fallback | 20.524 ms | 31.851 ms | 22.87 MiB | 4.268 s | 5.128 s |
| History withheld | 14.288 ms | 24.869 ms | 22.86 MiB | 4.275 s | 5.120 s |

Shared observed costs were 63.686 ms wall and 63.863 ms Python CPU for target generation, plus 4.060 ms signing-child CPU. Independent scoring took 7.541 ms wall and 5.108 ms CPU. The reused 24-record history bank comprises an eight-record seed and a 16-record extension. The seed receipt preserves two history-worker processes at 3.466 ms CPU, 3.121 ms summed wall, and 22.9 MiB maximum process memory, but its task-generation and independent-scorer costs are unavailable. The 16-record extension comes from the separately reported [fresh three-arm follow-up](native_pair_history_exact_profile_matched_evaluation.md); that cohort keeps its generation, runner, and scorer costs separate from this target-stage table. Earlier archive and procedure acquisition costs also remain unavailable. These measurements do not provide a complete lifecycle total or a lifecycle-efficiency comparison.

## Evidence and limits

| Artifact | Digest |
| --- | --- |
| Protocol | sha256:e8f4246cda751064c10769a7247fb296f9a6bdd20a653e9fd26e0183b80cfbf2 |
| Corrected signed freeze | sha256:4609bebda18dcb66b0b2afed2a13c34e340b6b7ad0d9627064275bca9f761e9d |
| Fresh signed target roster | sha256:0c0a528a57c853595bb831650992e849d09367ddca69ea94085622e5afb80b25 |
| Private score receipt | sha256:0afb8a4cbd1c7e757840fb180b0f23370a43374ce8f4717291b7b13fba33c3dd |
| Cumulative source-history bundle | sha256:2df375d54265bf00f177c1c4cc6493e2552729f5f15ee6082a182a97d94b3a8f |
| Eligible pair inventory | sha256:22b36345d983f1236fbb63a340c6e15e6b8f6a17d9826a24bf92d14b72397bbb |

The original incomplete generation directories, private answer material, raw runner responses, raw score receipt, and machine-specific paths remain outside Git. The evidence is specific to this source archive, exact pair inventory, adapter, and four-task roster. Archive growth and strategy-history effects remain separate. No claim of lower full-lifecycle acquisition cost or completed developmental learning is made.

## Independent saved-response audit

For publication, the frozen protocol, corrected freeze, analysis plan, roster, source and withheld history bundles, runner-validation receipt, and fallback-canary signatures were verified again. All five cohort implementation pins and five SentientOS source blob pins matched their recorded versions. The four-packet roster reports zero overlap with previously public task inputs and contains 32 mutually distinct target inputs.

The pinned reference scorer was run against copies of the 12 saved runner responses and sealed answer material in a separate private verification directory. No task runner or model was launched. Per-task candidate scoring, worker process costs, and arm totals exactly matched the saved score receipt. The original frozen cohort was not changed. This target roster reuses the same 24-record source-history bundle as the already published related-profile pilot; it is a fresh target-roster replication, not an independent source-bank acquisition.

The custodian-signed, public-safe audit is available in the adjacent `evidence/native_pair_related_profile_support_fallback_replication_20270202_audit.json` and its `.sig` and `.pub` files. Its canonical digest is `sha256:d7bcdc0916d3e7bbaec9ed57f74db5c27bc52602a238ae78bd2cf436f24d901b`. It contains aggregate outcomes and evidence digests, not task inputs, answer values, or raw runner responses.
