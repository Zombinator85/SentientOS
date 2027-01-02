"""Durable state transitions for treatment-bound procedure acquisition.

The treatment dispatcher proposes candidates; this module binds each proposal
to a pending state and accepts only the independent scorer's signed
qualification receipt. It does not launch a process or expose held-out data.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from tools.boolean_procedure_cycle_treatment_binding import (
    TREATMENT_ARM_CONDITION_V2,
    TREATMENT_ARM_CONDITION_V3,
    TREATMENT_ARM_CONDITION_V4,
    TREATMENT_ARM_CONDITION_V5,
    TREATMENT_ARM_CONDITION_V6,
    verify_cycle_treatment_attestation,
    verify_cycle_treatment_binding,
)
from tools.boolean_procedure_cycle_treatment_runner import (
    TREATMENT_ARM_CONDITION,
)
from tools.score_boolean_procedure_cycle_independent import (
    ATTESTATION_SCHEMA,
    verify_boolean_procedure_score_attestation,
)
from tools.search_boolean_procedure_cycle_candidates import (
    _validate_acquisition_release,
)

TREATMENT_STATE_SCHEMA = (
    "sentientos.boolean_procedure_cycle_treatment_state:v1")
_TREATMENT_ARM_CONDITION_ALL = {
    **TREATMENT_ARM_CONDITION, **TREATMENT_ARM_CONDITION_V2,
    **TREATMENT_ARM_CONDITION_V3, **TREATMENT_ARM_CONDITION_V4,
    **TREATMENT_ARM_CONDITION_V5, **TREATMENT_ARM_CONDITION_V6}
QUALIFICATION_SCHEMA = (
    "sentientos.boolean_procedure_cycle_qualification_score:v1")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_STATE_FIELDS = {
    "schema_version", "treatment_id", "arm_condition", "task_digest",
    "acquisition_release_digest", "protocol_digest",
    "scorer_software_digest", "signing_key_id",
    "treatment_binding_digest", "max_candidate_evaluations", "status",
    "excluded_candidate_digests", "pending_candidate", "retained_candidate",
    "rejected_candidates", "proposal_count", "state_digest",
}


class CycleTreatmentLifecycleError(ValueError):
    """A treatment lifecycle transition violated its frozen binding."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _effective_uid() -> int:
    getter = getattr(os, "geteuid", None)
    if not callable(getter):
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_state_requires_posix_uid")
    return int(getter())


def _seal(state: Mapping[str, Any]) -> dict[str, Any]:
    semantic = {key: value for key, value in state.items()
        if key != "state_digest"}
    return {**semantic, "state_digest": _digest(semantic)}


