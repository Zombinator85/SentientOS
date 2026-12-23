import copy
import hashlib
import json

import pytest

from sentientos.adaptive_acquisition_cross_context_transfer_preflight import (
    make_durable_learning_cross_context_transfer_preflight,
    make_durable_learning_cross_context_transfer_candidate_packet,
    verify_durable_learning_cross_context_transfer_preflight,
    verify_durable_learning_cross_context_transfer_candidate_packet,
)

pytestmark = pytest.mark.no_legacy_skip


def _sha(value: str) -> str:
    return "sha256:" + hashlib.sha256(value.encode("utf-8")).hexdigest()


def _digest(value: object) -> str:
    raw = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _ref(evidence_type: str, evidence_id: str) -> dict[str, str]:
    return {
        "evidence_id": evidence_id,
        "evidence_digest": _sha(evidence_type + ":" + evidence_id),
        "evidence_type": evidence_type,
    }


def _fixture():
    model_digest = _sha("model-identity")
    target_inputs = [_sha("target-input-1"), _sha("target-input-2")]
    prior_inputs = [_sha("source-task"), _sha("source-input-1"), _sha("prior-probe-1")]
    source = {
        "record_id": "lesson-01",
        "record_digest": _sha("source-record"),
        "source_task_digest": _sha("source-task"),
        "task_family_id": "typed_affine",
        "recurrence_context_id": "ctx_" + "a" * 64,
        "recurrence_context_status": "stable",
        "active_model_identity_digest": model_digest,
        "evidence_ref": _ref("source_record", "lesson-01"),
    }
    target = {
        "task_digest": _sha("target-task"),
        "task_family_id": "typed_affine",
        "recurrence_context_id": "ctx_" + "b" * 64,
        "recurrence_context_status": "stable",
        "active_model_identity_digest": model_digest,
        "evidence_ref": _ref("target_task", "task-02"),
    }
    qualifications = [_ref("source_qualification", "qualification-01")]
    model_ref = _ref("model_identity", "model-01")
    probes = {
        "input_digests": target_inputs,
        "commitment_digest": _digest(target_inputs),
        "evidence_ref": _ref("target_probe_set", "probe-set-02"),
    }
    prior = {
        "input_digests": prior_inputs,
        "inventory_digest": _digest(prior_inputs),
        "evidence_ref": _ref("prior_probe_exposure", "prior-inventory-01"),
    }
    projection_digest = _sha("projection")
    projection_ref = _ref("prompt_projection", "projection-01")
    revision_digest = _sha("implementation-revision")
    revision_ref = _ref("implementation_revision", "revision-01")

    def verifier(*, evidence_ref, expected_bindings):
        return {
            "evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": True,
            "bindings": expected_bindings,
        }

    args = {
        "source_record": source,
        "target_task": target,
        "source_qualification_refs": qualifications,
        "source_to_target_transfer_ref": None,
        "model_identity_ref": model_ref,
        "target_probe_set": probes,
        "prior_probe_exposure": prior,
        "prompt_projection_digest": projection_digest,
        "prompt_projection_ref": projection_ref,
        "implementation_revision_digest": revision_digest,
        "implementation_revision_ref": revision_ref,
        "evidence_verifier": verifier,
    }
    return args


def test_preflight_is_bound_and_candidate_only():
    args = _fixture()
    preflight = make_durable_learning_cross_context_transfer_preflight(**args)
    verification = verify_durable_learning_cross_context_transfer_preflight(
        preflight=preflight, **args
    )

    assert verification["external_evidence_reverified"] is True
    assert preflight["historical_candidate_only"] is True
    assert preflight["current_truth"] is False
    assert preflight["authority"] is False
    assert preflight["does_not_qualify_transfer"] is True
    assert preflight["model_invocation_performed"] is False
    assert preflight["ordinary_memory_writeback_performed"] is False
    assert preflight["answer_values_included"] is False


def test_same_or_unstable_context_is_rejected():
    args = _fixture()
    args["target_task"]["recurrence_context_id"] = args[
        "source_record"
    ]["recurrence_context_id"]
    with pytest.raises(ValueError, match="contexts_not_distinct"):
        make_durable_learning_cross_context_transfer_preflight(**args)

    args = _fixture()
    args["target_task"]["recurrence_context_status"] = "unstable"
    with pytest.raises(ValueError, match="target_task_invalid"):
        make_durable_learning_cross_context_transfer_preflight(**args)


def test_model_identity_drift_is_rejected():
    args = _fixture()
    args["target_task"]["active_model_identity_digest"] = _sha("other-model")
    with pytest.raises(ValueError, match="model_identity_drift"):
        make_durable_learning_cross_context_transfer_preflight(**args)


