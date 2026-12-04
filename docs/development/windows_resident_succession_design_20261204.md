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

## Proposed state machine and crash recovery

The durable journal is append-only. Every transition names the transaction,
predecessor and successor generation, exact executable/configuration digests,
and any process-instance identity already established. A transition is accepted
only as the next legal prefix for that transaction. Repeated or conflicting
events do not advance state. The process handle, rather than a PID lookup, is
retained while a live process instance is being checked.

| State | Required evidence | Effect permission | Recovery after a crash |
| --- | --- | --- | --- |
| `ACTIVE` | Current generation owns the existing runtime custody | Current generation only | Continue under existing policy. |
| `INTENT_RECORDED` | Validated successor generation, executable, arguments, working directory, sealed configuration, and lineage receipt | Predecessor only until it begins quiescence; successor none | If no child instance was recorded, an operator may explicitly cancel the intent after checking the predecessor identity. Otherwise keep effects disabled pending reconciliation. |
| `PREDECESSOR_QUIESCED` | Durable quiescence receipt; no queued owner-only work; predecessor marked unable to accept new work | Neither generation | Do not infer that the predecessor can resume. Reconcile the exact recorded predecessor and child instances; require explicit operator recovery if the prefix is ambiguous. |
| `CHILD_CREATED` | Exact child process handle and creation-time identity; child remains behind its startup effect gate | Neither generation | Validate the recorded child instance. A PID match alone is insufficient. If identity or liveness cannot be established, keep the transaction incomplete and require operator recovery. |
| `CHILD_VALIDATED` | Child verified executable/configuration/lineage and reported the expected transaction and generation | Neither generation | Revalidate the same process instance and evidence. A replacement child is a new transaction, not an automatic retry. |
| `SUCCESSOR_READY` | Readiness receipt bound to both process instances, the transaction, reconstructed state, and required custody digests | Neither generation until custody transfer is committed | Reconcile the exact receipt and process handles. Missing or late readiness leaves effects disabled. |
| `CUSTODY_TRANSFERRED` | Durable transfer event plus a validated single-owner gate naming the successor process instance | Successor only | Reopen only if the gate proves this exact live successor still owns custody. If the gate state and journal disagree, disable effects and require operator recovery. |
| `PREDECESSOR_EXITED` | Process handle confirms predecessor exit; exit event is linked to the transferred transaction | Successor only | Continue only through the same custody gate and successor identity; otherwise remain disabled. |
| `COMPLETE` | Transfer and predecessor-exit evidence fully reconciled | Successor only | Ordinary successor startup validation applies. |

`PREDECESSOR_QUIESCED` is a one-way runtime boundary for automatic behavior:
there is no timeout-based return to predecessor authority and no fallback to a
new executable. Recovery can inspect and reconcile evidence, but it cannot
make either process effectful while ownership is uncertain. In particular, a
valid readiness receipt proves the child is prepared; it does not itself grant
the right to perform cognition or maintenance.

The table does not yet solve the atomic ownership primitive. A journal event
and a process handle alone cannot prevent two live processes from acting if
both independently accept a transfer decision. Before implementation, select
and demonstrate a Windows mechanism whose lifetime, crash behavior, process
binding, and restart semantics make the gate single-owner across every prefix.
Do not treat inherited handles, PID plus creation time, Job Object membership,
or a durable `CUSTODY_TRANSFERRED` row as that proof by themselves. This is a
design boundary, not an implementation authorization.

## What documented Windows primitives establish

The API documentation narrows the design, but does not supply the missing
custody protocol:

- [`CreateProcessW`](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-createprocessw)
  normally returns after creating a runnable process. The
  `CREATE_SUSPENDED` flag keeps its primary thread from running until
  `ResumeThread`; this can stage a child while the supervisor validates
  identity and containment. It does not make the child ready or authorize its
  effects.