def _checked_state(state: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(state, Mapping) or set(state) != _STATE_FIELDS:
        raise CycleTreatmentLifecycleError("cycle_treatment_state_invalid")
    semantic = {key: value for key, value in state.items()
        if key != "state_digest"}
    treatment = state.get("treatment_id")
    if (state.get("schema_version") != TREATMENT_STATE_SCHEMA
            or not isinstance(treatment, str)
            or treatment not in _TREATMENT_ARM_CONDITION_ALL
            or state.get("arm_condition")
                != _TREATMENT_ARM_CONDITION_ALL[treatment]
            or not all(_valid_digest(state.get(key)) for key in (
                "task_digest", "acquisition_release_digest", "protocol_digest",
                "scorer_software_digest", "treatment_binding_digest"))
            or type(state.get("max_candidate_evaluations")) is not int
            or not 1 <= state["max_candidate_evaluations"] <= 5_000_000
            or state.get("status") not in {
                "searching", "qualification_pending", "qualified"}
            or not isinstance(state.get("excluded_candidate_digests"), list)
            or any(not _valid_digest(item) for item in
                state["excluded_candidate_digests"])
            or type(state.get("proposal_count")) is not int
            or state["proposal_count"] < 0
            or not _valid_digest(state.get("state_digest"))
            or state["state_digest"] != _digest(semantic)):
        raise CycleTreatmentLifecycleError("cycle_treatment_state_invalid")
    pending = state.get("pending_candidate")
    retained = state.get("retained_candidate")
    if (state["status"] == "qualification_pending") != isinstance(pending, Mapping):
        raise CycleTreatmentLifecycleError("cycle_treatment_state_invalid")
    if (state["status"] == "qualified") != isinstance(retained, Mapping):
        raise CycleTreatmentLifecycleError("cycle_treatment_state_invalid")
    if not isinstance(state.get("rejected_candidates"), list):
        raise CycleTreatmentLifecycleError("cycle_treatment_state_invalid")
    return dict(state)


def save_cycle_treatment_state(*, path: str | Path,
        state: Mapping[str, Any]) -> None:
    """Atomically persist a sealed treatment state in a private arm directory."""
    checked = _checked_state(state)
    target = Path(path)
    parent = target.parent
    expected_name = (checked["task_digest"][7:] + "-"
        + checked["treatment_id"] + ".json")
    if (target.name != expected_name or parent.is_symlink()
            or not parent.is_dir()):
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_state_path_invalid")
    if os.name == "posix":
        parent_info = parent.stat()
        if (parent.resolve(strict=True) != parent.absolute()
                or parent_info.st_uid != _effective_uid()
                or stat.S_IMODE(parent_info.st_mode) != 0o700):
            raise CycleTreatmentLifecycleError(
                "cycle_treatment_state_directory_not_private")
    if target.exists() or target.is_symlink():
        if target.is_symlink() or not target.is_file():
            raise CycleTreatmentLifecycleError(
                "cycle_treatment_state_file_invalid")
        if os.name == "posix":
            file_info = target.stat()
            if (file_info.st_uid != _effective_uid()
                    or stat.S_IMODE(file_info.st_mode) != 0o600):
                raise CycleTreatmentLifecycleError(
                    "cycle_treatment_state_file_not_private")
    temporary = parent / ("." + target.name + "." + secrets.token_hex(8))
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(_canonical(checked))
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


def load_cycle_treatment_state(*, path: str | Path,
        expected_treatment_id: str, expected_task_digest: str,
        expected_acquisition_release_digest: str,
        expected_protocol_digest: str, expected_scorer_software_digest: str,
        expected_signing_key_id: str,
        expected_treatment_binding_digest: str) -> dict[str, Any]:
    """Reload state only when every immutable experiment pin still matches."""
    target = Path(path)
    expected_name = expected_task_digest[7:] + "-" + expected_treatment_id + ".json"
    if (target.name != expected_name or target.is_symlink() or not target.is_file()
            or target.resolve(strict=True).parent != target.parent.resolve(strict=True)):
        raise CycleTreatmentLifecycleError("cycle_treatment_state_path_invalid")
    if os.name == "posix":
        info = target.stat()
        if (info.st_uid != _effective_uid()
                or stat.S_IMODE(info.st_mode) != 0o600):
            raise CycleTreatmentLifecycleError(
                "cycle_treatment_state_file_not_private")
    try:
        value = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_state_file_invalid") from exc
    checked = _checked_state(value)
    expected = {
        "treatment_id": expected_treatment_id,
        "task_digest": expected_task_digest,
        "acquisition_release_digest": expected_acquisition_release_digest,
        "protocol_digest": expected_protocol_digest,
        "scorer_software_digest": expected_scorer_software_digest,
        "signing_key_id": expected_signing_key_id,
        "treatment_binding_digest": expected_treatment_binding_digest,
    }
    if any(checked.get(key) != value for key, value in expected.items()):
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_state_binding_mismatch")
    return checked


def new_cycle_treatment_state(*, treatment_binding: Mapping[str, Any],
        treatment_attestation: Mapping[str, Any], public_key: bytes,
        scorer_software_digest: str, signing_key_id: str,
        acquisition_release: Mapping[str, Any]) -> dict[str, Any]:
    """Create a fresh state only from an attested binding and exact release."""
    try:
        binding = verify_cycle_treatment_binding(binding=treatment_binding)
        task_digest, release_digest, _, _, _ = _validate_acquisition_release(
            acquisition_release)
    except (TypeError, ValueError) as exc:
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_state_binding_invalid") from exc
    if (binding["task_digest"] != task_digest
            or not verify_cycle_treatment_attestation(
                binding=binding, scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key,
                attestation=treatment_attestation)):
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_state_attestation_invalid")
    semantic = {
        "schema_version": TREATMENT_STATE_SCHEMA,
        "treatment_id": binding["treatment_id"],
        "arm_condition": _TREATMENT_ARM_CONDITION_ALL[
            binding["treatment_id"]],
        "task_digest": task_digest,
        "acquisition_release_digest": release_digest,
        "protocol_digest": binding["protocol_digest"],
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "treatment_binding_digest": binding["binding_digest"],
        "max_candidate_evaluations": binding["max_candidate_evaluations"],
        "status": "searching", "excluded_candidate_digests": [],
        "pending_candidate": None, "retained_candidate": None,
        "rejected_candidates": [], "proposal_count": 0,
    }
    return _seal(semantic)


def record_treatment_proposal(*, state: Mapping[str, Any],
        proposal: Mapping[str, Any]) -> dict[str, Any]:
    """Persist one unqualified proposal pending independent score feedback."""
    checked = _checked_state(state)
    if checked["status"] != "searching":
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_proposal_state_not_searching")
    response = proposal.get("program_response") if isinstance(proposal, Mapping) else None
    if (not isinstance(response, Mapping)
            or proposal.get("status") not in {"candidate_found",
                "search_exhausted", "search_budget_exceeded"}
            or proposal.get("treatment_id") != checked["treatment_id"]
            or proposal.get("arm_condition") != checked["arm_condition"]
            or proposal.get("task_digest") != checked["task_digest"]
            or proposal.get("treatment_binding_digest")
                != checked["treatment_binding_digest"]
            or proposal.get("candidate_qualification_status") != "unqualified"
            or proposal.get("qualification_answers_accessed") is not False
            or proposal.get("heldout_answers_accessed") is not False
            or proposal.get("authority") is not False
            or response.get("task_digest") != checked["task_digest"]
            or response.get("schema_version")
                != "sentientos.boolean_procedure_cycle_program_response:v1"
            or response.get("status") not in {"candidate", "abstained"}):
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_proposal_binding_invalid")
    candidate = response.get("candidate_program")
    if ((response["status"] == "candidate") != isinstance(candidate, list)
            or (response["status"] == "abstained" and candidate is not None)):
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_proposal_response_invalid")
    candidate_digest = _digest(candidate) if isinstance(candidate, list) else None
    if proposal.get("candidate_program_digest") != candidate_digest:
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_proposal_candidate_digest_invalid")
    failure_work = proposal.get("failure_conflict_work")
    if checked["treatment_id"] in {"failure_conflict",
            "failure_conflict_cached", "failure_conflict_uncached"}:
        cache_controlled = checked["treatment_id"] in {
            "failure_conflict_cached", "failure_conflict_uncached"}
        fields = {"enabled", "explanations_derived", "applicability_checks",
            "candidate_programs_pruned", "partial_operator_applications",
            "partial_operator_application_budget", "noop_cache_entries",
            "noop_cache_hits", "noop_cache_misses",
            "noop_cache_capacity_bypasses", "noop_cache_capacity",
            "budget_exhausted"}
        if cache_controlled:
            fields.add("noop_cache_enabled")
        if (not isinstance(failure_work, Mapping)
                or set(failure_work) != fields
                or failure_work.get("enabled") is not True
                or any(type(failure_work.get(field)) is not int
                    or failure_work[field] < 0 for field in (
                        "explanations_derived", "applicability_checks",
                        "candidate_programs_pruned",
                        "partial_operator_applications",
                        "partial_operator_application_budget",
                        "noop_cache_entries", "noop_cache_hits",
                        "noop_cache_misses",
                        "noop_cache_capacity_bypasses",
                        "noop_cache_capacity"))
                or (cache_controlled and type(failure_work.get(
                    "noop_cache_enabled")) is not bool)
                or (cache_controlled and failure_work["noop_cache_enabled"]
                    != (checked["treatment_id"] == "failure_conflict_cached"))
                or (failure_work["noop_cache_capacity"] < 1
                    if not cache_controlled or failure_work.get(
                        "noop_cache_enabled") else
                    failure_work["noop_cache_capacity"] != 0)
                or failure_work["noop_cache_entries"]
                    > failure_work["noop_cache_capacity"]
                or ((not cache_controlled or failure_work.get(
                        "noop_cache_enabled"))
                    and failure_work["noop_cache_hits"]
                        + failure_work["noop_cache_misses"]
                        != failure_work["applicability_checks"])
                or (cache_controlled and not failure_work["noop_cache_enabled"]
                    and (failure_work["noop_cache_hits"] != 0
                        or failure_work["noop_cache_misses"] != 0
                        or failure_work["noop_cache_capacity_bypasses"] != 0))
                or failure_work["noop_cache_capacity_bypasses"]
                    > failure_work["noop_cache_misses"]
                or failure_work["partial_operator_applications"]
                    > failure_work["partial_operator_application_budget"]
                or type(failure_work.get("budget_exhausted")) is not bool):
            raise CycleTreatmentLifecycleError(
                "cycle_treatment_proposal_failure_work_invalid")
    elif failure_work is not None:
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_proposal_failure_work_invalid")
    prefix_work = proposal.get("shared_prefix_work")
    if checked["treatment_id"] == "shared_prefix":
        fields = {"enabled", "cache_capacity", "cache_entries", "cache_hits",
            "cache_misses", "capacity_bypasses", "operator_applications",
            "operator_applications_avoided",
            "operator_applications_without_cache"}
        if (not isinstance(prefix_work, Mapping)
                or set(prefix_work) != fields
                or prefix_work.get("enabled") is not True
                or any(type(prefix_work.get(field)) is not int
                    or prefix_work[field] < 0 for field in fields - {"enabled"})
                or prefix_work["cache_capacity"] < 1
                or prefix_work["cache_entries"] > prefix_work["cache_capacity"]
                or prefix_work["cache_hits"] + prefix_work["cache_misses"]
                    != proposal.get("candidate_example_evaluations")
                or prefix_work["capacity_bypasses"]
                    > prefix_work["operator_applications"]
                or prefix_work["operator_applications"]
                    + prefix_work["operator_applications_avoided"]
                    != prefix_work["operator_applications_without_cache"]):
            raise CycleTreatmentLifecycleError(
                "cycle_treatment_proposal_shared_prefix_work_invalid")
    elif prefix_work is not None:
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_proposal_shared_prefix_work_invalid")
    pending = {
        "program_response": dict(response),
        "search_status": proposal["status"],
        "response_digest": _digest(response),
        "candidate_program": candidate,
        "candidate_program_digest": candidate_digest,
        "proposal_digest": proposal.get("proposal_digest"),
        "candidate_evaluations": proposal.get("candidate_evaluations"),
        "candidate_example_evaluations": proposal.get(
            "candidate_example_evaluations"),
    }
    if checked["treatment_id"] in {"failure_conflict",
            "failure_conflict_cached", "failure_conflict_uncached"}:
        pending["failure_conflict_work"] = dict(failure_work)
    if checked["treatment_id"] == "shared_prefix":
        pending["shared_prefix_work"] = dict(prefix_work)
    if (not _valid_digest(pending["proposal_digest"])
            or type(pending["candidate_evaluations"]) is not int
            or pending["candidate_evaluations"] < 0
            or type(pending["candidate_example_evaluations"]) is not int
            or pending["candidate_example_evaluations"] < 0):
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_proposal_work_invalid")
    return _seal({**{key: value for key, value in checked.items()
            if key != "state_digest"},
        "status": "qualification_pending", "pending_candidate": pending,
        "proposal_count": checked["proposal_count"] + 1})


def apply_treatment_qualification_receipt(*, state: Mapping[str, Any],
        score: Mapping[str, Any], attestation: Mapping[str, Any],
        public_key: bytes) -> tuple[dict[str, Any], dict[str, Any]]:
    """Accept only a scorer-attested receipt for this exact pending response."""
    checked = _checked_state(state)
    pending = checked["pending_candidate"]
    if checked["status"] != "qualification_pending" or not isinstance(pending, Mapping):
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_no_pending_candidate")
    if (not isinstance(score, Mapping)
            or score.get("schema_version") != QUALIFICATION_SCHEMA
            or score.get("task_digest") != checked["task_digest"]
            or score.get("response_digest") != pending["response_digest"]
            or score.get("candidate_program_digest")
                != pending["candidate_program_digest"]
            or score.get("heldout_evaluated") is not False
            or score.get("heldout_answers_accessed") is not False
            or score.get("answer_values_revealed") is not False
            or score.get("authority") is not False
            or type(score.get("candidate_qualified")) is not bool
            or not isinstance(attestation, Mapping)
            or attestation.get("schema_version") != ATTESTATION_SCHEMA
            or not verify_boolean_procedure_score_attestation(
                protocol_digest=checked["protocol_digest"],
                scorer_software_digest=checked["scorer_software_digest"],
                signing_key_id=checked["signing_key_id"], public_key=public_key,
                score=score, attestation=attestation)):
        raise CycleTreatmentLifecycleError(
            "cycle_treatment_qualification_receipt_invalid")
    common = {key: value for key, value in checked.items()
        if key != "state_digest"}
    if score["candidate_qualified"]:
        retained = {
            "candidate_program": pending["candidate_program"],
            "candidate_program_digest": pending["candidate_program_digest"],
            "response_digest": pending["response_digest"],
            "proposal_digest": pending["proposal_digest"],
            "qualification_score_digest": score["score_digest"],
            "qualification_attestation_digest": _digest(attestation),
        }
        updated = _seal({**common, "status": "qualified",
            "pending_candidate": None, "retained_candidate": retained})
        return updated, {"status": "qualified", "task_digest": checked["task_digest"],
            "candidate_program_digest": pending["candidate_program_digest"],
            "qualification_score_digest": score["score_digest"]}
    rejected = {"candidate_program_digest": pending["candidate_program_digest"],
        "proposal_digest": pending["proposal_digest"],
        "qualification_score_digest": score["score_digest"],
        "qualification_attestation_digest": _digest(attestation)}
    excluded = list(checked["excluded_candidate_digests"])
    candidate_digest = pending["candidate_program_digest"]
    if candidate_digest is not None:
        excluded.append(candidate_digest)
    updated = _seal({**common, "status": "searching",
        "pending_candidate": None, "retained_candidate": None,
        "excluded_candidate_digests": excluded,
        "rejected_candidates": [*checked["rejected_candidates"], rejected]})
    return updated, {"status": "rejected_and_excluded",
        "task_digest": checked["task_digest"],
        "candidate_program_digest": candidate_digest,
        "qualification_score_digest": score["score_digest"]}
