# Task-specific feedback schedules

The durable learning experiment runner can preflight feedback in either of two
forms:

- A shared feedback batch, applied to every acquisition task for compatibility
  with earlier protocols.
- A mapping from each frozen acquisition task digest to that task's own
  feedback records.

For a mapped schedule, the keys must match the protocol's acquisition task
digests exactly. Each record must match the frozen feedback policy, retain its
content digest, and identify a distinct source within its task. The runner
preflights the full schedule before making an acquisition invocation and binds
each task's prompt to only its assigned feedback. A no-feedback policy requires
an empty record list for every task.

The focused tests cover schedule shape, digest checks, and per-task verifier
dispatch. They do not execute a model, establish that a procedure is learned,
or show improved acquisition efficiency. A measured efficiency result must
include the full preregistered cost scope and independently scored held-out
performance.