- [`STARTUPINFOEX` with
  `PROC_THREAD_ATTRIBUTE_HANDLE_LIST`](https://learn.microsoft.com/en-us/windows/win32/procthread/creating-processes)
  can restrict which
  inheritable handles reach the child. Inheritance duplicates access to
  handles; it does not transfer ownership of a mutex or prove exclusive
  authority.
- [Windows mutex ownership](https://learn.microsoft.com/en-us/windows/win32/sync/mutex-objects)
  belongs to the thread that acquired it. If that
  thread terminates, the mutex becomes abandoned; the next waiter receives
  `WAIT_ABANDONED`, which signals that protected state may be indeterminate.
  A mutex therefore cannot be treated as a clean predecessor-to-successor
  ownership token without a recovery protocol for abandonment.
- [Job Object membership](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)
  can contain process trees and can be configured so
  closing the last job handle terminates associated processes. This may help
  contain a child when its supervisor disappears, but it is not an effect
  permission mechanism. The design must prove the handle topology and define
  behavior for nested jobs, breakaway, supervisor crash, and intentional
  shutdown on every supported Windows version.
- [A process object](https://learn.microsoft.com/en-us/windows/win32/procthread/terminating-a-process)
  remains valid while another process holds an open handle
  after the process exits. Retaining that handle supports liveness and exit
  checks; it does not by itself establish that the process was the only one
  authorized to act.
- [`LockFileEx`](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-lockfileex)
  grants exclusive access to a byte range to the calling process. Windows
  releases outstanding byte-range locks when that process terminates, but the
  documentation warns that release can be delayed. An inherited file handle
  does not grant the child access to the locked region; a second handle opened
  by the same process cannot access that region until it unlocks it. This is a
  better lease candidate than a thread-owned mutex, provided the lock file is
  separate from the journal and all processes cooperate with the gate.

These facts support a staged, fail-closed child launch and reject a simple
“inherit the lock” solution. They do not yet resolve crash-safe single-owner
custody. The implementation gate remains closed pending a process-level design
and Windows verification.

## Candidate local process-lease protocol

For a local Windows installation, evaluate a dedicated lock file plus the
append-only owner journal as the primary custody candidate. This is a proposed
protocol, not a verified implementation:

1. Each process opens the same ACL-protected local lock file independently;
   it never inherits or duplicates the lock handle. It acquires one fixed byte
   range exclusively with `LockFileEx`. A failed or pending acquisition means
   no effect permission. It must wait for a later successful acquisition;
   timeout is not proof that the prior owner is dead.
2. After acquiring the range, the process re-reads the journal and compares
   the active owner tuple with its own generation, PID, and kernel-reported
   creation time. A successful file lock without an exact active-owner match
   remains non-effectful. All cognition, maintenance, and other owner-only
   operations require a live in-process lease guard; memory-mapped access to
   the lock file is prohibited.
3. For succession, the predecessor holds the lease while it closes its local
   effect gate, drains in-flight owner-only operations, starts and validates
   the exact successor, and receives its readiness receipt. It then appends a
   framed, digest-bound transfer record naming the successor process instance
   and flushes the journal. The predecessor seals its own effect gate before
   releasing the byte-range lock.
4. The successor remains effect-disabled until it independently acquires the
   byte-range lock, reads the flushed transfer record, verifies its process
   identity and readiness receipt, and constructs its lease guard. The lock
   acquisition serializes the two process instances; the journal owner tuple
   decides which one may use the lease.
5. If the predecessor dies before a complete transfer record is durable, the
   successor cannot match the still-current predecessor owner tuple and stays
   disabled. If the transfer record is durable first, the predecessor has
   already sealed effects; after Windows releases its lease, only the exact
   successor instance can match the new owner tuple. A partial journal tail,
   delayed lock release, process-identity mismatch, or disagreement between
   lease and journal keeps effects disabled and requires explicit recovery.

This protocol depends on cooperative coverage: every owner-only action must
pass through the guarded resident path, and the local effect gate must prevent
new work while it drains and seals. Byte-range locks do not block memory-mapped
views and do not constrain unrelated processes that ignore the lease. Keep the
lock file on a supported local filesystem, prohibit mapped views and remote
lock paths, and verify sharing, ACL, crash-release, and restart behavior on
every supported Windows version. The process-level proof gates and Windows
tests remain required before implementation or activation.

## Current runtime integration audit (2026-12-04)

The inspected source revision was `2674e293abf8a24222c8c0c27b8f81c38396f520`.

The current source has no process-lifetime daemon lease. Its existing locks
have narrower scopes:

- `MaintenanceResidentRuntimeAdoptionController._transition_lock` in
  `sentientos/maintenance_resident_runtime_adoption.py` protects one transition
  request. It is not held while the daemon performs ordinary cognition or
  maintenance.
- `ResidentParentSupervisionOwner._acquire_owner_lock` in
  `sentientos/maintenance_resident_parent_supervision.py` prevents duplicate
  parent supervisors; it does not fence the supervised daemon's work.
- `sentientosd.RuntimeMaintenanceSurfaces._registered_invocation_receipt_process_lock`
  serializes receipt-file updates, not runtime effects.
- `ResidentCognitionQuiescenceGate` in
  `sentientos/resident_cognitive_model_transition_experiment.py` quiesces the
  developmental cognition owner for model transition. It is not a whole-daemon
  maintenance lease.

The natural daemon boundary is `sentientosd.run_loop`: it validates resident
launch custody before boot and before maintenance-capable owner construction,
then dispatches cognition and maintenance through the runtime surfaces. A
future process lease would need to be acquired before this startup path can
initialize an effect-capable owner and held for the daemon's full lifetime.
The transition path would then need a coordinated lease-transfer protocol,
while the parent supervisor retains its separate singleton lock. This source
audit identifies integration points; it does not demonstrate guard coverage
for every effect adapter and therefore is not implementation approval.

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
