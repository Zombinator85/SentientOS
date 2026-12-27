"""Closed, answer-free treatment bindings for the Stitch comparison pilot.

This module validates what a runner is authorized to use. It does not launch
the runner, verify filesystem isolation, or authorize qualification.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

TREATMENT_BINDING_SCHEMA = (
    "sentientos.boolean_procedure_cycle_treatment_binding:v1")
TREATMENT_ATTESTATION_SCHEMA = (
    "sentientos.boolean_procedure_cycle_treatment_attestation:v1")
TREATMENTS = {"primitive", "retained_procedure", "stitch_abstraction"}
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")


class CycleTreatmentBindingError(ValueError):
    """A treatment binding is malformed or grants mismatched search material."""


def _canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _valid_digest(value: Any) -> bool:
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def build_cycle_treatment_binding(*, treatment_id: str, task_digest: str,
        protocol_digest: str, source_archive_digest: str,
        search_implementation_digest: str, max_candidate_evaluations: int,
        authorized_material_digest: str | None = None
        ) -> dict[str, Any]:
    """Bind one matched task to exactly one treatment's search material.

    All treatments bind the same source archive identity for the matched
    comparison. Only retained-procedure and Stitch treatments authorize a
    material digest to the target runner. Stitch material is the validated
    template packet; retained-procedure material is the procedure inventory.
    """
    if not isinstance(treatment_id, str):
        raise CycleTreatmentBindingError("cycle_treatment_binding_input_invalid")
    expected_material = treatment_id in {"retained_procedure",
        "stitch_abstraction"}
    if (treatment_id not in TREATMENTS
            or not _valid_digest(task_digest)
            or not _valid_digest(protocol_digest)
            or not _valid_digest(source_archive_digest)
            or not _valid_digest(search_implementation_digest)
            or type(max_candidate_evaluations) is not int
            or not 1 <= max_candidate_evaluations <= 5_000_000
            or (expected_material and not _valid_digest(
                authorized_material_digest))
            or (not expected_material and authorized_material_digest is not None)):
        raise CycleTreatmentBindingError("cycle_treatment_binding_input_invalid")
    semantic = {
        "schema_version": TREATMENT_BINDING_SCHEMA,
        "treatment_id": treatment_id,
        "task_digest": task_digest,
        "protocol_digest": protocol_digest,
        "source_archive_digest": source_archive_digest,
        "search_implementation_digest": search_implementation_digest,
        "max_candidate_evaluations": max_candidate_evaluations,
        "authorized_material_digest": authorized_material_digest,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }
    return {**semantic, "binding_digest": _digest(semantic)}


def verify_cycle_treatment_binding(*, binding: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Verify the closed schema, treatment/material pairing, and digest."""
    fields = {"schema_version", "treatment_id", "task_digest",
        "protocol_digest", "source_archive_digest",
        "search_implementation_digest", "max_candidate_evaluations",
        "authorized_material_digest", "answer_values_recorded",
        "heldout_answers_accessed", "authority", "binding_digest"}
    if not isinstance(binding, Mapping) or set(binding) != fields:
        raise CycleTreatmentBindingError("cycle_treatment_binding_invalid")
    semantic = {key: value for key, value in binding.items()
        if key != "binding_digest"}
    treatment = binding.get("treatment_id")
    material_digest = binding.get("authorized_material_digest")
    expected_material = (isinstance(treatment, str) and treatment in {
        "retained_procedure", "stitch_abstraction"})
    if (binding.get("schema_version") != TREATMENT_BINDING_SCHEMA
            or not isinstance(treatment, str) or treatment not in TREATMENTS
            or not all(_valid_digest(binding.get(key)) for key in (
                "task_digest", "protocol_digest", "source_archive_digest",
                "search_implementation_digest"))
            or type(binding.get("max_candidate_evaluations")) is not int
            or not 1 <= binding["max_candidate_evaluations"] <= 5_000_000
            or (expected_material and not _valid_digest(material_digest))
            or (not expected_material and material_digest is not None)
            or binding.get("answer_values_recorded") is not False
            or binding.get("heldout_answers_accessed") is not False
            or binding.get("authority") is not False
            or not _valid_digest(binding.get("binding_digest"))
            or binding["binding_digest"] != _digest(semantic)):
        raise CycleTreatmentBindingError("cycle_treatment_binding_invalid")
    return dict(binding)


def create_cycle_treatment_attestation(*, binding: Mapping[str, Any],
        scorer_software_digest: str, signing_key_id: str, signer: Any
        ) -> dict[str, Any]:
    """Sign an exact treatment binding with the custodian's Ed25519 signer."""
    checked = verify_cycle_treatment_binding(binding=binding)
    if (not _valid_digest(scorer_software_digest)
            or not isinstance(signing_key_id, str)
            or _ID.fullmatch(signing_key_id) is None or not callable(signer)):
        raise CycleTreatmentBindingError(
            "cycle_treatment_attestation_input_invalid")
    payload = {
        "schema_version": TREATMENT_ATTESTATION_SCHEMA,
        "protocol_digest": checked["protocol_digest"],
        "scorer_software_digest": scorer_software_digest,
        "signing_key_id": signing_key_id,
        "treatment_id": checked["treatment_id"],
        "task_digest": checked["task_digest"],
        "binding_digest": checked["binding_digest"],
        "authority": False,
    }
    try:
        signature = signer(_canonical(payload))
    except Exception as exc:
        raise CycleTreatmentBindingError(
            "cycle_treatment_attestation_signing_failed") from exc
    if not isinstance(signature, bytes) or len(signature) != 64:
        raise CycleTreatmentBindingError(
            "cycle_treatment_attestation_signature_invalid")
    return {**payload, "signature": base64.urlsafe_b64encode(signature)
        .decode("ascii").rstrip("=")}


def verify_cycle_treatment_attestation(*, binding: Mapping[str, Any],
        scorer_software_digest: str, signing_key_id: str, public_key: bytes,
        attestation: Mapping[str, Any]) -> bool:
    """Verify exact binding, protocol, scorer, custodian key, and signature."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PublicKey,
        )
        checked = verify_cycle_treatment_binding(binding=binding)
        fields = {"schema_version", "protocol_digest", "scorer_software_digest",
            "signing_key_id", "treatment_id", "task_digest", "binding_digest",
            "authority", "signature"}
        if (not _valid_digest(scorer_software_digest)
                or not isinstance(signing_key_id, str)
                or _ID.fullmatch(signing_key_id) is None
                or not isinstance(public_key, bytes) or len(public_key) != 32
                or not isinstance(attestation, Mapping)
                or set(attestation) != fields
                or attestation.get("schema_version")
                    != TREATMENT_ATTESTATION_SCHEMA
                or attestation.get("protocol_digest")
                    != checked["protocol_digest"]
                or attestation.get("scorer_software_digest")
                    != scorer_software_digest
                or attestation.get("signing_key_id") != signing_key_id
                or attestation.get("treatment_id") != checked["treatment_id"]
                or attestation.get("task_digest") != checked["task_digest"]
                or attestation.get("binding_digest") != checked["binding_digest"]
                or attestation.get("authority") is not False
                or not isinstance(attestation.get("signature"), str)
                or re.fullmatch(r"[A-Za-z0-9_-]{86}",
                    attestation["signature"]) is None):
            return False
        encoded = attestation["signature"]
        signature = base64.b64decode(encoded + "==", altchars=b"-_",
            validate=True)
        payload = {key: value for key, value in attestation.items()
            if key != "signature"}
        Ed25519PublicKey.from_public_bytes(public_key).verify(
            signature, _canonical(payload))
        return True
    except Exception:
        return False
