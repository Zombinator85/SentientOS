from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from typing import Callable, Mapping

from sentientos.runtime_governor_policy import (
    DEFAULT_RUNTIME_GOVERNOR_ACTION_PROFILES,
    DEFAULT_RUNTIME_GOVERNOR_POLICY,
    evaluate_runtime_arbitration,
)
from sentientos.federation_quorum_policy import peer_quorum_vote_eligible


@dataclass(frozen=True)
class PropertyResult:
    property_id: str
    description: str
    passed: bool
    checked_states: int
    counterexample: dict[str, object] | None

    def to_dict(self) -> dict[str, object]:
        return {
            "property_id": self.property_id,
            "description": self.description,
            "passed": self.passed,
            "checked_states": self.checked_states,
            "counterexample": self.counterexample,
        }


@dataclass(frozen=True)
class SpecResult:
    spec_id: str
    title: str
    passed: bool
    states_explored: int
    properties: tuple[PropertyResult, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "spec_id": self.spec_id,
            "title": self.title,
            "passed": self.passed,
            "states_explored": self.states_explored,
            "properties": [item.to_dict() for item in self.properties],
        }


def _stable_hash(payload: object) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _load_model_config(repo_root: Path, spec_id: str) -> dict[str, object]:
    path = repo_root / "formal" / "models" / f"{spec_id}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def _discover_specs(repo_root: Path) -> list[str]:
    model_dir = repo_root / "formal" / "models"
    specs = sorted(path.stem for path in model_dir.glob("*.json"))
    return specs


def _config_object(value: object, field: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"formal model field {field!r} must be an object")
    return value


def _config_int(value: object, field: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"formal model field {field!r} must be an integer")
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError as exc:
            raise ValueError(f"formal model field {field!r} must be an integer") from exc
    raise ValueError(f"formal model field {field!r} must be an integer")


def _config_strings(value: object, field: str) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"formal model field {field!r} must be a list of strings")
    return value


