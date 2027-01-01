"""Rebuild target-qualified procedures from a signed treatment generation.

This custodian-side projection verifies the closed oracle packet and each
retained treatment response. It builds archive entries from acquisition and
qualification examples only; the held-out score is verified as part of the
close packet but no held-out examples or answers enter procedure validation.
The resulting archive remains experimental and has no resident writeback.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
    verify_experimental_procedure_archive,
)
from tools.boolean_procedure_cycle_treatment_binding import (
    TREATMENT_BINDING_SCHEMA,
    TREATMENT_ARM_CONDITION_V2,
    TREATMENT_ARM_CONDITION_V3,
    TREATMENT_ARM_CONDITION_V4,
    TREATMENT_BINDING_SCHEMA_V2,
    TREATMENT_BINDING_SCHEMA_V3,
    TREATMENT_BINDING_SCHEMA_V4,
    verify_cycle_treatment_attestation,
    verify_cycle_treatment_binding,
)
from tools.boolean_procedure_cycle_treatment_runner import (
    TREATMENT_ARM_CONDITION,
)
from tools.prepare_cognition_cycle_cohort import (
    audit_boolean_procedure_cycle_roster,
    boolean_procedure_task_digest,
)
from tools.score_boolean_procedure_cycle_independent import (
    PROGRAM_RESPONSE_SCHEMA,
    _reference_answer,
    score_boolean_procedure_cycle_qualification,
    verify_boolean_procedure_score_attestation,
)
from tools.score_boolean_procedure_cycle_packets import (
    verify_treatment_generation_close_attestation,
)

_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_PACKET_SCHEMA = "sentientos.boolean_procedure_cycle_oracle_packet:v1"
_CLOSE_SCHEMA = "sentientos.boolean_procedure_cycle_treatment_generation_close:v1"
_CLOSE_SCHEMA_V2 = "sentientos.boolean_procedure_cycle_treatment_generation_close:v2"
_CLOSE_SCHEMA_V3 = "sentientos.boolean_procedure_cycle_treatment_generation_close:v3"
_CLOSE_SCHEMA_V4 = "sentientos.boolean_procedure_cycle_treatment_generation_close:v4"


class CycleTreatmentArchiveError(ValueError):
    """A signed treatment close cannot safely supply qualified procedures."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def build_cycle_treatment_procedure_archive(*, cohort: Mapping[str, Any],
        generation_index: int, treatment_id: str,
        close_packet: Mapping[str, Any],
        runner_packets: Mapping[str, Mapping[str, Any]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, oracle_public_key: bytes,
        treatment_version: str = "v1") -> dict[str, Any]:
    """Rebuild target-validated text procedures from one signed close.

    Only the selected treatment arm is projected. A candidate is included
    only when its task-bound qualification score is independently signed and
    exactly replays from the supplied runner packet. The signed close binds
    the qualification barrier and held-out scoring, but held-out values are
    never used as procedure validation examples.
    """
    if treatment_version == "v1":
        arm_condition_map = TREATMENT_ARM_CONDITION
        expected_treatment_ids = ["primitive", "retained_procedure",
            "stitch_abstraction"]
        close_schema = _CLOSE_SCHEMA
    elif treatment_version == "v2":
        arm_condition_map = TREATMENT_ARM_CONDITION_V2
        expected_treatment_ids = ["primitive", "retained_static",
            "retained_cumulative"]
        close_schema = _CLOSE_SCHEMA_V2
    elif treatment_version == "v3":
        arm_condition_map = TREATMENT_ARM_CONDITION_V3
        expected_treatment_ids = ["primitive", "failure_conflict"]
        close_schema = _CLOSE_SCHEMA_V3
    elif treatment_version == "v4":
        arm_condition_map = TREATMENT_ARM_CONDITION_V4
        expected_treatment_ids = ["primitive", "fail_fast"]
        close_schema = _CLOSE_SCHEMA_V4
    else:
        raise CycleTreatmentArchiveError("cycle_treatment_archive_input_invalid")
    if (not isinstance(cohort, Mapping)
            or type(generation_index) is not int
            or not 0 <= generation_index < 3
            or treatment_id not in arm_condition_map
            or not _valid_digest(protocol_digest)
            or not _valid_digest(scorer_software_digest)
            or not isinstance(signing_key_id, str) or not signing_key_id
            or not isinstance(oracle_public_key, bytes)
            or len(oracle_public_key) != 32
            or not isinstance(runner_packets, Mapping)):
        raise CycleTreatmentArchiveError("cycle_treatment_archive_input_invalid")
    try:
        audit_boolean_procedure_cycle_roster(cohort=cohort)
    except (TypeError, ValueError) as exc:
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_roster_invalid") from exc

    packet_fields = {"schema_version", "action", "cohort_digest",
        "generation_index", "protocol_digest", "scorer_software_digest",
        "signing_key_id", "close_receipt", "close_attestation",
        "final_score_packets", "answer_values_revealed", "authority",
        "packet_digest", "oracle_public_key_hex"}
    if not isinstance(close_packet, Mapping):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_close_packet_invalid")
    packet_semantic = {key: value for key, value in close_packet.items()
        if key not in {"packet_digest", "oracle_public_key_hex"}}
    if (set(close_packet) != packet_fields
            or close_packet.get("schema_version") != _PACKET_SCHEMA
            or close_packet.get("action") != "treatment_generation_close"
            or close_packet.get("cohort_digest") != _digest(cohort)
            or close_packet.get("generation_index") != generation_index
            or close_packet.get("protocol_digest") != protocol_digest
            or close_packet.get("scorer_software_digest")
                != scorer_software_digest
            or close_packet.get("signing_key_id") != signing_key_id
            or close_packet.get("answer_values_revealed") is not False
            or close_packet.get("authority") is not False
            or close_packet.get("oracle_public_key_hex")
                != oracle_public_key.hex()
            or close_packet.get("packet_digest") != _digest(packet_semantic)):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_close_packet_invalid")

    close_receipt = close_packet.get("close_receipt")
    if (not isinstance(close_receipt, Mapping)
            or close_receipt.get("schema_version") != close_schema
            or close_receipt.get("cohort_id") != cohort.get("cohort_id")
            or close_receipt.get("generation_index") != generation_index
            or not verify_treatment_generation_close_attestation(
                attestation=close_packet.get("close_attestation"),
                close_receipt=close_receipt,
                cohort_digest=_digest(cohort), protocol_digest=protocol_digest,
                scorer_software_digest=scorer_software_digest,
                signing_key_id=signing_key_id, public_key=oracle_public_key)):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_close_attestation_invalid")

    try:
        arm_condition = arm_condition_map[treatment_id]
        tasks = cohort["generations"][generation_index][
            "tasks_by_condition"][arm_condition]
    except (IndexError, KeyError, TypeError) as exc:
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_roster_invalid") from exc
    tasks_by_digest = {boolean_procedure_task_digest(task=task): task
        for task in tasks}
    if (len(tasks_by_digest) != len(tasks)
            or set(runner_packets) != set(tasks_by_digest)
            or close_receipt.get("treatment_task_digests")
                != sorted(tasks_by_digest)
            or close_receipt.get("treatment_ids") != expected_treatment_ids):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_roster_mismatch")
    final_packets = close_packet.get("final_score_packets")
    final_by_task = (final_packets.get(treatment_id)
        if isinstance(final_packets, Mapping) else None)
    if not isinstance(final_by_task, Mapping) or set(final_by_task) != set(
            tasks_by_digest):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_score_roster_invalid")

    qualified = []
    source_artifacts = {
        protocol_digest, _digest(cohort), close_receipt["close_digest"],
        close_packet["packet_digest"], close_receipt["source_archive_digest"],
    }
    for task_digest, task in tasks_by_digest.items():
        runner = runner_packets[task_digest]
        final = final_by_task[task_digest]
        if (not isinstance(runner, Mapping)
                or not isinstance(final, Mapping)
                or set(final) != {"treatment_binding",
                    "treatment_binding_attestation",
                    "qualification_feedback_packet", "qualification_score",
                    "qualification_attestation", "heldout_score",
                    "heldout_attestation"}):
            raise CycleTreatmentArchiveError(
                "cycle_treatment_archive_candidate_packet_invalid")
        try:
            binding = verify_cycle_treatment_binding(
                binding=final["treatment_binding"])
        except (TypeError, ValueError) as exc:
            raise CycleTreatmentArchiveError(
                "cycle_treatment_archive_binding_invalid") from exc
        expected_binding_schema = (
            TREATMENT_BINDING_SCHEMA_V4 if treatment_version == "v4" else
            TREATMENT_BINDING_SCHEMA_V3 if treatment_version == "v3" else
            TREATMENT_BINDING_SCHEMA_V2 if treatment_version == "v2" else
            TREATMENT_BINDING_SCHEMA)
        if (binding.get("treatment_id") != treatment_id
                or binding.get("schema_version") != expected_binding_schema
                or binding.get("task_digest") != task_digest
                or binding.get("protocol_digest") != protocol_digest
                or binding.get("source_archive_digest")
                    != close_receipt.get("source_archive_digest")
                or not verify_cycle_treatment_attestation(
                    binding=binding,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id,
                    public_key=oracle_public_key,
                    attestation=final["treatment_binding_attestation"])):
            raise CycleTreatmentArchiveError(
                "cycle_treatment_archive_binding_invalid")
        response = runner.get("program_response")
        if (not isinstance(runner, Mapping)
                or set(runner) != {"schema_version", "action", "treatment_id",
                "task_digest", "state_digest", "status", "search_status",
                "program_response", "proposal_digest",
                "candidate_program_digest", "candidate_evaluations",
                "candidate_example_evaluations", "authority"}
                or runner.get("schema_version")
                    != "sentientos.boolean_procedure_cycle_treatment_output:v1"
                or runner.get("action") != "propose"
                or runner.get("treatment_id") != treatment_id
                or runner.get("task_digest") != task_digest
                or runner.get("status") != "qualification_pending"
                or runner.get("search_status") not in {"candidate_found",
                    "search_exhausted", "search_budget_exceeded"}
                or not _valid_digest(runner.get("state_digest"))
                or not _valid_digest(runner.get("proposal_digest"))
                or type(runner.get("candidate_evaluations")) is not int
                or runner["candidate_evaluations"] < 0
                or runner["candidate_evaluations"]
                    > binding["max_candidate_evaluations"]
                or type(runner.get("candidate_example_evaluations")) is not int
                or runner["candidate_example_evaluations"] < 0
                or runner.get("authority") is not False
                or not isinstance(response, Mapping)
                or set(response) != {"schema_version", "task_digest",
                    "status", "candidate_program"}
                or response.get("schema_version") != PROGRAM_RESPONSE_SCHEMA
                or response.get("task_digest") != task_digest
                or response.get("status") not in {"candidate", "abstained"}
                or ((response.get("status") == "candidate")
                    != isinstance(response.get("candidate_program"), list))
                or (response.get("status") == "abstained"
                    and response.get("candidate_program") is not None)
                or (runner["search_status"] == "candidate_found")
                    != (response.get("status") == "candidate")
                or runner.get("candidate_program_digest") != (
                    _digest(response["candidate_program"])
                    if isinstance(response.get("candidate_program"), list)
                    else None)):
            raise CycleTreatmentArchiveError(
                "cycle_treatment_archive_runner_packet_invalid")
        feedback = final["qualification_feedback_packet"]
        feedback_semantic = ({key: value for key, value in feedback.items()
            if key != "packet_digest"} if isinstance(feedback, Mapping) else {})
        if (not isinstance(feedback, Mapping)
                or feedback.get("schema_version") != _PACKET_SCHEMA
                or feedback.get("action") != "treatment_qualification_feedback"
                or feedback.get("cohort_digest") != _digest(cohort)
                or feedback.get("generation_index") != generation_index
                or feedback.get("arm_condition") != arm_condition
                or feedback.get("treatment_id") != treatment_id
                or feedback.get("task_digest") != task_digest
                or feedback.get("treatment_binding_digest")
                    != binding["binding_digest"]
                or feedback.get("runner_state_digest")
                    != runner.get("state_digest")
                or feedback.get("proposal_digest") != runner.get("proposal_digest")
                or feedback.get("packet_digest") != _digest(feedback_semantic)
                or feedback.get("answer_values_revealed") is not False
                or feedback.get("heldout_answers_accessed") is not False
                or feedback.get("authority") is not False):
            raise CycleTreatmentArchiveError(
                "cycle_treatment_archive_qualification_feedback_invalid")

        try:
            qualification = score_boolean_procedure_cycle_qualification(
                task=task, response=response)
        except (TypeError, ValueError) as exc:
            raise CycleTreatmentArchiveError(
                "cycle_treatment_archive_qualification_replay_failed") from exc
        score = final["qualification_score"]
        if (not isinstance(score, Mapping)
                or dict(score) != dict(qualification)
                or feedback.get("score") != dict(qualification)
                or not verify_boolean_procedure_score_attestation(
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, public_key=oracle_public_key,
                    score=score, attestation=final["qualification_attestation"])
                or feedback.get("attestation") != final[
                    "qualification_attestation"]):
            raise CycleTreatmentArchiveError(
                "cycle_treatment_archive_qualification_score_invalid")
        if qualification["candidate_qualified"] is not True:
            if final["heldout_score"] is not None or final[
                    "heldout_attestation"] is not None:
                raise CycleTreatmentArchiveError(
                    "cycle_treatment_archive_unqualified_heldout_invalid")
            continue
        heldout = final["heldout_score"]
        if (not isinstance(heldout, Mapping)
                or heldout.get("candidate_qualified") is not True
                or heldout.get("task_digest") != task_digest
                or heldout.get("response_digest")
                    != qualification.get("response_digest")
                or not verify_boolean_procedure_score_attestation(
                    protocol_digest=protocol_digest,
                    scorer_software_digest=scorer_software_digest,
                    signing_key_id=signing_key_id, public_key=oracle_public_key,
                    score=heldout, attestation=final["heldout_attestation"])):
            raise CycleTreatmentArchiveError(
                "cycle_treatment_archive_heldout_score_invalid")

        probe_rows = task.get("probe_rows")
        if not isinstance(probe_rows, list):
            raise CycleTreatmentArchiveError(
                "cycle_treatment_archive_examples_invalid")
        by_role = {role: [probe for probe in probe_rows
            if isinstance(probe, Mapping) and probe.get("role") == role]
            for role in ("acquisition", "qualification")}
        context = task.get("recurrence_context_id")
        if (not isinstance(context, str) or len(by_role["acquisition"]) < 2
                or len(by_role["qualification"]) < 2
                or not isinstance(response.get("candidate_program"), list)):
            raise CycleTreatmentArchiveError(
                "cycle_treatment_archive_examples_invalid")
        acquisition = [{"input": probe["input"],
            "expected_output": _reference_answer(task, probe["input"]),
            "recurrence_context_id": context}
            for probe in by_role["acquisition"]]
        validation = [{"input": probe["input"],
            "expected_output": _reference_answer(task, probe["input"]),
            "recurrence_context_id": context}
            for probe in by_role["qualification"]]
        score_digest = qualification["score_digest"]
        source_artifacts.add(score_digest)
        skill = build_experimental_procedure(
            skill_id=(f"treatment-{treatment_id}-g{generation_index}-"
                f"{task_digest[-16:]}"),
            task_family_id=task["task_family_id"], input_type="text",
            output_type="boolean", program=response["candidate_program"],
            source_bindings=[{"source_id":
                f"treatment-score-{treatment_id}-g{generation_index}-"
                    f"{task_digest[-16:]}", "source_digest": score_digest}],
            recurrence_context_id=context)
        validation_receipt = validate_experimental_procedure(
            skill=skill, acquisition_examples=acquisition,
            validation_examples=validation)
        qualified.append(build_target_validated_procedure_from_skill(
            skill=skill, validation_receipt=validation_receipt,
            skill_id=f"qualified-{skill['skill_id']}"))

    if not qualified:
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_no_qualified_candidates")
    return build_experimental_procedure_archive(
        archive_id=(f"cycle-treatment-{cohort['cohort_id']}-g{generation_index}-"
            f"{treatment_id}"), procedures=qualified,
        source_protocol_digest=protocol_digest,
        source_artifact_digests=sorted(source_artifacts))