def test_target_probe_overlap_with_prior_exposure_is_rejected():
    args = _fixture()
    overlap = args["prior_probe_exposure"]["input_digests"][0]
    target_inputs = [overlap, _sha("new-target-input")]
    args["target_probe_set"]["input_digests"] = target_inputs
    args["target_probe_set"]["commitment_digest"] = _digest(target_inputs)
    with pytest.raises(ValueError, match="probe_overlap"):
        make_durable_learning_cross_context_transfer_preflight(**args)


def test_prior_inventory_must_cover_source_and_not_target_task():
    args = _fixture()
    args["prior_probe_exposure"]["input_digests"].remove(
        args["source_record"]["source_task_digest"]
    )
    args["prior_probe_exposure"]["inventory_digest"] = _digest(
        args["prior_probe_exposure"]["input_digests"]
    )
    with pytest.raises(ValueError, match="prior_source_missing"):
        make_durable_learning_cross_context_transfer_preflight(**args)

    args = _fixture()
    args["prior_probe_exposure"]["input_digests"].append(
        args["target_task"]["task_digest"]
    )
    args["prior_probe_exposure"]["inventory_digest"] = _digest(
        args["prior_probe_exposure"]["input_digests"]
    )
    with pytest.raises(ValueError, match="target_previously_exposed"):
        make_durable_learning_cross_context_transfer_preflight(**args)


def test_cross_family_source_requires_independent_transfer_reference():
    args = _fixture()
    args["target_task"]["task_family_id"] = "typed_sequence"
    with pytest.raises(ValueError, match="family_evidence_missing"):
        make_durable_learning_cross_context_transfer_preflight(**args)

    args["source_to_target_transfer_ref"] = _ref(
        "source_to_target_transfer", "transfer-score-01"
    )
    preflight = make_durable_learning_cross_context_transfer_preflight(**args)
    assert preflight["source_to_target_transfer_ref"] == args[
        "source_to_target_transfer_ref"
    ]
    assert preflight["does_not_qualify_transfer"] is True


def test_unverified_evidence_reference_is_rejected():
    args = _fixture()

    def reject(*, evidence_ref, expected_bindings):
        return {
            "evidence_id": evidence_ref["evidence_id"],
            "evidence_digest": evidence_ref["evidence_digest"],
            "verified": False,
            "bindings": expected_bindings,
        }

    args["evidence_verifier"] = reject
    with pytest.raises(ValueError, match="evidence_unverified"):
        make_durable_learning_cross_context_transfer_preflight(**args)


def test_answer_fields_and_prompt_projection_drift_are_rejected():
    args = _fixture()
    args["target_task"]["answer_key"] = {"private": "value"}
    with pytest.raises(ValueError, match="preflight_input_invalid"):
        make_durable_learning_cross_context_transfer_preflight(**args)

    args = _fixture()
    preflight = make_durable_learning_cross_context_transfer_preflight(**args)
    changed = copy.deepcopy(args)
    changed["prompt_projection_digest"] = _sha("different-projection")
    with pytest.raises(ValueError, match="preflight_mismatch"):
        verify_durable_learning_cross_context_transfer_preflight(
            preflight=preflight, **changed
        )


def test_mutated_preflight_is_rejected():
    args = _fixture()
    preflight = make_durable_learning_cross_context_transfer_preflight(**args)
    preflight["current_truth"] = True
    with pytest.raises(ValueError, match="preflight_mismatch"):
        verify_durable_learning_cross_context_transfer_preflight(
            preflight=preflight, **args
        )


def _candidate_packet_case():
    args = _fixture()
    projection = {
        "schema_version": (
            "sentientos.durable_learning_cross_context_transfer_candidate_projection:v1"
        ),
        "source_record_digest": args["source_record"]["record_digest"],
        "source_task_digest": args["source_record"]["source_task_digest"],
        "source_task_family_id": args["source_record"]["task_family_id"],
        "source_recurrence_context_id": (
            args["source_record"]["recurrence_context_id"]
        ),
        "candidate_content": {
            "procedure": {"kind": "integer_affine", "multiplier": 7, "offset": 3}
        },
    }
    args["prompt_projection_digest"] = _digest(projection)
    preflight = make_durable_learning_cross_context_transfer_preflight(**args)
    projection_ref = _ref(
        "transfer_candidate_projection", "candidate-projection-01"
    )
    packet = make_durable_learning_cross_context_transfer_candidate_packet(
        preflight=preflight,
        source_record=args["source_record"],
        target_task=args["target_task"],
        source_qualification_refs=args["source_qualification_refs"],
        model_identity_ref=args["model_identity_ref"],
        target_probe_set=args["target_probe_set"],
        prior_probe_exposure=args["prior_probe_exposure"],
        candidate_projection=projection,
        candidate_projection_ref=projection_ref,
        evidence_verifier=args["evidence_verifier"],
    )
    return args, preflight, projection, projection_ref, packet


