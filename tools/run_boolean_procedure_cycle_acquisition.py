"""Persist one arm's model-free procedure acquisition across runner restarts.

This runner consumes acquisition-only releases and signed qualification-only
oracle feedback. It cannot read task plans or score held-out rows. The
supervisor remains responsible for launching it under the arm's WSL identity,
delivering verified history policy, routing oracle feedback, and closing a
generation.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import stat
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from tools.cognition_cycle_paths import cycle_root

from tools.score_boolean_procedure_cycle_independent import (
    ATTESTATION_SCHEMA,
    CYCLE_CONDITIONS,
    verify_boolean_procedure_score_attestation,
)
from tools.boolean_procedure_cycle_strategy_policy import (
    verify_cycle_strategy_policy,
    verify_cycle_strategy_policy_attestation,
)
from tools.boolean_procedure_cycle_library import (
    CycleLibraryCandidateError,
    load_cycle_library_candidate_inventory,
    verify_cycle_library_candidate_inventory,
)
from tools.cognition_cycle_os_boundary_contract import LIBRARY_ARMS
from tools.search_boolean_procedure_cycle_candidates import (
    CycleSearchEventCapture,
    DEFAULT_STRATEGY_ORDER,
    as_program_response,
    propose_next_cycle_candidate,
)


STATE_SCHEMA = "sentientos.boolean_procedure_cycle_runner_state:v3"
QUALIFICATION_SCHEMA = (
    "sentientos.boolean_procedure_cycle_qualification_score:v1")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_STATE_FIELDS = {
    "schema_version", "arm_condition", "task_digest",
    "acquisition_release_digest", "protocol_digest",
    "scorer_software_digest", "signing_key_id", "strategy_policy_digest",
    "strategy_order",
    "max_candidate_evaluations", "status", "excluded_candidate_digests", "pending_candidate",
    "retained_candidate", "rejected_candidates", "search_work",
    "state_digest",
}
_ROOT = cycle_root()
_ARM_SLUGS = {
    "no-library-no-history": "nolib-none",
    "library-no-history": "lib-none",
    "no-library-static-history": "nolib-static",
    "library-static-history": "lib-static",
    "no-library-cumulative-history": "nolib-cum",
    "library-cumulative-history": "lib-cum",
    "ordinary-exposure": "exposure",
}
_REQUEST_SCHEMA = "sentientos.boolean_procedure_cycle_runner_request:v2"
_OUTPUT_SCHEMA = "sentientos.boolean_procedure_cycle_runner_output:v4"
_SOURCE_LIBRARY_INVENTORY_PATH = (
    _ROOT / "source-archive" / "cycle-library-candidates.json")
_ARM_LIBRARY_INVENTARIES_PATH = (
    _ROOT / "source-archive" / "arm-inventories")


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
                "scorer_software_digest", "strategy_policy_digest"))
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
            or type(state.get("max_candidate_evaluations")) is not int
            or not 1 <= state["max_candidate_evaluations"] <= 5_000_000
            or not isinstance(state.get("excluded_candidate_digests"), list)
            or any(not _valid_digest(item)
                for item in state["excluded_candidate_digests"])
            or len(set(state["excluded_candidate_digests"]))
                != len(state["excluded_candidate_digests"])
            or not isinstance(state.get("rejected_candidates"), list)
            or not isinstance(state.get("search_work"), Mapping)
            or set(state["search_work"]) != {"search_calls",
                "candidate_programs_enumerated", "candidate_evaluations",
                "candidate_example_evaluations", "library_candidates_scanned",
                "library_candidates_proposed"}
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
                    "search_work", "source_skill_id", "source_skill_digest",
                    "library_inventory_digest"}
                or not isinstance(pending.get("candidate_program"), list)
                or not all(_valid_digest(pending.get(key)) for key in (
                    "candidate_program_digest", "proposal_digest",
                    "response_digest"))
                or not isinstance(pending.get("strategy_id"), str)
                or ((pending.get("source_skill_id") is None)
                    != (pending.get("source_skill_digest") is None))
                or ((pending.get("source_skill_id") is None)
                    != (pending.get("library_inventory_digest") is None))
                or (pending.get("source_skill_id") is not None
                    and (not isinstance(pending["source_skill_id"], str)
                        or _ID.fullmatch(pending["source_skill_id"]) is None
                        or not _valid_digest(pending["source_skill_digest"])
                        or not _valid_digest(pending[
                            "library_inventory_digest"])))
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
                    "qualification_score_digest", "qualification_attestation_digest",
                    "source_skill_id", "source_skill_digest",
                    "library_inventory_digest"}
                or not isinstance(retained.get("candidate_program"), list)
                or not all(_valid_digest(retained.get(key)) for key in (
                    "candidate_program_digest", "proposal_digest", "response_digest",
                    "qualification_score_digest",
                    "qualification_attestation_digest"))
                or not isinstance(retained.get("strategy_id"), str)):
            raise CycleAcquisitionRunnerError("cycle_runner_retained_candidate_invalid")
        if ((retained.get("source_skill_id") is None)
                != (retained.get("source_skill_digest") is None)
                or ((retained.get("source_skill_id") is None)
                    != (retained.get("library_inventory_digest") is None))
                or (retained.get("source_skill_id") is not None
                    and (not isinstance(retained["source_skill_id"], str)
                        or _ID.fullmatch(retained["source_skill_id"]) is None
                        or not _valid_digest(retained["source_skill_digest"])
                        or not _valid_digest(retained[
                            "library_inventory_digest"])) )):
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
        strategy_policy_digest: str,
        strategy_order: Sequence[str] = DEFAULT_STRATEGY_ORDER,
        max_candidate_evaluations: int = 5_000_000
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
            or not _valid_digest(strategy_policy_digest)
            or not isinstance(strategy_order, Sequence)
            or isinstance(strategy_order, (str, bytes, bytearray))
            or any(not isinstance(item, str) for item in strategy_order)
            or set(strategy_order) != set(DEFAULT_STRATEGY_ORDER)
            or len(strategy_order) != len(DEFAULT_STRATEGY_ORDER)
            or len(set(strategy_order)) != len(DEFAULT_STRATEGY_ORDER)
            or type(max_candidate_evaluations) is not int
            or not 1 <= max_candidate_evaluations <= 5_000_000):
        raise CycleAcquisitionRunnerError("cycle_runner_initialization_invalid")
    state = {
        "schema_version": STATE_SCHEMA,
        "arm_condition": arm_condition,
        "task_digest": acquisition_release["task_digest"],
        "acquisition_release_digest": acquisition_release["release_digest"],
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "strategy_policy_digest": strategy_policy_digest,
        "strategy_order": list(strategy_order),
        "max_candidate_evaluations": max_candidate_evaluations,
        "status": "searching",
        "excluded_candidate_digests": [],
        "pending_candidate": None,
        "retained_candidate": None,
        "rejected_candidates": [],
        "search_work": {"search_calls": 0, "candidate_programs_enumerated": 0,
            "candidate_evaluations": 0, "candidate_example_evaluations": 0,
            "library_candidates_scanned": 0,
            "library_candidates_proposed": 0},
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
        max_candidate_evaluations: int | None = None,
        library_inventory: Mapping[str, Any] | None = None,
        expected_library_archive_digest: str | None = None,
        event_observer: Callable[[str, Mapping[str, Any]], None] | None = None,
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Resume deterministic search and persist exactly one pending candidate."""
    _state_semantic(state)
    _validate_release_binding(state, acquisition_release)
    if max_candidate_evaluations is None:
        max_candidate_evaluations = state["max_candidate_evaluations"]
    if max_candidate_evaluations != state["max_candidate_evaluations"]:
        raise CycleAcquisitionRunnerError("cycle_runner_search_budget_changed")
    if (state["arm_condition"].startswith("library-")
            != (library_inventory is not None)):
        raise CycleAcquisitionRunnerError(
            "cycle_runner_library_inventory_arm_mismatch")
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

    updated = dict(state)
    work = dict(state["search_work"])
    work["search_calls"] += 1
    examples = acquisition_release.get("examples", [])
    sequence_input = (isinstance(examples, list) and bool(examples)
        and isinstance(examples[0], Mapping)
        and isinstance(examples[0].get("input"), list))
    sequence_library_candidates: list[Mapping[str, Any]] = []
    sequence_inventory_digest: str | None = None
    if library_inventory is not None:
        try:
            inventory = verify_cycle_library_candidate_inventory(
                inventory=library_inventory,
                expected_archive_digest=expected_library_archive_digest,
                input_type="text" if sequence_input else "text",
                output_type="text" if sequence_input else "boolean")
        except CycleLibraryCandidateError as exc:
            raise CycleAcquisitionRunnerError(
                "cycle_runner_library_inventory_invalid") from exc
        if not inventory["candidates"]:
            raise CycleAcquisitionRunnerError(
                "cycle_runner_library_candidate_inventory_empty")
        if sequence_input:
            sequence_library_candidates = inventory["candidates"]
            sequence_inventory_digest = inventory["inventory_digest"]
            work["library_candidates_scanned"] += len(
                sequence_library_candidates)
        else:
            selected = None
            for candidate in inventory["candidates"]:
                work["library_candidates_scanned"] += 1
                if candidate["candidate_program_digest"] not in state[
                        "excluded_candidate_digests"]:
                    selected = candidate
                    break
            if selected is not None:
                response = {"schema_version":
                        "sentientos.boolean_procedure_cycle_program_response:v1",
                    "task_digest": state["task_digest"], "status": "candidate",
                    "candidate_program": selected["candidate_program"]}
                proposal_semantic = {
                    "schema_version":
                        "sentientos.boolean_procedure_cycle_library_proposal:v1",
                    "task_digest": state["task_digest"],
                    "acquisition_release_digest": state[
                        "acquisition_release_digest"],
                    "strategy_policy_digest": state["strategy_policy_digest"],
                    "library_inventory_digest": inventory["inventory_digest"],
                    "source_skill_id": selected["source_skill_id"],
                    "source_skill_digest": selected["source_skill_digest"],
                    "candidate_program_digest": selected[
                        "candidate_program_digest"],
                    "authority": False,
                }
                work["library_candidates_proposed"] += 1
                updated["search_work"] = work
                updated["status"] = "proposal_pending"
                updated["pending_candidate"] = {
                    "candidate_program": selected["candidate_program"],
                    "candidate_program_digest": selected[
                        "candidate_program_digest"],
                    "strategy_id": "library:" + selected["source_skill_id"],
                    "proposal_digest": _digest(proposal_semantic),
                    "response_digest": _digest(response),
                    "search_work": {"candidate_programs_enumerated": 0,
                        "candidate_evaluations": 0,
                        "candidate_example_evaluations": 0},
                    "source_skill_id": selected["source_skill_id"],
                    "source_skill_digest": selected["source_skill_digest"],
                    "library_inventory_digest": inventory["inventory_digest"],
                }
                return _seal_state(updated), response

    proposal = propose_next_cycle_candidate(
        acquisition_release=acquisition_release,
        excluded_candidate_digests=state["excluded_candidate_digests"],
        strategy_order=state["strategy_order"],
        max_candidate_evaluations=max_candidate_evaluations,
        library_candidates=sequence_library_candidates,
        event_observer=event_observer)
    for key in ("candidate_programs_enumerated", "candidate_evaluations",
            "candidate_example_evaluations"):
        work[key] += proposal[key]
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
    source_map = next((operation for operation in proposal["candidate_program"]
        if operation.get("op") == "sequence_map_text"), None)
    source_skill_id = (source_map.get("source_skill_id")
        if source_map is not None and sequence_inventory_digest is not None
        else None)
    source_skill_digest = (source_map.get("source_skill_digest")
        if source_skill_id is not None else None)
    if source_skill_id is not None:
        work["library_candidates_proposed"] += 1
        updated["search_work"] = work
        proposal_digest = _digest({
            "schema_version":
                "sentientos.boolean_procedure_cycle_sequence_library_proposal:v1",
            "task_digest": state["task_digest"],
            "search_proposal_digest": proposal["search_digest"],
            "library_inventory_digest": sequence_inventory_digest,
            "source_skill_id": source_skill_id,
            "source_skill_digest": source_skill_digest,
            "candidate_program_digest": proposal["candidate_program_digest"],
            "authority": False})
    else:
        proposal_digest = proposal["search_digest"]
    pending = {
        "candidate_program": proposal["candidate_program"],
        "candidate_program_digest": proposal["candidate_program_digest"],
        "strategy_id": proposal["strategy_id"],
        "proposal_digest": proposal_digest,
        "response_digest": _digest(response),
        "search_work": {key: proposal[key] for key in (
            "candidate_programs_enumerated", "candidate_evaluations",
            "candidate_example_evaluations")},
        "source_skill_id": source_skill_id,
        "source_skill_digest": source_skill_digest,
        "library_inventory_digest": (sequence_inventory_digest
            if source_skill_id is not None else None),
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
            "source_skill_id": pending["source_skill_id"],
            "source_skill_digest": pending["source_skill_digest"],
            "library_inventory_digest": pending["library_inventory_digest"],
        }
        result = {"status": "qualified",
            "task_digest": state["task_digest"],
            "candidate_program_digest": pending["candidate_program_digest"],
            "strategy_id": pending["strategy_id"],
            "source_skill_id": pending["source_skill_id"],
            "source_skill_digest": pending["source_skill_digest"],
            "library_inventory_digest": pending["library_inventory_digest"],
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
            "source_skill_id": pending["source_skill_id"],
            "source_skill_digest": pending["source_skill_digest"],
            "library_inventory_digest": pending["library_inventory_digest"],
        }]
        result = {"status": "rejected_and_excluded",
            "task_digest": state["task_digest"],
            "candidate_program_digest": pending["candidate_program_digest"],
            "strategy_id": pending["strategy_id"],
            "source_skill_id": pending["source_skill_id"],
            "source_skill_digest": pending["source_skill_digest"],
            "library_inventory_digest": pending["library_inventory_digest"],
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
        expected_signing_key_id: str,
        expected_strategy_policy_digest: str) -> dict[str, Any]:
    """Reload state and recheck OS privacy plus every frozen identity pin."""
    target = Path(path)
    if (not all(_valid_digest(value) for value in (
                expected_task_digest, expected_acquisition_release_digest,
                expected_protocol_digest, expected_scorer_software_digest,
                expected_strategy_policy_digest))
            or not isinstance(expected_arm_condition, str)
            or not isinstance(expected_signing_key_id, str)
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
            or state["signing_key_id"] != expected_signing_key_id
            or state["strategy_policy_digest"] != expected_strategy_policy_digest):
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