def extend_cycle_procedure_archive(*, prior_archive: Mapping[str, Any],
        generation_archive: Mapping[str, Any],
        source_protocol_digest: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Append independently target-validated procedures with explicit lineage.

    Both input archives are verified first. The previous qualified procedures
    are retained as complete records, the generation archive's procedures are
    appended, and both archive digests plus all existing evidence digests are
    carried into the new archive. This is an experimental archive revision;
    it does not write resident memory or grant authority.
    """
    if not _valid_digest(source_protocol_digest):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_extension_protocol_invalid")
    try:
        prior = verify_experimental_procedure_archive(prior_archive)
        generation = verify_experimental_procedure_archive(generation_archive)
    except (TypeError, ValueError) as exc:
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_extension_input_invalid") from exc
    prior_ids = {skill["skill_id"] for skill in prior["procedures"]}
    prior_digests = {skill["skill_digest"] for skill in prior["procedures"]}
    added_ids = {skill["skill_id"] for skill in generation["procedures"]}
    added_digests = {skill["skill_digest"] for skill in generation[
        "procedures"]}
    if prior_ids & added_ids or prior_digests & added_digests:
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_extension_duplicate_procedure")
    source_artifacts = sorted({
        *prior["source_artifact_digests"], prior["archive_digest"],
        *generation["source_artifact_digests"], generation["archive_digest"],
    })
    try:
        extended = build_experimental_procedure_archive(
            archive_id=prior["archive_id"],
            procedures=[*prior["procedures"], *generation["procedures"]],
            source_protocol_digest=source_protocol_digest,
            source_artifact_digests=source_artifacts,
            version=prior["version"] + 1)
    except ValueError as exc:
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_extension_invalid") from exc
    receipt_semantic = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_archive_extension:v1",
        "previous_archive_digest": prior["archive_digest"],
        "generation_archive_digest": generation["archive_digest"],
        "extended_archive_digest": extended["archive_digest"],
        "previous_version": prior["version"],
        "extended_version": extended["version"],
        "retained_skill_digests": sorted(prior_digests),
        "added_skill_digests": sorted(added_digests),
        "source_protocol_digest": source_protocol_digest,
        "authority": False,
        "persistent_write_performed": False,
    }
    return extended, {**receipt_semantic,
        "extension_digest": _digest(receipt_semantic)}


def build_cycle_procedure_inventory_pair(*, seed_archive: Mapping[str, Any],
        cumulative_archive: Mapping[str, Any], input_type: str,
        output_type: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Build matched seed-only and cumulative inventories from one archive.

    Both inventories bind the same full archive digest. The static inventory
    exposes only the seed archive's procedures of the requested type, while
    the cumulative inventory exposes every compatible procedure in the
    extended archive. This keeps archive identity common across a generation
    close without silently giving the static arm newly acquired procedures.
    """
    from tools.boolean_procedure_cycle_library import (
        CycleLibraryCandidateError,
        build_cycle_library_candidate_inventory,
        verify_cycle_library_candidate_inventory,
    )

    try:
        seed = verify_experimental_procedure_archive(seed_archive)
        cumulative = verify_experimental_procedure_archive(cumulative_archive)
    except (TypeError, ValueError) as exc:
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_inventory_pair_archive_invalid") from exc
    if (not isinstance(input_type, str)
            or input_type not in {"integer", "text", "sequence_text"}):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_inventory_pair_type_invalid")
    if (not isinstance(output_type, str)
            or output_type not in {
                "integer", "text", "sequence_text", "boolean"}):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_inventory_pair_type_invalid")
    seed_by_id = {row["skill_id"]: row for row in seed["procedures"]}
    cumulative_by_id = {row["skill_id"]: row
        for row in cumulative["procedures"]}
    archive_advanced = cumulative["archive_digest"] != seed["archive_digest"]
    seed_ids = sorted(skill_id for skill_id, row in seed_by_id.items()
        if row["input_type"] == input_type
            and row["output_type"] == output_type)
    if (not seed_ids
            or (archive_advanced and seed["archive_digest"] not in cumulative[
                "source_artifact_digests"])
            or any(skill_id not in cumulative_by_id
                or cumulative_by_id[skill_id]["skill_digest"]
                    != seed_by_id[skill_id]["skill_digest"]
                for skill_id in seed_by_id)):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_inventory_pair_lineage_invalid")
    try:
        static_inventory = build_cycle_library_candidate_inventory(
            archive=cumulative,
            expected_archive_digest=cumulative["archive_digest"],
            input_type=input_type, output_type=output_type,
            source_skill_id_allowlist=seed_ids)
        cumulative_inventory = build_cycle_library_candidate_inventory(
            archive=cumulative,
            expected_archive_digest=cumulative["archive_digest"],
            input_type=input_type, output_type=output_type)
        static_inventory = verify_cycle_library_candidate_inventory(
            inventory=static_inventory,
            expected_archive_digest=cumulative["archive_digest"],
            input_type=input_type, output_type=output_type)
        cumulative_inventory = verify_cycle_library_candidate_inventory(
            inventory=cumulative_inventory,
            expected_archive_digest=cumulative["archive_digest"],
            input_type=input_type, output_type=output_type)
    except (CycleLibraryCandidateError, TypeError, ValueError) as exc:
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_inventory_pair_invalid") from exc
    static_ids = [row["source_skill_id"]
        for row in static_inventory["candidates"]]
    cumulative_ids = [row["source_skill_id"]
        for row in cumulative_inventory["candidates"]]
    if static_ids != seed_ids or not set(seed_ids).issubset(cumulative_ids):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_inventory_pair_candidate_set_invalid")
    procedures_added = len(set(cumulative_by_id) - set(seed_by_id))
    candidate_growth = len(set(cumulative_ids) - set(seed_ids))
    receipt_semantic = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_inventory_pair:v1",
        "seed_archive_digest": seed["archive_digest"],
        "cumulative_archive_digest": cumulative["archive_digest"],
        "static_inventory_digest": static_inventory["inventory_digest"],
        "cumulative_inventory_digest": cumulative_inventory[
            "inventory_digest"],
        "static_source_skill_ids": static_ids,
        "cumulative_source_skill_ids": cumulative_ids,
        "archive_advanced": archive_advanced,
        "procedures_added": procedures_added,
        "candidate_growth": candidate_growth,
        "growth_observed": candidate_growth > 0,
        "input_type": input_type,
        "output_type": output_type,
        "qualification_inherited": False,
        "answer_values_recorded": False,
        "authority": False,
    }
    return static_inventory, cumulative_inventory, {
        **receipt_semantic, "pair_digest": _digest(receipt_semantic)}


