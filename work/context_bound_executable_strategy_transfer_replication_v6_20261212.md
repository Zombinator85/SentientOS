# Context-bound strategy transfer replication V6 — 2026-12-12

## Question

Does the previously scored, owner-verified history lesson again improve
Hermes's answers on fresh, support-free tasks in the same verified recurrence
context, when the complete implementation source bytes are preserved before
target generation?

This is a source-custodied replication of the V5 successor comparison. It does
not test a new memory, cross-context transfer, cumulative acquisition across
sequential rounds, or resident integration. A positive result remains
conditional on one synthetic task family, one source lesson, one recurrence
context, and the bound model/runtime.

## Frozen design inherited from V8

- Primary unit: paired recurring target task.
- Primary test: one-sided exact sign test, alpha 0.025.
- Planning assumptions: 0.70 history wins among non-ties, 0.20 ties, target
  power 0.80. The registered exact fixed-block calculator sets 64 recurring
  tasks as the minimum. Preserve all 64 pairs; do not select a subset after
  target generation.
- 12 probes per task, with current-only and owner-approved history-guidance
  prompts: 128 model calls in four complete 32-call sessions.
- Generate three owner-checked mismatch controls (changed, unseen, and foreign
  recurring), but do not infer on them, matching the completed V5 cohort.
- Report correct answers, wrong answers, abstentions, and input-copy errors
  separately. Preserve the existing no-retry stop rule.

## Freshness and custody

V5 used target inputs in `[450001, 480001)`. V6 uses `[480001, 510001)` and
adds the V5 range to the explicit prior-exposure exclusions. The earlier source
and target exclusion ranges remain in force. The global sampler must verify
all source/target and target/target probe sets are disjoint before inference.

The V6 coordinator binds the exact V8 score-receipt file hash and captures all
implementation bytes in private source archives before creating any V6 target
task, request, owner receipt, or scoring key. The V8 protocol stages are
invoked through `context_bound_history_v8_transfer_v6_cli.py`, which installs
the same V6 range profile before each stage imports its verifier. The frozen
source archive and precommit must be reverified before prompt fitting,
execution-plan issuance, and scoring.

The score receipt is checked before target generation. Scoring keys and target
outputs remain unopened until every planned model receipt has passed the
frozen roster and identity checks. Any incomplete session or custody mismatch
terminates the cohort; no retry or outcome-dependent reduction is allowed.

## GPU boundary and current status

This specification authorizes CPU-only preparation. It does not authorize
Hermes/CUDA inference. As of this document, V6 target generation has not been
run, no V6 target keys or prompts exist, and no model calls have occurred.
