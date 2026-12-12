# Context-bound strategy transfer replication V7 — 2026-12-12

## Question

Does the previously scored, owner-verified history lesson again improve Hermes's answers on fresh, support-free tasks in the same verified recurrence context, when the complete implementation source bytes are preserved before target generation?

This is a source-custodied replication of the V5 successor comparison. It does not test a new memory, cross-context transfer, cumulative acquisition across sequential rounds, or resident integration. A positive result remains conditional on one synthetic task family, one source lesson, one recurrence context, and the bound model/runtime.

## Frozen design inherited from V8

- Primary unit: paired recurring target task.
- Primary test: one-sided exact sign test, alpha 0.025.
- Planning assumptions: 0.70 history wins among non-ties, 0.20 ties, target power 0.80. The registered exact fixed-block calculator sets 64 recurring tasks as the minimum. Preserve all 64 pairs; do not select a subset after target generation.
- 12 probes per task, with current-only and owner-approved history-guidance prompts: 128 model calls in four complete 32-call sessions.
- Generate three owner-checked mismatch controls (changed, unseen, and foreign recurring), but do not infer on them, matching the completed V5 cohort.
- Report correct answers, wrong answers, abstentions, and input-copy errors separately. Preserve the existing no-retry stop rule.

## Freshness and custody

V6 generated answer-free prompt pairs from `[480001, 510001)` but stopped before prompt-fit or inference. Its source bundle captured Windows line endings for the tokenizer worker, producing a worker-file hash inconsistent with the separately approved tokenizer identity. V6 remains preserved as a failed, unscored cohort; none of its prompts or probes will be reused.

V7 uses the non-overlapping target range `[510001, 540001)` and adds the entire V6 range to explicit prior-exposure exclusions. Earlier source and target exclusions remain in force. The global sampler must verify all source/target and target/target probe sets are disjoint before inference.

Before V7 source precommit, materialize the approved CPU tokenizer worker and runtime lock at their exact pinned file hashes: worker `6cd4c142ef39f79f225fe84a50be20a746bb5d90f02a76d2259b3e33c2f1d5d2`; runtime lock `95b0fa0c886265829b81b543d39b5fde52fc8c7eda8e96c381ec4cf34c2f77ef`. The complete V7 implementation source archive and precommit must bind these bytes before any V7 target is generated. Prompt-fit must independently verify the live tokenizer process, its source path, model/manifest identity, one CPU thread, and zero GPU layers.

The score receipt is checked before target generation. Scoring keys and target outputs remain unopened until every planned model receipt has passed the frozen roster and identity checks. Any incomplete session or custody mismatch terminates the cohort; no retry or outcome-dependent reduction is allowed.

## GPU boundary and current status

This specification authorizes CPU-only preparation. It does not authorize Hermes/CUDA inference while the user has the GPU reserved. At freeze time, V7 target generation, prompt creation, and prompt-fit have not run; no V7 target keys or prompts exist, and no V7 model calls have occurred.
