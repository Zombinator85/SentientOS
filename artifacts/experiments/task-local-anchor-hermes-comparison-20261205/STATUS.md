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
