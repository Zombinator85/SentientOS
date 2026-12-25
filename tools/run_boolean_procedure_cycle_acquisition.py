"""Persist one arm's model-free procedure acquisition across runner restarts.

This runner consumes acquisition-only releases and signed qualification-only
oracle feedback. It cannot read task plans or score held-out rows. The
supervisor remains responsible for launching it under the arm's WSL identity,
delivering verified history policy, routing oracle feedback, and closing a
generation.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tools.score_boolean_procedure_cycle_independent import (
    ATTESTATION_SCHEMA,
    CYCLE_CONDITIONS,
    verify_boolean_procedure_score_attestation,
)
from tools.search_boolean_procedure_cycle_candidates import (
    DEFAULT_STRATEGY_ORDER,
    as_program_response,
    propose_next_cycle_candidate,
)


STATE_SCHEMA = "sentientos.boolean_procedure_cycle_runner_state:v1"
QUALIFICATION_SCHEMA = (
    "sentientos.boolean_procedure_cycle_qualification_score:v1")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_STATE_FIELDS = {
    "schema_version", "arm_condition", "task_digest",
    "acquisition_release_digest", "protocol_digest",
    "scorer_software_digest", "signing_key_id", "strategy_order",
    "status", "excluded_candidate_digests", "pending_candidate",
    "retained_candidate", "rejected_candidates", "search_work",
    "state_digest",
}


class CycleAcquisitionRunnerError(ValueError):
    """A runner state or qualification receipt violates its bound contract."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _state_semantic(state: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(state, Mapping) or set(state) != _STATE_FIELDS:
        raise CycleAcquisitionRunnerError("cycle_runner_state_invalid")
    semantic = {key: value for key, value in state.items()
        if key != "state_digest"}
    if (state.get("schema_version") != STATE_SCHEMA
            or not isinstance(state.get("arm_condition"), str)
            or _ID.fullmatch(state["arm_condition"]) is None
            or not all(_valid_digest(state.get(key)) for key in (
                "task_digest", "acquisition_release_digest", "protocol_digest",
                "scorer_software_digest"))
            or not isinstance(state.get("signing_key_id"), str)
            or _ID.fullmatch(state["signing_key_id"]) is None
            or state.get("status") not in {"searching", "proposal_pending",
                "qualified", "search_exhausted", "search_budget_exceeded"}
            or not isinstance(state.get("strategy_order"), list)
            or any(not isinstance(item, str) for item in state["strategy_order"])
            or tuple(state["strategy_order"]) == ()
            or set(state["strategy_order"]) != set(DEFAULT_STRATEGY_ORDER)
            or len(state["strategy_order"]) != len(DEFAULT_STRATEGY_ORDER)
            or len(set(state["strategy_order"])) != len(DEFAULT_STRATEGY_ORDER)
            or not isinstance(state.get("excluded_candidate_digests"), list)
            or any(not _valid_digest(item)
                for item in state["excluded_candidate_digests"])
            or len(set(state["excluded_candidate_digests"]))
                != len(state["excluded_candidate_digests"])
            or not isinstance(state.get("rejected_candidates"), list)
            or not isinstance(state.get("search_work"), Mapping)
            or set(state["search_work"]) != {"search_calls",
                "candidate_programs_enumerated", "candidate_evaluations",
                "candidate_example_evaluations"}
            or any(type(value) is not int or value < 0
                for value in state["search_work"].values())
            or state.get("state_digest") != _digest(semantic)):
        raise CycleAcquisitionRunnerError("cycle_runner_state_invalid")
    pending = state["pending_candidate"]
    retained = state["retained_candidate"]
    if pending is not None:
        if (not isinstance(pending, Mapping)
                or set(pending) != {"candidate_program", "candidate_program_digest",
                    "strategy_id", "proposal_digest", "response_digest",
                    "search_work"}
                or not isinstance(pending.get("candidate_program"), list)
                or not all(_valid_digest(pending.get(key)) for key in (
                    "candidate_program_digest", "proposal_digest",
                    "response_digest"))
                or not isinstance(pending.get("strategy_id"), str)
                or pending["candidate_program_digest"]
                    != _digest(pending["candidate_program"])
                or not isinstance(pending.get("search_work"), Mapping)
                or set(pending["search_work"]) != {
                    "candidate_programs_enumerated", "candidate_evaluations",
                    "candidate_example_evaluations"}
                or any(type(value) is not int or value < 0
                    for value in pending["search_work"].values())):
            raise CycleAcquisitionRunnerError("cycle_runner_pending_candidate_invalid")
        response = {"schema_version":
                "sentientos.boolean_procedure_cycle_program_response:v1",
            "task_digest": state["task_digest"], "status": "candidate",
            "candidate_program": pending["candidate_program"]}
        if _digest(response) != pending["response_digest"]:
            raise CycleAcquisitionRunnerError("cycle_runner_pending_candidate_invalid")
    if retained is not None:
        if (not isinstance(retained, Mapping)
                or set(retained) != {"candidate_program", "candidate_program_digest",
                    "strategy_id", "proposal_digest", "response_digest",
                    "qualification_score_digest", "qualification_attestation_digest"}
                or not isinstance(retained.get("candidate_program"), list)
                or not all(_valid_digest(retained.get(key)) for key in (
                    "candidate_program_digest", "proposal_digest", "response_digest",
                    "qualification_score_digest",
                    "qualification_attestation_digest"))
                or not isinstance(retained.get("strategy_id"), str)):
            raise CycleAcquisitionRunnerError("cycle_runner_retained_candidate_invalid")
        response = {"schema_version":
                "sentientos.boolean_procedure_cycle_program_response:v1",
            "task_digest": state["task_digest"], "status": "candidate",
            "candidate_program": retained["candidate_program"]}
        if (retained["candidate_program_digest"]
                != _digest(retained["candidate_program"])
                or _digest(response) != retained["response_digest"]):
            raise CycleAcquisitionRunnerError("cycle_runner_retained_candidate_invalid")
    if ((state["status"] == "proposal_pending") != (pending is not None)
            or (state["status"] == "qualified") != (retained is not None)
            or (pending is not None and retained is not None)):
        raise CycleAcquisitionRunnerError("cycle_runner_state_phase_invalid")
    return semantic


