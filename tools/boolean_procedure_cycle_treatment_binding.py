"""Closed, answer-free treatment bindings for the Stitch comparison pilot.

This module validates what a runner is authorized to use. It does not launch
the runner, verify filesystem isolation, or authorize qualification.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from typing import Any

TREATMENT_BINDING_SCHEMA = (
    "sentientos.boolean_procedure_cycle_treatment_binding:v1")
TREATMENTS = {"primitive", "retained_procedure", "stitch_abstraction"}
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")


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
