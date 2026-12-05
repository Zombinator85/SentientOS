# Task-local anchor Hermes comparison status

This artifact directory contains this status note only. Frozen prompt plans,
private scoring keys, and raw invocation records remain in user-local
rootless-experimental custody outside the repository. Plans contain held-out
query inputs, so the plan generator, runner, and scorer now reject plans inside
the repository and create new plans with private file permissions.

`plan_v1.json` through `plan_v3.json` were superseded during pre-inference
validation. No model calls used those plans.

`plan_v4.json` passed its source, model, cohort, and private-key binding checks.
Its first launch stopped before run-root allocation because the WSL process did
not have the repository on `PYTHONPATH`; no model call was made. The corrected
launch allocated the one-shot run root, loaded the pinned model, and attempted
one governed request. The request was deferred with `phase_mismatch`; its
receipt records no backend completion and zero output bytes. The block ended
with `execution_incomplete_no_retry`, zero verified answer receipts, and no
replacement attempts. The remaining prompts were not submitted.

The cause was a runner request pinned to the `maintenance` lifecycle phase while
the rootless local invocation kernel is in `runtime`. The cohort plan generator
and runner now pin `runtime` in the generation contract, and the runner checks
the session kernel phase before submitting a prompt. This corrects future
runner behavior; it does not authorize replay of v4 or establish any model
outcome. The failed one-shot run and all private receipts are preserved.

The current scorer is bound into future frozen plans. It will refuse to score
v4 because v4 is incomplete and predates that scorer binding; no answer key was
opened for v4.

The runner now writes a cohort-level terminal record on a caught block failure,
including completed, failed, and not-started block states. This improves future
failure auditability; it does not backfill or alter the preserved v4 run.

`plan_v5.json` was generated in private custody against source revision
`cd7a8ffef46ab5a0583c5e5930612b21a12e00e0`. Its first session block attempted
one Hermes call. The backend completed generation, but Ollama stopped at the
512-token limit and marked the output truncated. The runner also compared the
receipt status with the wrong success label (`completed` instead of
`admitted_completed`), so it rejected the receipt. The run is sealed as
`execution_incomplete_no_retry` with zero verified answer receipts; the second
block and remaining prompts were not submitted. The private response is not
copied here, v5 cannot be scored, and v4 remains untouched.

The next protocol revision fixes the receipt status comparison, adds a
task-specific, governed JSON Schema to both arms, and binds its objective-task
response metadata into request receipts. The schema constrains the answer to
the planned answer vector and inferred relation while preserving the existing
512-token ceiling. It is a new protocol; it does not authorize replay of v5.

The v6 cohort completed 36 of 36 governed calls across two session blocks.
Every invocation receipt passed the runner's verification; the private key was
not opened during inference. The first two CPU scoring passes caught scorer-side
digest normalization mismatches and an incorrect metadata lookup. No result
was emitted by either pass. The corrected scorer then verified the full receipt
roster and produced the sanitized [v6 score](result_v6.json).

The frozen v6 plan is bound to source commit
`2a51cd0b9b072cb02549b72011948c1565c7b66f`, retained by tag
`task-local-anchor-v6-plan-source`. The successful scoring implementation is
bound to commit `cef56062383ae6f12a105aeaa5345f2d025d7345`, retained by tag
`task-local-anchor-v6-scorer`; the score also records the scorer file digest.

Across 216 target probes per arm, the control abstained on all 216. The
task-anchor treatment produced 24 correct answers, 24 wrong answers, and 168
abstentions. Paired probe outcomes were 168 abstain-to-abstain, 24
abstain-to-correct, and 24 abstain-to-wrong. All 24 correct answers came from
detected-shift cases; stable and anchor-invisible cases each included 12 wrong
answers. This is a mixed synthetic result: anchors caused more answers, but
those answers were not reliably correct. It does not establish learning or
generalization.

## Post-hoc verified-anchor shadow projection

`anchor_shadow_gate_v1.json` is a separate CPU-only analysis of the completed
v6 receipts. It independently replayed the published score digest before
opening the private scoring key. From the three task-oracle-verified anchors,
it fit one exact integer-affine relation and projected a full task vector only
when every query fell inside the closed span of the anchors. The shadow fit
projected 12 of 18 task vectors (six stable and six detected-shift tasks),
yielding 144/144 correct projected answers; it withheld the six
anchor-invisible-shift vectors (72 queries). In the model-facing anchor arm,
24 of those projected outputs were already correct, 12 replaced wrong outputs,
and 108 replaced abstentions. The control arm abstained on all 216 probes.

This is an oracle-verified software shadow, not a Hermes answer or a runtime
gate. It shows that deterministic relation extraction from verified examples
is a candidate worth evaluating separately from asking Hermes to calculate
the relation. It does not justify answer replacement: a hidden regime change
inside the anchor span can still defeat the fit, and the oracle verification
used here is unavailable in ordinary deployment. The report retains aggregate
counts and digests only; projected values and raw responses remain private.
The v6 cohort remains separate from the arithmetic-procedure cohort.
