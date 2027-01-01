# Native procedure-history cycle operational failure

## Status

An attempted three-generation CPU lifecycle did not return its consolidated
result. This attempt is operationally incomplete, not a null or negative
cognition result.

## Publicly observed failure

The supervisor was launched from source revision
`adb5333b6aa5dd0c5239fa8a293a02af9e39a826` for three generations of the
`text-procedure-v1` task family, with 134 target tasks per generation and the
procedure-history treatment enabled. These are target-roster counts, not
arm-exposure totals.

The lifecycle supervisor exited with the sanitized error
`cycle_supervisor_lifecycle_failed`. Its last observed child process was
handling the generation 0 procedure-history close score packet. The supervisor
does not expose the underlying exception when it cannot safely classify its
message, so the exact cause and the final validation state of that packet are
not established here.

At this source revision, the CLI passed through only lowercase diagnostic
tokens of at most 120 characters. Longer composite failures, including ones
that append child failure and receipt digests, fell back to the generic
message above. Read-only searches of the default and run-scoped WSL ledgers
found neither a process-failure receipt nor a process-cost receipt matching
the generation 0 close request. Together these observations do not establish
whether a close result was accepted before the supervisor failed.

No consolidated lifecycle result was returned. Consequently, this report
does not claim independently verified arm outcomes, history-driven selection
changes, retention across generations, or complete per-arm and lifecycle
costs. It makes no efficacy comparison.

## Evidence handling

This record is based only on the supervisor's terminal status and its
sanitized process output. Private cohort contents, answer material, keys, raw
receipts, and machine-specific paths are not included. Preserve partial
experiment evidence in its existing custody; do not repair this attempt into
a completed result or reuse it as a continuous cohort. Any further attempt
requires its own frozen namespace and independent audit.

GPU, CUDA, and model inference were not part of this CPU lifecycle.

## Follow-up diagnostic correction

The supervisor now reduces recognized composite child failures to the
allowlisted component error code and omits both digests from terminal output.
Unknown or unclassified text remains generic. Two focused CPU tests cover
bounded child-code preservation and redaction; both pass. This correction
cannot recover the cause of the earlier attempt.
