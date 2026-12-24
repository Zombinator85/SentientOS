# Binary policy history transfer: exploratory pilot

## Result

A frozen CPU-only pilot tested whether a fixed binary-query selector could use saved acquisition outcomes to qualify procedures on held-out target families. Acquisition and execution were model-free. The cohort used a fixed candidate procedure archive and the implementation pinned by [PR #3965](https://github.com/Zombinator85/SentientOS/pull/3965).

Each of three 24-task target profiles had four arms: no history, irrelevant history, raw relevant history, and consolidated relevant history. All arms qualified 24/24 tasks and matched every held-out output. The text-to-Boolean profile had 48/48 correct held-out outputs per arm; each sequence-text-to-Boolean profile had 24/24.

| Target profile | No history: labels / candidate evaluations | Relevant history: labels / candidate evaluations | Held-out outputs, each arm |
| --- | ---: | ---: | ---: |
| Target 1, sequence-text to Boolean | 48 / 576 | 34 / 488 | 24/24 |
| Target 1, text to Boolean | 48 / 576 | 34 / 488 | 48/48 |
| Target 2, sequence-text to Boolean | 48 / 576 | 34 / 488 | 24/24 |

Across the three target profiles, relevant history reduced observed target acquisition by 42 feedback labels and 264 candidate-example evaluations relative to no history. Raw and consolidated relevant history had the same target label and candidate-evaluation totals. The irrelevant-history control tied the no-history arm on both measures. Paired deltas were recomputed from the saved score records: for each relevant-history arm, 24 paired tasks showed −14 labels, −88 candidate-example evaluations, and no held-out accuracy change; all 24 irrelevant-history pairs tied no history.

## Cost and attribution limits

The target-only reduction is not a net lifecycle cost improvement in this pilot. Acquiring the two relevant source profiles under both tested policies cost 162 feedback labels and 1,584 candidate-example evaluations. Adding that shared source cost to the relevant target arms gives 264 labels and 3,048 candidate-example evaluations, before selection, receipt-check, and consolidation work. The no-history target arms used 144 labels and 1,728 candidate-example evaluations. These resource units are reported separately and should not be combined into one cost measure.

The scorer also recorded separate history-selection and evidence-check units. Across the three target profiles, raw relevant history recorded 318 selection units and 315 receipt checks. Consolidated relevant history recorded 229 selection units, 221 receipt checks, and 9 consolidation units. These counters use distinct units and are not added to feedback labels or candidate-example evaluations.

Target 2's relevant-history arms contain both source-profile records and target-1 outcomes. There is no source-only-history target-2 arm, so this cohort cannot isolate the incremental causal contribution of target-1 experience to target-2 acquisition cost. A post-target-2 retest retained all 24 target-1 text procedures and reproduced 48/48 held-out outputs, but that retention result does not close the acquisition-attribution gap.

This is an exploratory, narrow pilot. The saved scorer is a separate standard-library-only program and does not import SentientOS acquisition or executor code. Scoring and custody were still conducted under one local operator and account; there was no independent operator or reproduction. The results support a marginal target-cost signal from relevant history in these fixed profiles, not net lifecycle savings, broad transfer, durable developmental learning, or general cognition.

## Evidence bindings

The private cohort, task packets, answer keys, raw receipts, and task-level records remain outside Git. The following public-safe digests bind the frozen plan and saved aggregate outputs:

- Frozen analysis plan: `sha256:13bb33281ce3676234d4815bdbcf1cf7280954afcd1e61f258f1ea33ae9c3c8c`
- Freeze file: `sha256:848a6493c2ca95aff203df1f6183398fc0943ac751b38e868d0566d9e1bac6bf`
- Source score bundle: `sha256:40d79be87002eb0910d3d9047e4a71006e6b368b5435d7328dc6489747cbb7fa`
- Target-1 sequence score bundle: `sha256:6212c8b9f1119dfbf65eee56cecfa93e4f8d9b872d40b81b215681eb3089a6b5`
- Target-1 text score bundle: `sha256:46d131ece22a3ab58fdcefd59a8634eae3450608034ebc92f0294c92792af563`
- Target-2 sequence score bundle: `sha256:d9833050726ae12ba7d536f886b646f3c2f99329c37d4fc9f9eb565d1b507e1b`
- Paired cost audit: `sha256:78911713568e9e2d480f43ffce2bf8ce9e1b64afe9ded2d5d94124316594e690`

The freeze binds implementation commit `fc52a7c653c3fa452a62fdfa93dc68f168d3bb79`. Its two source-file SHA-256 pins match that commit after Windows CRLF materialization; the committed content and frozen source are identical after line-ending normalization. No GPU, CUDA, or model inference was used.