def _current_arm_paths() -> tuple[str, Path, Path, Path, int, int]:
    """Verify the real WSL UID and provisioned directories for this arm."""
    if os.name != "posix" or not hasattr(os, "geteuid"):
        raise CycleAcquisitionRunnerError("cycle_runner_requires_wsl_uid")
    import grp
    import pwd

    entry = pwd.getpwuid(os.geteuid())
    prefix = "sc-runner-"
    if not entry.pw_name.startswith(prefix):
        raise CycleAcquisitionRunnerError("cycle_runner_identity_invalid")
    slug = entry.pw_name[len(prefix):]
    if slug not in set(_ARM_SLUGS.values()):
        raise CycleAcquisitionRunnerError("cycle_runner_identity_invalid")
    arm_condition = next(condition for condition, value in _ARM_SLUGS.items()
        if value == slug)
    inbox = _ROOT / "inbox" / slug
    responses = _ROOT / "responses" / slug
    learners = _ROOT / "learners" / slug
    input_group = grp.getgrnam("sc-in-" + slug).gr_gid
    response_group = grp.getgrnam("sc-out-" + slug).gr_gid
    custodian_uid = pwd.getpwnam("sentient-custodian").pw_uid
    expectations = (
        (inbox, custodian_uid, input_group, 0o2750),
        (responses, entry.pw_uid, response_group, 0o2770),
        (learners, entry.pw_uid, entry.pw_gid, 0o700),
    )
    for path, owner, group, mode in expectations:
        if path.is_symlink() or not path.is_dir():
            raise CycleAcquisitionRunnerError("cycle_runner_directory_invalid")
        info = path.stat()
        if (info.st_uid != owner or info.st_gid != group
                or stat.S_IMODE(info.st_mode) != mode):
            raise CycleAcquisitionRunnerError("cycle_runner_directory_binding_invalid")
    return arm_condition, inbox, responses, learners, input_group, response_group