def _seal_state(state: Mapping[str, Any]) -> dict[str, Any]:
    semantic = {key: value for key, value in state.items()
        if key != "state_digest"}
    return {**semantic, "state_digest": _digest(semantic)}


def new_cycle_acquisition_runner_state(*, arm_condition: str,
        acquisition_release: Mapping[str, Any], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        strategy_order: Sequence[str] = DEFAULT_STRATEGY_ORDER
        ) -> dict[str, Any]:
    """Initialize state pinned to one arm, task release, and scorer revision."""
    release_fields = {"schema_version", "task_digest", "examples",
        "qualification_answers_released", "heldout_answers_released",
        "authority", "release_digest"}
    release_semantic = ({key: value for key, value in acquisition_release.items()
        if key != "release_digest"} if isinstance(acquisition_release, Mapping)
        else {})
    if (not isinstance(acquisition_release, Mapping)
            or set(acquisition_release) != release_fields
            or acquisition_release.get("schema_version")
                != "sentientos.boolean_procedure_acquisition_examples:v1"
            or not _valid_digest(acquisition_release.get("task_digest"))
            or not isinstance(acquisition_release.get("examples"), list)
            or not acquisition_release["examples"]
            or acquisition_release.get("qualification_answers_released") is not False
            or acquisition_release.get("heldout_answers_released") is not False
            or acquisition_release.get("authority") is not False
            or acquisition_release.get("release_digest")
                != _digest(release_semantic)):
        raise CycleAcquisitionRunnerError("cycle_runner_acquisition_release_invalid")
    if (not isinstance(arm_condition, str) or arm_condition not in CYCLE_CONDITIONS
            or not _valid_digest(protocol_digest)
            or not _valid_digest(scorer_software_digest)
            or not isinstance(signing_key_id, str)
            or _ID.fullmatch(signing_key_id) is None
            or not isinstance(strategy_order, Sequence)
            or isinstance(strategy_order, (str, bytes, bytearray))
            or any(not isinstance(item, str) for item in strategy_order)
            or set(strategy_order) != set(DEFAULT_STRATEGY_ORDER)
            or len(strategy_order) != len(DEFAULT_STRATEGY_ORDER)
            or len(set(strategy_order)) != len(DEFAULT_STRATEGY_ORDER)):
        raise CycleAcquisitionRunnerError("cycle_runner_initialization_invalid")
    state = {
        "schema_version": STATE_SCHEMA,
        "arm_condition": arm_condition,
        "task_digest": acquisition_release["task_digest"],
        "acquisition_release_digest": acquisition_release["release_digest"],
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "strategy_order": list(strategy_order),
        "status": "searching",
        "excluded_candidate_digests": [],
        "pending_candidate": None,
        "retained_candidate": None,
        "rejected_candidates": [],
        "search_work": {"search_calls": 0, "candidate_programs_enumerated": 0,
            "candidate_evaluations": 0, "candidate_example_evaluations": 0},
    }
    return _seal_state(state)