def _runtime_governor_properties(config: dict[str, object]) -> tuple[list[PropertyResult], int]:
    """Bound the live RuntimeGovernor arbitration method, not the whole posture stack."""
    raw_actions = config.get("actions")
    if not isinstance(raw_actions, list) or not raw_actions:
        raise ValueError("runtime_governor model actions must be a nonempty list")
    actions: list[Mapping[str, object]] = []
    for index, value in enumerate(raw_actions):
        action = _config_object(value, f"actions[{index}]")
        if (not isinstance(action.get("name"), str)
                or not isinstance(action.get("family"), str)
                or type(action.get("local_safety")) is not bool
                or type(action.get("deferrable")) is not bool):
            raise ValueError(f"runtime_governor model action {index} has invalid profile fields")
        actions.append(action)
    configured_policy = {
        key: _config_int(config[key], key)
        for key in DEFAULT_RUNTIME_GOVERNOR_POLICY
    }
    if configured_policy != DEFAULT_RUNTIME_GOVERNOR_POLICY:
        raise ValueError("runtime_governor model policy thresholds do not match live defaults")
    if any(name != profile.action_class
            for name, profile in DEFAULT_RUNTIME_GOVERNOR_ACTION_PROFILES.items()):
        raise ValueError("runtime_governor default action-profile keys do not match profile identities")
    expected_actions = {
        name: (profile.priority, profile.family, profile.local_safety, profile.deferrable)
        for name, profile in DEFAULT_RUNTIME_GOVERNOR_ACTION_PROFILES.items()
    }
    configured_actions = {
        str(action["name"]): (
            _config_int(action["priority"], "actions[].priority"),
            str(action["family"]),
            action["local_safety"],
            action["deferrable"],
        )
        for action in actions
    }
    if len(configured_actions) != len(actions) or configured_actions != expected_actions:
        raise ValueError("runtime_governor model action profiles do not match live defaults")
    contention_limit = _config_int(config["contention_limit"], "contention_limit")
    reserved_slots = _config_int(config["recovery_reserved_slots"], "recovery_reserved_slots")
    warn_low_priority_limit = _config_int(config["warn_low_priority_limit"], "warn_low_priority_limit")
    storm_federated_limit = _config_int(config["storm_federated_limit"], "storm_federated_limit")
    low_priority_bound = _config_int(config["bounded_low_priority_count"], "bounded_low_priority_count")
    federated_bound = _config_int(config["bounded_federated_count"], "bounded_federated_count")
    critical_storm_values = config["bounded_critical_storm"]
    if low_priority_bound != warn_low_priority_limit + 1:
        raise ValueError("runtime_governor low-priority bound must include the first over-threshold value")
    if federated_bound != storm_federated_limit + 1:
        raise ValueError("runtime_governor federated bound must include the first over-threshold value")
    if critical_storm_values != [False, True]:
        raise ValueError("runtime_governor critical-storm domain must cover both inactive and active states")
    assert isinstance(critical_storm_values, list)
    critical_storms = tuple(bool(value) for value in critical_storm_values)

    states = list(product(
        ("normal", "warn", "block"),
        ("local", "federated"),
        range(contention_limit + 2),
        range(low_priority_bound + 1),
        range(federated_bound + 1),
        critical_storms,
    ))

    def decision(pressure: str, scope: str, total: int, low_priority_count: int,
                 federated_count: int, critical_storm: bool,
                 action: Mapping[str, object]) -> tuple[str, bool, int]:
        return evaluate_runtime_arbitration(
            family=str(action["family"]),
            priority=_config_int(action["priority"], "actions[].priority"),
            deferrable=bool(action["deferrable"]),
            scope=scope,
            pressure_warn=pressure in {"warn", "block"},
            pressure_block=pressure == "block",
            total=total,
            low_priority_count=low_priority_count,
            federated_count=federated_count,
            critical_storm=critical_storm,
            contention_limit=contention_limit,
            recovery_reserved_slots=reserved_slots,
            warn_low_priority_limit=warn_low_priority_limit,
            storm_federated_limit=storm_federated_limit,
        )

    def expected_decision(pressure: str, scope: str, total: int, low_priority_count: int,
                          federated_count: int, critical_storm: bool,
                          action: Mapping[str, object]) -> tuple[str, bool, int]:
        """Independent ordered-guard oracle for reason, block, and precedence."""
        family = str(action["family"])
        deferrable = bool(action["deferrable"])
        priority = _config_int(action["priority"], "actions[].priority")
        pressure_warn = pressure in {"warn", "block"}
        guards = (
            (pressure == "block" and scope == "federated" and deferrable,
             ("deferred_for_local_safety_under_pressure", True, 90)),
            (pressure_warn and priority >= 3 and low_priority_count >= warn_low_priority_limit,
             ("deferred_low_priority_under_pressure", True, 50)),
            ((pressure_warn or critical_storm) and family == "federated"
             and federated_count >= storm_federated_limit,
             ("deferred_federated_under_storm", True, 80)),
            (family != "recovery" and max(0, contention_limit - total) <= reserved_slots,
             ("deferred_reserved_for_recovery", True, 60)),
        )
        result = next((result for matched, result in guards if matched),
                      ("arbitration_nominal", False, 40))
        reason, blocks, precedence_value = result
        if reason == "arbitration_nominal":
            if family == "recovery" and (pressure_warn or critical_storm):
                reason, blocks, precedence_value = "allowed_recovery_precedence", False, 65
            elif total >= contention_limit and deferrable:
                reason, blocks, precedence_value = "deferred_contention_limit", True, 45
            elif total >= contention_limit and not deferrable:
                reason, blocks, precedence_value = "allowed_recovery_contention_override", False, 65
        return reason, blocks, precedence_value

    counterexample = None
    checked = 0
    for pressure, scope, total, low_priority_count, federated_count, critical_storm in states:
        checked += 1
        for action in actions:
            actual = decision(pressure, scope, total, low_priority_count,
                              federated_count, critical_storm, action)
            expected = expected_decision(pressure, scope, total, low_priority_count,
                                         federated_count, critical_storm, action)
            if actual != expected:
                counterexample = {
                    "state": {"pressure": pressure, "scope": scope,
                              "contention_total": total,
                              "low_priority_count": low_priority_count,
                              "federated_count": federated_count,
                              "critical_storm": critical_storm},
                    "action": action, "expected": expected, "actual": actual,
                }
                break
        if counterexample is not None:
            break
    precedence = PropertyResult(
        property_id="rg_precedence_order",
        description="Bounded arbitration reason, block flag, and numeric precedence follow the live governor's ordered guards.",
        passed=counterexample is None,
        checked_states=checked,
        counterexample=counterexample,
    )

    checked = 0
    counterexample = None
    recovery_actions = [action for action in actions if str(action["family"]) == "recovery"]
    for pressure, scope, total, low_priority_count, federated_count, critical_storm in states:
        checked += 1
        for action in recovery_actions:
            reason, blocks, precedence_value = decision(
                pressure, scope, total, low_priority_count,
                federated_count, critical_storm, action)
            if blocks:
                counterexample = {
                    "state": {"pressure": pressure, "scope": scope,
                              "contention_total": total,
                              "low_priority_count": low_priority_count,
                              "federated_count": federated_count,
                              "critical_storm": critical_storm},
                    "action": action, "reason": reason,
                    "precedence": precedence_value,
                }
                break
        if counterexample is not None:
            break
    recovery = PropertyResult(
        property_id="rg_recovery_arbitration_precedence",
        description="Recovery-family actions are never denied by the arbitration layer across the bounded input space.",
        passed=counterexample is None,
        checked_states=checked,
        counterexample=counterexample,
    )
    return [precedence, recovery], len(states)


