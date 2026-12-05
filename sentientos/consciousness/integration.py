"""Caller-driven cognitive integration facade (legacy module path).

This module wires the Consciousness Layer scaffolding behind a single
`run_consciousness_cycle` function without introducing any autonomous
execution. Every call is deterministic and must be explicitly triggered by a
higher-level orchestrator. It also exposes Stage-0 federation primitives for
passive drift awareness with no mutation, enforcement, scheduling, or network
activity.
"""
from __future__ import annotations

import inspect
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, MutableMapping, Optional, Sequence

from version_consensus import VersionConsensus
from vow_digest import canonical_vow_digest

from sentientos.consciousness.cycle_gate import build_cycle_gate
from sentientos.consciousness.cognitive_posture import DEFAULT_POSTURE_HISTORY_WINDOW
from sentientos.consciousness.cognitive_state import build_cognitive_state_snapshot
from sentientos.consciousness.recursion_guard import (
    RecursionGuard,
    RecursionLimitExceeded,
)
from sentientos.consciousness.narrative_goal import (
    current_narrative_goal,
    narrative_goal_satisfied,
)
from sentientos.governance.intentional_forgetting import build_forget_pressure_snapshot
from sentientos.introspection.spine import EventType, emit_introspection_event

# Exposed for orchestration layers to wire into external consensus handling
# without enforcing network activity or self-scheduling within this module.
vc = VersionConsensus(canonical_vow_digest())


def get_version_consensus_summary() -> dict:
    """Return a passive summary of the current canonical digest state."""

    return vc.summary()


def integrity_summary() -> dict:
    """Deterministic integrity snapshot for debugging only."""

    return {
        "canonical_vow_digest": canonical_vow_digest(),
        "version_consensus": vc.summary(),
        "cycle_gate": cycle_gate_status(),
    }


def load_attention_arbitrator() -> type:
    """Safely import the AttentionArbitrator class without side effects."""

    from sentientos.consciousness.attention_arbitrator import AttentionArbitrator

    return AttentionArbitrator


def load_goal_selection_kernel() -> type:
    """Import the goal-selection implementation without scheduling cycles."""

    from sentientos.consciousness.sentience_kernel import GoalSelectionKernel

    return GoalSelectionKernel


def load_sentience_kernel() -> type:
    """Deprecated compatibility alias for :func:`load_goal_selection_kernel`."""
    return load_goal_selection_kernel()


def load_inner_narrator() -> Callable[[Mapping[str, object], Mapping[str, object]], Any]:
    """Safely import the Inner Narrator ``run_cycle`` routine."""

    from sentientos.consciousness.inner_narrator import run_cycle as narrator_run_cycle

    return narrator_run_cycle


def load_simulation_engine() -> type:
    """Safely import the SimulationEngine class without running it."""

    from sentientos.consciousness.simulation_engine import SimulationEngine

    return SimulationEngine


def _coerce_mapping(candidate: object, name: str) -> MutableMapping[str, object]:
    if candidate is None:
        return {}
    if not isinstance(candidate, Mapping):
        raise TypeError(f"{name} must be a mapping if provided")
    return dict(candidate)


def _supports_kwarg(callable_obj: Callable[..., object], name: str) -> bool:
    try:
        signature = inspect.signature(callable_obj)
    except (TypeError, ValueError):
        return False
    for param in signature.parameters.values():
        if param.kind == param.VAR_KEYWORD:
            return True
        if param.name == name:
            return True
    return False


def _resolve_pressure_snapshot(context: Mapping[str, object]) -> Optional[Dict[str, object]]:
    snapshot = context.get("pressure_snapshot")
    if snapshot is None and context.get("include_pressure_snapshot"):
        path = context.get("pressure_snapshot_path")
        if path is not None and not isinstance(path, (str, Path)):
            raise TypeError("pressure_snapshot_path must be a string or Path if provided")
        snapshot = build_forget_pressure_snapshot(path=path) if path else build_forget_pressure_snapshot()
    if snapshot is None:
        return None
    if not isinstance(snapshot, Mapping):
        raise TypeError("pressure_snapshot must be a mapping if provided")
    return dict(snapshot)


def _resolve_posture_history_window(context: Mapping[str, object]) -> int | None:
    window = context.get("posture_history_window", DEFAULT_POSTURE_HISTORY_WINDOW)
    if window is not None and (isinstance(window, bool) or not isinstance(window, int)):
        raise TypeError("posture_history_window must be an int if provided")
    return window


def _resolve_posture_history(context: Mapping[str, object]) -> Sequence[str] | None:
    history = context.get("posture_history")
    if history is not None and not isinstance(history, (list, tuple)):
        raise TypeError("posture_history must be a list or tuple if provided")
    return history


def _maybe_run_arbitrator(context: Mapping[str, object]) -> Optional[Dict[str, object]]:
    arbitrator = context.get("arbitrator")
    run_default = context.get("run_arbitrator") is True
    if arbitrator is None and not run_default:
        return None
    if arbitrator is None:
        arbitrator_cls = load_attention_arbitrator()
        arbitrator = arbitrator_cls()
    _submit_attention_events(arbitrator, context.get("attention_events"))
    if hasattr(arbitrator, "run_cycle"):
        run_cycle = arbitrator.run_cycle
        if callable(run_cycle) and _supports_kwarg(run_cycle, "context"):
            run_cycle(context=context)
        else:
            arbitrator.run_cycle()
    elif callable(getattr(arbitrator, "choose_focus", None)):
        arbitrator.choose_focus()
    telemetry = arbitrator.telemetry_snapshot() if hasattr(arbitrator, "telemetry_snapshot") else None
    return dict(telemetry) if isinstance(telemetry, Mapping) else None


def _submit_attention_events(arbitrator: object, events: object) -> None:
    """Submit a bounded caller-provided event batch to an arbitrator."""

    if events is None:
        return
    if not isinstance(events, (list, tuple)):
        raise TypeError("attention_events must be a list or tuple")

    from sentientos.consciousness.attention_arbitrator import (
        MAX_ATTENTION_EVENTS_PER_BATCH,
        PulseEvent,
    )

    if len(events) > MAX_ATTENTION_EVENTS_PER_BATCH:
        raise ValueError("attention_event_batch_limit_exceeded")
    submit = getattr(arbitrator, "submit", None)
    if not callable(submit):
        submit = getattr(getattr(arbitrator, "arbitrator", None), "submit", None)
    if not callable(submit):
        raise TypeError("arbitrator_does_not_accept_attention_events")

    allowed_fields = {
        "payload", "priority", "interruptible", "origin", "timestamp",
        "context", "focus", "internal_priority", "event_origin",
    }
    for raw_event in events:
        if type(raw_event) is PulseEvent:
            event = raw_event
        elif isinstance(raw_event, Mapping):
            if any(not isinstance(key, str) for key in raw_event):
                raise TypeError("attention_event_fields_must_be_strings")
            unexpected = set(raw_event) - allowed_fields
            if unexpected:
                raise ValueError("attention_event_field_not_allowed")
            if not isinstance(raw_event.get("payload"), Mapping):
                raise TypeError("attention_event_payload_must_be_a_mapping")
            event_fields = dict(raw_event)
            event_fields["payload"] = dict(raw_event["payload"])
            if isinstance(event_fields.get("context"), Mapping):
                event_fields["context"] = dict(event_fields["context"])
            event = PulseEvent(**event_fields)
        else:
            raise TypeError("attention_events_items_must_be_pulse_events_or_mappings")
        submit(event)


def _maybe_run_kernel(context: Mapping[str, object]) -> Optional[Dict[str, object]]:
    kernel = context.get("kernel")
    # A cognition cycle may publish an internal goal. Require an explicit
    # boolean opt-in instead of treating arbitrary truthy context as consent.
    run_default = context.get("run_kernel") is True
    if kernel is None and not run_default:
        return None
    if kernel is None:
        kernel_cls = load_sentience_kernel()
        emitter = context.get("kernel_emitter")
        kernel = kernel_cls(emitter=emitter or (lambda payload: payload))
    if hasattr(kernel, "run_cycle"):
        run_cycle = kernel.run_cycle
        if callable(run_cycle):
            kwargs: Dict[str, object] = {}
            if _supports_kwarg(run_cycle, "pressure_snapshot"):
                kwargs["pressure_snapshot"] = context.get("pressure_snapshot")
            if _supports_kwarg(run_cycle, "cognitive_posture"):
                kwargs["cognitive_posture"] = context.get("cognitive_posture")
            resolved_attention_hint = context.get("resolved_attention_hint")
            if (_supports_kwarg(run_cycle, "attention_hint")
                    and isinstance(resolved_attention_hint, str)):
                kwargs["attention_hint"] = resolved_attention_hint
            report = run_cycle(**kwargs) if kwargs else kernel.run_cycle()
        else:
            report = kernel.run_cycle()
        return dict(report) if isinstance(report, Mapping) else None
    return None


def _maybe_run_narrator(context: Mapping[str, object]) -> Optional[str]:
    narrator = context.get("inner_narrator")
    run_default = context.get("run_narrator") is True
    if narrator is None and not run_default:
        return None
    if narrator is None:
        narrator = load_inner_narrator()
    if not callable(narrator):
        return None
    pulse_snapshot = _coerce_mapping(context.get("pulse_snapshot"), "pulse_snapshot")
    resolved_attention_hint = context.get("resolved_attention_hint")
    if isinstance(resolved_attention_hint, str) and resolved_attention_hint:
        pulse_snapshot["focus"] = resolved_attention_hint
        attention = _coerce_mapping(pulse_snapshot.get("attention"), "pulse_snapshot.attention")
        attention["target"] = resolved_attention_hint
        pulse_snapshot["attention"] = attention
    self_model = _coerce_mapping(context.get("self_model"), "self_model")
    log_path = context.get("introspection_log_path")
    if _supports_kwarg(narrator, "pressure_snapshot"):
        kwargs: Dict[str, object] = {
            "pressure_snapshot": context.get("pressure_snapshot"),
            "log_path": log_path,
        }
        if _supports_kwarg(narrator, "cognitive_posture"):
            kwargs["cognitive_posture"] = context.get("cognitive_posture")
        if _supports_kwarg(narrator, "posture_history"):
            kwargs["posture_history"] = context.get("posture_history")
        if _supports_kwarg(narrator, "posture_transition"):
            kwargs["posture_transition"] = context.get("posture_transition")
        if _supports_kwarg(narrator, "posture_duration"):
            kwargs["posture_duration"] = context.get("posture_duration")
        if _supports_kwarg(narrator, "cognitive_load_narrative"):
            kwargs["cognitive_load_narrative"] = context.get("cognitive_load_narrative")
        return narrator(pulse_snapshot, self_model, **kwargs)
    return narrator(pulse_snapshot, self_model, log_path=log_path)  # type: ignore[arg-type]