def _read_custodian_request(*, path: Path, inbox: Path, arm_condition: str,
        input_group: int) -> dict[str, Any]:
    if (path.is_symlink() or not path.is_file()
            or path.resolve(strict=True).parent != inbox.resolve(strict=True)):
        raise CycleAcquisitionRunnerError("cycle_runner_request_path_invalid")
    info = path.stat()
    import pwd
    if (info.st_uid != pwd.getpwnam("sentient-custodian").pw_uid
            or info.st_gid != input_group or stat.S_IMODE(info.st_mode) != 0o440):
        raise CycleAcquisitionRunnerError("cycle_runner_request_permissions_invalid")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CycleAcquisitionRunnerError("cycle_runner_request_invalid") from exc
    if (not isinstance(value, Mapping)
            or value.get("schema_version") != _REQUEST_SCHEMA
            or value.get("arm_condition") != arm_condition):
        raise CycleAcquisitionRunnerError("cycle_runner_request_invalid")
    return dict(value)


def _request_pins(request: Mapping[str, Any]) -> tuple[str, str, str, str]:
    protocol = request.get("protocol_digest")
    scorer = request.get("scorer_software_digest")
    key_id = request.get("signing_key_id")
    release_digest = request.get("acquisition_release_digest")
    if (not all(_valid_digest(value) for value in (protocol, scorer,
            release_digest))
            or not isinstance(key_id, str) or _ID.fullmatch(key_id) is None):
        raise CycleAcquisitionRunnerError("cycle_runner_request_pins_invalid")
    return release_digest, protocol, scorer, key_id