def build_cycle_cumulative_generation_material(*, seed_archive: Mapping[str, Any],
        prior_cumulative_archive: Mapping[str, Any],
        cohort: Mapping[str, Any], generation_index: int,
        close_packet: Mapping[str, Any],
        runner_packets: Mapping[str, Mapping[str, Any]],
        protocol_digest: str, scorer_software_digest: str,
        signing_key_id: str, oracle_public_key: bytes,
        input_type: str = "text", output_type: str = "boolean",
        treatment_version: str = "v1"
        ) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Project one signed generation and bind its next static/cumulative pair.

    The input archive must already descend from the frozen seed. Only the
    retained-procedure arm in v1 or retained-cumulative arm in v2 is projected
    from independently closed qualification rows. The returned cumulative
    archive appends those procedures, and the static/cumulative inventories
    are both derived from that exact new archive digest. A zero-growth
    generation remains a valid matched result.
    """
    try:
        seed = verify_experimental_procedure_archive(seed_archive)
        prior = verify_experimental_procedure_archive(
            prior_cumulative_archive)
    except (TypeError, ValueError) as exc:
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_generation_ancestry_invalid") from exc
    if (type(generation_index) is not int or not 0 <= generation_index < 3
            or (prior["archive_digest"] != seed["archive_digest"]
                and seed["archive_digest"] not in prior[
                    "source_artifact_digests"])
            or not isinstance(close_packet, Mapping)
            or not isinstance(close_packet.get("close_receipt"), Mapping)
            or close_packet["close_receipt"].get("source_archive_digest")
                != prior["archive_digest"]):
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_generation_binding_invalid")

    generation_treatment_id = ("retained_procedure"
        if treatment_version == "v1" else "retained_cumulative"
        if treatment_version == "v2" else None)
    if generation_treatment_id is None:
        raise CycleTreatmentArchiveError(
            "cycle_treatment_archive_generation_version_invalid")
    generation_archive = None
    try:
        generation_archive = build_cycle_treatment_procedure_archive(
            cohort=cohort, generation_index=generation_index,
            treatment_id=generation_treatment_id, close_packet=close_packet,
            runner_packets=runner_packets, protocol_digest=protocol_digest,
            scorer_software_digest=scorer_software_digest,
            signing_key_id=signing_key_id, oracle_public_key=oracle_public_key,
            treatment_version=treatment_version)
    except CycleTreatmentArchiveError as exc:
        if str(exc) != "cycle_treatment_archive_no_qualified_candidates":
            raise
    if generation_archive is None:
        cumulative_archive = prior
        extension_digest = None
    else:
        cumulative_archive, extension_receipt = extend_cycle_procedure_archive(
            prior_archive=prior, generation_archive=generation_archive,
            source_protocol_digest=protocol_digest)
        extension_digest = extension_receipt["extension_digest"]
    static_inventory, cumulative_inventory, inventory_pair = (
        build_cycle_procedure_inventory_pair(seed_archive=seed,
            cumulative_archive=cumulative_archive, input_type=input_type,
            output_type=output_type))
    semantic = {
        "schema_version":
            "sentientos.boolean_procedure_cycle_generation_material:v1",
        "treatment_version": treatment_version,
        "generation_treatment_id": generation_treatment_id,
        "generation_index": generation_index,
        "seed_archive_digest": seed["archive_digest"],
        "prior_cumulative_archive_digest": prior["archive_digest"],
        "generation_archive_digest": (generation_archive["archive_digest"]
            if generation_archive is not None else None),
        "extension_digest": extension_digest,
        "cumulative_archive_digest": cumulative_archive["archive_digest"],
        "inventory_pair_digest": inventory_pair["pair_digest"],
        "qualified_procedure_count": (len(generation_archive["procedures"])
            if generation_archive is not None else 0),
        "archive_advanced": inventory_pair["archive_advanced"],
        "candidate_growth": inventory_pair["candidate_growth"],
        "answer_values_recorded": False,
        "authority": False,
    }
    material_receipt = {**semantic, "material_digest": _digest(semantic)}
    return (cumulative_archive, static_inventory, cumulative_inventory,
        material_receipt)