def _validate_release_binding(state: Mapping[str, Any],
        acquisition_release: Mapping[str, Any]) -> None:
    if not isinstance(acquisition_release, Mapping):
        raise CycleAcquisitionRunnerError("cycle_runner_release_binding_mismatch")
    semantic = {key: value for key, value in acquisition_release.items()
        if key != "release_digest"}
    if (acquisition_release.get("schema_version")
            != "sentientos.boolean_procedure_acquisition_examples:v1"
            or acquisition_release.get("task_digest") != state["task_digest"]
            or acquisition_release.get("release_digest")
                != state["acquisition_release_digest"]
            or _digest(semantic) != state["acquisition_release_digest"]):
        raise CycleAcquisitionRunnerError("cycle_runner_release_binding_mismatch")


def propose_cycle_acquisition_candidate(*, state: Mapping[str, Any],
        acquisition_release: Mapping[str, Any],
        max_candidate_evaluations: int = 5_000_000
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Resume deterministic search and persist exactly one pending candidate."""
    _state_semantic(state)
    _validate_release_binding(state, acquisition_release)
    if state["status"] == "proposal_pending":
        response = {"schema_version":
                "sentientos.boolean_procedure_cycle_program_response:v1",
            "task_digest": state["task_digest"], "status": "candidate",
            "candidate_program": state["pending_candidate"]["candidate_program"]}
        if _digest(response) != state["pending_candidate"]["response_digest"]:
            raise CycleAcquisitionRunnerError("cycle_runner_pending_response_digest_mismatch")
        return dict(state), response
    if state["status"] == "qualified":
        raise CycleAcquisitionRunnerError("cycle_runner_candidate_already_qualified")
    if state["status"] in {"search_exhausted", "search_budget_exceeded"}:
        raise CycleAcquisitionRunnerError("cycle_runner_search_already_terminal")

    proposal = propose_next_cycle_candidate(
        acquisition_release=acquisition_release,
        excluded_candidate_digests=state["excluded_candidate_digests"],
        strategy_order=state["strategy_order"],
        max_candidate_evaluations=max_candidate_evaluations)
    work = dict(state["search_work"])
    work["search_calls"] += 1
    for key in ("candidate_programs_enumerated", "candidate_evaluations",
            "candidate_example_evaluations"):
        work[key] += proposal[key]
    updated = dict(state)
    updated["search_work"] = work
    if proposal["status"] != "candidate_found":
        updated["status"] = proposal["status"]
        updated["pending_candidate"] = None
        sealed = _seal_state(updated)
        return sealed, {"status": proposal["status"],
            "task_digest": state["task_digest"],
            "proposal_digest": proposal["search_digest"],
            "search_work": dict(proposal)}
    response = as_program_response(search_result=proposal)
    pending = {
        "candidate_program": proposal["candidate_program"],
        "candidate_program_digest": proposal["candidate_program_digest"],
        "strategy_id": proposal["strategy_id"],
        "proposal_digest": proposal["search_digest"],
        "response_digest": _digest(response),
        "search_work": {key: proposal[key] for key in (
            "candidate_programs_enumerated", "candidate_evaluations",
            "candidate_example_evaluations")},
    }
    updated["status"] = "proposal_pending"
    updated["pending_candidate"] = pending
    return _seal_state(updated), response


def apply_cycle_qualification_receipt(*, state: Mapping[str, Any],
        score: Mapping[str, Any], attestation: Mapping[str, Any],
        public_key: bytes) -> tuple[dict[str, Any], dict[str, Any]]:
    """Accept only a scorer-attested receipt for this pending candidate."""
    _state_semantic(state)
    pending = state["pending_candidate"]
    if state["status"] != "proposal_pending" or not isinstance(pending, Mapping):
        raise CycleAcquisitionRunnerError("cycle_runner_no_pending_candidate")
    if (not isinstance(score, Mapping)
            or score.get("schema_version") != QUALIFICATION_SCHEMA
            or score.get("task_digest") != state["task_digest"]
            or score.get("response_digest") != pending["response_digest"]
            or score.get("candidate_program_digest")
                != pending["candidate_program_digest"]
            or score.get("heldout_evaluated") is not False
            or score.get("heldout_answers_accessed") is not False
            or type(score.get("candidate_qualified")) is not bool):
        raise CycleAcquisitionRunnerError("cycle_runner_qualification_binding_invalid")
    if (not isinstance(attestation, Mapping)
            or attestation.get("schema_version") != ATTESTATION_SCHEMA
            or not verify_boolean_procedure_score_attestation(
                protocol_digest=state["protocol_digest"],
                scorer_software_digest=state["scorer_software_digest"],
                signing_key_id=state["signing_key_id"],
                public_key=public_key, score=score, attestation=attestation)):
        raise CycleAcquisitionRunnerError("cycle_runner_attestation_invalid")

    updated = dict(state)
    updated["pending_candidate"] = None
    if score["candidate_qualified"]:
        updated["status"] = "qualified"
        updated["retained_candidate"] = {
            "candidate_program": pending["candidate_program"],
            "candidate_program_digest": pending["candidate_program_digest"],
            "strategy_id": pending["strategy_id"],
            "proposal_digest": pending["proposal_digest"],
            "response_digest": pending["response_digest"],
            "qualification_score_digest": score["score_digest"],
            "qualification_attestation_digest": _digest(attestation),
        }
        result = {"status": "qualified",
            "task_digest": state["task_digest"],
            "candidate_program_digest": pending["candidate_program_digest"],
            "strategy_id": pending["strategy_id"],
            "qualification_score_digest": score["score_digest"]}
    else:
        updated["status"] = "searching"
        updated["excluded_candidate_digests"] = [
            *state["excluded_candidate_digests"],
            pending["candidate_program_digest"]]
        updated["rejected_candidates"] = [*state["rejected_candidates"], {
            "candidate_program_digest": pending["candidate_program_digest"],
            "strategy_id": pending["strategy_id"],
            "proposal_digest": pending["proposal_digest"],
            "qualification_score_digest": score["score_digest"],
            "qualification_attestation_digest": _digest(attestation),
        }]
        result = {"status": "rejected_and_excluded",
            "task_digest": state["task_digest"],
            "candidate_program_digest": pending["candidate_program_digest"],
            "strategy_id": pending["strategy_id"],
            "qualification_score_digest": score["score_digest"]}
    return _seal_state(updated), result


def save_cycle_acquisition_runner_state(*, path: str | Path,
        state: Mapping[str, Any]) -> None:
    """Atomically save state under the runner's private learner directory."""
    _state_semantic(state)
    target = Path(path)
    parent = target.parent
    if (target.name != state["task_digest"][7:] + ".json"
            or parent.is_symlink() or not parent.is_dir()):
        raise CycleAcquisitionRunnerError("cycle_runner_state_path_invalid")
    if os.name == "posix":
        parent_stat = parent.stat()
        if (parent.resolve(strict=True) != parent.absolute()
                or parent_stat.st_uid != os.geteuid()
                or stat.S_IMODE(parent_stat.st_mode) != 0o700):
            raise CycleAcquisitionRunnerError("cycle_runner_state_directory_not_private")
    if target.exists() or target.is_symlink():
        if target.is_symlink() or not target.is_file():
            raise CycleAcquisitionRunnerError("cycle_runner_state_file_invalid")
        if os.name == "posix":
            target_stat = target.stat()
            if (target_stat.st_uid != os.geteuid()
                    or stat.S_IMODE(target_stat.st_mode) != 0o600):
                raise CycleAcquisitionRunnerError("cycle_runner_state_file_not_private")
    temporary = parent / ("." + target.name + "." + secrets.token_hex(8))
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    descriptor = os.open(temporary, flags, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(_canonical(state))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, target)
        if os.name == "posix":
            directory_descriptor = os.open(parent, os.O_RDONLY)
            try:
                os.fsync(directory_descriptor)
            finally:
                os.close(directory_descriptor)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def load_cycle_acquisition_runner_state(*, path: str | Path,
        expected_task_digest: str, expected_arm_condition: str,
        expected_acquisition_release_digest: str, expected_protocol_digest: str,
        expected_scorer_software_digest: str,
        expected_signing_key_id: str) -> dict[str, Any]:
    """Reload state and recheck OS privacy plus every frozen identity pin."""
    target = Path(path)
    if (not _valid_digest(expected_task_digest)
            or target.is_symlink() or not target.is_file()
            or target.name != expected_task_digest[7:] + ".json"):
        raise CycleAcquisitionRunnerError("cycle_runner_state_file_invalid")
    if os.name == "posix":
        info = target.stat()
        if (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600
                or target.parent.is_symlink()
                or target.parent.resolve(strict=True) != target.parent.absolute()
                or stat.S_IMODE(target.parent.stat().st_mode) != 0o700):
            raise CycleAcquisitionRunnerError("cycle_runner_state_file_not_private")
    try:
        state = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CycleAcquisitionRunnerError("cycle_runner_state_file_invalid") from exc
    _state_semantic(state)
    if (state["task_digest"] != expected_task_digest
            or state["arm_condition"] != expected_arm_condition
            or state["acquisition_release_digest"]
                != expected_acquisition_release_digest
            or state["protocol_digest"] != expected_protocol_digest
            or state["scorer_software_digest"] != expected_scorer_software_digest
            or state["signing_key_id"] != expected_signing_key_id):
        raise CycleAcquisitionRunnerError("cycle_runner_state_task_mismatch")
    return state


def retained_cycle_program_response(*, state: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Return the retained answer-free candidate packet for generation close."""
    _state_semantic(state)
    if state["status"] != "qualified" or not isinstance(
            state["retained_candidate"], Mapping):
        raise CycleAcquisitionRunnerError("cycle_runner_candidate_not_qualified")
    response = {"schema_version":
            "sentientos.boolean_procedure_cycle_program_response:v1",
        "task_digest": state["task_digest"], "status": "candidate",
        "candidate_program": state["retained_candidate"]["candidate_program"]}
    if _digest(response) != state["retained_candidate"]["response_digest"]:
        raise CycleAcquisitionRunnerError("cycle_runner_retained_response_digest_mismatch")
    return response
