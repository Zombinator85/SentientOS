# Affine composition order: confirmatory result

## Scope

This report summarizes the frozen `affine-composition-order-discovery-confirmatory-v1` study. It tests whether two previously retained affine procedures can reduce the number of target feedback labels needed to select a hidden composition order. It is a bounded synthetic result, not evidence of general or durable learning.

The treatment had the same two untrusted historical source procedures available for each task. It selected their order using one target feedback label, then predicted six held-out outputs. The no-history control received no source procedures, fit the target affine relation from two labels, then predicted the same six held-out outputs. Target-stage label counts exclude the earlier cost of acquiring the source procedures.

## Saved result

| Arm | Tasks | Held-out outputs correct | Target feedback labels |
| --- | ---: | ---: | ---: |
| Composition treatment | 12/12 | 72/72 | 12 (one per task) |
| No-history affine control | 12/12 | 72/72 | 24 (two per task) |

The hidden composition orders were balanced across the 12 tasks: six tasks for each order. Each arm was correct on all 36 held-out outputs in each order. The treatment therefore used half as many target feedback labels as this control at equal held-out accuracy in this study.

This is an acquisition-efficiency result for the target stage. It does not account for the cost of acquiring, verifying, or retaining the two source procedures, and does not show lower total lifecycle cost.

## Evidence bindings

The private frozen artifacts remain in their original custody and are not copied into this repository. The saved score and independent-audit records bind to protocol digest `sha256:aaec0e356a614e5aba8387a79d9169cccab6742061f9a26df9e69e3ccde0f355` and freeze digest `sha256:605e712cd37e0667eff559933e047b1f7b47e96c02dd7789ce0dff5288f93b31`. The score digest is `sha256:894dacd89229d54b112884c6bdc4c3aa34e44d6ae333750deba2542c7173613c`; the independent-audit digest is `sha256:ffa2d7da451c5f4c42a37946c199c30dd1ede017fe7c03c8fdcf6363eba8ed24`.

Review recomputed the canonical protocol, freeze, score, and independent-audit digests; checked the frozen protocol, analysis-plan, treatment-runner, and scorer file hashes; and verified the score/audit bindings. The selector source and focused test match the frozen hashes in local Git commit `9eb5954c549938a24620fe0d199c6125663dcd91`:

- Selector source: `sentientos/affine_skill_composition.py`, SHA-256 `cb0abb568ae8ca62dc4994e3179803444e1dc98ad798c5d44a61767308c2293a`.
- Focused test: `tests/test_affine_skill_composition.py`, SHA-256 `f3c887f70bf330b0bcbc616f162d977ef15b250f6409e301785f9b508426bd75`.

The selector snapshot matching the frozen source hash is preserved at commit [`56206c1`](https://github.com/Zombinator85/SentientOS/blob/56206c1ad253bd70becf087cd6d3264f2a9ad268/sentientos/affine_skill_composition.py). [PR #3938](https://github.com/Zombinator85/SentientOS/pull/3938) merged that implementation with a later context-isolation correction, so the current `main` source differs from the frozen snapshot. The frozen test-file hash identifies its historical test snapshot; the current test file also differs. The private source procedure records and cohort remain unavailable in this repository, so the experiment is not independently reproducible from this report. No private answer key, raw treatment receipt, or frozen cohort is included.

A subsequent local custody check of the frozen source-record digests and protocol metadata confirmed that the two source records bind to distinct recurrence contexts, neither of which overlaps any of the 12 target-task contexts. This supports cross-context reuse within the affine task family. The context identifiers and source records remain private, so this check is not independently reproducible from this repository.

## Limits

- All 12 tasks reuse the same two untrusted synthetic source procedures. This is not an independent source-pair replication.
- The result covers one affine composition task family and does not establish broad transfer to other procedure families.
- The study did not write the result to ordinary memory or test retention after restart. Durable learning is not established.
- The experiment does not demonstrate model improvement or recursive improvement of the acquisition process.
- No Hermes, model inference, CUDA, or GPU use was part of this study.

The saved independent audit characterizes this as descriptive repeated-task evidence: equal held-out accuracy with half the target feedback labels, subject to the limits above.
