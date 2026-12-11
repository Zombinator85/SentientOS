"""Construct one hidden-rule, abstention-capable v8 target request.

This is a deterministic task-contract helper only. Cohort generation must be
performed by the precommit-bound target preparer; this module writes no files,
opens no roster, and does not authorize scoring or inference.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any

from sentientos.developmental_model_replacement_experiment import (
    ObjectivePredictionTask,
    TASK_RESPONSE_CONTRACT_EVIDENCE_V3,
)
from work.build_context_bound_history_response_pair import (
    _V8_ANSWER_FORMAT,
    _V8_DESCRIPTOR_FIELDS,
    _V8_RESPONSE_SCHEMA,
    _V8_TASK_SCHEMA,
    _v8_question,
)


_CONTEXT_ID = re.compile(r"ctx_[0-9a-f]{64}\Z")
_CONTEXT_STATUSES = frozenset({"stable", "changed", "unseen"})
_KEY_SCHEMA = "sentientos.affine_verified_guideline_key:v2"
_KEY_SCHEMA_V3 = "sentientos.affine_verified_guideline_key:v3"
_REQUEST_SCHEMA_V3 = "sentientos.affine_verified_guideline_request:v3"


def canonical_request_bytes(request: Mapping[str, Any]) -> bytes:
    return (json.dumps(dict(request), ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def build_v8_target_contract(*, multiplier: int, offset: int,
        probe_inputs: Sequence[int], recurrence_context_id: str,
        recurrence_context_status: str) -> tuple[dict[str, Any], bytes,
        dict[str, Any]]:
    return _build_v8_target_contract(multiplier=multiplier, offset=offset,
        probe_inputs=probe_inputs,
        recurrence_context_id=recurrence_context_id,
        recurrence_context_status=recurrence_context_status,
        response_contract_version=2)


def build_v8_target_contract_v3(*, multiplier: int, offset: int,
        probe_inputs: Sequence[int], recurrence_context_id: str,
        recurrence_context_status: str) -> tuple[dict[str, Any], bytes,
        dict[str, Any]]:
    """Build the v3 paired-response request and its separate private key."""
    return _build_v8_target_contract(multiplier=multiplier, offset=offset,
        probe_inputs=probe_inputs,
        recurrence_context_id=recurrence_context_id,
        recurrence_context_status=recurrence_context_status,
        response_contract_version=3)


def _build_v8_target_contract(*, multiplier: int, offset: int,
        probe_inputs: Sequence[int], recurrence_context_id: str,
        recurrence_context_status: str, response_contract_version: int
        ) -> tuple[dict[str, Any], bytes, dict[str, Any]]:
    """Return the public request, its canonical bytes, and private score key.

    The key is returned separately so a precommit-bound caller can write it
    into private custody without ever embedding it in the public request.
    This function deliberately performs no target-owner receipt or cohort
    precommit verification; callers must do that before invoking it.
    """
    probes = list(probe_inputs)
    if (type(multiplier) is not int or multiplier == 0
            or type(offset) is not int
            or len(probes) != 12
            or any(type(value) is not int or abs(value) > 1_000_000
                for value in probes)
            or len(set(probes)) != len(probes)
            or not isinstance(recurrence_context_id, str)
            or _CONTEXT_ID.fullmatch(recurrence_context_id) is None
            or not isinstance(recurrence_context_status, str)
            or recurrence_context_status not in _CONTEXT_STATUSES):
        raise ValueError("v8_target_contract_parameters_invalid")
    # The owner retrieval gate consumes a canonical sorted probe roster. The
    # cohort sampler may draw a randomized order, so normalize before the task
    # commitment, public question, and private key are constructed.
    probes.sort()

    task = ObjectivePredictionTask(multiplier=multiplier, offset=offset,
        probe_input=probes[0], additional_probe_inputs=tuple(probes[1:]),
        task_family_id="integer_affine_prediction",
        requires_task_family_history=False, family_contract_version=8,
        response_contract_version=response_contract_version,
        recurrence_context_id=recurrence_context_id,
        recurrence_context_status=recurrence_context_status)
    descriptor = task.public_descriptor()
    descriptor["question"] = _v8_question(probes=probes,
        context_id=recurrence_context_id,
        context_status=recurrence_context_status)
    expected_response_schema = (_V8_RESPONSE_SCHEMA
        if response_contract_version == 2 else
        TASK_RESPONSE_CONTRACT_EVIDENCE_V3)
    expected_answer_format = (_V8_ANSWER_FORMAT
        if response_contract_version == 2 else
        task.public_descriptor().get("answer_format"))
    if (set(descriptor) != _V8_DESCRIPTOR_FIELDS
            or descriptor.get("answer_format") != expected_answer_format
            or descriptor.get("response_schema_version")
                != expected_response_schema
            or descriptor.get("task_digest_posture")
                != f"salted_private_oracle_commitment:v{response_contract_version}"
            or descriptor.get("question") != _v8_question(probes=probes,
                context_id=recurrence_context_id,
                context_status=recurrence_context_status)):
        raise ValueError("v8_target_contract_descriptor_invalid")

    request = {
        "schema_version": (_REQUEST_SCHEMA_V3
            if response_contract_version == 3 else
            "sentientos.affine_verified_guideline_request:v2"),
        "task_schema_version": _V8_TASK_SCHEMA,
        "task_descriptor": descriptor,
        "target_support_examples": [],
        "target_probes_included": True,
        "answer_keys_included": False,
        "candidate_authority": False,
        "model_inference_performed": False,
        "resident_integration": False,
    }
    request_bytes = canonical_request_bytes(request)
    key = {
        "schema_version": (_KEY_SCHEMA_V3 if response_contract_version == 3
            else _KEY_SCHEMA),
        "task_digest": descriptor["task_digest"],
        "multiplier": multiplier,
        "offset": offset,
        "commitment_nonce": task.commitment_nonce,
        "probe_inputs": probes,
        "expected_probe_outputs": [multiplier * value + offset
            for value in probes],
        "recurrence_context_id": recurrence_context_id,
        "recurrence_context_status": recurrence_context_status,
    }
    return request, request_bytes, key
