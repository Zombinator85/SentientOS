"""Oracle-side scoring packets for the isolated Boolean cycle runner.

This process runs only as ``sentient-oracle`` in the provisioned WSL layout.
Runner identities can submit candidate responses but cannot read this process,
its private roster, score packets, or signing key. Qualification requests never
evaluate held-out rows. Generation-close requests use the scorer's complete
matched qualification barrier before any held-out result is emitted.
"""
from __future__ import annotations

import argparse
import base64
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

from tools.score_boolean_procedure_cycle_independent import (
    CYCLE_CONDITIONS,
    PROGRAM_RESPONSE_SCHEMA,
    BooleanProcedureScoreError,
    boolean_procedure_task_digest,
    close_boolean_procedure_cycle_generation,
    close_boolean_procedure_cycle_seed_cohort,
    create_boolean_procedure_score_attestation,
    release_boolean_procedure_acquisition_examples,
    score_boolean_procedure_cycle_program,
    score_boolean_procedure_cycle_qualification,
)
from tools.boolean_procedure_cycle_strategy_policy import (
    SEED_POLICY_SCHEMA,
    create_cycle_strategy_policy_attestation,
    verify_cycle_strategy_policy,
    verify_cycle_strategy_policy_attestation,
)
from tools.search_boolean_procedure_cycle_candidates import (
    verify_cycle_search_event_payload,
)
from tools.prepare_cognition_cycle_cohort import (
    audit_cycle_seed_cohort,
    cycle_task_profile_digest,
)


ROOT = Path("/var/lib/sentient-cycle")
PRIVATE = ROOT / "private"
RESPONSES = ROOT / "responses"
SCORES = ROOT / "scores"
COHORT_PATH = PRIVATE / "cohort.json"
SEED_COHORT_PATH = PRIVATE / "seed-cohort.json"
FREEZE_PATH = PRIVATE / "cycle-freeze.json"
SIGNING_KEY_PATH = SCORES / "oracle-ed25519.pem"
CUSTODIAN = "sentient-custodian"
ORACLE = "sentient-oracle"
SEALED_GROUP = "sentient-cycle-sealed"

REQUEST_SCHEMA = "sentientos.boolean_procedure_cycle_oracle_request:v1"
PACKET_SCHEMA = "sentientos.boolean_procedure_cycle_oracle_packet:v1"
CLOSE_ATTESTATION_SCHEMA = (
    "sentientos.boolean_procedure_cycle_close_attestation:v1")
FREEZE_SCHEMA = "sentientos.boolean_procedure_cycle_freeze:v3"
RUNNER_OUTPUT_SCHEMA = "sentientos.boolean_procedure_cycle_runner_output:v4"
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_NAME = re.compile(r"cycle-score-[A-Za-z0-9_.-]{1,120}\.json\Z")
_RESPONSE_NAME = re.compile(r"[A-Za-z0-9_.-]{1,180}\.response\.json\Z")
_ARM_SLUGS = {
    "no-library-no-history": "nolib-none",
    "library-no-history": "lib-none",
    "no-library-static-history": "nolib-static",
    "library-static-history": "lib-static",
    "no-library-cumulative-history": "nolib-cum",
    "library-cumulative-history": "lib-cum",
    "ordinary-exposure": "exposure",
}
_SCORER_FILES = (
    "tools/boolean_procedure_cycle_strategy_policy.py",
    "tools/score_boolean_procedure_cycle_packets.py",
    "tools/score_boolean_procedure_cycle_independent.py",
)
_IMPLEMENTATION_FILES = tuple(dict.fromkeys((*_SCORER_FILES,
    "tools/prepare_cognition_cycle_cohort.py",
    "tools/prepare_cognition_cycle_frozen_cohorts.py",
    "tools/run_boolean_procedure_cycle_acquisition.py",
    "tools/search_boolean_procedure_cycle_candidates.py",
    "tools/boolean_procedure_cycle_library.py",
    "tools/cognition_cycle_runner_process.py",
    "sentientos/experimental_procedural_skill_archive.py",
    "sentientos/experimental_procedural_skill.py",
    "work/acquisition_strategy_history_ablation.py",
    "work/strategy_feedback_trace_contract.py",
    "work/cumulative_strategy_history_cycle.py",
    "sentientos/durable_learning_cost_ledger.py",
    "tools/provision_cognition_cycle_os_boundary.py",
    "tools/preflight_cognition_cycle_os_boundary.py")))


