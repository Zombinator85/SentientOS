# Windows Resident Succession Design

Status: design note only. This change does not add or enable Windows process
replacement, a supervisor, or any new runtime authority.

## Why this is a cognition project concern

SentientOS records bounded software maintenance and succession, but its live
resident replacement chain currently depends on POSIX `fcntl` locking and
`os.execve`. The implementation explicitly rejects non-POSIX hosts, and the
architecture document says Windows replacement is unsupported. This leaves a
real platform gap for cognition work performed on Windows: the repository can
describe a successor, but cannot safely transfer the resident process there.

The gap should be addressed as a separate Windows-native capability. Windows
process creation is not an in-place image replacement equivalent to `execve`.
The parent and child coexist during a handoff, so preserving single-owner
behavior and proving which process owns each effect are central design
requirements.

## Proposed shape

Use an explicit parent-supervisor topology. The predecessor first enters a
quiescent state and records a handoff intent bound to the exact successor
generation, executable, argument vector, working directory, sealed
configuration, and lineage receipt. A supervisor creates the successor with a
fully constructed environment and explicit inherited-handle allowlist. The
successor validates the handoff, reconstructs state, and emits a readiness
receipt bound to the predecessor and successor process instances. Only after
that receipt validates may the supervisor record transfer completion and
release predecessor custody.

The supervisor must never permit both generations to perform cognition,
maintenance, or other owner-only effects concurrently. If readiness is
missing, malformed, late, or bound to the wrong process, the transaction
remains incomplete and effectful work stays disabled. Recovery may reconcile
an exact recorded prefix; it must not silently retry with another executable,
relaunch an arbitrary command, or roll back automatically. Operator recovery
remains explicit.

## Windows identity and custody requirements

- Bind each process to both its PID and kernel-reported creation time. A PID by
  itself is insufficient because Windows may reuse it. Retain and validate
  process handles while the transaction needs to distinguish live instances.
- Construct the child command line and environment from sealed, validated
  fields. Do not invoke a shell, inherit the ambient environment wholesale, or
  accept model/provider output as executable authority.
- Pass only explicitly authorized handles using the supported process-start
  handle-list mechanism. Define which handles represent lock, journal, and
  readiness custody; reject unexpected inherited handles.
- Specify Job Object membership and breakaway behavior before implementation.
  The supervisor must prove whether the child remains in the required job and
  what happens if the supervisor or predecessor exits.
- Keep transition events append-only and digest-linked to the existing
  generation, commit/tree, authority-continuity receipt, handoff intent,
  process-instance identities, quiescence evidence, and readiness receipt.
- Preserve fail-closed behavior on STOP, pause, expiry, malformed evidence,
  timeout, crash, or ambiguous ownership. No network/provider access,
  Git mutation, authority widening, or automatic rollback is introduced.

Microsoft's process APIs distinguish handles from reusable identifiers;
`GetProcessTimes` supplies process creation time, and process creation supports
explicit handle inheritance controls. Job Object membership and breakaway
rules are separate lifecycle concerns that must be incorporated into the
custody proof before code is written. See [process handles and identifiers],
[`GetProcessTimes`], [`CreateProcessW`], [creating processes], and [Job
Objects].

## Proof gates before implementation

1. Define a state machine and recovery table for every prefix: intent,
   predecessor quiescence, child creation, child validation, readiness,
   custody transfer, and predecessor exit.
2. Specify lock transfer and single-owner enforcement across crashes at each
   prefix, including supervisor death and PID reuse.
3. Resolve Job Object, handle inheritance, cancellation, and shutdown behavior
   on supported Windows versions.
4. Implement behind a disabled-by-default capability with no effect until
   deterministic validation and an explicit operator grant pass.
5. Add process-level tests covering successful transfer, duplicate owners,
   stale/reused identities, malformed receipts, child and supervisor crashes,
   timeout, STOP/pause, and restart reconciliation. Test Windows behavior on
   Windows rather than inferring it from POSIX or mocks.
6. Keep Linux/POSIX succession semantics and existing historical evidence
   unchanged unless a separately reviewed migration is justified.

## Current boundary

This note does not authorize implementation, activation, parent installation,
or testing. Existing runtime behavior remains unchanged: Windows live resident
replacement is unsupported. The design becomes actionable only after the
custody and recovery questions above have deterministic answers and the
process-level proof gates can be run on Windows.

[process handles and identifiers]: https://learn.microsoft.com/en-us/windows/win32/procthread/process-handles-and-identifiers
[`GetProcessTimes`]: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocesstimes
[`CreateProcessW`]: https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw
[creating processes]: https://learn.microsoft.com/en-us/windows/win32/procthread/creating-processes
[Job Objects]: https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects
