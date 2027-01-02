"""Run one isolated Stitch-comparison treatment request inside WSL.

This entrypoint accepts only custodian-owned request basenames in the current
treatment's inbox. Candidate state is private to that treatment identity;
qualification is accepted only from the independently signed cycle scorer.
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
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from tools.boolean_procedure_cycle_treatment_binding import (
    FAILURE_CONFLICT_TREATMENT_IDS,
    verify_cycle_treatment_attestation,
    verify_cycle_treatment_binding,
)
from tools.boolean_procedure_cycle_treatment_lifecycle import (
    CycleTreatmentLifecycleError,
    apply_treatment_qualification_receipt,
    load_cycle_treatment_state,
    new_cycle_treatment_state,
    record_treatment_proposal,
    save_cycle_treatment_state,
)
from tools.boolean_procedure_cycle_treatment_runner import (
    CycleTreatmentRunnerError,
    current_treatment_search_implementation_digest,
    propose_treatment_candidate,
)
from tools.cognition_cycle_os_boundary_contract import (
    FAILURE_CONFLICT_CACHE_V6_ARMS,
    FAILURE_CONFLICT_V3_ARMS,
    FAIL_FAST_V4_ARMS,
    PROCEDURE_HISTORY_V2_ARMS,
    SHARED_PREFIX_V5_ARMS,
)
from tools.cognition_cycle_paths import cycle_root

_ROOT = cycle_root()
_SLUGS = {
    "primitive": "treat-primitive",
    "retained_procedure": "lib-treat-retained",
    "stitch_abstraction": "treat-stitch",
    **PROCEDURE_HISTORY_V2_ARMS,
    **FAILURE_CONFLICT_V3_ARMS,
    **FAILURE_CONFLICT_CACHE_V6_ARMS,
    **FAIL_FAST_V4_ARMS,
    **SHARED_PREFIX_V5_ARMS,
}
_LIBRARY_TREATMENT_IDS = {
    "retained_procedure", "retained_static", "retained_cumulative"}
_REQUEST_SCHEMA = "sentientos.boolean_procedure_cycle_treatment_request:v1"
_OUTPUT_SCHEMA = "sentientos.boolean_procedure_cycle_treatment_output:v1"
_NAME = re.compile(r"[A-Za-z0-9_.-]{1,180}\.json\Z")
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_KEY_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
_MAX_REQUEST_BYTES = 8 * 1024 * 1024


class CycleTreatmentProcessError(ValueError):
    """A treatment request violated its identity or packet boundary."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _effective_treatment_paths() -> tuple[str, Path, Path, Path, int, int]:
    if os.name != "posix" or not callable(getattr(os, "geteuid", None)):
        raise CycleTreatmentProcessError("cycle_treatment_process_requires_wsl_uid")
    import grp
    import pwd

    entry = pwd.getpwuid(os.geteuid())
    prefix = "sc-runner-"
    if not entry.pw_name.startswith(prefix):
        raise CycleTreatmentProcessError("cycle_treatment_process_identity_invalid")
    slug = entry.pw_name[len(prefix):]
    treatment_id = next((key for key, value in _SLUGS.items()
        if value == slug), None)
    if treatment_id is None:
        raise CycleTreatmentProcessError("cycle_treatment_process_identity_invalid")
    inbox = _ROOT / "inbox" / slug
    responses = _ROOT / "responses" / slug
    learners = _ROOT / "learners" / slug
    input_group = grp.getgrnam("sc-in-" + slug).gr_gid
    response_group = grp.getgrnam("sc-out-" + slug).gr_gid
    custodian_uid = pwd.getpwnam("sentient-custodian").pw_uid
    expected = ((inbox, custodian_uid, input_group, 0o2750),
        (responses, entry.pw_uid, response_group, 0o2770),
        (learners, entry.pw_uid, entry.pw_gid, 0o700))
    for path, owner, group, mode in expected:
        if path.is_symlink() or not path.is_dir():
            raise CycleTreatmentProcessError(
                "cycle_treatment_process_directory_invalid")
        info = path.stat()
        if (info.st_uid != owner or info.st_gid != group
                or stat.S_IMODE(info.st_mode) != mode
                or path.resolve(strict=True) != path.absolute()):
            raise CycleTreatmentProcessError(
                "cycle_treatment_process_directory_binding_invalid")
    return treatment_id, inbox, responses, learners, input_group, response_group


def _read_request(*, request_name: str, treatment_id: str, inbox: Path,
        input_group: int) -> dict[str, Any]:
    if not isinstance(request_name, str) or _NAME.fullmatch(request_name) is None:
        raise CycleTreatmentProcessError("cycle_treatment_request_name_invalid")
    path = inbox / request_name
    if (path.is_symlink() or not path.is_file()
            or path.resolve(strict=True).parent != inbox.resolve(strict=True)):
        raise CycleTreatmentProcessError("cycle_treatment_request_path_invalid")
    import pwd
    info = path.stat()
    if (info.st_uid != pwd.getpwnam("sentient-custodian").pw_uid
            or info.st_gid != input_group or stat.S_IMODE(info.st_mode) != 0o440
            or info.st_size > _MAX_REQUEST_BYTES):
        raise CycleTreatmentProcessError("cycle_treatment_request_permissions_invalid")

    def reject_duplicate_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        value: dict[str, Any] = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("duplicate_field")
            value[key] = item
        return value

    try:
        value = json.loads(path.read_text(encoding="utf-8"),
            object_pairs_hook=reject_duplicate_fields)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        raise CycleTreatmentProcessError("cycle_treatment_request_invalid") from exc
    if (not isinstance(value, Mapping)
            or value.get("schema_version") != _REQUEST_SCHEMA
            or value.get("treatment_id") != treatment_id):
        raise CycleTreatmentProcessError("cycle_treatment_request_invalid")
    return dict(value)


def _validate_request(*, request: Mapping[str, Any], treatment_id: str
        ) -> tuple[dict[str, Any], dict[str, Any], bytes, str, str, str]:
    action = request.get("action")
    common = {"schema_version", "action", "treatment_id", "protocol_digest",
        "scorer_software_digest", "signing_key_id", "acquisition_release_digest",
        "treatment_binding", "treatment_attestation", "oracle_public_key_hex"}
    if action == "propose":
        expected = common | {"acquisition_release", "max_candidate_evaluations"}
        if treatment_id in _LIBRARY_TREATMENT_IDS:
            expected.add("library_inventory")
        elif treatment_id == "stitch_abstraction":
            expected.add("stitch_template")
    elif action == "qualification_feedback":
        expected = common | {"task_digest", "score", "attestation"}
    else:
        raise CycleTreatmentProcessError("cycle_treatment_action_invalid")
    if set(request) != expected:
        raise CycleTreatmentProcessError("cycle_treatment_request_fields_invalid")
    protocol_digest = request.get("protocol_digest")
    scorer_digest = request.get("scorer_software_digest")
    key_id = request.get("signing_key_id")
    release_digest = request.get("acquisition_release_digest")
    public_hex = request.get("oracle_public_key_hex")
    if (not isinstance(protocol_digest, str)
            or _DIGEST.fullmatch(protocol_digest) is None
            or not isinstance(scorer_digest, str)
            or _DIGEST.fullmatch(scorer_digest) is None
            or not isinstance(release_digest, str)
            or _DIGEST.fullmatch(release_digest) is None
            or not isinstance(key_id, str) or _KEY_ID.fullmatch(key_id) is None
            or not isinstance(public_hex, str)
            or re.fullmatch(r"[0-9a-f]{64}", public_hex) is None):
        raise CycleTreatmentProcessError("cycle_treatment_request_pins_invalid")
    public_key = bytes.fromhex(public_hex)
    try:
        binding = verify_cycle_treatment_binding(
            binding=request.get("treatment_binding"))
    except (TypeError, ValueError) as exc:
        raise CycleTreatmentProcessError(
            "cycle_treatment_binding_invalid") from exc
    if (binding["treatment_id"] != treatment_id
            or binding["protocol_digest"] != protocol_digest
            or binding["search_implementation_digest"]
                != current_treatment_search_implementation_digest()
            or (action == "propose" and (
                type(request.get("max_candidate_evaluations")) is not int
                or request["max_candidate_evaluations"]
                    != binding["max_candidate_evaluations"]
                or not isinstance(request.get("acquisition_release"), Mapping)
                or request["acquisition_release"].get("release_digest")
                    != release_digest))
            or (action == "qualification_feedback"
                and (request.get("task_digest") != binding["task_digest"]
                    or not _DIGEST.fullmatch(str(request["task_digest"]))))
            or not verify_cycle_treatment_attestation(
                binding=binding, scorer_software_digest=scorer_digest,
                signing_key_id=key_id, public_key=public_key,
                attestation=request.get("treatment_attestation"))):
        raise CycleTreatmentProcessError("cycle_treatment_binding_scope_invalid")
    return binding, dict(request), public_key, protocol_digest, scorer_digest, key_id


def _publish_response(*, path: Path, payload: Mapping[str, Any],
        response_group: int) -> tuple[str, str]:
    name = path.name
    if path.exists() or path.is_symlink():
        if path.is_symlink() or not path.is_file() or path.read_bytes() != _canonical(payload):
            raise CycleTreatmentProcessError("cycle_treatment_response_collision")
        return name, _digest(payload)
    temporary = path.parent / ("." + name + "." + secrets.token_hex(8))
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o640)
    try:
        os.fchown(descriptor, os.geteuid(), response_group)
        os.fchmod(descriptor, 0o640)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(_canonical(payload))
            handle.flush()
            os.fsync(handle.fileno())
        os.link(temporary, path)
    except FileExistsError:
        if (path.is_symlink() or not path.is_file()
                or path.read_bytes() != _canonical(payload)
                or path.stat().st_gid != response_group):
            raise CycleTreatmentProcessError(
                "cycle_treatment_response_collision")
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    return name, _digest(payload)


def run_treatment_request(*, request_name: str) -> dict[str, Any]:
    """Handle one attested acquisition or qualification-feedback request."""
    treatment_id, inbox, responses, learners, input_group, response_group = (
        _effective_treatment_paths())
    request = _read_request(request_name=request_name, treatment_id=treatment_id,
        inbox=inbox, input_group=input_group)
    binding, request, public_key, protocol_digest, scorer_digest, key_id = (
        _validate_request(request=request, treatment_id=treatment_id))
    task_digest = binding["task_digest"]
    release_digest = request["acquisition_release_digest"]
    state_path = learners / (task_digest[7:] + "-" + treatment_id + ".json")
    response_name = request_name[:-5] + ".response.json"
    if request["action"] == "propose":
        release = request["acquisition_release"]
        if state_path.exists():
            state = load_cycle_treatment_state(path=state_path,
                expected_treatment_id=treatment_id,
                expected_task_digest=task_digest,
                expected_acquisition_release_digest=release_digest,
                expected_protocol_digest=protocol_digest,
                expected_scorer_software_digest=scorer_digest,
                expected_signing_key_id=key_id,
                expected_treatment_binding_digest=binding["binding_digest"])
        else:
            state = new_cycle_treatment_state(
                treatment_binding=binding,
                treatment_attestation=request["treatment_attestation"],
                public_key=public_key,
                scorer_software_digest=scorer_digest, signing_key_id=key_id,
                acquisition_release=release)
        if state["status"] == "searching":
            material = ("library_inventory"
                if treatment_id in _LIBRARY_TREATMENT_IDS else
                "stitch_template" if treatment_id == "stitch_abstraction"
                else None)
            kwargs = {} if material is None else {material: request[material]}
            proposal = propose_treatment_candidate(
                treatment_binding=binding,
                treatment_attestation=request["treatment_attestation"],
                public_key=public_key, scorer_software_digest=scorer_digest,
                signing_key_id=key_id, acquisition_release=release,
                excluded_candidate_digests=state["excluded_candidate_digests"],
                max_candidate_evaluations=binding["max_candidate_evaluations"],
                **kwargs)
            updated = record_treatment_proposal(state=state, proposal=proposal)
            save_cycle_treatment_state(path=state_path, state=updated)
        elif state["status"] == "qualification_pending":
            pending = state["pending_candidate"]
            proposal = {"program_response": pending["program_response"],
                "status": pending["search_status"],
                "proposal_digest": pending["proposal_digest"],
                "candidate_program_digest": pending[
                    "candidate_program_digest"],
                "candidate_evaluations": pending["candidate_evaluations"],
                "candidate_example_evaluations": pending[
                    "candidate_example_evaluations"]}
            if treatment_id in FAILURE_CONFLICT_TREATMENT_IDS:
                proposal["failure_conflict_work"] = pending[
                    "failure_conflict_work"]
            if treatment_id == "shared_prefix":
                proposal["shared_prefix_work"] = pending[
                    "shared_prefix_work"]
            updated = state
        else:
            raise CycleTreatmentProcessError(
                "cycle_treatment_candidate_already_qualified")
        output = {"schema_version": _OUTPUT_SCHEMA, "action": "propose",
            "treatment_id": treatment_id, "task_digest": task_digest,
            "state_digest": updated["state_digest"], "status": updated["status"],
            "search_status": proposal["status"],
            "program_response": proposal["program_response"],
            "proposal_digest": proposal["proposal_digest"],
            "candidate_program_digest": proposal["candidate_program_digest"],
            "candidate_evaluations": proposal["candidate_evaluations"],
            "candidate_example_evaluations": proposal[
                "candidate_example_evaluations"], "authority": False}
        if treatment_id in FAILURE_CONFLICT_TREATMENT_IDS:
            output["failure_conflict_work"] = proposal[
                "failure_conflict_work"]
        if treatment_id == "shared_prefix":
            output["shared_prefix_work"] = proposal["shared_prefix_work"]
    else:
        state = load_cycle_treatment_state(path=state_path,
            expected_treatment_id=treatment_id,
            expected_task_digest=task_digest,
            expected_acquisition_release_digest=release_digest,
            expected_protocol_digest=protocol_digest,
            expected_scorer_software_digest=scorer_digest,
            expected_signing_key_id=key_id,
            expected_treatment_binding_digest=binding["binding_digest"])
        updated, result = apply_treatment_qualification_receipt(state=state,
            score=request["score"], attestation=request["attestation"],
            public_key=public_key)
        save_cycle_treatment_state(path=state_path, state=updated)
        output = {"schema_version": _OUTPUT_SCHEMA,
            "action": "qualification_feedback", "treatment_id": treatment_id,
            "task_digest": task_digest, "state_digest": updated["state_digest"],
            "status": result["status"],
            "candidate_program_digest": result["candidate_program_digest"],
            "qualification_score_digest": result["qualification_score_digest"],
            "authority": False}
    name, digest = _publish_response(path=responses / response_name,
        payload=output, response_group=response_group)
    return {"response_name": name, "response_digest": digest,
        "status": output["status"]}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request_name")
    args = parser.parse_args(argv)
    try:
        result = run_treatment_request(request_name=args.request_name)
    except (CycleTreatmentProcessError, CycleTreatmentRunnerError,
            CycleTreatmentLifecycleError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