class CycleOraclePacketError(ValueError):
    """A scorer packet, freeze, or OS custody binding is invalid."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _bytes_digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def current_implementation_file_digests() -> dict[str, str]:
    """Pin every current cycle runner, selector, archive, scorer, and reducer."""
    repo_root = Path(__file__).resolve(strict=True).parent.parent
    observed = {}
    for relative in _IMPLEMENTATION_FILES:
        try:
            observed[relative] = _bytes_digest(
                (repo_root / relative).read_bytes())
        except OSError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_implementation_unavailable") from exc
    return observed


def current_scorer_software_digest() -> str:
    """Return the separate digest used to bind oracle score attestations."""
    files = current_implementation_file_digests()
    return _digest({relative: files[relative] for relative in _SCORER_FILES})


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _find_task(*, cohort: Mapping[str, Any], generation_index: int,
        arm_condition: str, task_digest: str) -> dict[str, Any]:
    if (type(generation_index) is not int or generation_index < 0
            or not isinstance(arm_condition, str)
            or arm_condition not in CYCLE_CONDITIONS
            or not _valid_digest(task_digest)):
        raise CycleOraclePacketError("cycle_oracle_task_scope_invalid")
    generations = cohort.get("generations")
    if (not isinstance(generations, list)
            or generation_index >= len(generations)):
        raise CycleOraclePacketError("cycle_oracle_generation_scope_invalid")
    generation = generations[generation_index]
    tasks_by_condition = generation.get("tasks_by_condition")
    if (not isinstance(tasks_by_condition, Mapping)
            or arm_condition not in tasks_by_condition
            or not isinstance(tasks_by_condition[arm_condition], list)):
        raise CycleOraclePacketError("cycle_oracle_task_scope_invalid")
    matches = [dict(task) for task in tasks_by_condition[arm_condition]
        if isinstance(task, Mapping)
        and boolean_procedure_task_digest(task=task) == task_digest]
    if len(matches) != 1:
        raise CycleOraclePacketError("cycle_oracle_task_scope_invalid")
    return matches[0]


def _runner_program_response(*, packet: Mapping[str, Any], action: str,
        arm_condition: str, task_digest: str,
        task: Mapping[str, Any]) -> dict[str, Any]:
    common = {"schema_version", "action", "arm_condition", "task_digest",
        "strategy_policy_digest", "source_skill_id", "source_skill_digest",
        "library_inventory_digest", "state_digest", "status",
        "program_response", "search_event_payload"}
    if action == "propose":
        expected = common | {"history_policy", "history_source_ids",
            "selection_digest", "strategy_order", "search_work",
            "search_call_work"}
        expected_status = "proposal_pending"
    else:
        expected = common | {"search_work"}
        expected_status = "qualified"
    if (not isinstance(packet, Mapping) or set(packet) != expected
            or packet.get("schema_version") != RUNNER_OUTPUT_SCHEMA
            or packet.get("action") != action
            or packet.get("arm_condition") != arm_condition
            or packet.get("task_digest") != task_digest
            or packet.get("status") != expected_status
            or not _valid_digest(packet.get("strategy_policy_digest"))
            or not _valid_digest(packet.get("state_digest"))
            or (packet.get("source_skill_digest") is not None
                and not _valid_digest(packet.get("source_skill_digest")))
            or (packet.get("library_inventory_digest") is not None
                and not _valid_digest(packet.get("library_inventory_digest")))):
        raise CycleOraclePacketError("cycle_oracle_runner_packet_invalid")
    if action != "propose":
        work = packet["search_work"]
        if (not isinstance(work, Mapping)
                or set(work) != {"search_calls",
                    "candidate_programs_enumerated", "candidate_evaluations",
                    "candidate_example_evaluations", "library_candidates_scanned",
                    "library_candidates_proposed"}
                or any(type(value) is not int or value < 0
                    for value in work.values())):
            raise CycleOraclePacketError("cycle_oracle_runner_packet_invalid")
    response = packet.get("program_response")
    if (not isinstance(response, Mapping)
            or set(response) != {"schema_version", "task_digest", "status",
                "candidate_program"}
            or response.get("schema_version") != PROGRAM_RESPONSE_SCHEMA
            or response.get("task_digest") != task_digest
            or response.get("status") != "candidate"
            or not isinstance(response.get("candidate_program"), list)):
        raise CycleOraclePacketError("cycle_oracle_program_response_invalid")
    if action == "propose":
        acquisition_release = release_boolean_procedure_acquisition_examples(
            task=task)
        try:
            event_payload = verify_cycle_search_event_payload(
                payload=packet["search_event_payload"],
                task_digest=task_digest,
                acquisition_release_digest=acquisition_release[
                    "release_digest"],
                strategy_policy_digest=packet["strategy_policy_digest"],
                support_example_count=len(acquisition_release["examples"]))
        except ValueError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_runner_event_capture_invalid") from exc
        work = packet.get("search_call_work")
        if (not isinstance(work, Mapping)
                or set(work) != {"candidate_programs_enumerated",
                    "candidate_evaluations", "candidate_example_evaluations"}
                or any(type(value) is not int or value < 0
                    for value in work.values())
                or work["candidate_evaluations"]
                    > work["candidate_programs_enumerated"]
                or event_payload["candidate_evaluations"]
                    != work["candidate_evaluations"]
                or event_payload["candidate_example_evaluations"]
                    != work["candidate_example_evaluations"]):
            raise CycleOraclePacketError(
                "cycle_oracle_runner_event_capture_mismatch")
        if (work["candidate_evaluations"] > 0
                and event_payload["last_candidate_digest"] != _digest(
                    response["candidate_program"])):
            raise CycleOraclePacketError(
                "cycle_oracle_runner_event_capture_mismatch")
    elif packet["search_event_payload"] is not None:
        raise CycleOraclePacketError("cycle_oracle_runner_event_capture_mismatch")
    return dict(response)


def _verify_policy_binding(*, policy: Mapping[str, Any],
        policy_attestation: Mapping[str, Any], runner_packet: Mapping[str, Any],
        arm_condition: str, task_digest: str, task: Mapping[str, Any],
        generation_index: int,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes) -> dict[str, Any]:
    try:
        checked = verify_cycle_strategy_policy(policy=policy)
    except ValueError as exc:
        raise CycleOraclePacketError("cycle_oracle_policy_invalid") from exc
    if (checked["arm_condition"] != arm_condition
            or checked["task_digest"] != task_digest
            or checked["task_profile_digest"]
                != cycle_task_profile_digest(task=task)
            or checked["generation_index"] != generation_index
            or checked["policy_digest"]
                != runner_packet.get("strategy_policy_digest")
            or (runner_packet.get("action") == "propose"
                and (runner_packet.get("history_policy")
                        != checked["history_policy"]
                    or runner_packet.get("history_source_ids")
                        != checked["history_source_ids"]
                    or runner_packet.get("selection_digest")
                        != checked["selection_digest"]
                    or runner_packet.get("strategy_order")
                        != checked["strategy_order"]))
            or not verify_cycle_strategy_policy_attestation(
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key,
                policy=checked, attestation=policy_attestation)):
        raise CycleOraclePacketError("cycle_oracle_policy_binding_invalid")
    return checked


def score_qualification_packet(*, cohort: Mapping[str, Any],
        generation_index: int, arm_condition: str, task_digest: str,
        runner_packet: Mapping[str, Any], strategy_policy: Mapping[str, Any],
        strategy_policy_attestation: Mapping[str, Any], protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        public_key: bytes, signer: Any,
        seed_task_index: int | None = None) -> dict[str, Any]:
    """Produce signed qualification-only feedback for one runner response."""
    cohort_digest = _digest(cohort)
    if seed_task_index is None:
        task = _find_task(cohort=cohort, generation_index=generation_index,
            arm_condition=arm_condition, task_digest=task_digest)
    else:
        entries = cohort.get("tasks")
        if (type(seed_task_index) is not int
                or not isinstance(entries, list)
                or not 0 <= seed_task_index < len(entries)):
            raise CycleOraclePacketError("cycle_oracle_seed_task_scope_invalid")
        entry = entries[seed_task_index]
        if (not isinstance(entry, Mapping)
                or entry.get("seed_task_index") != seed_task_index
                or entry.get("generation_index") != generation_index
                or not isinstance(entry.get("task"), Mapping)
                or boolean_procedure_task_digest(task=entry["task"])
                    != task_digest):
            raise CycleOraclePacketError("cycle_oracle_seed_task_scope_invalid")
        task = dict(entry["task"])
    response = _runner_program_response(packet=runner_packet, action="propose",
        arm_condition=arm_condition, task_digest=task_digest, task=task)
    checked_policy = _verify_policy_binding(policy=strategy_policy,
        policy_attestation=strategy_policy_attestation,
        runner_packet=runner_packet, arm_condition=arm_condition,
        task_digest=task_digest, task=task,
        generation_index=generation_index,
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, public_key=public_key)
    score = score_boolean_procedure_cycle_qualification(task=task,
        response=response)
    attestation = create_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, score=score, signer=signer)
    semantic = {
        "schema_version": PACKET_SCHEMA,
        "action": "qualification_feedback",
        "cohort_digest": cohort_digest,
        "generation_index": generation_index,
        "arm_condition": arm_condition,
        "task_digest": task_digest,
        "strategy_policy_digest": checked_policy["policy_digest"],
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "score": score,
        "attestation": attestation,
        "answer_values_revealed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "packet_digest": _digest(semantic)}


def _close_attestation(*, close_receipt: Mapping[str, Any],
        cohort_digest: str, protocol_digest: str,
        scorer_software_digest: str, signing_key_id: str,
        signer: Any) -> dict[str, Any]:
    payload = {
        "schema_version": CLOSE_ATTESTATION_SCHEMA,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "cohort_digest": cohort_digest,
        "generation_index": close_receipt["generation_index"],
        "close_digest": close_receipt["close_digest"],
        "all_candidates_qualified_before_heldout_scoring": True,
        "authority": False,
    }
    try:
        signature = signer(_canonical(payload))
    except Exception as exc:
        raise CycleOraclePacketError("cycle_oracle_close_signing_failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise CycleOraclePacketError("cycle_oracle_close_signing_failed")
    return {**payload, "signature": base64.urlsafe_b64encode(signature)
        .decode("ascii").rstrip("=")}


def close_generation_packet(*, cohort: Mapping[str, Any],
        generation_index: int,
        runner_packets: Mapping[str, Mapping[str, Mapping[str, Any]]],
        policy_bindings: Mapping[str, Mapping[str, Mapping[str, Any]]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes, signer: Any) -> dict[str, Any]:
    """Close a complete matched generation and emit signed final scores.

    No final score packet is constructed until the scorer's batch close
    function has qualified every arm/task response. A single abstention,
    malformed response, or unqualified candidate aborts the operation.
    """
    if not _valid_digest(protocol_digest) or not _valid_digest(
            scorer_software_digest):
        raise CycleOraclePacketError("cycle_oracle_protocol_pin_invalid")
    generations = cohort.get("generations")
    if (not isinstance(generations, list)
            or type(generation_index) is not int
            or not 0 <= generation_index < len(generations)):
        raise CycleOraclePacketError("cycle_oracle_generation_scope_invalid")
    expected_conditions = set(CYCLE_CONDITIONS)
    generation = generations[generation_index]
    tasks_by_condition = generation.get("tasks_by_condition")
    if (set(runner_packets) != expected_conditions
            or set(policy_bindings) != expected_conditions
            or not isinstance(tasks_by_condition, Mapping)
            or set(tasks_by_condition) != expected_conditions):
        raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
    accepted: dict[str, dict[str, dict[str, Any]]] = {}
    for condition in CYCLE_CONDITIONS:
        tasks = tasks_by_condition[condition]
        packets = runner_packets[condition]
        condition_policies = policy_bindings[condition]
        if (not isinstance(tasks, list) or not isinstance(packets, Mapping)):
            raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
        expected_digests = {boolean_procedure_task_digest(task=task)
            for task in tasks}
        if (set(packets) != expected_digests
                or not isinstance(condition_policies, Mapping)
                or set(condition_policies) != expected_digests):
            raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
        accepted[condition] = {}
        for task_digest in expected_digests:
            runner_packet = packets[task_digest]
            binding = condition_policies[task_digest]
            if (not isinstance(binding, Mapping)
                    or set(binding) != {"policy", "attestation"}):
                raise CycleOraclePacketError(
                    "cycle_oracle_policy_binding_invalid")
            _verify_policy_binding(
                policy=binding["policy"],
                policy_attestation=binding["attestation"],
                runner_packet=runner_packet,
                arm_condition=condition, task_digest=task_digest,
                task=_find_task(cohort=cohort,
                    generation_index=generation_index,
                    arm_condition=condition, task_digest=task_digest),
                generation_index=generation_index,
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=public_key)
            accepted[condition][task_digest] = _runner_program_response(
                packet=runner_packet, action="retained_candidate",
                arm_condition=condition, task_digest=task_digest,
                task=_find_task(cohort=cohort,
                    generation_index=generation_index,
                    arm_condition=condition, task_digest=task_digest))

    close = close_boolean_procedure_cycle_generation(cohort=cohort,
        generation_index=generation_index, accepted_responses=accepted)
    cohort_digest = _digest(cohort)
    final_packets: dict[str, dict[str, dict[str, Any]]] = {}
    for condition in CYCLE_CONDITIONS:
        final_packets[condition] = {}
        for task_digest, response in accepted[condition].items():
            task = _find_task(cohort=cohort,
                generation_index=generation_index,
                arm_condition=condition, task_digest=task_digest)
            score = score_boolean_procedure_cycle_program(
                task=task, response=response)
            attestation = create_boolean_procedure_score_attestation(
                protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, score=score, signer=signer)
            final_packets[condition][task_digest] = {
                "score": score, "attestation": attestation,
            }
    close_attestation = _close_attestation(close_receipt=close,
        cohort_digest=cohort_digest, protocol_digest=protocol_digest,
        scorer_software_digest=scorer_software_digest,
        signing_key_id=signing_key_id, signer=signer)
    semantic = {
        "schema_version": PACKET_SCHEMA,
        "action": "generation_close",
        "cohort_digest": cohort_digest,
        "generation_index": generation_index,
        "protocol_digest": protocol_digest,
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "close_receipt": close,
        "close_attestation": close_attestation,
        "final_score_packets": final_packets,
        "answer_values_revealed": False,
        "authority": False,
    }
    return {**semantic, "packet_digest": _digest(semantic)}


def verify_generation_close_attestation(*, attestation: Mapping[str, Any],
        close_receipt: Mapping[str, Any], cohort_digest: str,
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, public_key: bytes) -> bool:
    """Verify the signed matched-generation closure and held-out barrier."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PublicKey,
        )
        close_fields = {"schema_version", "cohort_id", "cycle_design_digest",
            "roster_digest", "generation_index", "generation_id",
            "condition_task_counts", "condition_scores",
            "all_candidates_qualified_before_heldout_scoring",
            "heldout_scoring_complete", "answer_values_recorded",
            "answer_values_revealed", "authority", "close_digest"}
        if (not isinstance(close_receipt, Mapping)
                or set(close_receipt) != close_fields
                or close_receipt.get("schema_version") !=
                    "sentientos.boolean_procedure_cycle_generation_close:v1"
                or not isinstance(close_receipt.get("cohort_id"), str)
                or not _valid_digest(close_receipt.get("cycle_design_digest"))
                or not _valid_digest(close_receipt.get("roster_digest"))
                or type(close_receipt.get("generation_index")) is not int
                or not 0 <= close_receipt["generation_index"] < 3
                or not isinstance(close_receipt.get("generation_id"), str)
                or close_receipt.get(
                    "all_candidates_qualified_before_heldout_scoring") is not True
                or close_receipt.get("heldout_scoring_complete") is not True
                or close_receipt.get("answer_values_recorded") is not False
                or close_receipt.get("answer_values_revealed") is not False
                or close_receipt.get("authority") is not False
                or not _valid_digest(close_receipt.get("close_digest"))):
            return False
        semantic_close = {key: value for key, value in close_receipt.items()
            if key != "close_digest"}
        if close_receipt["close_digest"] != _digest(semantic_close):
            return False
        counts = close_receipt.get("condition_task_counts")
        condition_scores = close_receipt.get("condition_scores")
        if (not isinstance(counts, Mapping)
                or set(counts) != set(CYCLE_CONDITIONS)
                or any(type(counts[item]) is not int or counts[item] < 1
                    for item in CYCLE_CONDITIONS)
                or not isinstance(condition_scores, Mapping)
                or set(condition_scores) != set(CYCLE_CONDITIONS)):
            return False
        score_fields = {"task_digest", "response_digest",
            "qualification_score_digest", "final_score_digest",
            "heldout_accuracy_numerator", "heldout_accuracy_denominator",
            "outcomes_by_role"}
        for condition in CYCLE_CONDITIONS:
            rows = condition_scores[condition]
            if not isinstance(rows, list) or len(rows) != counts[condition]:
                return False
            for row in rows:
                if (not isinstance(row, Mapping) or set(row) != score_fields
                        or any(not _valid_digest(row.get(name)) for name in (
                            "task_digest", "response_digest",
                            "qualification_score_digest", "final_score_digest"))
                        or type(row.get("heldout_accuracy_numerator")) is not int
                        or type(row.get("heldout_accuracy_denominator")) is not int
                        or row["heldout_accuracy_denominator"] < 1
                        or not 0 <= row["heldout_accuracy_numerator"]
                            <= row["heldout_accuracy_denominator"]
                        or not isinstance(row.get("outcomes_by_role"), Mapping)):
                    return False
        expected = {
            "schema_version": CLOSE_ATTESTATION_SCHEMA,
            "protocol_digest": protocol_digest,
            "scorer_software_digest": scorer_software_digest,
            "signing_key_id": signing_key_id,
            "cohort_digest": cohort_digest,
            "generation_index": close_receipt["generation_index"],
            "close_digest": close_receipt["close_digest"],
            "all_candidates_qualified_before_heldout_scoring": True,
            "authority": False,
        }
        if (not isinstance(attestation, Mapping)
                or set(attestation) != set(expected) | {"signature"}
                or any(attestation.get(key) != value
                    for key, value in expected.items())
                or not isinstance(public_key, bytes) or len(public_key) != 32
                or not isinstance(attestation.get("signature"), str)
                or re.fullmatch(r"[A-Za-z0-9_-]{86}",
                    attestation["signature"]) is None):
            return False
        signature = base64.b64decode(attestation["signature"] + "==",
            altchars=b"-_", validate=True)
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, _canonical(expected))
        return True
    except Exception:
        return False


def _check_regular_file(*, path: Path, owner: str, group: str,
        mode: int) -> None:
    import grp
    import pwd

    try:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode)
                or info.st_uid != pwd.getpwnam(owner).pw_uid
                or info.st_gid != grp.getgrnam(group).gr_gid
                or stat.S_IMODE(info.st_mode) != mode
                or path.resolve(strict=True) != path.absolute()):
            raise CycleOraclePacketError("cycle_oracle_file_permissions_invalid")
    except CycleOraclePacketError:
        raise
    except (OSError, KeyError) as exc:
        raise CycleOraclePacketError("cycle_oracle_file_unavailable") from exc


def _check_directory(*, path: Path, owner: str, group: str,
        mode: int) -> None:
    import grp
    import pwd

    try:
        info = path.lstat()
        if (not stat.S_ISDIR(info.st_mode)
                or info.st_uid != pwd.getpwnam(owner).pw_uid
                or info.st_gid != grp.getgrnam(group).gr_gid
                or stat.S_IMODE(info.st_mode) != mode
                or path.resolve(strict=True) != path.absolute()):
            raise CycleOraclePacketError(
                "cycle_oracle_directory_permissions_invalid")
    except CycleOraclePacketError:
        raise
    except (OSError, KeyError) as exc:
        raise CycleOraclePacketError("cycle_oracle_directory_unavailable") from exc


def _read_json(*, path: Path, owner: str, group: str,
        mode: int) -> dict[str, Any]:
    import grp
    import pwd

    descriptor = None

    def unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate_json_field")
            result[key] = value
        return result

    def reject_constant(value: str) -> None:
        raise ValueError("nonfinite_json_number")

    try:
        flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(
            os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        info = os.fstat(descriptor)
        if (not stat.S_ISREG(info.st_mode)
                or info.st_uid != pwd.getpwnam(owner).pw_uid
                or info.st_gid != grp.getgrnam(group).gr_gid
                or stat.S_IMODE(info.st_mode) != mode
                or info.st_size > 32 * 1024 * 1024):
            raise CycleOraclePacketError(
                "cycle_oracle_file_permissions_invalid")
        with os.fdopen(descriptor, "rb") as handle:
            descriptor = None
            value = json.loads(handle.read().decode("utf-8"),
                object_pairs_hook=unique_object, parse_constant=reject_constant)
    except CycleOraclePacketError:
        raise
    except (OSError, UnicodeError, ValueError, RecursionError, KeyError) as exc:
        raise CycleOraclePacketError("cycle_oracle_json_invalid") from exc
    finally:
        if descriptor is not None:
            os.close(descriptor)
    if not isinstance(value, Mapping):
        raise CycleOraclePacketError("cycle_oracle_json_invalid")
    return dict(value)


def _key_identity(*, key_path: Path) -> tuple[Any, bytes, str]:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
    )

    _check_regular_file(path=key_path, owner=ORACLE, group=SEALED_GROUP,
        mode=0o600)
    try:
        key = serialization.load_pem_private_key(key_path.read_bytes(),
            password=None)
    except (OSError, ValueError, TypeError) as exc:
        raise CycleOraclePacketError("cycle_oracle_signing_key_invalid") from exc
    if not isinstance(key, Ed25519PrivateKey):
        raise CycleOraclePacketError("cycle_oracle_signing_key_invalid")
    public = key.public_key().public_bytes(serialization.Encoding.Raw,
        serialization.PublicFormat.Raw)
    key_id = "cycle-oracle-" + hashlib.sha256(public).hexdigest()[:16]
    return key, public, key_id


def _show_key() -> dict[str, Any]:
    """Return the provisioned oracle identity without exposing its secret."""
    _, public, key_id = _key_identity(key_path=SIGNING_KEY_PATH)
    return {"signing_key_id": key_id, "oracle_public_key_hex": public.hex(),
        "authority": False}


def _response_path(*, arm_condition: str, response_name: str) -> Path:
    if (arm_condition not in _ARM_SLUGS
            or not isinstance(response_name, str)
            or _RESPONSE_NAME.fullmatch(response_name) is None):
        raise CycleOraclePacketError("cycle_oracle_response_name_invalid")
    return RESPONSES / _ARM_SLUGS[arm_condition] / response_name


def _read_runner_response(*, arm_condition: str,
        response_name: str) -> dict[str, Any]:
    path = _response_path(arm_condition=arm_condition,
        response_name=response_name)
    _check_directory(path=path.parent,
        owner=f"sc-runner-{_ARM_SLUGS[arm_condition]}",
        group=f"sc-out-{_ARM_SLUGS[arm_condition]}", mode=0o2770)
    return _read_json(path=path, owner=f"sc-runner-{_ARM_SLUGS[arm_condition]}",
        group=f"sc-out-{_ARM_SLUGS[arm_condition]}", mode=0o640)


def _atomic_publish(*, path: Path, payload: Mapping[str, Any]) -> str:
    import grp

    encoded = _canonical(payload)
    digest = _bytes_digest(encoded)
    if path.exists():
        existing = _read_json(path=path, owner=ORACLE, group=SEALED_GROUP,
            mode=0o640)
        if _canonical(existing) != encoded:
            raise CycleOraclePacketError("cycle_oracle_packet_collision")
        return digest
    temporary = path.parent / ("." + path.name + "." + secrets.token_hex(8))
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchown(descriptor, os.geteuid(), grp.getgrnam(SEALED_GROUP).gr_gid)
        os.fchmod(descriptor, 0o640)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            existing = _read_json(path=path, owner=ORACLE,
                group=SEALED_GROUP, mode=0o640)
            if _canonical(existing) != encoded:
                raise CycleOraclePacketError("cycle_oracle_packet_collision")
        _check_regular_file(path=path, owner=ORACLE, group=SEALED_GROUP,
            mode=0o640)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    return digest