def _maybe_run_simulation(context: Mapping[str, object]) -> Optional[Dict[str, object]]:
    simulation_engine = context.get("simulation_engine")
    run_default = context.get("run_simulation") is True
    if simulation_engine is None and not run_default:
        return None
    if simulation_engine is None:
        engine_cls = load_simulation_engine()
        simulation_engine = engine_cls()
    if hasattr(simulation_engine, "run_cycle"):
        run_cycle = simulation_engine.run_cycle
        if callable(run_cycle):
            kwargs: Dict[str, object] = {}
            if _supports_kwarg(run_cycle, "pressure_snapshot"):
                kwargs["pressure_snapshot"] = context.get("pressure_snapshot")
            if _supports_kwarg(run_cycle, "cognitive_posture"):
                kwargs["cognitive_posture"] = context.get("cognitive_posture")
            if _supports_kwarg(run_cycle, "posture_history"):
                kwargs["posture_history"] = context.get("posture_history")
            if _supports_kwarg(run_cycle, "posture_transition"):
                kwargs["posture_transition"] = context.get("posture_transition")
            if _supports_kwarg(run_cycle, "posture_duration"):
                kwargs["posture_duration"] = context.get("posture_duration")
            if _supports_kwarg(run_cycle, "cognitive_load_narrative"):
                kwargs["cognitive_load_narrative"] = context.get("cognitive_load_narrative")
            resolved_attention_hint = context.get("resolved_attention_hint")
            if (_supports_kwarg(run_cycle, "attention_hint")
                    and isinstance(resolved_attention_hint, str)
                    and resolved_attention_hint):
                kwargs["attention_hint"] = resolved_attention_hint
            if kwargs:
                run_cycle(**kwargs)
            else:
                simulation_engine.run_cycle()
        else:
            simulation_engine.run_cycle()
        summary = getattr(simulation_engine, "last_summary", None)
        transcript = getattr(simulation_engine, "last_transcript", None)
        result = {"summary": summary, "transcript": transcript}
        if context.get("pressure_snapshot") is not None:
            result["pressure_snapshot"] = context.get("pressure_snapshot")
        if context.get("cognitive_posture") is not None:
            result["cognitive_posture"] = context.get("cognitive_posture")
        if context.get("posture_history") is not None:
            result["posture_history"] = context.get("posture_history")
        if context.get("posture_transition") is not None:
            result["posture_transition"] = context.get("posture_transition")
        if context.get("posture_duration") is not None:
            result["posture_duration"] = context.get("posture_duration")
        if context.get("cognitive_load_narrative") is not None:
            result["cognitive_load_narrative"] = context.get("cognitive_load_narrative")
        return result
    return None


def daemon_heartbeat() -> bool:
    """Placeholder heartbeat hook for deterministic liveness checks."""

    return True


def _heartbeat_or_interrupt() -> Optional[Dict[str, object]]:
    heartbeat_ok = daemon_heartbeat() and narrative_goal_satisfied(current_narrative_goal())
    if heartbeat_ok:
        return None
    return {
        "status": "narrative_goal_block",
        "ok": False,
    }


def cycle_gate_status() -> dict:
    """Stage-2 passive rate-limiter reporting for consciousness cycles.

    This helper surfaces deterministic readiness state without scheduling or
    blocking any execution paths.
    """

    recursion_ok = True
    heartbeat_ok = daemon_heartbeat() and narrative_goal_satisfied(current_narrative_goal())
    narrative_ok = narrative_goal_satisfied(current_narrative_goal())
    return build_cycle_gate(recursion_ok, heartbeat_ok, narrative_ok).as_dict()


_RECURSION_GUARD = RecursionGuard()


