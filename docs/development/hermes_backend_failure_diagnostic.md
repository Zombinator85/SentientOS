# Hermes backend failure diagnostic

## Saved attempt status

A later Hermes diagnostic planned six calls, but the backend failed before
generation. The saved audit records zero completed calls, no prompt or
completion token counts, no model output, no fallback, and no scoring or
answer-key access. The runner's historical inference flag represented an
invocation attempt; it did not establish that generation completed.

This is a backend-failure record, not a six-call model-performance result.
It should not be combined with completed inference runs or counted toward
model accuracy. The audit reports no source-attempt reruns and no learning
claim.

## Evidence bindings

- Saved audit file: `sha256:9577ddcd437dca175480993434b514b52410662e06fb392c97e62b524665c6ac`
- Run-results digest: `sha256:eddc237668ad7e871be95024bb847ad39d2cf857fa2130e19225d7258d24e54f`
- Governed receipt digest: `sha256:3d203b682dea4b1a553c0e918b1a972e5484bbb92fc66e95bf3231c893cae8f0`

The report records only aggregate execution status and digest bindings.
Private receipts, prompts, outputs, keys, frozen cohort files, and
machine-specific paths remain outside the repository.
