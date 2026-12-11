"""Qualify certificate decisions on synthetic bounded-rule edge cases.

This CPU-only contract qualification does not access cohorts, model outputs,
answer keys, resident state, or runtime authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from work.executable_developmental_candidate import (
    AFFINE_FAMILY, DSL, MODULAR_FAMILY, execute, induce,
)
from work.negative_guidance_intervention import digest
from work.verified_guideline_applicability import (
    _expected_guideline, certify_applicability, verify_certificate,
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _request(*, label: str, family: str,
        support: list[tuple[int, int]], probes: list[int]) -> dict[str, Any]:
    descriptor = {"task_family_id": family,
        "task_digest": "sha256:" + hashlib.sha256(label.encode()).hexdigest(),
        "probe_inputs": list(probes), "probe_count": len(probes)}
    return {"schema_version": "public_rule_applicability_qualification:v1",
        "task_descriptor": descriptor,
        "target_support_examples": [{"probe_input": x,
            "observed_answer": y, "evaluator_correct": True}
            for x, y in support],
        "answer_keys_included": False, "target_probes_included": True,
        "candidate_authority": False, "model_inference_performed": False,
        "resident_integration": False}


def _binding(request: dict[str, Any]) -> dict[str, Any]:
    result = induce(request)
    if result.get("status") != "unique_bounded_candidate_induced":
        raise ValueError("qualification_source_candidate_not_unique")
    candidate = result["candidate"]
    body = _expected_guideline(candidate)
    guideline = {**body, "candidate_record_digest": candidate["candidate_digest"]}
    guideline["guideline_digest"] = digest(body)
    return {"guideline": guideline, "candidate": candidate,
        "source_request": request}


def _case(name: str, status: str, selected: list[str], *, passed: bool,
        detail: str) -> dict[str, Any]:
    return {"case": name, "observed_status": status,
        "selected_guideline_count": len(selected),
        "selected_guideline_ids": selected, "passed": passed,
        "detail": detail}


def qualify() -> dict[str, Any]:
    affine_source = _binding(_request(label="source-affine-2-3",
        family=AFFINE_FAMILY,
        support=[(100, 203), (200, 403), (300, 603)], probes=[1000, 1001]))
    modular_source = _binding(_request(label="source-modular-3",
        family=MODULAR_FAMILY,
        support=[(0, 0), (1, 1), (2, 2), (3, 0)], probes=[4, 5]))
    bank = [affine_source, modular_source]
    cases: list[dict[str, Any]] = []
    valid_requests = [
        ("affine_independent_support_match", _request(
            label="target-affine-2-3", family=AFFINE_FAMILY,
            support=[(400, 803), (500, 1003), (600, 1203)],
            probes=[700, 701]), 1),
        ("modular_independent_support_match", _request(
            label="target-modular-3", family=MODULAR_FAMILY,
            support=[(4, 1), (7, 1), (8, 2)], probes=[9, 10]), 1),
        ("different_unique_rule_withheld", _request(
            label="target-affine-negative", family=AFFINE_FAMILY,
            support=[(10, -25), (20, -55), (30, -85)], probes=[40, 41]), 0),
        ("ambiguous_modular_support_withheld", _request(
            label="target-modular-ambiguous", family=MODULAR_FAMILY,
            support=[(0, 0), (15, 0)], probes=[18, 19]), 0),
        ("conflicting_affine_support_withheld", _request(
            label="target-affine-conflict", family=AFFINE_FAMILY,
            support=[(0, 3), (1, 5), (2, 8)], probes=[4, 5]), 0),
        ("out_of_range_affine_rule_withheld", _request(
            label="target-affine-out-of-range", family=AFFINE_FAMILY,
            support=[(0, 0), (1, 33), (2, 66)], probes=[3, 4]), 0),
    ]
    certificates: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for name, request, expected_selected_count in valid_requests:
        certificate = certify_applicability(target_request=request,
            source_bindings=bank)
        checked = verify_certificate(certificate, target_request=request,
            source_bindings=bank)
        selected = checked["selected_guideline_ids"]
        passed = (len(selected) == expected_selected_count
            and certificate.get("candidate_authority") is False
            and certificate.get("execution_authority") is False
            and certificate.get("resident_integration") is False)
        cases.append(_case(name, certificate["target_induction_status"],
            selected, passed=passed,
            detail=certificate["decision_reason"]))
        certificates[name] = (request, certificate)

    rejected_requests = [
        ("support_row_marked_incorrect_rejected", _request(
            label="target-noisy-flag", family=AFFINE_FAMILY,
            support=[(0, 3), (1, 5)], probes=[2, 3]),
            lambda value: value["target_support_examples"][1].update(
                {"evaluator_correct": False})),
        ("insufficient_support_rejected", _request(
            label="target-insufficient", family=AFFINE_FAMILY,
            support=[(0, 3)], probes=[2, 3]), lambda value: None),
    ]
    for name, request, mutate in rejected_requests:
        mutate(request)
        try:
            certificate = certify_applicability(target_request=request,
                source_bindings=bank)
            selected = certificate.get("selected_guideline_ids", [])
            status = certificate.get("target_induction_status", "missing_status")
            passed = not selected
        except ValueError as exc:
            selected, status = [], "rejected_closed:" + str(exc)
            passed = True
        cases.append(_case(name, status, selected, passed=passed,
            detail="rejected or withheld; no source guideline selected"))

    request, certificate = certificates["affine_independent_support_match"]
    tamper_mutations = (
        ("certificate_selected_id_mutation", "selected_guideline_ids",
            lambda value: value["selected_guideline_ids"].clear()),
        ("certificate_support_digest_mutation", "target_support_digest",
            lambda value: value.update({"target_support_digest": "sha256:" + "0" * 64})),
        ("certificate_authority_mutation", "execution_authority",
            lambda value: value.update({"execution_authority": True})),
    )
    for name, _field, mutate in tamper_mutations:
        altered = json.loads(json.dumps(certificate))
        mutate(altered)
        try:
            verify_certificate(altered, target_request=request,
                source_bindings=bank)
            rejected = False
        except ValueError:
            rejected = True
        cases.append(_case(name, "mutation_rejected" if rejected else "mutation_accepted",
            [], passed=rejected,
            detail="certificate re-computation rejects altered decision or binding"))

    # A truth-flag mismatch is not inferable from the examples themselves. This
    # controlled hidden-rule demonstration records the trust boundary: the
    # certificate must trust the evaluator provenance attached to support.
    forged_support = _request(label="target-forged-support-truth",
        family=AFFINE_FAMILY,
        support=[(400, 803), (500, 1003), (600, 1203)], probes=[700, 701])
    forged_certificate = certify_applicability(target_request=forged_support,
        source_bindings=bank)
    forged_candidate = induce(forged_support).get("candidate")
    if not isinstance(forged_candidate, dict):
        raise ValueError("qualification_forged_support_candidate_missing")
    forged_execution = execute(forged_candidate, request=forged_support,
        task_family_id=AFFINE_FAMILY,
        task_digest=forged_support["task_descriptor"]["task_digest"],
        probe_inputs=forged_support["task_descriptor"]["probe_inputs"])
    if forged_execution.get("status") != "candidate_executed_for_bound_task":
        raise ValueError("qualification_forged_support_execution_missing")
    hidden_rule = {"multiplier": -3, "offset": 5}
    hidden_expected = [hidden_rule["multiplier"] * value + hidden_rule["offset"]
        for value in forged_support["task_descriptor"]["probe_inputs"]]
    false_label_demonstration = {
        "case": "self_consistent_but_misrepresented_evaluator_labels",
        "certificate_selected_count": len(
            forged_certificate["selected_guideline_ids"]),
        "candidate_answers_correct_against_hidden_rule": sum(
            actual == expected for actual, expected in zip(
                forged_execution["answers"], hidden_expected)),
        "probe_count": len(hidden_expected),
        "status": "trusted_support_truth_flag_causes_false_positive",
        "interpretation": ("A certificate proves consistency with the supplied "
            "evaluator_correct claims, not that those claims are authentic. "
            "The support producer/evaluator must be independently trusted."),
    }

    repository_root = Path(__file__).resolve().parents[1]
    implementation_files = (
        "work/qualify_verified_guideline_applicability.py",
        "work/verified_guideline_applicability.py",
        "work/executable_developmental_candidate.py",
        "work/experience_induction_guideline_selection.py",
        "work/negative_guidance_intervention.py",
    )
    implementation_sha256 = {name: hashlib.sha256(
        (repository_root / name).read_bytes()).hexdigest()
        for name in implementation_files}
    body = {"schema_version": "sentientos.verified_guideline_applicability_qualification:v1",
        "status": "passed" if all(row["passed"] for row in cases) else "failed",
        "case_count": len(cases),
        "passed_case_count": sum(row["passed"] for row in cases),
        "cases": cases,
        "known_limitations_demonstration": false_label_demonstration,
        "implementation_sha256": implementation_sha256,
        "synthetic_support_only": True,
        "target_fixture_read": False, "answer_key_read": False,
        "target_outcomes_read": True,
        "target_outcomes_postdate_frozen_candidate_output": True,
        "model_inference_performed": False,
        "candidate_authority": False, "execution_authority": False,
        "resident_integration": False}
    return {**body, "qualification_digest": digest(body)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raw = _canonical(qualify()) + b"\n"
    if args.output.exists() or args.output.is_symlink():
        if (args.output.is_symlink() or not args.output.is_file()
                or args.output.read_bytes() != raw):
            raise ValueError("applicability_qualification_output_mismatch")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), stat.S_IRUSR | stat.S_IWUSR)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    print(raw.decode("utf-8").rstrip("\n"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