def _audit_reanchor_properties(config: dict[str, object]) -> tuple[list[PropertyResult], int]:
    _ = config
    actions = ("break_detected", "checkpoint", "append_bad", "append_good")
    max_depth = 4
    explored = 0

    def apply(state: dict[str, object], action: str) -> dict[str, object]:
        next_state = dict(state)
        if action == "break_detected":
            next_state["history_state"] = "broken_preserved"
            next_state["break_visible"] = True
            next_state["degraded"] = True
        elif action == "checkpoint" and next_state["history_state"] == "broken_preserved":
            next_state["checkpoint_explicit"] = True
        elif action == "append_bad":
            next_state["continuation_descends"] = False
            if next_state["checkpoint_explicit"]:
                next_state["history_state"] = "broken_preserved"
                next_state["degraded"] = True
        elif action == "append_good":
            next_state["continuation_descends"] = True
            if next_state["checkpoint_explicit"]:
                next_state["history_state"] = "reanchored_continuation"
                next_state["degraded"] = False
        return next_state

    traces: list[list[tuple[str, dict[str, object]]]] = []
    seed = {
        "history_state": "intact_trusted",
        "break_visible": False,
        "checkpoint_explicit": False,
        "continuation_descends": None,
        "degraded": False,
    }
    frontier = [[("init", seed)]]
    for _ in range(max_depth):
        next_frontier: list[list[tuple[str, dict[str, object]]]] = []
        for trace in frontier:
            traces.append(trace)
            current = trace[-1][1]
            for action in actions:
                nxt = apply(current, action)
                next_frontier.append([*trace, (action, nxt)])
                explored += 1
        frontier = next_frontier
    traces.extend(frontier)

    def check_property(property_id: str, description: str, predicate: Callable[[list[tuple[str, dict[str, object]]]], bool]) -> PropertyResult:
        checked_states = 0
        for trace in traces:
            checked_states += 1
            if not predicate(trace):
                return PropertyResult(property_id, description, False, checked_states, {"trace": trace})
        return PropertyResult(property_id, description, True, checked_states, None)

    p1 = check_property(
        "audit_no_silent_rewrite",
        "Broken history is never silently rewritten once break visibility is established.",
        lambda trace: not any(state["break_visible"] and state["history_state"] == "intact_trusted" for _, state in trace[1:]),
    )
    p2 = check_property(
        "audit_continuation_requires_anchor",
        "Continuation is accepted only when descending from an explicit re-anchor checkpoint.",
        lambda trace: not any(
            state["history_state"] == "reanchored_continuation"
            and not (state["checkpoint_explicit"] and state["continuation_descends"])
            for _, state in trace
        ),
    )
    p3 = check_property(
        "audit_break_visibility_persists",
        "Break visibility remains true after re-anchor continuation.",
        lambda trace: not any(
            state["history_state"] == "reanchored_continuation" and not state["break_visible"] for _, state in trace
        ),
    )
    p4 = check_property(
        "audit_reanchor_coexists_with_preserved_break",
        "Healthy continuation can coexist with preserved broken-history visibility.",
        lambda trace: not any(
            state["history_state"] == "reanchored_continuation" and not (state["break_visible"] and not state["degraded"])
            for _, state in trace
        ),
    )
    return [p1, p2, p3, p4], max(1, explored)


