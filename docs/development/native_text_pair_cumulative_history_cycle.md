# Native text pair cumulative history cycle

A three generation CPU pilot used a frozen two candidate ordered-pair library over a single text-to-sequence profile. The two source procedures in each candidate were independently qualified before the cycle. The candidate target changed between the seed bank and the main roster, so the seed-stage winner was not the main-stage target.

The learner ran in an isolated rootless namespace with only its current task packet, the pinned source archive, pair inventory, and signed history bundle. The answer key and signing key stayed outside that boundary. A separate scorer replayed the reported candidates and issued signed generation receipts. The receipts, cumulative bundle chain, protocol pins, and public summary signatures verified after execution. The pilot used no model inference, CUDA, or GPU.

## Results

Each arm qualified all four tasks in every generation and scored all 16 held-out items per generation.

| Generation | Cumulative selected target | Static selected target | Tasks where selections differed | Cumulative candidate examples | Static candidate examples | Withheld candidate examples |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0/4 | 0/4 | 0/4 | 64 | 64 | 64 |
| 1 | 4/4 | 0/4 | 4/4 | 32 | 64 | 64 |
| 2 | 4/4 | 0/4 | 4/4 | 32 | 64 | 64 |

The cumulative arm incorporated independently scored outcomes from the previous cumulative generation. Static history reused its original seed bank. The history-withheld arm searched the full two-pair inventory. In generation 0, both history arms selected the seed-stage pair, then fell back to exhaustive search on all four tasks. In generations 1 and 2, cumulative history selected the target before support probing on all eight tasks; static history continued selecting the seed-stage pair and fell back to exhaustive search on all eight tasks.

| Arm | Lifecycle CPU seconds | Lifecycle wall seconds | Candidate-example evaluations |
| --- | ---: | ---: | ---: |
| Cumulative history | 5.167 | 4.326 | 128 |
| Static history | 5.099 | 4.234 | 192 |
| History withheld | 5.104 | 4.234 | 192 |

Lifecycle totals include measured source-material qualification and inventory creation, seed roster generation, seed execution and scoring, main roster generation, isolated runner launches, scoring, orchestration, and cumulative history extension. Shared source and seed setup was allocated equally across the three arms in generation 0. Primitive-program authoring time was not measured, so these are not full lifetime costs. Despite cutting candidate-example evaluations by one third overall, the cumulative arm did not reduce measured lifecycle time in this small run.

## Interpretation and limits

This pilot shows that verified cumulative history can change pair selection on fresh tasks in this fixed library and reduce candidate evaluation work. It does not show a lifecycle cost saving, autonomous discovery of the primitive procedures, generalization beyond this profile, or recursive improvement of the acquisition process. The controls and timings come from one small cohort; follow-up should test additional fresh profiles and account for primitive authoring if a full lifetime-cost comparison is needed.

The pilot exposed a wrapper gap: the lower-level selector already supports explicitly allowing same-profile history, but the native composition API did not expose that option. The API now forwards the explicit opt-in while preserving the rejecting default. The opt-in does not widen the signed history profile set.
