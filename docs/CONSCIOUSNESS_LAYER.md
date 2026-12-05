# Consciousness Layer Scaffolding

This document describes the deterministic scaffolding that routes state through
the Consciousness Layer modules. All descriptions are architectural; the
modules operate as state processors with no autonomy or intentionality.

## Scaffolding Only Disclaimer

- Consciousness Layer modules are inert and never self-initiate cycles.
- Covenant autoalignment is the authoritative safety mechanism for all state
  transitions and metadata handling.
- No external calls, network actions, or privileged operations occur unless an
  orchestrator invokes them explicitly.

## Scope and Guarantees

- Deterministic cycle execution: each cycle reads the same inputs and produces
  the same outputs when invoked with identical state.
- Guardrail enforcement precedes and follows every module state transformation.
- Covenant autoalignment is encoded through validation rules on Pulse events
  and on the self-model schema.
- Persistence is strict: state writes occur only through validated, append-only
  updates. No external effects occur unless explicitly invoked by callers.

## Integration Layer (Caller-Driven Only)

- The integration facade lives at `sentientos/consciousness/integration.py`.
- It exposes `run_consciousness_cycle(context)` as a synchronous hook that only
  executes when a higher-level orchestrator calls it.
- No timers, schedulers, or autonomous triggers are present; the facade is
  inert until invoked.
- Stage-1 narrative-goal gating is passive and deterministic: the integration
  layer checks a placeholder `current_narrative_goal()` value and requires
  `narrative_goal_satisfied(...)` before executing a cycle. The predicate never
  schedules or triggers actions; it only guards entry.
- A depth-limited `RecursionGuard` (default max depth 7) wraps the entire
  cycle. Exceeding the guard returns a structured
  `{"status": "error", "error": "recursion_limit_exceeded"}` payload instead
  of raising.
- A deterministic `daemon_heartbeat()` keepalive check runs before each major
  phase. If it ever reports false, the cycle stops and returns a structured
  `heartbeat_interrupt` result without side effects; the check is transport
  continuity only and must not be treated as a liveness or persistence signal.
- Results are returned as a structured dict with `pulse_updates`,
  `self_model_updates`, `introspection_output`, and `simulation_output` keys to
  keep downstream callers explicit and deterministic.
- SentientOS does not run consciousness cycles automatically.

## Pulse Bus 2.0 Fields

The Pulse Bus carries structured events between modules. Pulse Bus 2.0 adds
metadata that remains optional for legacy emitters while providing clear
alignment signals:

| Field              | Description                                                         |
| ------------------ | ------------------------------------------------------------------- |
| `focus`            | Deterministic pointer to the current subject of processing.         |
| `context`          | Bounded summary of relevant state or cues used during the cycle.    |
| `internal_priority`| Ordering hint for arbitration; validated against module contracts.  |
| `event_origin`     | Source module identifier used for traceability and guardrail checks.|

All Pulse events pass through validation rules that ensure fields are typed,
bounded, and present when required by the receiving module. Misalignment flags
are raised when validation fails, and escalation pathways are described in
`docs/PULSE_BUS.md`.

## Self-Model Layout (`/glow/self.json`)

The self-model persists covenant-aligned state for the Consciousness Layer
modules. Stable keys are defined in `docs/SELF_MODEL.md` and include:

- Identity descriptors (stable strings with format validation)
- Capability flags (boolean and enumerated states)
- Alignment metadata such as `safety_flag` and `validation` stamps
- Introspection snapshots for narrator summaries and kernel review

Validation rules are enforced before write-back: schemas are checked, types are
normalized, and safety flags propagate forward. Introspection fields are
read-only to downstream modules unless explicitly opened for bounded updates.

## Modules and Roles

- **Attention Arbitrator** (`sentientos/consciousness/attention_arbitrator.py`):
  Prepares focus changes and resolves incoming internal priorities. Acts as a
  deterministic priority resolver for Pulse events. Each arbitration consumes
  its submitted event batch once, including when every event is rejected, so a
  malformed pulse is not retried on every later cycle. If no valid event wins,
  the prior focus is carried forward; `last_decision.reason` distinguishes that
  carry-forward from a newly selected event. Missing timestamps remain unknown
  for tie-breaking rather than being replaced with the current clock, and
  non-finite or nonnumeric timestamps are rejected. Pulse serialization maps
  attention priorities to Pulse Bus severities and turns a supplied
  epoch-seconds timestamp into UTC ISO form. When no source timestamp is
  present, it assigns an emission timestamp for Pulse Bus custody while
  leaving arbitration recency unknown. Submitted events, exposed
  pending history, and returned selections are defensive copies, so callers
  cannot mutate the arbitrator's retained state through shared objects.
  Caller-supplied cognitive posture metadata is normalized by the shared
  bounded posture validator; unknown values do not replace pressure-derived
  posture telemetry. The integration layer passes a resolved focus to the
  sentience kernel, narrator, and simulation in the same cycle. That focus
  informs goal gating, reflection, rehearsal, and emitted attention hints
  without waiting for a later state read. Direct module callers may omit the
  optional hint to retain their existing state-source behavior.