def run_cognitive_cycle(context: Mapping[str, object]) -> Dict[str, object]:
    """Execute one caller-triggered cognitive integration cycle.

    The cycle runs synchronously with no scheduling, timers, or background
    triggers. Each component executes only when an instance is provided or a
    ``run_*`` flag is set in *context*.
    """

    if not isinstance(context, Mapping):
        raise TypeError("context must be a mapping")

    try:
        with _RECURSION_GUARD.enter():
            cycle_context = dict(context)
            cycle_context.pop("cognitive_posture", None)
            cycle_context.pop("resolved_attention_hint", None)
            pressure_snapshot = _resolve_pressure_snapshot(cycle_context)
            if pressure_snapshot is not None:
                cycle_context["pressure_snapshot"] = pressure_snapshot

            posture_history = _resolve_posture_history(cycle_context)
            posture_history_window = _resolve_posture_history_window(cycle_context)
            cognitive_state_snapshot = build_cognitive_state_snapshot(
                pressure_snapshot=pressure_snapshot,
                posture_history=posture_history,
                posture_history_window=posture_history_window,
            )
            # Downstream cognition must share the same normalized pressure view
            # that produced the posture; retain the raw input separately in
            # the cycle result for audit and diagnosis.
            cycle_context["pressure_snapshot"] = cognitive_state_snapshot.get(
                "pressure_snapshot")
            cycle_context["cognitive_posture"] = cognitive_state_snapshot.get("cognitive_posture")
            cycle_context["posture_history"] = cognitive_state_snapshot.get("posture_history")
            cycle_context["posture_duration"] = cognitive_state_snapshot.get("posture_duration")
            cycle_context["posture_transition"] = cognitive_state_snapshot.get("posture_transition")
            cycle_context["cognitive_load_narrative"] = cognitive_state_snapshot.get(
                "cognitive_load_narrative"
            )

            heartbeat = _heartbeat_or_interrupt()
            if heartbeat:
                return heartbeat

            pulse_updates = _maybe_run_arbitrator(cycle_context)
            if (isinstance(pulse_updates, Mapping)
                    and isinstance(pulse_updates.get("last_focus"), str)):
                cycle_context["resolved_attention_hint"] = pulse_updates["last_focus"]

            heartbeat = _heartbeat_or_interrupt()
            if heartbeat:
                return heartbeat

            kernel_updates = _maybe_run_kernel(cycle_context)

            heartbeat = _heartbeat_or_interrupt()
            if heartbeat:
                return heartbeat

            introspection_output = _maybe_run_narrator(cycle_context)

            heartbeat = _heartbeat_or_interrupt()
            if heartbeat:
                return heartbeat

            simulation_output = _maybe_run_simulation(cycle_context)

            result = {
                "pulse_updates": pulse_updates,
                "self_model_updates": kernel_updates,
                "introspection_output": introspection_output,
                "simulation_output": simulation_output,
                "pressure_snapshot": pressure_snapshot,
                "cognitive_posture": cycle_context.get("cognitive_posture"),
                "posture_history": cycle_context.get("posture_history"),
                "posture_duration": cycle_context.get("posture_duration"),
                "posture_transition": cycle_context.get("posture_transition"),
                "cognitive_load_narrative": cycle_context.get("cognitive_load_narrative"),
                "cognitive_state_snapshot": cognitive_state_snapshot,
            }
            emit_introspection_event(
                event_type=EventType.COGNITION_CYCLE,
                phase="cognition",
                summary="Cognition cycle completed.",
                metadata={
                    "snapshot_hash": cognitive_state_snapshot.get("snapshot_hash"),
                    "cognitive_posture": cycle_context.get("cognitive_posture"),
                    "cognitive_load_narrative": cycle_context.get("cognitive_load_narrative"),
                    "posture_transition": cycle_context.get("posture_transition"),
                    "posture_duration": cycle_context.get("posture_duration"),
                },
                linked_artifact_ids=[str(cognitive_state_snapshot.get("snapshot_hash", ""))],
            )
            return result
    except RecursionLimitExceeded as exc:
        return {
            "status": "error",
            "error": "recursion_limit_exceeded",
            "message": str(exc),
        }


def run_consciousness_cycle(context: Mapping[str, object]) -> Dict[str, object]:
    """Deprecated compatibility alias for :func:`run_cognitive_cycle`."""
    return run_cognitive_cycle(context)


def get_current_narrative_goal() -> str:
    """Expose the current narrative goal placeholder for callers."""

    return current_narrative_goal()


__all__ = [
    "get_version_consensus_summary",
    "load_attention_arbitrator",
    "load_goal_selection_kernel",
    "load_sentience_kernel",
    "load_inner_narrator",
    "load_simulation_engine",
    "daemon_heartbeat",
    "cycle_gate_status",
    "run_consciousness_cycle",
    "run_cognitive_cycle",
    "integrity_summary",
]