def _check_freeze(*, freeze: Mapping[str, Any], cohort: Mapping[str, Any],
        seed_cohort: Mapping[str, Any], request: Mapping[str, Any]) -> None:
    fields = {"schema_version", "cohort_digest", "seed_cohort_digest",
        "protocol_digest",
        "scorer_software_digest", "signing_key_id",
        "implementation_file_digests", "authority"}
    files = freeze.get("implementation_file_digests")
    if (set(freeze) != fields or freeze.get("schema_version") != FREEZE_SCHEMA
            or freeze.get("cohort_digest") != _digest(cohort)
            or freeze.get("seed_cohort_digest") != _digest(seed_cohort)
            or request.get("seed_cohort_digest") != _digest(seed_cohort)
            or freeze.get("protocol_digest") != request.get("protocol_digest")
            or freeze.get("scorer_software_digest")
                != request.get("scorer_software_digest")
            or freeze.get("signing_key_id") != request.get("signing_key_id")
            or freeze.get("authority") is not False
            or not isinstance(files, Mapping)
            or set(files) != set(_IMPLEMENTATION_FILES)):
        raise CycleOraclePacketError("cycle_oracle_freeze_binding_invalid")
    try:
        audit_cycle_seed_cohort(cohort=seed_cohort)
    except BooleanProcedureScoreError as exc:
        raise CycleOraclePacketError(
            "cycle_oracle_seed_roster_invalid") from exc
    observed = current_implementation_file_digests()
    scorer_digest = _digest({relative: observed[relative]
        for relative in _SCORER_FILES})
    if (dict(files) != observed
            or scorer_digest != request["scorer_software_digest"]):
        raise CycleOraclePacketError("cycle_oracle_implementation_pin_mismatch")