def _federation_quorum_properties(config: dict[str, object]) -> tuple[list[PropertyResult], int]:
    quorum_requirements = _config_object(config["quorum_requirements"], "quorum_requirements")
    high_quorum = _config_int(quorum_requirements["high"], "quorum_requirements.high")
    peers = _config_strings(config["peers"], "peers")
    if (len(peers) < 2 or any(not item.strip() for item in peers)
            or len(set(peers)) != len(peers)
            or "node-01" not in peers or not 1 <= high_quorum <= len(peers)):
        raise ValueError("federated_governance model peer set or high quorum is invalid")
    for impact in ("low", "medium", "high"):
        required = _config_int(quorum_requirements[impact], f"quorum_requirements.{impact}")
        if not 1 <= required <= len(peers):
            raise ValueError(f"federated_governance {impact} quorum is outside the peer bound")
    states_explored = 0

    allowed_categories = {"exact_match", "compatible_family"}

    def vote_eligible(peer: dict[str, bool]) -> bool:
        return peer_quorum_vote_eligible(
            trusted_peer=peer["trusted"],
            quorum_eligible=peer["quorum_eligible"],
            epoch_status="expected" if peer["epoch_expected"] else "unexpected",
            compatibility_category=(
                "compatible_family" if peer["digest_compatible"] else "incompatible"),
            allowed_categories=allowed_categories,
        )

    def quorum_present(peer_states: dict[str, dict[str, bool]]) -> int:
        return sum(
            1
            for row in peer_states.values()
            if vote_eligible(row)
        )

    peer_flags = list(product((True, False), repeat=4))
    examples: list[tuple[dict[str, dict[str, bool]], int, bool]] = []
    for combo in product(peer_flags, repeat=len(peers)):
        mapping: dict[str, dict[str, bool]] = {}
        for idx, peer in enumerate(peers):
            trusted, eligible, digest_ok, epoch_ok = combo[idx]
            mapping[str(peer)] = {
                "trusted": trusted,
                "quorum_eligible": eligible,
                "digest_compatible": digest_ok,
                "epoch_expected": epoch_ok,
            }
        q_present = quorum_present(mapping)
        source = mapping.get("node-01", {})
        source_required_ok = vote_eligible(source)
        allow = q_present >= high_quorum and source_required_ok
        examples.append((mapping, q_present, allow))
        states_explored += 1

    def find_counter(predicate: Callable[[dict[str, dict[str, bool]], int, bool], bool]) -> tuple[dict[str, object] | None, int]:
        checked = 0
        for mapping, quorum, allow in examples:
            checked += 1
            if not predicate(mapping, quorum, allow):
                return {
                    "peer_states": mapping,
                    "quorum": f"{quorum}/{high_quorum}",
                    "allowed": allow,
                }, checked
        return None, checked

    c1, n1 = find_counter(lambda mapping, quorum, allow: (not allow) or quorum >= high_quorum)
    p1 = PropertyResult(
        "fed_high_impact_requires_quorum",
        "High-impact federated action cannot pass without quorum.",
        passed=c1 is None,
        checked_states=n1,
        counterexample=c1,
    )

    def digest_rule(mapping: dict[str, dict[str, bool]], quorum: int, allow: bool) -> bool:
        _ = quorum
        # Model the required-action source peer as node-01; if that source is trusted but digest-incompatible,
        # high-impact admission must not pass.
        source = mapping.get("node-01", {})
        source_mismatch = bool(source.get("trusted")) and (not bool(source.get("digest_compatible")))
        if source_mismatch and allow:
            return False
        return True

    c2, n2 = find_counter(digest_rule)
    p2 = PropertyResult(
        "fed_digest_mismatch_excludes_source_vote",
        "A digest-incompatible source peer cannot satisfy the modeled high-impact quorum gate.",
        passed=c2 is None,
        checked_states=n2,
        counterexample=c2,
    )

    def source_peer_gate(mapping: dict[str, dict[str, bool]], quorum: int, allow: bool) -> bool:
        _ = quorum
        source = mapping.get("node-01", {})
        source_eligible = vote_eligible(source)
        return source_eligible or not allow

    c3, n3 = find_counter(source_peer_gate)
    p3 = PropertyResult(
        "fed_source_peer_requires_eligibility",
        "The event's source peer must itself be trusted, quorum-eligible, digest-compatible, and on the expected epoch.",
        passed=c3 is None,
        checked_states=n3,
        counterexample=c3,
    )

    def incompatible_not_counted(mapping: dict[str, dict[str, bool]], present: int, allow: bool) -> bool:
        _ = allow
        incompatible = sum(1 for peer in mapping.values() if not peer["digest_compatible"])
        return present <= len(mapping) - incompatible

    c4, n4 = find_counter(incompatible_not_counted)
    p4 = PropertyResult(
        "fed_incompatible_peers_cannot_satisfy_quorum",
        "Incompatible peers cannot satisfy quorum eligibility.",
        passed=c4 is None,
        checked_states=n4,
        counterexample=c4,
    )
    return [p1, p2, p3, p4], states_explored


