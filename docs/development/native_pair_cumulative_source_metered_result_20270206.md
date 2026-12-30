# Native pair cumulative acquisition: source-metered CPU result

This report records the frozen three-generation native pair cumulative acquisition cohort. The signed machine-readable summary and cost/selection audit addendum are in [`artifacts/experiments/native_pair_cumulative_source_metered_cpu_20270206_v3/public/`](../../artifacts/experiments/native_pair_cumulative_source_metered_cpu_20270206_v3/public/).

## Audit scope

The public summary and cost addendum signatures verify against the included Ed25519 public key. The frozen protocol, protocol freeze, roster, pair-task freeze, seed and empty bundles, all three cumulative bundles, pair-history score receipt, four source-bank receipts, and all 12 generation score, launch, custody-cost, and launch-journal receipts also verify against that key. The implementation pin is `ee47d2943106586182103691264942e24b16ee60`; the protocol digest is `sha256:a73479ebe90ca9699559cbedf441dbb58ed95168f4d4288be69bfb13e747a932`; the fixed pair inventory digest is `sha256:7ab898ffc1315f9c220363b26fb8276edc8616823d391cb00d26737fbd5a754e`.

The published files contain no task inputs or answer values. The frozen receipts report no GPU, CUDA, or model inference. This is an audit of preserved evidence; no cohort was rerun.

## Result

One fixed library setting was tested across three generations, with four matched tasks per arm per generation. In every generation, all three arms qualified 4/4 procedures and scored 16/16 held-out items. The held-out scores therefore do not distinguish the arms.

| Arm | Target selections by generation | Candidate example evaluations | Fallback tasks | Ordered-pair evaluations | Accounted CPU | Accounted wall |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Cumulative history | 0, 4, 4 | 192 | 4 | 52 | 3.762640752 s | 3.266950517 s |
| Static history | 0, 0, 0 | 384 | 12 | 60 | 3.760383724 s | 3.237371484 s |
| History withheld | 0, 0, 0 | 384 | 0 | 48 | 3.731891804 s | 3.219258507 s |

In generations 1 and 2, cumulative outcomes changed selection to the target pair on all four matched tasks in each generation; static history selected the target on none. This demonstrates a history-guided selection effect and halves candidate example evaluations versus either control. It did not improve held-out accuracy. Accounted generation lifecycle cost was slightly higher for cumulative history: 0.82% more CPU and 1.48% more wall time than history withheld, and 0.06% more CPU and 0.91% more wall time than static history. The search-work reduction did not yield a lifecycle saving in this cohort.

Generation 0 began with off-target selections in both history-bearing arms and required four fallbacks in each. The frozen audit labels negative transfer as not observed; the observed initial off-target selection and fallback should not be relabeled as negative transfer.

## Source-bank cost boundary

The audit reconciles signed task-generation, source-runner, and independent-scoring components to 2,025,511,924 CPU ns and 1,740,013,360 wall ns. These measured components cover eight independent outcomes, two observations for each of four ordered pairs. The source profile matches the target profile. The task-generation, runner-launch, and scoring components sum exactly to the reported measured total.

This is not a complete source-bank lifecycle cost. Orchestration and some signing overhead are not separately measured, and primitive/archive/procedure acquisition cost is unavailable. The frozen summary also marks historical seed-bank creation cost unavailable. The cycle totals above therefore are not full-lifetime acquisition costs and must not be presented as such.

## Interpretation and next measurement

This is bounded evidence that retained cumulative outcomes can change native composition selection and reduce candidate-search evaluations on later matched tasks. It is not evidence of better task performance, lower lifecycle cost, or improved acquisition efficiency after all source and archive costs. The next useful measurement should close the missing source-bank and seed-history cost terms while keeping history and library inventories matched. Preserve the null lifecycle result and do not infer a general benefit from one fixed library setting.
