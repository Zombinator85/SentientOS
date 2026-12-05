# Durable goal-state contract

`sentientos.goal_graph` stores the goal graph and its longitudinal execution state
under `glow/forge/goals/`. These records are planning inputs: losing or silently
filtering them can change which work the runtime selects and can erase evidence of
repeated failures.

## Read behavior

- A missing graph is initialized as an empty schema-v1 graph. A missing state file
  means no prior execution records.
- Goal and state paths must stay under the resolved repository root. Every
  existing directory component below that root must be a real directory, and
  the leaf must be a single-link regular file. Symlinks and Windows reparse
  points are rejected. On POSIX, reads and writes traverse parent directories
  through no-follow directory descriptors, so a concurrent path swap cannot redirect
  the operation. On Windows, reads use the handle-bound explicit-file reader
  and reject replacement races. Windows writes still use path-based validation
  and reject reparse points observed during validation; concurrent hostile path
  replacement is outside that write guarantee. Only a missing directory entry
  counts as absent; inaccessible entries and redirects are errors, not empty
  state.
- Existing files are read with a 2 MiB plus one byte cap and must be UTF-8 JSON
  with unique object keys and finite numbers.
- Existing graph and state files are validated as complete documents. Invalid
  schemas, rows, field types, duplicate goal IDs, or invalid v2 work-run identity
  raise `GoalPersistenceError`; invalid rows are never skipped to produce a
  plausible partial history.
- Unknown top-level or row fields are rejected rather than discarded during a
  load-and-save cycle; new persisted fields require an explicit schema version.
- Goal rows that contain both legacy and canonical completion-check names must
  agree; conflicting aliases are rejected instead of silently choosing one.
- State progress must be finite and within `[0, 1]`. Status is `active`, `blocked`,
  or `completed`; failure counts are nonnegative integers. Schema-v2 records bind
  a work-run ID to its SHA-256 digest so a failure streak cannot be continued
  against a different run payload.

Callers should surface `GoalPersistenceError` with the affected path and preserve
both files for inspection or explicit repair. They should not convert it into an
empty graph or state map.

Operator-facing goal commands identify graph or state loading failures, print
the corresponding repository path and stable reason code, and return nonzero.
This includes `goal_progress`, `goal_state_show`, `goal_validate`,
`goal_allocate`, `goal_check`, `goal_list`, `strategic_simulate`, and
`work_plan_build`. Allocation loads the graph before computing other inputs, so
invalid durable planning state is reported before the command performs further
work. Library callers such as orchestration, forge indexing, and strategic
adaptation allow the persistence error to propagate to their owning boundary;
they must not continue planning from a synthesized empty state.

Before planning, orchestration rechecks the latest catalog-bound work run and
execution journal. If the run is verified, its goal-state transition is replayed
when the prior state file does not yet bind that run ID and digest. Reconciliation
uses the run's immutable plan evidence and recorded execution context, then
reevaluates its completion checks only when the run's goal-graph digest still
matches the loaded graph. Reapplying an already-recorded run is idempotent; an
unverifiable run or malformed state stops planning rather than being skipped.

The orchestrator daemon and one-shot tick command share a per-repository
process lock held across the complete tick. This prevents concurrent tick
invocations from duplicating planning/execution or interleaving goal-state
read/modify/write transitions. The lock has a bounded acquisition wait and
fails closed if its file custody or platform lock is unavailable.

Strategic goal-graph changes use the same repository lock, including direct
approval and application paths. An approved proposal is applied only when its
recorded base graph hash still matches the current graph; stale proposals fail
before approval is persisted or the graph is changed. The orchestrator marks
its internal approval call as already holding the lock to avoid reacquisition.

Persisted graphs must reference existing goal IDs for every dependency. The
allocator then treats every dependency as unresolved until its ID is selected in
the current plan or appears in the verified-completion evidence set. Even for a
malformed in-memory graph, an absent dependency is not silently treated as complete.

## Write behavior and limits

Writers validate graph and state records before serialization. They reject an
existing nonregular destination instead of silently replacing it. Writes
serialize before touching the destination, enforce the same 2 MiB limit, write
a sibling temporary file, flush and sync it, then atomically replace the
individual destination. POSIX writers also sync the containing directory after
replacement so the rename survives a crash, and sync each parent directory when
creating a new goal-state directory. If the final sync fails, the new
file may already be visible; the distinct `*_directory_sync_failed_after_replace`
reason reports that durability is uncertain and must not be treated as a failed
replacement eligible for blind retry.
The graph and state files are separate records; these writes do not form a
cross-file transaction, backup, or automatic repair procedure.

This contract protects durable goal continuity from partial writes and silent
corruption recovery. It does not establish that a goal is beneficial, authorize
its execution, or prove that the referenced work run completed successfully.
