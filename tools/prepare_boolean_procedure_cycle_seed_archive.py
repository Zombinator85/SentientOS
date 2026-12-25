"""Materialize the independently scored seed procedures for cycle library arms.

This custodian-side bridge consumes the closed seed cohort and its retained
runner responses. It uses acquisition and qualification rows only when
constructing procedures. The independently signed close receipt is verified
before any procedure is admitted; held-out answers are never needed by this
module.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
    persist_experimental_procedure_archive,
)
from tools.prepare_cognition_cycle_cohort import (
    audit_cycle_seed_cohort,
    boolean_procedure_task_digest,
)
from tools.score_boolean_procedure_cycle_independent import (
    score_boolean_procedure_cycle_qualification,
    verify_boolean_procedure_cycle_seed_close_attestation,
    verify_boolean_procedure_score_attestation,
    _reference_answer,
)
from tools.score_boolean_procedure_cycle_packets import (
    CUSTODIAN,
    ORACLE,
    PRIVATE,
    SCORES,
    SEALED_GROUP,
    _check_directory,
    _read_json,
    _read_runner_response,
)


_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
SEED_COHORT_PATH = PRIVATE / "source-seed-cohort.json"
FREEZE_PATH = PRIVATE / "source-cycle-freeze.json"
SEED_CLOSE_REQUEST_PATH = SCORES / "source-seed-close.json"
SEED_CLOSE_RESULT_PATH = SCORES / "source-seed-close.result.json"
SOURCE_ARCHIVE_PATH = PRIVATE / "qualified-source-archive.json"


def _set_private_archive_access(path: Path, *, sealed_gid: int) -> None:
    """Expose the immutable archive only to the sealed trust group."""
    os.chown(path, -1, sealed_gid)
    os.chmod(path, 0o440)


class CycleSeedArchiveError(ValueError):
    """A seed close cannot safely supply the cycle's source archive."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    import hashlib

    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def build_cycle_seed_procedure_archive(*, seed_cohort: Mapping[str, Any],
        seed_close_receipt: Mapping[str, Any],
        runner_packets: Mapping[str, Mapping[str, Any]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, oracle_public_key: bytes) -> dict[str, Any]:
    """Rebuild qualified text-to-boolean sources from a signed seed close.

    The close signature covers the complete held-out score, but the procedure
    validation receipt is built only from the seed's acquisition and
    qualification rows. This function does not read a held-out answer key.
    """
    if (not isinstance(protocol_digest, str)
            or _DIGEST.fullmatch(protocol_digest) is None
            or not isinstance(scorer_software_digest, str)
            or _DIGEST.fullmatch(scorer_software_digest) is None
            or not isinstance(signing_key_id, str) or not signing_key_id
            or not isinstance(oracle_public_key, bytes)
            or len(oracle_public_key) != 32
            or not isinstance(runner_packets, Mapping)):
        raise CycleSeedArchiveError("cycle_seed_archive_input_invalid")
    try:
        roster_audit = audit_cycle_seed_cohort(cohort=seed_cohort)
    except (TypeError, ValueError) as exc:
        raise CycleSeedArchiveError("cycle_seed_archive_roster_invalid") from exc
    if (not verify_boolean_procedure_cycle_seed_close_attestation(
            receipt=seed_close_receipt, protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id, public_key=oracle_public_key)
            or seed_close_receipt.get("seed_cohort_id")
                != seed_cohort.get("seed_cohort_id")
            or seed_close_receipt.get("seed_design_digest")
                != seed_cohort.get("seed_design_digest")
            or seed_close_receipt.get("seed_roster_audit_digest")
                != roster_audit["audit_digest"]
            or seed_close_receipt.get("task_count")
                != len(seed_cohort["tasks"])):
        raise CycleSeedArchiveError("cycle_seed_archive_close_invalid")
    entries = seed_cohort["tasks"]
    task_entries = {boolean_procedure_task_digest(task=row["task"]): row
        for row in entries}
    scored = seed_close_receipt.get("scores")
    if (set(runner_packets) != set(task_entries)
            or not isinstance(scored, list)
            or len(scored) != len(task_entries)):
        raise CycleSeedArchiveError("cycle_seed_archive_roster_mismatch")
    scores_by_task: dict[str, Mapping[str, Any]] = {}
    for row in scored:
        if not isinstance(row, Mapping):
            raise CycleSeedArchiveError("cycle_seed_archive_score_invalid")
        task_digest = row.get("task_digest")
        if (not isinstance(task_digest, str) or task_digest in scores_by_task
                or task_digest not in task_entries):
            raise CycleSeedArchiveError("cycle_seed_archive_score_invalid")
        scores_by_task[task_digest] = row
    if set(scores_by_task) != set(task_entries):
        raise CycleSeedArchiveError("cycle_seed_archive_score_roster_invalid")

    qualified = []
    source_artifacts = {protocol_digest, _digest(seed_cohort),
        seed_close_receipt["close_digest"]}
    for task_digest, entry in task_entries.items():
        task = entry["task"]
        packet = runner_packets[task_digest]
        row = scores_by_task[task_digest]
        response = packet.get("program_response") if isinstance(packet,
            Mapping) else None
        score = row.get("score")
        if (not isinstance(response, Mapping)
                or packet.get("schema_version")
                    != "sentientos.boolean_procedure_cycle_runner_output:v4"
                or packet.get("action") != "retained_candidate"
                or packet.get("arm_condition") != "no-library-no-history"
                or packet.get("task_digest") != task_digest
                or packet.get("status") != "qualified"
                or packet.get("source_skill_id") is not None
                or packet.get("source_skill_digest") is not None
                or packet.get("library_inventory_digest") is not None
                or not isinstance(score, Mapping)
                or not verify_boolean_procedure_score_attestation(
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, public_key=oracle_public_key,
                    score=score, attestation=row.get("attestation"))):
            raise CycleSeedArchiveError("cycle_seed_archive_candidate_binding_invalid")
        try:
            qualification = score_boolean_procedure_cycle_qualification(
                task=task, response=response)
        except (TypeError, ValueError) as exc:
            raise CycleSeedArchiveError(
                "cycle_seed_archive_qualification_replay_failed") from exc
        if (qualification.get("candidate_qualified") is not True
                or qualification.get("task_digest") != task_digest
                or qualification.get("response_digest") != row.get(
                    "response_digest")
                or qualification.get("score_digest") != row.get(
                    "qualification_score_digest")
                or score.get("candidate_qualified") is not True
                or score.get("task_digest") != task_digest
                or score.get("response_digest") != row.get("response_digest")
                or score.get("candidate_program_digest")
                    != qualification.get("candidate_program_digest")):
            raise CycleSeedArchiveError("cycle_seed_archive_qualification_mismatch")
        program = response.get("candidate_program")
        context = task["recurrence_context_id"]
        rows_by_role = {role: [probe for probe in task["probe_rows"]
            if probe["role"] == role]
            for role in ("acquisition", "qualification")}
        acquisition = [{"input": probe["input"],
            "expected_output": _reference_answer(task, probe["input"]),
            "recurrence_context_id": context}
            for probe in rows_by_role["acquisition"]]
        validation = [{"input": probe["input"],
            "expected_output": _reference_answer(task, probe["input"]),
            "recurrence_context_id": context}
            for probe in rows_by_role["qualification"]]
        if (not isinstance(program, list) or len(acquisition) < 2
                or len(validation) < 2):
            raise CycleSeedArchiveError("cycle_seed_archive_examples_invalid")
        score_digest = score.get("score_digest")
        source_artifacts.add(score_digest)
        skill = build_experimental_procedure(
            skill_id=f"seed-{entry['seed_task_index']:02d}-{task_digest[-12:]}",
            task_family_id=task["task_family_id"], input_type="text",
            output_type="boolean", program=program,
            source_bindings=[{"source_id":
                f"seed-score-{entry['seed_task_index']:02d}",
                "source_digest": score_digest}],
            recurrence_context_id=context)
        receipt = validate_experimental_procedure(skill=skill,
            acquisition_examples=acquisition,
            validation_examples=validation)
        qualified.append(build_target_validated_procedure_from_skill(
            skill=skill, validation_receipt=receipt,
            skill_id=f"seed-qualified-{entry['seed_task_index']:02d}-"
                f"{task_digest[-12:]}"))

    return build_experimental_procedure_archive(
        archive_id="cycle-seed-" + seed_cohort["seed_cohort_id"],
        procedures=qualified, source_protocol_digest=protocol_digest,
        source_artifact_digests=sorted(source_artifacts))


def prepare_cycle_seed_archive(*, oracle_public_key_hex: str) -> dict[str, Any]:
    """Verify the sealed seed close and publish its immutable private archive."""
    import os
    import pwd

    if os.name != "posix" or os.geteuid() != pwd.getpwnam(CUSTODIAN).pw_uid:
        raise CycleSeedArchiveError("cycle_seed_archive_custodian_required")
    if (not isinstance(oracle_public_key_hex, str)
            or re.fullmatch(r"[0-9a-f]{64}", oracle_public_key_hex) is None):
        raise CycleSeedArchiveError("cycle_seed_archive_public_key_invalid")
    public_key = bytes.fromhex(oracle_public_key_hex)
    _check_directory(path=PRIVATE, owner=CUSTODIAN, group=SEALED_GROUP,
        mode=0o750)
    _check_directory(path=SCORES, owner=ORACLE, group=SEALED_GROUP,
        mode=0o2770)
    seed_cohort = _read_json(path=SEED_COHORT_PATH, owner=CUSTODIAN,
        group=SEALED_GROUP, mode=0o640)
    freeze = _read_json(path=FREEZE_PATH, owner=CUSTODIAN,
        group=SEALED_GROUP, mode=0o440)
    close_request = _read_json(path=SEED_CLOSE_REQUEST_PATH, owner=CUSTODIAN,
        group=SEALED_GROUP, mode=0o440)
    close_receipt = _read_json(path=SEED_CLOSE_RESULT_PATH, owner=ORACLE,
        group=SEALED_GROUP, mode=0o640)
    from tools.score_boolean_procedure_cycle_packets import _check_source_freeze

    _check_source_freeze(freeze=freeze,
        source_seed_cohort=seed_cohort, request=close_request)
    responses = close_request.get("responses")
    task_digests = {boolean_procedure_task_digest(task=row["task"])
        for row in seed_cohort["tasks"]}
    if (not isinstance(responses, Mapping) or set(responses) != task_digests
            or close_request.get("action") != "source_seed_close"):
        raise CycleSeedArchiveError("cycle_seed_archive_close_request_invalid")
    packets = {task_digest: _read_runner_response(
        arm_condition="no-library-no-history", response_name=response_name)
        for task_digest, response_name in responses.items()}
    archive = build_cycle_seed_procedure_archive(
        seed_cohort=seed_cohort, seed_close_receipt=close_receipt,
        runner_packets=packets,
        protocol_digest=freeze["protocol_digest"],
        scorer_software_digest=freeze["scorer_software_digest"],
        signing_key_id=freeze["signing_key_id"], oracle_public_key=public_key)
    persisted = persist_experimental_procedure_archive(
        path=SOURCE_ARCHIVE_PATH, archive=archive)
    import grp

    _set_private_archive_access(SOURCE_ARCHIVE_PATH,
        sealed_gid=grp.getgrnam(SEALED_GROUP).gr_gid)
    return {"status": "scored_cycle_seed_archive_published",
        "archive_digest": archive["archive_digest"],
        "procedure_count": len(archive["procedures"]),
        "input_type": "text", "output_type": "boolean",
        "source_close_digest": close_receipt["close_digest"],
        "archive_file_created": persisted["file_created"],
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "resident_writeback_performed": False, "authority": False}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--oracle-public-key-hex", required=True)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(prepare_cycle_seed_archive(
            oracle_public_key_hex=args.oracle_public_key_hex),
            sort_keys=True, separators=(",", ":")))
        return 0
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