def _read_public_key(value: Any) -> bytes:
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise CycleAcquisitionRunnerError("cycle_runner_oracle_public_key_invalid")
    return bytes.fromhex(value)


def _load_cycle_library_inventory(*, expected_archive_digest: str,
        input_type: str = "text", output_type: str = "boolean",
        arm_condition: str | None = None
        ) -> dict[str, Any]:
    """Load the arm-scoped answer-free library projection.

    Omitting ``arm_condition`` preserves the legacy shared-path loader for
    read-only compatibility checks. Runner requests always supply their exact
    library arm, which selects a file readable only through that arm's
    existing ``sc-in-*`` group.
    """
    import grp
    import pwd

    if arm_condition is None:
        target = _SOURCE_LIBRARY_INVENTORY_PATH
        parent = target.parent
        expected_group = "sentient-cycle-library"
        arm_root = None
    else:
        arm_slug = LIBRARY_ARMS.get(arm_condition)
        if arm_slug is None:
            raise CycleAcquisitionRunnerError(
                "cycle_runner_library_inventory_arm_invalid")
        target = (_ARM_LIBRARY_INVENTARIES_PATH / arm_slug
            / "cycle-library-candidates.json")
        expected_group = "sc-in-" + arm_slug
        arm_root = _ARM_LIBRARY_INVENTARIES_PATH
    parent = target.parent
    try:
        parent_info = parent.lstat()
        file_info = target.lstat()
        custodian_uid = pwd.getpwnam("sentient-custodian").pw_uid
        expected_gid = grp.getgrnam(expected_group).gr_gid
        source_directory = _ROOT / "source-archive"
        source_info = source_directory.lstat()
        arm_root_info = arm_root.lstat() if arm_root is not None else None
        arm_root_invalid = (arm_root is not None and (
            arm_root.parent != source_directory
            or arm_root_info is None
            or stat.S_ISLNK(arm_root_info.st_mode)
            or not stat.S_ISDIR(arm_root_info.st_mode)
            or arm_root_info.st_uid != custodian_uid
            or arm_root_info.st_gid
                != grp.getgrnam("sentient-cycle-library").gr_gid
            or stat.S_IMODE(arm_root_info.st_mode) != 0o2750
            or arm_root.resolve(strict=True) != arm_root.absolute()))
        if (stat.S_ISLNK(source_info.st_mode)
                or not stat.S_ISDIR(source_info.st_mode)
                or source_info.st_uid != custodian_uid
                or source_info.st_gid
                    != grp.getgrnam("sentient-cycle-library").gr_gid
                or stat.S_IMODE(source_info.st_mode) != 0o2750
                or arm_root_invalid
                or (arm_condition is not None
                    and parent.parent != arm_root)
                or (arm_condition is None and parent != source_directory)
                or stat.S_ISLNK(parent_info.st_mode)
                or not stat.S_ISDIR(parent_info.st_mode)
                or parent_info.st_uid != custodian_uid
                or parent_info.st_gid != expected_gid
                or stat.S_IMODE(parent_info.st_mode) != 0o2750
                or stat.S_ISLNK(file_info.st_mode)
                or not stat.S_ISREG(file_info.st_mode)
                or file_info.st_uid != custodian_uid
                or file_info.st_gid != expected_gid
                or stat.S_IMODE(file_info.st_mode) != 0o440
                or source_directory.resolve(strict=True)
                    != source_directory.absolute()
                or (arm_root is not None
                    and arm_root.resolve(strict=True) != arm_root.absolute())
                or parent.resolve(strict=True) != parent.absolute()
                or target.resolve(strict=True) != target.absolute()):
            raise CycleAcquisitionRunnerError(
                "cycle_runner_library_inventory_path_invalid")
        inventory = load_cycle_library_candidate_inventory(
            path=target, expected_archive_digest=expected_archive_digest,
            input_type=input_type, output_type=output_type)
    except CycleAcquisitionRunnerError:
        raise
    except (OSError, CycleLibraryCandidateError, ValueError, TypeError) as exc:
        raise CycleAcquisitionRunnerError(
            "cycle_runner_library_inventory_unavailable") from exc
    if inventory.get("procedure_archive_digest") != expected_archive_digest:
        raise CycleAcquisitionRunnerError(
            "cycle_runner_library_inventory_digest_mismatch")
    return inventory


