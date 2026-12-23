# Generation 4 history and evaluation score

A separate [post-run candidate-coverage analysis](cumulative_procedure_history_generation4_posthoc_candidate_coverage.md)
decomposes the zero/zero paired result. It is exploratory, was not
preregistered, and does not change this independent score.

## Result

The frozen CPU generation-four study completed its history phase and paired evaluation. The history phase independently scored 596 candidate strategy-outcome records across 15 tasks and 15 profiles. Fifteen records qualified after two qualification examples each, using 45 history-feedback labels.

The independent paired evaluation then scored 15 fresh tasks with history-enabled and history-withheld selection. Both arms had 0 of 15 tasks qualify, 0 of 30 qualification outputs correct, and 0 of 180 held-out outputs correct. Each arm performed 30 candidate-example evaluations. History-enabled selection scanned 596 prior outcome records and used 596 selection work units; the withheld arm scanned zero records and used zero history-selection work units. The evaluation phase used 45 evaluation-feedback labels. The scorer opened the held-out key only after the complete evaluation run and scored 360 held-out labels across both arms.

The retained history did not improve qualification or held-out accuracy in this cohort. The result does not support a transfer benefit on these tasks. It does show the selection cost of scanning the accumulated history without a measured accuracy gain here.

## Scope and custody

The evaluation run used deterministic CPU procedures, not model inference. The history and evaluation runs record no model inference, CUDA, resident writeback, or authority. Held-out answers were not accessed during either run; the independent scorer replayed both arms and then opened the held-out key under the frozen protocol.

The protocol, freeze, run, score, and cross-record bindings recomputed successfully. All 596 history outcome-evidence digests and bindings verified. The evaluation score's digest and its protocol, freeze, history-score, source-transfer, and evaluation-run bindings also verified. All 13 frozen implementation pins matched the source files in the research checkout during integration review. Private cohort files, keys, receipts, and machine-specific paths remain outside Git.

## Evidence bindings

- Protocol: `sha256:6f6d81449f21b151a9deb78fd68a6a72bee4238972dd256f9a717d5df914b22d`
- Freeze: `sha256:ede42d292d837c3f74ab9e0fc3150bb6958fe6cf1fe7a7ab57e3ec2a714c4324`
- History run: `sha256:f926f9baa65a8ae7bd6d4ef6584fce77e11aa5b4a33309ee45f8df66509659ac`
- History score: `sha256:8f2a3cfa79396a785c9e332332094f67c2ed1f47844cf8a67e5a5e3c04708e82`
- Evaluation run: `sha256:70f775fddc01c2d6ab86aaef7f10d238ae13de93b9c49aa3d18f221e298d8a08`
- Evaluation score: `sha256:cb9eb309ba2bfc6d9b38935f9b6acf58f63026202b46781061879d027944ddb3`
- Source-transfer score prerequisite: `sha256:20a329a5669947b3af73bc2a910364cb1eb75e04b0192445ff776a38ed98df9c`
- Source archive: `sha256:268934d2fb86f736684ce522827517566d387d71467d70b29b56c9bdf29c7209`

## Limits

This is one frozen task family and one paired evaluation. It does not establish that experience never helps, durable developmental learning, or general cognition. The observed zero accuracy in both arms leaves no measured performance improvement to attribute to history.