def _process_request(*, request: Mapping[str, Any],
        cohort: Mapping[str, Any], seed_cohort: Mapping[str, Any],
        key: Any, public_key: bytes,
        key_id: str) -> dict[str, Any]:
    common = {"schema_version", "action", "cohort_digest",
        "seed_cohort_digest",
        "protocol_digest", "scorer_software_digest", "signing_key_id"}
    if (not isinstance(request, Mapping)
            or request.get("schema_version") != REQUEST_SCHEMA
            or request.get("cohort_digest") != _digest(cohort)
            or request.get("seed_cohort_digest") != _digest(seed_cohort)
            or not _valid_digest(request.get("protocol_digest"))
            or not _valid_digest(request.get("scorer_software_digest"))
            or request.get("signing_key_id") != key_id):
        raise CycleOraclePacketError("cycle_oracle_request_invalid")
    if request.get("action") == "qualification":
        expected = common | {"generation_index", "arm_condition", "task_digest", "response_name",
            "strategy_policy", "strategy_policy_attestation"}
        if set(request) != expected:
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        runner_packet = _read_runner_response(
            arm_condition=request["arm_condition"],
            response_name=request["response_name"])
        packet = score_qualification_packet(cohort=cohort,
            generation_index=request["generation_index"],
            arm_condition=request["arm_condition"],
            task_digest=request["task_digest"], runner_packet=runner_packet,
            strategy_policy=request["strategy_policy"],
            strategy_policy_attestation=request[
                "strategy_policy_attestation"],
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, public_key=public_key, signer=key.sign)
        return {**packet, "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "policy_attestation":
        expected = common | {"generation_index", "strategy_policy"}
        if set(request) != expected:
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        policy = request["strategy_policy"]
        try:
            checked = verify_cycle_strategy_policy(policy=policy)
        except ValueError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_policy_invalid") from exc
        if (checked["history_policy"] not in {"none", "ordinary_exposure"}
                or checked["generation_index"] != request["generation_index"]):
            # History-selected policy attestations need oracle-side replay of
            # their protected evidence bundle. A caller-supplied selection
            # record is not sufficient evidence.
            raise CycleOraclePacketError(
                "cycle_oracle_policy_history_reverification_required")
        task = _find_task(cohort=cohort,
            generation_index=request["generation_index"],
            arm_condition=checked["arm_condition"],
            task_digest=checked["task_digest"])
        if checked["task_profile_digest"] != cycle_task_profile_digest(
                task=task):
            raise CycleOraclePacketError(
                "cycle_oracle_policy_task_profile_mismatch")
        attestation = create_cycle_strategy_policy_attestation(
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, policy=checked, signer=key.sign)
        semantic = {
            "schema_version": PACKET_SCHEMA,
            "action": "policy_attestation",
            "cohort_digest": request["cohort_digest"],
            "generation_index": request["generation_index"],
            "protocol_digest": request["protocol_digest"],
            "scorer_software_digest": request["scorer_software_digest"],
            "signing_key_id": key_id,
            "strategy_policy": checked,
            "attestation": attestation,
            "answer_values_revealed": False,
            "heldout_answers_accessed": False,
            "authority": False,
        }
        return {**semantic, "packet_digest": _digest(semantic),
            "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "seed_policy_attestation":
        expected = common | {"seed_task_index", "strategy_policy"}
        if set(request) != expected:
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        try:
            audit_cycle_seed_cohort(cohort=seed_cohort)
            policy = verify_cycle_strategy_policy(
                policy=request["strategy_policy"])
        except (BooleanProcedureScoreError, ValueError) as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_seed_policy_invalid") from exc
        index = request["seed_task_index"]
        if (policy.get("schema_version") != SEED_POLICY_SCHEMA
                or type(index) is not int
                or not 0 <= index < len(seed_cohort["tasks"])):
            raise CycleOraclePacketError("cycle_oracle_seed_policy_invalid")
        entry = seed_cohort["tasks"][index]
        if (policy["seed_task_index"] != index
                or policy["seed_design_digest"]
                    != seed_cohort["seed_design_digest"]
                or policy["seed_priority_strategy_id"]
                    != entry["strategy_priority_id"]
                or policy["task_digest"]
                    != boolean_procedure_task_digest(task=entry["task"])
                or policy["task_profile_digest"]
                    != cycle_task_profile_digest(task=entry["task"])
                or policy["generation_index"] != entry["generation_index"]
                or policy["arm_condition"] != "no-library-no-history"):
            raise CycleOraclePacketError(
                "cycle_oracle_seed_policy_binding_invalid")
        attestation = create_cycle_strategy_policy_attestation(
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, policy=policy, signer=key.sign)
        semantic = {
            "schema_version": PACKET_SCHEMA,
            "action": "seed_policy_attestation",
            "cohort_digest": request["cohort_digest"],
            "seed_cohort_digest": request["seed_cohort_digest"],
            "seed_task_index": index,
            "generation_index": entry["generation_index"],
            "protocol_digest": request["protocol_digest"],
            "scorer_software_digest": request["scorer_software_digest"],
            "signing_key_id": key_id,
            "strategy_policy": policy,
            "attestation": attestation,
            "answer_values_revealed": False,
            "heldout_answers_accessed": False,
            "authority": False,
        }
        return {**semantic, "packet_digest": _digest(semantic),
            "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "seed_qualification":
        expected = common | {"generation_index", "seed_task_index", "arm_condition", "task_digest",
            "response_name", "strategy_policy", "strategy_policy_attestation"}
        if (set(request) != expected
                or request.get("arm_condition") != "no-library-no-history"):
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        try:
            policy = verify_cycle_strategy_policy(
                policy=request["strategy_policy"])
        except ValueError as exc:
            raise CycleOraclePacketError(
                "cycle_oracle_seed_policy_invalid") from exc
        index = request["seed_task_index"]
        if type(index) is not int or not 0 <= index < len(seed_cohort["tasks"]):
            raise CycleOraclePacketError("cycle_oracle_seed_task_scope_invalid")
        entry = seed_cohort["tasks"][index]
        if (policy.get("schema_version") != SEED_POLICY_SCHEMA
                or policy.get("task_digest") != request["task_digest"]
                or policy.get("seed_task_index") != index
                or policy.get("seed_design_digest")
                    != seed_cohort["seed_design_digest"]
                or policy.get("seed_priority_strategy_id")
                    != entry["strategy_priority_id"]
                or policy.get("generation_index")
                    != entry["generation_index"]
                or request["generation_index"] != entry["generation_index"]
                or request["task_digest"]
                    != boolean_procedure_task_digest(task=entry["task"])):
            raise CycleOraclePacketError(
                "cycle_oracle_seed_policy_binding_invalid")
        runner_packet = _read_runner_response(
            arm_condition=request["arm_condition"],
            response_name=request["response_name"])
        packet = score_qualification_packet(cohort=seed_cohort,
            generation_index=request["generation_index"],
            arm_condition=request["arm_condition"],
            task_digest=request["task_digest"], runner_packet=runner_packet,
            strategy_policy=request["strategy_policy"],
            strategy_policy_attestation=request[
                "strategy_policy_attestation"],
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, public_key=public_key, signer=key.sign,
            seed_task_index=request["seed_task_index"])
        return {**packet, "action": "seed_qualification_feedback",
            "seed_task_index": request["seed_task_index"],
            "seed_cohort_digest": request["seed_cohort_digest"],
            "oracle_public_key_hex": public_key.hex()}
    if request.get("action") == "seed_close":
        expected = common | {"responses", "policy_bindings"}
        if (set(request) != expected
                or not isinstance(request.get("responses"), Mapping)
                or not isinstance(request.get("policy_bindings"), Mapping)):
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        responses = request["responses"]
        raw_bindings = request["policy_bindings"]
        task_digests = {
            boolean_procedure_task_digest(task=entry["task"])
            for entry in seed_cohort["tasks"]}
        if set(responses) != task_digests or set(raw_bindings) != task_digests:
            raise CycleOraclePacketError("cycle_oracle_seed_close_incomplete")
        runner_packets = {
            task_digest: _read_runner_response(
                arm_condition="no-library-no-history",
                response_name=response_name)
            for task_digest, response_name in responses.items()}
        bindings = {}
        for task_digest, binding in raw_bindings.items():
            if (not isinstance(binding, Mapping)
                    or set(binding) != {"strategy_policy",
                        "strategy_policy_attestation"}):
                raise CycleOraclePacketError(
                    "cycle_oracle_seed_close_incomplete")
            bindings[task_digest] = {
                "policy": binding["strategy_policy"],
                "attestation": binding["strategy_policy_attestation"],
            }
        receipt = close_boolean_procedure_cycle_seed_cohort(
            cohort=seed_cohort, accepted_responses=runner_packets,
            policy_bindings=bindings,
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, public_key=public_key, signer=key.sign)
        return receipt
    if request.get("action") == "generation_close":
        expected = common | {"generation_index", "responses", "policy_bindings"}
        if (set(request) != expected
                or not isinstance(request.get("responses"), Mapping)
                or not isinstance(request.get("policy_bindings"), Mapping)):
            raise CycleOraclePacketError("cycle_oracle_request_fields_invalid")
        response_refs = request["responses"]
        if set(response_refs) != set(CYCLE_CONDITIONS):
            raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
        policy_bindings = request["policy_bindings"]
        if set(policy_bindings) != set(CYCLE_CONDITIONS):
            raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
        packets = {}
        for condition in CYCLE_CONDITIONS:
            refs = response_refs[condition]
            bindings = policy_bindings[condition]
            if (not isinstance(refs, Mapping)
                    or not isinstance(bindings, Mapping)
                    or set(refs) != set(bindings)):
                raise CycleOraclePacketError("cycle_oracle_generation_incomplete")
            packets[condition] = {task_digest: _read_runner_response(
                arm_condition=condition, response_name=response_name)
                for task_digest, response_name in refs.items()}
        return close_generation_packet(cohort=cohort,
            generation_index=request["generation_index"],
            runner_packets=packets,
            policy_bindings=policy_bindings,
            protocol_digest=request["protocol_digest"],
            scorer_software_digest=request["scorer_software_digest"],
            signing_key_id=key_id, public_key=public_key, signer=key.sign)
    raise CycleOraclePacketError("cycle_oracle_action_invalid")


def _initialize_key() -> dict[str, Any]:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
    )
    import grp
    import pwd

    if os.geteuid() != pwd.getpwnam(ORACLE).pw_uid:
        raise CycleOraclePacketError("cycle_oracle_identity_required")
    _check_directory(path=SCORES, owner=ORACLE, group=SEALED_GROUP,
        mode=0o2770)
    if SIGNING_KEY_PATH.exists() or SIGNING_KEY_PATH.is_symlink():
        raise CycleOraclePacketError("cycle_oracle_signing_key_already_exists")
    key = Ed25519PrivateKey.generate()
    encoded = key.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    descriptor = os.open(SIGNING_KEY_PATH,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.fchown(descriptor, os.geteuid(), grp.getgrnam(SEALED_GROUP).gr_gid)
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        try:
            SIGNING_KEY_PATH.unlink()
        except OSError:
            pass
        raise
    loaded, public, key_id = _key_identity(key_path=SIGNING_KEY_PATH)
    del loaded
    return {"signing_key_id": key_id, "oracle_public_key_hex": public.hex(),
        "authority": False}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request_name", nargs="?")
    parser.add_argument("--initialize-key", action="store_true")
    parser.add_argument("--show-key", action="store_true")
    args = parser.parse_args(argv)
    try:
        import pwd
        if os.geteuid() != pwd.getpwnam(ORACLE).pw_uid:
            raise CycleOraclePacketError("cycle_oracle_identity_required")
        if args.initialize_key:
            if args.request_name is not None or args.show_key:
                raise CycleOraclePacketError("cycle_oracle_arguments_invalid")
            print(json.dumps(_initialize_key(), sort_keys=True,
                separators=(",", ":")))
            return 0
        if args.show_key:
            if args.request_name is not None:
                raise CycleOraclePacketError("cycle_oracle_arguments_invalid")
            print(json.dumps(_show_key(), sort_keys=True,
                separators=(",", ":")))
            return 0
        if (not isinstance(args.request_name, str)
                or _NAME.fullmatch(args.request_name) is None):
            raise CycleOraclePacketError("cycle_oracle_request_name_invalid")
        _check_directory(path=PRIVATE, owner=CUSTODIAN,
            group=SEALED_GROUP, mode=0o750)
        _check_directory(path=SCORES, owner=ORACLE,
            group=SEALED_GROUP, mode=0o2770)
        request_path = SCORES / args.request_name
        request = _read_json(path=request_path, owner=CUSTODIAN,
            group=SEALED_GROUP, mode=0o440)
        cohort = _read_json(path=COHORT_PATH, owner=CUSTODIAN,
            group=SEALED_GROUP, mode=0o640)
        seed_cohort = _read_json(path=SEED_COHORT_PATH, owner=CUSTODIAN,
            group=SEALED_GROUP, mode=0o640)
        freeze = _read_json(path=FREEZE_PATH, owner=CUSTODIAN,
            group=SEALED_GROUP, mode=0o440)
        _check_freeze(freeze=freeze, cohort=cohort,
            seed_cohort=seed_cohort, request=request)
        key, public_key, key_id = _key_identity(key_path=SIGNING_KEY_PATH)
        packet = _process_request(request=request, cohort=cohort,
            seed_cohort=seed_cohort, key=key, public_key=public_key,
            key_id=key_id)
        output_path = SCORES / (args.request_name[:-5] + ".result.json")
        packet_digest = _atomic_publish(path=output_path, payload=packet)
        print(json.dumps({"result_name": output_path.name,
            "packet_digest": packet_digest, "authority": False},
            sort_keys=True, separators=(",", ":")))
        return 0
    except (CycleOraclePacketError, BooleanProcedureScoreError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