def _validate_proposal_policy(request: Mapping[str, Any], *,
        arm_condition: str) -> dict[str, Any]:
    budget = request.get("max_candidate_evaluations")
    if type(budget) is not int or not 1 <= budget <= 5_000_000:
        raise CycleAcquisitionRunnerError("cycle_runner_search_budget_invalid")
    policy = request.get("strategy_policy")
    try:
        checked = verify_cycle_strategy_policy(policy=policy)
    except ValueError as exc:
        raise CycleAcquisitionRunnerError(
            "cycle_runner_strategy_policy_invalid") from exc
    release = request.get("acquisition_release")
    if (not isinstance(release, Mapping)
            or checked["arm_condition"] != arm_condition
            or checked["task_digest"] != release.get("task_digest")):
        raise CycleAcquisitionRunnerError("cycle_runner_strategy_policy_scope_mismatch")
    try:
        public_key = _read_public_key(request.get("oracle_public_key_hex"))
    except CycleAcquisitionRunnerError:
        raise
    if not verify_cycle_strategy_policy_attestation(
            protocol_digest=request.get("protocol_digest"),
            scorer_software_digest=request.get("scorer_software_digest"),
            signing_key_id=request.get("signing_key_id"),
            public_key=public_key, policy=checked,
            attestation=request.get("strategy_policy_attestation")):
        raise CycleAcquisitionRunnerError(
            "cycle_runner_strategy_policy_attestation_invalid")
    if request.get("strategy_policy_digest") != checked["policy_digest"]:
        raise CycleAcquisitionRunnerError(
            "cycle_runner_strategy_policy_digest_mismatch")
    return checked