def test_transfer_candidate_packet_is_bound_and_non_authoritative():
    args, preflight, _, _, packet = _candidate_packet_case()
    verification = verify_durable_learning_cross_context_transfer_candidate_packet(
        packet=packet,
        preflight=preflight,
        source_record=args["source_record"],
        target_task=args["target_task"],
        source_qualification_refs=args["source_qualification_refs"],
        model_identity_ref=args["model_identity_ref"],
        target_probe_set=args["target_probe_set"],
        prior_probe_exposure=args["prior_probe_exposure"],
        evidence_verifier=args["evidence_verifier"],
    )

    assert verification["external_evidence_reverified"] is True
    assert packet["preflight_digest"] == preflight["preflight_digest"]
    assert packet["source_record_digest"] == args["source_record"]["record_digest"]
    assert packet["target_task_digest"] == args["target_task"]["task_digest"]
    assert packet["source_recurrence_context_id"] != (
        packet["target_recurrence_context_id"]
    )
    assert packet["candidate_only"] is True
    assert packet["does_not_qualify_transfer"] is True
    assert packet["current_truth"] is False
    assert packet["authority"] is False
    assert packet["model_invocation_performed"] is False
    assert packet["ordinary_memory_writeback_performed"] is False
    assert packet["answer_values_included"] is False

    tampered = copy.deepcopy(packet)
    tampered["authority"] = True
    with pytest.raises(ValueError, match="candidate_packet_mismatch"):
        verify_durable_learning_cross_context_transfer_candidate_packet(
            packet=tampered,
            preflight=preflight,
            source_record=args["source_record"],
            target_task=args["target_task"],
            source_qualification_refs=args["source_qualification_refs"],
            model_identity_ref=args["model_identity_ref"],
            target_probe_set=args["target_probe_set"],
            prior_probe_exposure=args["prior_probe_exposure"],
            evidence_verifier=args["evidence_verifier"],
        )


def test_candidate_packet_rejects_projection_drift_and_answer_fields():
    args, preflight, projection, projection_ref, _ = _candidate_packet_case()
    changed_projection = copy.deepcopy(projection)
    changed_projection["candidate_content"]["procedure"]["offset"] = 4
    with pytest.raises(ValueError, match="preflight_mismatch"):
        make_durable_learning_cross_context_transfer_candidate_packet(
            preflight=preflight,
            source_record=args["source_record"],
            target_task=args["target_task"],
            source_qualification_refs=args["source_qualification_refs"],
            model_identity_ref=args["model_identity_ref"],
            target_probe_set=args["target_probe_set"],
            prior_probe_exposure=args["prior_probe_exposure"],
            candidate_projection=changed_projection,
            candidate_projection_ref=projection_ref,
            evidence_verifier=args["evidence_verifier"],
        )

    answer_projection = copy.deepcopy(projection)
    answer_projection["candidate_content"]["heldOutAnswer"] = 9
    with pytest.raises(ValueError, match="candidate_projection_invalid"):
        make_durable_learning_cross_context_transfer_candidate_packet(
            preflight=preflight,
            source_record=args["source_record"],
            target_task=args["target_task"],
            source_qualification_refs=args["source_qualification_refs"],
            model_identity_ref=args["model_identity_ref"],
            target_probe_set=args["target_probe_set"],
            prior_probe_exposure=args["prior_probe_exposure"],
            candidate_projection=answer_projection,
            candidate_projection_ref=projection_ref,
            evidence_verifier=args["evidence_verifier"],
        )


def test_candidate_packet_requires_independent_projection_binding():
    args, preflight, projection, _, _ = _candidate_packet_case()

    def reject_projection(*, evidence_ref, expected_bindings):
        proof = args["evidence_verifier"](
            evidence_ref=evidence_ref, expected_bindings=expected_bindings
        )
        if evidence_ref["evidence_type"] == "transfer_candidate_projection":
            proof["verified"] = False
        return proof

    with pytest.raises(ValueError, match="evidence_unverified"):
        make_durable_learning_cross_context_transfer_candidate_packet(
            preflight=preflight,
            source_record=args["source_record"],
            target_task=args["target_task"],
            source_qualification_refs=args["source_qualification_refs"],
            model_identity_ref=args["model_identity_ref"],
            target_probe_set=args["target_probe_set"],
            prior_probe_exposure=args["prior_probe_exposure"],
            candidate_projection=projection,
            candidate_projection_ref=_ref(
                "transfer_candidate_projection", "candidate-projection-02"
            ),
            evidence_verifier=reject_projection,
        )
