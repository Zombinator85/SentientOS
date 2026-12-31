# Native pair cross-profile cumulative correction pilot

## Scope

This CPU-only pilot tested whether qualified ordered-pair history could transfer between two distinct text profiles, detect a wrong initial preference, and change later selection after retaining target-profile outcomes. The two-pair library and its revisions stayed fixed. The source bank held 12 independently scored records, six for each eligible ordered pair, and preferred the pair opposite the target requirement. The target profile was distinct from the source profile.

The target roster covered three generations with four matched tasks per arm per generation. The arms were cumulative history, static source history, and history withheld. Each task had fresh support, qualification, and held-out examples. Every qualified target procedure was checked on 16 held-out items. The fixed target schedule and small cohort limit the result to this specific library and profile pair.

The source bank’s ordered-pair coverage was checked before selector use. It contained six independently scored outcomes for each of the two exact eligible ordered pairs. Generation outcomes were independently scored and signed before the cumulative arm could use them in its next generation. Task answers and task inputs are not included here.

## Results

| Generation | Arm | Target pair selected | Support fallback | Qualified tasks | Held-out correct |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | Cumulative history | 0/4 | 4/4 | 4/4 | 16/16 |
| 0 | Static source history | 0/4 | 4/4 | 4/4 | 16/16 |
| 0 | History withheld | 0/4 | 0/4 | 4/4 | 16/16 |
| 1 | Cumulative history | 4/4 | 0/4 | 4/4 | 16/16 |
| 1 | Static source history | 0/4 | 4/4 | 4/4 | 16/16 |
| 1 | History withheld | 0/4 | 0/4 | 4/4 | 16/16 |
| 2 | Cumulative history | 4/4 | 0/4 | 4/4 | 16/16 |
| 2 | Static source history | 0/4 | 4/4 | 4/4 | 16/16 |
| 2 | History withheld | 0/4 | 0/4 | 4/4 | 16/16 |

At generation 0, the source history selected the off-target pair for all eight tasks across the two history arms. Existing support fallback recovered the target procedure. After retaining the generation-0 outcomes, the cumulative arm selected the target pair on all four generation-1 tasks and all four generation-2 tasks. Static history continued selecting the source-preferred pair and used support fallback on all eight later tasks. The withheld arm used exhaustive search.

Cumulative history reduced candidate-example evaluations from 192 to 128 across the three generations. Static history and history withheld each used 192. All arms qualified 12/12 target tasks and scored 48/48 held-out items across generations.

## Accounted lifecycle costs

The reducer’s per-arm lifecycle accounting includes run launch, cumulative-history extension where applicable, and equal one-third allocations of shared source-bank setup, task-roster generation, scoring, and orchestration.

| Generation | Cumulative CPU s | Cumulative wall s | Static CPU s | Static wall s | Withheld CPU s | Withheld wall s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 1.953 | 1.673 | 1.946 | 1.658 | 2.016 | 1.716 |
| 1 | 1.260 | 1.085 | 1.324 | 1.124 | 1.246 | 1.060 |
| 2 | 1.253 | 1.082 | 1.254 | 1.070 | 1.247 | 1.064 |
| **Sum** | **4.466** | **3.840** | **4.523** | **3.853** | **4.509** | **3.840** |

The source-bank origin allocation was 2.013 CPU seconds and 1.687 wall seconds before equal allocation across the three generation-0 arms. Cross-profile rebinding added 5.208 ms CPU and 22.477 ms wall time; the shared setup allocation includes both. The source-bank origin figure is inherited from a prior cohort’s generation-0 cumulative lifecycle total, not a bank-only marginal cost. Primitive procedure authoring cost was unavailable. These totals therefore do not support a complete lifetime-cost claim. The small observed lifecycle differences are descriptive for this cohort.

## Interpretation and limits

The result shows that this existing selector used an exactly covered source bank, encountered a wrong cross-profile preference, recovered through support fallback, and changed selection after the cumulative arm retained independently scored target outcomes. In this run, the change reduced candidate-example evaluations; it did not improve held-out accuracy, which was perfect in every arm.

This does not establish broad transfer, autonomous task discovery, model learning, or recursive improvement of acquisition. The fixed two-pair library, one source profile, one target profile, four tasks per arm per generation, and predeclared opposite target strategy bound the finding. Negative transfer was detected through off-target selection and fallback, not a drop in held-out accuracy.

## Evidence binding

The public-safe reducer summary excludes task inputs and answer values. Detached Ed25519 signatures and self-digests for the protocol, freeze, roster, summary, generation score receipts, and generation lifecycle receipts were independently checked. The source-bank bundle and its signed source-provenance artifacts were also verified. No cohort was rerun for this audit.

- Protocol digest: `sha256:8ab5154893b61e3cc370a4e427b6c40d3b09ca6af0c8567cc462693d6d4407bb`
- Roster digest: `sha256:e343b3e346694f425483f17890af26425c9076036f29d9fe3e48e2bbdb6f2d89`
- Signed public reducer-summary digest: `sha256:69708ae53b984f39f82158ea18bb3276f67d14ead3886815cf32e33c5ee5da7c`
- GPU, CUDA, and model inference: disabled