def _validate_library_inventory_policy(*, policy: Mapping[str, Any],
        inventory: Mapping[str, Any]) -> None:
    """Enforce the signed inventory pin when a v2 policy carries one."""
    if (policy.get("schema_version")
            == "sentientos.boolean_cycle_strategy_policy:v2"
            and policy.get("library_inventory_digest")
                != inventory.get("inventory_digest")):
        raise CycleAcquisitionRunnerError(
            "cycle_runner_library_inventory_policy_mismatch")

def _publish_response(*, response_dir: Path, response_name: str,
        payload: Mapping[str, Any], response_group: int) -> str:
    if (Path(response_name).name != response_name
            or re.fullmatch(r"[A-Za-z0-9_.-]{1,180}\.json", response_name)
                is None):
        raise CycleAcquisitionRunnerError("cycle_runner_response_name_invalid")
    target = response_dir / response_name
    encoded = _canonical(payload)
    if target.exists():
        if target.is_symlink() or not target.is_file() or target.read_bytes() != encoded:
            raise CycleAcquisitionRunnerError("cycle_runner_response_collision")
        return _digest(payload)
    temporary = response_dir / ("." + response_name + "." + secrets.token_hex(8))
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
    try:
        os.fchown(descriptor, os.geteuid(), response_group)
        os.fchmod(descriptor, 0o640)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, target)
        except FileExistsError:
            if target.is_symlink() or not target.is_file() or target.read_bytes() != encoded:
                raise CycleAcquisitionRunnerError("cycle_runner_response_collision")
        if os.stat(target, follow_symlinks=False).st_gid != response_group:
            raise CycleAcquisitionRunnerError("cycle_runner_response_group_invalid")
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    return _digest(payload)