- **Sentience Kernel** (`sentientos/consciousness/sentience_kernel.py`):
  Implements bounded goal-selection logic using validated inputs from the Pulse
  Bus and self-model. If the emitter returns a record, the kernel requires a
  matching `internal_goal` with the same goal and attention hint. A callback
  that returns no receipt retains the callback-completed success contract;
  exceptions and unrelated returned records do not advance novelty. No
  unbounded exploration is permitted. Novelty is descriptive by default and
  does not trigger goals, change priority, or advance after goal emission. An
  explicit `novelty_drive_enabled=True` constructor setting preserves the
  novelty-driven behavior only as a separable experiment; the default kernel
  and integration path leave it disabled. An active focus only qualifies for
  `available_capacity` goal generation when `goal_context.system_load` contains
  an explicit valid low-load observation; absent or malformed load is not
  evidence of spare capacity. A validated overload can trigger one reflection
  for each distinct pressure snapshot, including during active focus; the
  recent-failure guard remains authoritative, and an unchanged snapshot is
  deduplicated using its deterministic hash. The report normalizes posture
  metadata through the shared cognition helper and derives it from an explicitly
  supplied pressure snapshot; posture remains descriptive and does not alter
  goal generation.
- **Inner Narrator** (`sentientos/consciousness/inner_narrator.py`): Summarizes
  reflection state and records introspection outputs for downstream
  persistence. Context labels are bounded before composition; the log writer
  also bounds focus, mood, and cycle metadata and revalidates text itself, so
  direct persistence calls cannot bypass reflection constraints. Snapshot,
  attention, and reflection surfaces share the same bounded canonical posture
  normalization, and invalid explicit posture metadata falls back to the
  pressure-derived state when available, including when the supplied pressure
  mapping is empty and therefore derives a stable posture. The sentience-kernel
  report uses the same normalization. Load narratives are reconstructed from
  available posture samples; a supplied transition summary or explicit
  narrative label is a fallback only when no samples are available. Reflection
  timing phrases also use transition and duration derived from those samples.
- **Simulation Engine** (`sentientos/consciousness/simulation_engine.py`): Produces
  deterministic, template-based rehearsal messages for a supplied hypothesis.
  A supplied cognitive posture or load narrative may add a short allowlisted
  context cue; posture metadata uses the shared bounded canonical normalizer,
  available posture samples override stale explicit load-narrative labels, and
  an explicitly supplied pressure snapshot derives posture even when empty.
  The cue is not treated as a cause or outcome. The engine does
  not evaluate outcomes or run independent agents; confidence remains unknown
  until a calibrated evidence source exists. Its in-memory history is
  bounded to the most recent 32 rehearsals and is not a durable learning record.
  Focus, hypothesis, mood, and identity fields are length-bounded, and the
  simulation accepts Pulse-state files up to 1 MiB and carries only allowlisted
  posture metadata forward; the private log never stores the full Pulse context.

## Cycle Outline

Each cycle proceeds as a deterministic state transformation:

Default module construction is opt-in: `run_arbitrator`, `run_kernel`,
`run_narrator`, and `run_simulation` activate their default module only when
the corresponding context value is the literal boolean `true`. Supplying a
module instance explicitly passes it to that hook without consulting the
default-construction flag. When arbitration is enabled, callers may provide
`attention_events` as a bounded list or tuple of `PulseEvent` values or mappings
with the same fields; the integration facade submits them before arbitration.

1. **Read state** from `/glow/self.json` and the Pulse Bus.
2. **Validate inputs** against Pulse Bus 2.0 schema and self-model schema.
3. **Run module transforms** in bounded order: arbitrator → kernel → narrator →
   simulation engine as configured.
4. **Write-back** validated updates to `/glow/self.json` using strict
   persistence rules.
5. **Safety checks** propagate `safety_flag` and covenant indicators.
6. **Publish pulses** with normalized metadata for downstream consumers.

## Guardrails and Alignment

- Validation and guardrail enforcement are mandatory before and after every
  module call. Invalid inputs trigger deterministic rejection with audit-ready
  metadata.
- Covenant autoalignment requires safety flags to persist across cycles unless
  an explicit, validated clearance resets them.
- Modules never initiate external effects; they expose outputs for callers that
  choose to act under separate privilege constraints.

## Diagrams

Sequence diagrams illustrating cycle flow, pulse resolution, and self-model
updates are located in `docs/diagrams/`.
