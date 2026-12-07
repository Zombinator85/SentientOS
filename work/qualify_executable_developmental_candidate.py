"""Run the public, answer-key-free executable-candidate contract matrix.

This is a deterministic workbench qualification, not a model benchmark. It
uses only hand-authored toy support rows and synthetic task digests. It never
opens target fixtures or scores target answers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work.executable_developmental_candidate import (
    AFFINE_FAMILY,
    DSL,
    MODULAR_FAMILY,
    applicability,
    execute,
    find_disagreement_witness,
    induce,
)


_IMPLEMENTATION_FILES = (
    "work/executable_developmental_candidate.py",
    "work/qualify_executable_developmental_candidate.py",
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _synthetic_digest(label: str) -> str:
    return "sha256:" + hashlib.sha256(
        ("public-contract-case:" + label).encode("utf-8")).hexdigest()


def _implementation_digest() -> str:
    """Bind a qualification receipt to the exact code it exercises."""
    repository_root = Path(__file__).resolve().parents[1]
    digestor = hashlib.sha256()
    for relative_path in _IMPLEMENTATION_FILES:
        source = repository_root / relative_path
        if source.is_symlink() or not source.is_file():
            raise ValueError("qualification_implementation_source_invalid")
        digestor.update(relative_path.encode("utf-8"))
        digestor.update(b"\0")
        digestor.update(source.read_bytes())
        digestor.update(b"\0")
    return "sha256:" + digestor.hexdigest()


def _request(*, family: str, label: str, support: list[tuple[int, int]],
        probes: list[int]) -> dict[str, Any]:
    descriptor = {
        "task_family_id": family,
        "task_digest": _synthetic_digest(label),
        "probe_inputs": list(probes),
        "probe_count": len(probes),
    }
    return {
        "schema_version": "public_executable_candidate_contract:v1",
        "task_descriptor": descriptor,
        "target_support_examples": [
            {"probe_input": x, "observed_answer": y,
                "evaluator_correct": True}
            for x, y in support],
        "answer_keys_included": False,
        "target_probes_included": True,
        "model_inference_performed": False,
        "candidate_authority": False,
        "resident_integration": False,
    }


def _case(name: str, expected: Any, observed: Any,
        inputs: Any = None) -> dict[str, Any]:
    return {"case": name, "inputs": inputs, "expected": expected,
        "observed": observed, "passed": expected == observed,
        "oracle_consulted": False}


def qualify() -> dict[str, Any]:
    unique_request = _request(family=AFFINE_FAMILY,
        label="unique-affine-fit", support=[(0, 7), (1, 10), (2, 13)],
        probes=[3, 4])
    unique = induce(unique_request)
    candidate = unique["candidate"]
    unique_gate = applicability(candidate, request=unique_request,
        task_family_id=AFFINE_FAMILY,
        task_digest=unique_request["task_descriptor"]["task_digest"],
        probe_inputs=[3, 4])

    ambiguous_request = _request(family=MODULAR_FAMILY,
        label="underdetermined-modular-support",
        support=[(0, 0), (15, 0)], probes=[18, 19])
    ambiguous = induce(ambiguous_request)
    modulus_three = {"dsl": DSL, "operator": "integer_modular_residue",
        "modulus": 3}
    modulus_five = {"dsl": DSL, "operator": "integer_modular_residue",
        "modulus": 5}
    witness = find_disagreement_witness(modulus_three, modulus_five,
        domain_min=0, domain_max=15)

    inconsistent = induce(_request(family=AFFINE_FAMILY,
        label="inconsistent-affine-support",
        support=[(0, 0), (1, 1), (2, 3)], probes=[4, 5]))

    held_task = unique_request["task_descriptor"]["task_digest"]
    new_task = _synthetic_digest("different-affine-task")
    new_task_gate = applicability(candidate, request=unique_request,
        task_family_id=AFFINE_FAMILY,
        task_digest=new_task, probe_inputs=[3, 4])
    new_task_execution = execute(candidate, request=unique_request,
        task_family_id=AFFINE_FAMILY, task_digest=new_task,
        probe_inputs=[3, 4])
    wrong_family_gate = applicability(candidate, request=unique_request,
        task_family_id=MODULAR_FAMILY, task_digest=held_task,
        probe_inputs=[3, 4])
    wrong_family_execution = execute(candidate, request=unique_request,
        task_family_id=MODULAR_FAMILY, task_digest=held_task,
        probe_inputs=[3, 4])
    changed_probe_execution = execute(candidate, request=unique_request,
        task_family_id=AFFINE_FAMILY, task_digest=held_task,
        probe_inputs=[3, 4, 5])

    cases = [
        _case("unique_fit_candidate_emitted",
            ("unique_bounded_candidate_induced", True),
            (unique["status"], candidate is not None),
            {"family": AFFINE_FAMILY,
                "support": [[0, 7], [1, 10], [2, 13]], "probes": [3, 4]}),
        _case("unique_fit_exact_scope_passes",
            ("PASS", "candidate_executed_for_bound_task"),
            (unique_gate["decision"], execute(candidate,
                request=unique_request, task_family_id=AFFINE_FAMILY,
                task_digest=held_task, probe_inputs=[3, 4])["status"]),
            {"task_digest": held_task, "probes": [3, 4]}),
        _case("ambiguous_support_preserved",
            ("ambiguous_within_declared_dsl", None),
            (ambiguous["status"], ambiguous["candidate"]),
            {"family": MODULAR_FAMILY, "support": [[0, 0], [15, 0]]}),
        _case("ambiguous_rules_retained",
            ([3, 5, 15], True),
            (sorted(rule["modulus"]
                for rule in ambiguous["compatible_rules"]),
                ambiguous["compatible_rule_set_digest"].startswith("sha256:")),
            {"expected_moduli": [3, 5, 15]}),
        _case("oracle_free_disagreement_witness",
            ("disagreement_witness_found", 3, 0, 3, False),
            (witness["status"], witness["input"],
                witness["left_prediction"], witness["right_prediction"],
                witness["oracle_consulted"]),
            {"left_modulus": 3, "right_modulus": 5, "domain": [0, 15]}),
        _case("inconsistent_support_rejected",
            ("no_rule_in_declared_dsl_fits_support", None),
            (inconsistent["status"], inconsistent["candidate"]),
            {"family": AFFINE_FAMILY,
                "support": [[0, 0], [1, 1], [2, 3]]}),
        _case("new_task_unknown_and_withheld",
            ("UNKNOWN", "execution_withheld", None),
            (new_task_gate["decision"], new_task_execution["status"],
                new_task_execution["answers"]),
            {"same_family": AFFINE_FAMILY, "task_digest": new_task}),
        _case("wrong_family_fail_and_withheld",
            ("FAIL", "execution_withheld", None),
            (wrong_family_gate["decision"], wrong_family_execution["status"],
                wrong_family_execution["answers"]),
            {"family": MODULAR_FAMILY, "task_digest": held_task}),
        _case("changed_probe_scope_fail_and_withheld",
            ("FAIL", "execution_withheld", None),
            (changed_probe_execution["applicability"],
                changed_probe_execution["status"],
                changed_probe_execution["answers"]),
            {"bound_probes": [3, 4], "attempted_probes": [3, 4, 5]}),
    ]

    mutations = []
    for name, mutate in (
            ("answer_key_field", lambda r: r.update({"answer_key": "sealed"})),
            ("authority_flag", lambda r: r.update({"candidate_authority": True})),
            ("probe_disclosure_flag", lambda r: r.update(
                {"target_probes_included": False})),
            ("unknown_top_level_field", lambda r: r.update(
                {"unexpected_payload": "rejected"})),
            ("probe_count_mismatch", lambda r: r["task_descriptor"].update(
                {"probe_count": 999})),
            ("probe_count_boolean", lambda r: r["task_descriptor"].update(
                {"probe_count": True}))):
        request = _request(family=AFFINE_FAMILY, label="request-" + name,
            support=[(0, 7), (1, 10)],
            probes=[3] if name == "probe_count_boolean" else [3, 4])
        mutate(request)
        try:
            induce(request)
            observed = "accepted"
        except ValueError as exc:
            observed = str(exc)
        mutations.append({"case": "request_rejected_" + name,
            "inputs": {"mutated_field": name}, "expected": "rejected",
            "observed": observed, "passed": observed != "accepted",
            "oracle_consulted": False})

    cases.extend(mutations)
    body = {
        "schema_version": "sentientos.executable_candidate_public_contract_qualification:v2",
        "status": "passed" if all(row["passed"] for row in cases) else "failed",
        "case_count": len(cases),
        "passed_case_count": sum(row["passed"] for row in cases),
        "cases": cases,
        "qualification_implementation_files": list(_IMPLEMENTATION_FILES),
        "qualification_implementation_digest": _implementation_digest(),
        "synthetic_examples_only": True,
        "target_fixture_read": False,
        "answer_key_read": False,
        "model_inference_performed": False,
        "candidate_authority": False,
        "execution_authority": False,
        "resident_integration": False,
    }
    return {**body, "qualification_digest": "sha256:" + hashlib.sha256(
        _canonical(body)).hexdigest()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path,
        help="optionally write an immutable JSON qualification receipt")
    args = parser.parse_args()
    report = qualify()
    raw = _canonical(report) + b"\n"
    if args.output is not None:
        destination = args.output
        if destination.exists() or destination.is_symlink():
            if (destination.is_symlink() or not destination.is_file()
                    or destination.read_bytes() != raw):
                raise ValueError("qualification_existing_output_mismatch")
        else:
            fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                | getattr(os, "O_NOFOLLOW", 0), stat.S_IRUSR | stat.S_IWUSR)
            with os.fdopen(fd, "wb") as stream:
                stream.write(raw)
                stream.flush()
                os.fsync(stream.fileno())
    print(raw.decode("utf-8").rstrip("\n"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