def run_cycle_acquisition_runner_request(*, request_name: str) -> dict[str, Any]:
    """Handle one strict custodian packet under the provisioned arm UID."""
    arm_condition, inbox, response_dir, learner_dir, input_group, response_group = (
        _current_arm_paths())
    if (Path(request_name).name != request_name
            or re.fullmatch(r"[A-Za-z0-9_.-]{1,180}\.json", request_name)
                is None):
        raise CycleAcquisitionRunnerError("cycle_runner_request_name_invalid")
    request_path = inbox / request_name
    request = _read_custodian_request(path=request_path, inbox=inbox,
        arm_condition=arm_condition, input_group=input_group)
    action = request.get("action")
    common = {"schema_version", "action", "arm_condition", "protocol_digest",
        "scorer_software_digest", "signing_key_id", "acquisition_release_digest",
        "strategy_policy_digest"}
    if action == "propose":
        expected = common | {"acquisition_release", "oracle_public_key_hex",
            "strategy_policy", "strategy_policy_attestation",
            "max_candidate_evaluations"}
    elif action == "qualification_feedback":
        expected = common | {"task_digest", "oracle_public_key_hex", "score",
            "attestation"}
    elif action == "retained_candidate":
        expected = common | {"task_digest"}
    else:
        raise CycleAcquisitionRunnerError("cycle_runner_action_invalid")
    if set(request) != expected or request.get("arm_condition") != arm_condition:
        raise CycleAcquisitionRunnerError("cycle_runner_request_fields_invalid")
    release_digest, protocol_digest, scorer_digest, key_id = _request_pins(request)
    policy_digest = request.get("strategy_policy_digest")
    if not _valid_digest(policy_digest):
        raise CycleAcquisitionRunnerError("cycle_runner_strategy_policy_digest_invalid")
    task_digest = request.get("task_digest")
    policy = None
    if action == "propose":
        release = request.get("acquisition_release")
        if (not isinstance(release, Mapping)
                or release.get("release_digest") != release_digest):
            raise CycleAcquisitionRunnerError("cycle_runner_release_binding_mismatch")
        task_digest = release.get("task_digest")
        if not _valid_digest(task_digest):
            raise CycleAcquisitionRunnerError("cycle_runner_task_digest_invalid")
        policy = _validate_proposal_policy(request, arm_condition=arm_condition)
        if (policy["task_digest"] != task_digest
                or policy["policy_digest"] != policy_digest):
            raise CycleAcquisitionRunnerError(
                "cycle_runner_strategy_policy_scope_mismatch")
    library_inventory = None
    if action == "propose" and policy["library_available"]:
        try:
            first_example_input = release["examples"][0]["input"]
            source_input_type = ("text" if isinstance(first_example_input, str)
                else "sequence_text" if isinstance(first_example_input, list)
                else None)
            if source_input_type is None:
                raise CycleAcquisitionRunnerError(
                    "cycle_runner_acquisition_input_type_invalid")
            source_output_type = ("text" if source_input_type == "sequence_text"
                else "boolean")
            library_inventory = _load_cycle_library_inventory(
                expected_archive_digest=policy["procedure_archive_digest"],
                arm_condition=arm_condition,
                input_type=source_output_type if source_input_type == "sequence_text"
                    else source_input_type,
                output_type=source_output_type)
            _validate_library_inventory_policy(policy=policy,
                inventory=library_inventory)
            if not library_inventory["candidates"]:
                raise CycleAcquisitionRunnerError(
                    "cycle_runner_library_candidate_inventory_empty")
        except CycleLibraryCandidateError as exc:
            raise CycleAcquisitionRunnerError(
                "cycle_runner_library_inventory_invalid") from exc
    if not _valid_digest(task_digest):
        raise CycleAcquisitionRunnerError("cycle_runner_task_digest_invalid")
    state_path = learner_dir / (task_digest[7:] + ".json")

    if action == "propose":
        if state_path.exists():
            state = load_cycle_acquisition_runner_state(path=state_path,
                expected_task_digest=task_digest,
                expected_arm_condition=arm_condition,
                expected_acquisition_release_digest=release_digest,
                expected_protocol_digest=protocol_digest,
                expected_scorer_software_digest=scorer_digest,
                expected_signing_key_id=key_id,
                expected_strategy_policy_digest=policy_digest)
            if state["strategy_order"] != policy["strategy_order"]:
                raise CycleAcquisitionRunnerError(
                    "cycle_runner_strategy_policy_changed")
        else:
            state = new_cycle_acquisition_runner_state(
                arm_condition=arm_condition,
                acquisition_release=release,
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_digest,
                signing_key_id=key_id,
                strategy_policy_digest=policy_digest,
                strategy_order=policy["strategy_order"],
                max_candidate_evaluations=request["max_candidate_evaluations"])
        if state["max_candidate_evaluations"] != request["max_candidate_evaluations"]:
            raise CycleAcquisitionRunnerError("cycle_runner_search_budget_changed")
        search_event_capture = CycleSearchEventCapture(
            task_digest=task_digest,
            acquisition_release_digest=release_digest,
            strategy_policy_digest=policy_digest,
            support_example_count=len(release["examples"]))
        state, program_response = propose_cycle_acquisition_candidate(
            state=state, acquisition_release=release,
            max_candidate_evaluations=request["max_candidate_evaluations"],
            library_inventory=(library_inventory
                if library_inventory is not None
                else None),
            expected_library_archive_digest=(policy["procedure_archive_digest"]
                if library_inventory is not None else None),
            event_observer=search_event_capture)
        save_cycle_acquisition_runner_state(path=state_path, state=state)
        pending_candidate = state["pending_candidate"]
        search_call_work = (pending_candidate["search_work"]
            if isinstance(pending_candidate, Mapping)
            else {key: program_response.get("search_work", {}).get(key, 0)
                for key in ("candidate_programs_enumerated",
                    "candidate_evaluations", "candidate_example_evaluations")})
        output = {"schema_version": _OUTPUT_SCHEMA, "action": action,
            "arm_condition": arm_condition, "task_digest": task_digest,
            "strategy_policy_digest": policy_digest,
            "history_policy": policy["history_policy"],
            "history_source_ids": policy["history_source_ids"],
            "selection_digest": policy["selection_digest"],
            "library_inventory_digest": (pending_candidate.get(
                "library_inventory_digest") if isinstance(pending_candidate,
                    Mapping) else None),
            "strategy_order": policy["strategy_order"],
            "source_skill_id": (pending_candidate.get("source_skill_id")
                if isinstance(pending_candidate, Mapping) else None),
            "source_skill_digest": (pending_candidate.get("source_skill_digest")
                if isinstance(pending_candidate, Mapping) else None),
            "state_digest": state["state_digest"],
            "status": state["status"], "program_response": program_response,
            "search_work": state["search_work"],
            "search_call_work": search_call_work,
            "search_event_payload": search_event_capture.evidence_payload()}
    else:
        state = load_cycle_acquisition_runner_state(path=state_path,
            expected_task_digest=task_digest,
            expected_arm_condition=arm_condition,
            expected_acquisition_release_digest=release_digest,
            expected_protocol_digest=protocol_digest,
            expected_scorer_software_digest=scorer_digest,
            expected_signing_key_id=key_id,
            expected_strategy_policy_digest=policy_digest)
        if action == "qualification_feedback":
            updated, result = apply_cycle_qualification_receipt(
                state=state, score=request["score"],
                attestation=request["attestation"],
                public_key=_read_public_key(request["oracle_public_key_hex"]))
            save_cycle_acquisition_runner_state(path=state_path, state=updated)
            output = {"schema_version": _OUTPUT_SCHEMA, "action": action,
                "arm_condition": arm_condition, "task_digest": task_digest,
                "strategy_policy_digest": policy_digest,
                "source_skill_id": result["source_skill_id"],
                "source_skill_digest": result["source_skill_digest"],
                "library_inventory_digest": result[
                    "library_inventory_digest"],
                "state_digest": updated["state_digest"],
                "search_event_payload": None, **result}
        else:
            program_response = retained_cycle_program_response(state=state)
            output = {"schema_version": _OUTPUT_SCHEMA, "action": action,
                "arm_condition": arm_condition, "task_digest": task_digest,
                "strategy_policy_digest": policy_digest,
                "source_skill_id": state["retained_candidate"]["source_skill_id"],
                "source_skill_digest": state["retained_candidate"][
                    "source_skill_digest"],
                "library_inventory_digest": state["retained_candidate"][
                    "library_inventory_digest"],
                "state_digest": state["state_digest"], "status": "qualified",
                "program_response": program_response,
                "search_work": dict(state["search_work"]),
                "search_event_payload": None}
    response_name = request_name[:-5] + ".response.json"
    response_digest = _publish_response(response_dir=response_dir,
        response_name=response_name, payload=output,
        response_group=response_group)
    return {"response_name": response_name,
        "response_digest": response_digest, "status": output["status"]}

def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request_name",
        help="basename of one custodian request in this arm's inbox")
    args = parser.parse_args(argv)
    try:
        result = run_cycle_acquisition_runner_request(
            request_name=args.request_name)
    except CycleAcquisitionRunnerError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
