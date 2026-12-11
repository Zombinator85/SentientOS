# History-rule response comparison

## Question

Does a previously derived affine guideline change Hermes answers when the same task evidence and probes are presented with no guideline, every guideline, or only the verifier-selected guideline?

## Frozen design

- One post-hoc synthetic positive context and six negative contexts.
- Twelve fresh probes per task; no source/target probe overlap.
- Conditions: `no_guidelines`, `all_guidelines`, and `selected_guidelines`.
- The selected condition aliases to the all-guidelines prompt for the positive context and to the no-guidelines prompt for all six negative contexts. The unique inference roster therefore has 14 calls.
- The task and support-owner artifacts contain no answer values in the model prompts. Scoring keys remained closed until every inference receipt passed verification.
- The target questions themselves include the affine derivation instructions and verified examples. The source guideline adds no answer information.

The source candidate was the bounded rule `y=2x+1`, derived from retained history. The synthetic cohort was selected after inspecting that candidate, so its single matching target is a plumbing fixture rather than a blind transfer sample.

## Token and model setup

The v2 prompt freeze is `sha256:b68a2c496575f5a49eed1270a304e8ed472ece5e8b887c4c90427077e601b16c`. The fourteen unique prompt bodies were token-matched within each task using the same Hermes template and model blob. Counts were 614 for high-scale tasks, 584 for one low-scale task, and 588 for the other two low-scale tasks.

Tokenization used an already-running Ollama-bundled llama.cpp process on loopback, with one CPU thread and zero GPU layers. The process snapshot, model blob digest, executable hash, command-line hash, and endpoint were recorded. A pinned b13016 CPU CLI count and the resident endpoint agreed at 456 tokens on the preflight calibration prompt.

Hermes-4-14B Q4_K_M ran through the governed local invocation path with temperature 0, seed 42, and 40 GPU layers configured. All 14 calls completed with valid JSON, no truncation, and no fallback. Support-owner audit digest: `sha256:469c18e9dc2b6b07c5cbcb15c8f6488f700659f1d3d16da5178fb16abc83`.

## Results

| Condition | Correct | Abstained | Wrong answers | Input copies | Delta correct vs. no-guidelines |
| --- | ---: | ---: | ---: | ---: | ---: |
| No guidelines | 0/84 | 48 | 36 | 0 | — |
| All guidelines | 0/84 | 49 | 35 | 0 | 0 |
| Selected guidelines | 0/84 | 48 | 36 | 0 | 0 |

The all-guidelines condition fixed zero answers and broke zero correct answers. It changed 47 already-wrong answers to different wrong answers and increased abstentions by one. The selected-guideline condition produced the same answers as no-guidelines across all 84 probes: the positive target's all-guidelines output was itself identical to its no-guidelines output, and all six negative contexts alias to no-guidelines.

Both arms abstained on all twelve probes in the positive context. This gives no evidence that the retrieved historical rule improved answers.

## Limits and next experiment

This is not independent transfer evidence. The matching target mapping was chosen after the source rule was inspected. In addition, the model-visible task text already states how to derive the affine rule and includes enough correct examples to calculate it. The guideline's condition names an exact task digest, but the current task digest is absent from the model-visible prompt, so Hermes cannot directly check that condition.

Do not rerun this cohort. The prospective successor is now the frozen
context-bound history cohort documented in
`context_bound_history_cpu_preflight_20261207.md` and
`context_bound_history_information_flow_audit_20261207.md`. It has 54
support-free targets split evenly across recurring, changed, and unseen
contexts. Its v7 task descriptor exposes the owner-bound context identity and
status to the task prompt without exposing target rule parameters; current-only
and history-enabled policies receive the same target fields and executor. The
162-call source-acquisition schedule is frozen in three batches but remains
unrun while inference is paused. This successor addresses the post-hoc target
and rule-revealing-support limitations above, but has no behavioral result yet.

## Provenance

- Prompt packet: `/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/history-rule-response-prompts-20261208-v2/`
- Answer preregistration digest: `sha256:20927d7232e66fe4671049a435054b74d188d74fe33c6ef2f6911112dabab1a7`
- Run digest: `sha256:d0681e680fc887ad49f2d890445eee3d83e7eeb8985f8baf40b8a9265a8ccd8d`
- Receipt audit digest: `sha256:767dd2fccd498b4cda361db5ac63b187459679c1b5caa2e347d15d1de8446de9`
- Score digest: `ea82d69ce1d93545c2c112746f55a7d7585f60b7934e038290da11b1001ab003`
- Selected/all comparison summary digest: `sha256:c626f20e3ec7e219610a9904a80f99ce938e02869c33e868f4156b1648198813`
- Private inference and scoring run: `/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/modular-guideline-answers-c9d507e9f21c4820/`

Candidate authority and resident integration remain false. No resident behavior changed.