def _pulse_epoch_properties(config: dict[str, object]) -> tuple[list[PropertyResult], int]:
    action_classes = _config_strings(config["compromise_restricted_actions"], "compromise_restricted_actions")
    classifications = ("current_trusted_epoch", "historical_closed_epoch", "revoked_epoch", "unknown_epoch")
    states = list(product((True, False), classifications, action_classes + ["restart_daemon"]))

    def trusted(compromise_mode: bool, classification: str, action: str) -> tuple[bool, str]:
        if classification == "revoked_epoch":
            return False, "revoked"
        if classification == "unknown_epoch":
            return False, "unknown"
        if compromise_mode and action in action_classes:
            return False, "compromise_restricted"
        return True, "trusted"

    checked = 0
    counter: dict[str, object] | None = None
    for compromise, classification, action in states:
        checked += 1
        allow, _ = trusted(compromise, classification, action)
        if classification == "revoked_epoch" and allow:
            counter = {"compromise_mode": compromise, "classification": classification, "action": action}
            break
    p1 = PropertyResult(
        "pulse_revoked_never_current_trusted",
        "Revoked epochs are never treated as current trusted epochs.",
        passed=counter is None,
        checked_states=checked,
        counterexample=counter,
    )

    checked = 0
    counter = None
    for compromise, classification, action in states:
        checked += 1
        allow, reason = trusted(compromise, classification, action)
        if compromise and action in action_classes and classification in {"current_trusted_epoch", "historical_closed_epoch"} and allow:
            counter = {
                "compromise_mode": compromise,
                "classification": classification,
                "action": action,
                "reason": reason,
            }
            break
    p2 = PropertyResult(
        "pulse_compromise_mode_tightens",
        "Compromise-response mode tightens/blocks required action classes.",
        passed=counter is None,
        checked_states=checked,
        counterexample=counter,
    )

    checked = 0
    counter = None
    for compromise, _, action in states:
        checked += 1
        historical = trusted(compromise, "historical_closed_epoch", action)[1]
        revoked = trusted(compromise, "revoked_epoch", action)[1]
        unknown = trusted(compromise, "unknown_epoch", action)[1]
        if historical in {revoked, unknown}:
            counter = {
                "compromise_mode": compromise,
                "action": action,
                "historical_reason": historical,
                "revoked_reason": revoked,
                "unknown_reason": unknown,
            }
            break
    p3 = PropertyResult(
        "pulse_historical_distinct_from_revoked_unknown",
        "Historical closed epochs remain distinguishable from revoked/unknown epochs.",
        passed=counter is None,
        checked_states=checked,
        counterexample=counter,
    )

    return [p1, p2, p3], len(states)


def run_formal_verification(repo_root: Path, *, selected_specs: list[str] | None = None) -> dict[str, object]:
    available = _discover_specs(repo_root)
    wanted = available if not selected_specs else [item for item in selected_specs if item in available]

    runners: dict[str, Callable[[dict[str, object]], tuple[list[PropertyResult], int]]] = {
        "runtime_governor": _runtime_governor_properties,
        "audit_reanchor": _audit_reanchor_properties,
        "federated_governance": _federation_quorum_properties,
        "pulse_trust_epoch": _pulse_epoch_properties,
    }

    spec_results: list[SpecResult] = []
    for spec_id in wanted:
        config = _load_model_config(repo_root, spec_id)
        title = str(config.get("title") or spec_id)
        runner = runners[spec_id]
        properties, states_explored = runner(config)
        passed = all(item.passed for item in properties)
        spec_results.append(
            SpecResult(
                spec_id=spec_id,
                title=title,
                passed=passed,
                states_explored=states_explored,
                properties=tuple(properties),
            )
        )

    artifacts_root = repo_root / "glow" / "formal"
    artifacts_root.mkdir(parents=True, exist_ok=True)

    checked_files = sorted(
        str(path.relative_to(repo_root))
        for path in list((repo_root / "formal" / "models").glob("*.json")) + list((repo_root / "formal" / "specs").glob("*"))
        if path.is_file()
    )
    file_hashes = {}
    for rel in checked_files:
        file_hashes[rel] = hashlib.sha256((repo_root / rel).read_bytes()).hexdigest()

    overall_passed = all(item.passed for item in spec_results)
    payload = {
        "schema_version": 1,
        "tool": "sentientos.formal_verification",
        "status": "passed" if overall_passed else "failed",
        "ok": overall_passed,
        "exit_code": 0 if overall_passed else 2,
        "spec_count": len(spec_results),
        "specs": [item.to_dict() for item in spec_results],
        "checked_spec_files": checked_files,
        "checked_spec_file_hashes": file_hashes,
        "run_digest": _stable_hash([item.to_dict() for item in spec_results]),
    }
    summary_path = artifacts_root / "formal_check_summary.json"
    summary_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    manifest_path = artifacts_root / "formal_check_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "checked_files": checked_files,
                "file_hashes": file_hashes,
                "summary_path": str(summary_path.relative_to(repo_root)),
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    payload["artifact_paths"] = {
        "summary": str(summary_path.relative_to(repo_root)),
        "manifest": str(manifest_path.relative_to(repo_root)),
    }
    return payload
