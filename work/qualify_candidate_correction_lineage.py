"""Qualify candidate-correction lineage against synthetic local artifacts.

This CPU-only workbench qualification never reads a held-out task, answer key,
model output, or resident memory. Its evaluator-shaped artifacts are synthetic;
the fixture exercises the target evaluator's deterministic receipt constructor,
but cannot establish that the end-to-end scorer issued a receipt or that
candidate retirement improves cognition.
"""
from __future__ import annotations

import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import shutil
import sys
import tempfile
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work import candidate_correction_lineage as lineage
from work import executable_developmental_candidate as executable
from work import experience_induction_target_evaluation as target
from work.qualify_executable_developmental_candidate import _request
from sentientos.local_runtime_provisioning import semantic_digest


_IMPLEMENTATION_FILES = (
    "work/candidate_correction_lineage.py",
    "work/qualify_candidate_correction_lineage.py",
    "work/executable_developmental_candidate.py",
    "work/experience_induction_target_evaluation.py",
)


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _write_private(path: Path, value: Any) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    raw = _canonical(value) + b"\n"
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def _record(name: str, expected: Any, observed: Any) -> dict[str, Any]:
    return {"case": name, "passed": expected == observed,
        "expected": expected, "observed": observed}


def _assert_reject(action: Callable[[], Any]) -> str:
    try:
        action()
    except (OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        return str(exc) or type(exc).__name__
    return "accepted"


def _fresh_request(label: str, probes: list[int]
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    request = _request(family=executable.AFFINE_FAMILY, label=label,
        support=[(0, 7), (1, 10), (2, 13)], probes=probes)
    request["request_digest"] = executable._digest(request)
    induced = executable.induce(request)
    if induced.get("status") != "unique_bounded_candidate_induced":
        raise ValueError("synthetic_lineage_candidate_induction_failed")
    return request, induced["candidate"]


def _fixture(root: Path, label: str, probes: list[int]
        ) -> tuple[dict[str, Path], dict[str, Any], dict[str, Any]]:
    request, candidate = _fresh_request(label, probes)
    descriptor = request["task_descriptor"]
    result = executable.execute(candidate, request=request,
        task_family_id=descriptor["task_family_id"],
        task_digest=descriptor["task_digest"], probe_inputs=probes)
    if (result.get("status") != "candidate_executed_for_bound_task"
            or result.get("applicability") != "PASS"):
        raise ValueError("synthetic_lineage_candidate_execution_failed")

    fixture = root / label
    paths = {name: fixture / name for name in (
        "heldout", "freeze", "run", "lineage")}
    for path in paths.values():
        path.mkdir(mode=0o700, parents=True)
        os.chmod(path, 0o700)
        os.chmod(path.parent, 0o700)

    request_path = paths["heldout"] / "target-request" / "target-request.json"
    _write_private(request_path, request)
    prep = "sha256:" + hashlib.sha256(
        ("synthetic-preparation:" + label).encode()).hexdigest()
    binding = {"request_digest": request["request_digest"],
        "candidate_digest": candidate["candidate_digest"],
        "preparation_receipt_digest": prep}
    plan_body = {
        "schema_version": "synthetic.executable_candidate_heldout_plan:v1",
        "task_digest": descriptor["task_digest"],
        "target_probe_count": len(probes),
        "target_public_request_file_sha256": hashlib.sha256(
            request_path.read_bytes()).hexdigest(),
        "heldout_evaluation_performed": False,
        "target_keys_separate_from_request": True,
    }
    plan = {**plan_body, "plan_digest": target._digest(plan_body)}
    _write_private(paths["heldout"] / "heldout-plan.json", plan)
    freeze_body = {
        "schema_version": "synthetic.executable_candidate_freeze:v1",
        "heldout_plan_digest": plan["plan_digest"],
        "target_task_digest": descriptor["task_digest"],
        "executable_candidate_required": True,
        "executable_candidate_binding": binding,
    }
    freeze = {**freeze_body, "freeze_digest": target._digest(freeze_body)}
    _write_private(paths["freeze"] / "freeze.json", freeze)

    preregistration_digest = "sha256:" + hashlib.sha256(
        ("synthetic-preregistration:" + label).encode()).hexdigest()
    run_body = {
        "schema_version": "synthetic.executable_candidate_target_run:v1",
        "status": "all_ten_target_calls_completed",
        "run_preregistration_digest": preregistration_digest,
        "freeze_digest": freeze["freeze_digest"],
        "target_request_digest": binding["request_digest"],
        "target_task_digest": descriptor["task_digest"],
        "answer_key_read": False, "scoring_performed": False,
        "candidate_authority": False, "resident_integration": False,
    }
    run_digest = semantic_digest(run_body)
    run_receipt = {**run_body, "run_digest": run_digest}

    candidate_score_body = {
        "schema_version": "sentientos.executable_candidate_target_score:v1",
        "status": "preinference_candidate_scored_after_model_receipt_verification",
        "run_preregistration_digest": preregistration_digest,
        "candidate_digest": candidate["candidate_digest"],
        "target_request_digest": binding["request_digest"],
        "target_task_digest": descriptor["task_digest"],
        "run_digest": run_digest,
        "preparation_receipt_digest": prep,
        "answer_digest": result["answer_digest"],
        "correct_count": 1, "probe_count": len(probes),
        "model_inference_performed": False,
        "candidate_authority": False, "execution_authority": False,
        "resident_integration": False, "answer_values_included": False,
        "answer_vectors_included": False,
    }
    candidate_score = {**candidate_score_body,
        "score_digest": semantic_digest(candidate_score_body)}
    target_score_body = {
        "schema_version": "sentientos.experience_induction_target_score:v5",
        "status": "ten_arm_target_scored_after_receipt_verification",
        "run_digest": run_digest,
        "target_task_digest": descriptor["task_digest"],
        "answer_key_opened_after_receipt_verification": True,
        "candidate_authority": False, "resident_integration": False,
        "executable_candidate": candidate_score,
    }
    target_score = {**target_score_body,
        "score_digest": semantic_digest(target_score_body)}
    receipt = target.build_candidate_counterexample_receipt(
        candidate_score=candidate_score, target_score=target_score,
        target_request_digest=binding["request_digest"],
        candidate_digest=candidate["candidate_digest"],
        preparation_receipt_digest=prep)
    if receipt is None:
        raise ValueError("synthetic_counterexample_receipt_not_issued")
    _write_private(paths["run"] / "run-receipt.json", run_receipt)
    _write_private(paths["run"] / "target-score.json", target_score)
    _write_private(paths["run"] /
        "executable-candidate-counterexample-receipt.json", receipt)
    pair = (candidate, request)
    return paths, pair, receipt


def _install_candidate_verifier(pairs: dict[Path, tuple[dict[str, Any], dict[str, Any]]]
        ) -> Callable[..., Any]:
    original = target._verify_frozen_executable_candidate

    def verify(root: Path, freeze: dict[str, Any]):
        resolved = Path(root).resolve(strict=True)
        if resolved not in pairs:
            raise ValueError("synthetic_freeze_unbound")
        return pairs[resolved]

    target._verify_frozen_executable_candidate = verify
    return original


def _restore_candidate_verifier(original: Callable[..., Any]) -> None:
    target._verify_frozen_executable_candidate = original


def _hold_lineage_lock(root: str, ready: Any, release: Any) -> None:
    with lineage._lineage_lock(Path(root)):
        ready.set()
        release.wait(10)


def _implementation_digest(root: Path) -> str:
    digestor = hashlib.sha256()
    for relative in _IMPLEMENTATION_FILES:
        digestor.update(relative.encode("utf-8"))
        digestor.update(b"\0")
        digestor.update((root / relative).read_bytes())
        digestor.update(b"\0")
    return "sha256:" + digestor.hexdigest()


def qualify() -> dict[str, Any]:
    if os.name != "posix":
        raise ValueError("lineage_qualification_requires_posix_flock")
    cases: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="sentientos-lineage-qualification-") as temp:
        root = Path(temp)
        os.chmod(root, 0o700)
        first, second, third = (_fixture(root, name, probes) for name, probes in (
            ("case-one", [3, 4]), ("case-two", [5, 6]),
            ("case-three", [7, 8])))
        pairs = {entry[0]["freeze"].resolve(): entry[1]
            for entry in (first, second, third)}
        original = _install_candidate_verifier(pairs)
        try:
            paths, pair, receipt = first
            target_score = json.loads((paths["run"] / "target-score.json").read_text())
            candidate_score = target_score["executable_candidate"]
            binding = pair[1]
            reconstructed = target.build_candidate_counterexample_receipt(
                candidate_score=candidate_score, target_score=target_score,
                target_request_digest=binding["request_digest"],
                candidate_digest=pair[0]["candidate_digest"],
                preparation_receipt_digest=candidate_score[
                    "preparation_receipt_digest"])
            cases.append(_record("production_constructor_reproduces_error_receipt",
                receipt, reconstructed))

            perfect_candidate_body = dict(candidate_score)
            perfect_candidate_body.pop("score_digest")
            perfect_candidate_body["correct_count"] = perfect_candidate_body["probe_count"]
            perfect_candidate = {**perfect_candidate_body,
                "score_digest": semantic_digest(perfect_candidate_body)}
            perfect_target_body = dict(target_score)
            perfect_target_body.pop("score_digest")
            perfect_target_body["executable_candidate"] = perfect_candidate
            perfect_target = {**perfect_target_body,
                "score_digest": semantic_digest(perfect_target_body)}
            perfect_receipt = target.build_candidate_counterexample_receipt(
                candidate_score=perfect_candidate, target_score=perfect_target,
                target_request_digest=binding["request_digest"],
                candidate_digest=pair[0]["candidate_digest"],
                preparation_receipt_digest=candidate_score[
                    "preparation_receipt_digest"])
            cases.append(_record("perfect_score_suppresses_receipt", None,
                perfect_receipt))

            boolean_candidate_body = dict(candidate_score)
            boolean_candidate_body.pop("score_digest")
            boolean_candidate_body["correct_count"] = True
            boolean_candidate = {**boolean_candidate_body,
                "score_digest": semantic_digest(boolean_candidate_body)}
            boolean_target_body = dict(target_score)
            boolean_target_body.pop("score_digest")
            boolean_target_body["executable_candidate"] = boolean_candidate
            boolean_target = {**boolean_target_body,
                "score_digest": semantic_digest(boolean_target_body)}
            boolean_rejection = _assert_reject(lambda:
                target.build_candidate_counterexample_receipt(
                    candidate_score=boolean_candidate, target_score=boolean_target,
                    target_request_digest=binding["request_digest"],
                    candidate_digest=pair[0]["candidate_digest"],
                    preparation_receipt_digest=candidate_score[
                        "preparation_receipt_digest"]))
            cases.append(_record("boolean_count_rejected_by_production_constructor",
                "experience_target_counterexample_score_binding_invalid",
                boolean_rejection))

            tampered_candidate = dict(candidate_score)
            tampered_candidate["score_digest"] = "sha256:" + "0" * 64
            tampered_rejection = _assert_reject(lambda:
                target.build_candidate_counterexample_receipt(
                    candidate_score=tampered_candidate, target_score=target_score,
                    target_request_digest=binding["request_digest"],
                    candidate_digest=pair[0]["candidate_digest"],
                    preparation_receipt_digest=candidate_score[
                        "preparation_receipt_digest"]))
            cases.append(_record("altered_candidate_score_digest_rejected",
                "experience_target_counterexample_score_binding_invalid",
                tampered_rejection))

            appended = lineage.append_counterexample_event(
                heldout_root=paths["heldout"], freeze_root=paths["freeze"],
                run_root=paths["run"], lineage_root=paths["lineage"])
            cases.append(_record("valid_receipt_appended_once",
                "candidate_retired_by_verified_counterexample",
                appended.get("status")))
            eligibility = lineage.check_candidate_eligibility(
                freeze_root=paths["freeze"], lineage_root=paths["lineage"])
            cases.append(_record("retired_candidate_ineligible", "FAIL",
                eligibility.get("decision")))
            execution = lineage.execute_candidate_with_lineage(
                freeze_root=paths["freeze"], lineage_root=paths["lineage"])
            cases.append(_record("retired_candidate_execution_withheld",
                "candidate_execution_withheld", execution.get("status")))
            before = sorted(item.name for item in paths["lineage"].iterdir()
                if item.suffix == ".json")
            duplicate = _assert_reject(lambda: lineage.append_counterexample_event(
                heldout_root=paths["heldout"], freeze_root=paths["freeze"],
                run_root=paths["run"], lineage_root=paths["lineage"]))
            after = sorted(item.name for item in paths["lineage"].iterdir()
                if item.suffix == ".json")
            cases.append(_record("duplicate_receipt_rejected_without_change",
                ("candidate_lineage_receipt_already_consumed", before),
                (duplicate, after)))

            other_paths, _, _ = second
            other_eligibility = lineage.check_candidate_eligibility(
                freeze_root=other_paths["freeze"], lineage_root=paths["lineage"])
            cases.append(_record("different_candidate_not_retired", "PASS",
                other_eligibility.get("decision")))
            other_execution = lineage.execute_candidate_with_lineage(
                freeze_root=other_paths["freeze"], lineage_root=paths["lineage"])
            cases.append(_record("different_candidate_can_execute",
                "candidate_executed_after_lineage_check", other_execution.get("status")))

            binding_mutations = []
            for field in ("candidate_digest", "target_request_digest",
                    "target_task_digest", "run_digest", "target_score_digest",
                    "candidate_score_digest", "preparation_receipt_digest",
                    "candidate_answer_digest"):
                mutation_paths, _, mutation_receipt = _fixture(
                    root, "mutation-" + field, [9, 10])
                receipt_path = mutation_paths["run"] / (
                    "executable-candidate-counterexample-receipt.json")
                body = dict(mutation_receipt)
                body.pop("receipt_digest")
                body[field] = "sha256:" + hashlib.sha256(
                    ("mutated:" + field).encode()).hexdigest()
                mutated = {**body, "receipt_digest": semantic_digest(body)}
                receipt_path.write_bytes(_canonical(mutated) + b"\n")
                rejected = _assert_reject(lambda p=mutation_paths:
                    lineage.append_counterexample_event(
                        heldout_root=p["heldout"], freeze_root=p["freeze"],
                        run_root=p["run"], lineage_root=p["lineage"]))
                no_event = not any(item.suffix == ".json"
                    for item in mutation_paths["lineage"].iterdir())
                binding_mutations.append(rejected != "accepted" and no_event)
            cases.append(_record("receipt_binding_mutations_rejected_before_event",
                [True] * len(binding_mutations), binding_mutations))

            tamper_paths, _, _ = _fixture(root, "score-tamper", [11, 12])
            candidate_score_path = tamper_paths["run"] / "target-score.json"
            original_score = json.loads(candidate_score_path.read_text())
            changed_score = dict(original_score)
            changed_score["status"] = "tampered"
            candidate_score_path.write_bytes(_canonical(changed_score) + b"\n")
            score_rejection = _assert_reject(lambda: lineage.append_counterexample_event(
                heldout_root=tamper_paths["heldout"],
                freeze_root=tamper_paths["freeze"],
                run_root=tamper_paths["run"],
                lineage_root=tamper_paths["lineage"]))
            cases.append(_record("changed_score_rejected_before_event", True,
                score_rejection != "accepted" and not any(
                    item.suffix == ".json"
                    for item in tamper_paths["lineage"].iterdir())))

            chain_paths = [first, second, third]
            chain_root = root / "three-event-chain"
            chain_root.mkdir(mode=0o700)
            for entry in chain_paths:
                p, _, _ = entry
                lineage.append_counterexample_event(heldout_root=p["heldout"],
                    freeze_root=p["freeze"], run_root=p["run"],
                    lineage_root=chain_root)
            valid_chain = lineage._load_chain(chain_root)
            cases.append(_record("three_event_chain_loads", 3, len(valid_chain)))

            def copied_chain(name: str) -> Path:
                destination = root / ("tamper-" + name)
                shutil.copytree(chain_root, destination)
                os.chmod(destination, 0o700)
                return destination

            edited = copied_chain("edited")
            event_path = edited / "00000001.json"
            event = json.loads(event_path.read_text())
            event["status"] = "edited"
            event_path.write_bytes(_canonical(event) + b"\n")
            cases.append(_record("edited_event_rejected", True,
                _assert_reject(lambda: lineage._load_chain(edited)) != "accepted"))

            missing = copied_chain("missing-interior")
            (missing / "00000002.json").unlink()
            cases.append(_record("missing_interior_event_rejected", True,
                _assert_reject(lambda: lineage._load_chain(missing)) != "accepted"))

            reordered = copied_chain("reordered")
            left = (reordered / "00000001.json").read_bytes()
            right = (reordered / "00000003.json").read_bytes()
            (reordered / "00000001.json").write_bytes(right)
            (reordered / "00000003.json").write_bytes(left)
            cases.append(_record("reordered_events_rejected", True,
                _assert_reject(lambda: lineage._load_chain(reordered)) != "accepted"))

            boolean_sequence = copied_chain("boolean-sequence")
            event_path = boolean_sequence / "00000001.json"
            event = json.loads(event_path.read_text())
            body = dict(event)
            body.pop("event_digest")
            body["sequence"] = True
            event = {**body, "event_digest": lineage._digest(body)}
            event_path.write_bytes(_canonical(event) + b"\n")
            cases.append(_record("boolean_sequence_rejected", True,
                _assert_reject(lambda: lineage._load_chain(boolean_sequence))
                    != "accepted"))

            extra_event = copied_chain("extra-event-field")
            event_path = extra_event / "00000001.json"
            event = json.loads(event_path.read_text())
            body = dict(event)
            body.pop("event_digest")
            body["answers"] = [1, 2]
            event = {**body, "event_digest": lineage._digest(body)}
            event_path.write_bytes(_canonical(event) + b"\n")
            cases.append(_record("extra_event_answer_field_rejected", True,
                _assert_reject(lambda: lineage._load_chain(extra_event))
                    != "accepted"))

            extra_receipt = copied_chain("extra-receipt-answer-field")
            event_path = extra_receipt / "00000001.json"
            event = json.loads(event_path.read_text())
            body = dict(event)
            body.pop("event_digest")
            receipt_body = dict(body["counterexample_receipt"])
            receipt_body["answer_values"] = [8, 11]
            receipt = {**receipt_body,
                "receipt_digest": semantic_digest(receipt_body)}
            body["counterexample_receipt"] = receipt
            event = {**body, "event_digest": lineage._digest(body)}
            event_path.write_bytes(_canonical(event) + b"\n")
            cases.append(_record("receipt_answer_material_rejected", True,
                _assert_reject(lambda: lineage._load_chain(extra_receipt))
                    != "accepted"))

            partial = copied_chain("partial-write")
            (partial / "00000003.json").write_bytes(b"{\"partial\":")
            cases.append(_record("partial_event_rejected", True,
                _assert_reject(lambda: lineage._load_chain(partial)) != "accepted"))

            if multiprocessing.get_start_method(allow_none=True) is None:
                multiprocessing.set_start_method("fork")
            context = multiprocessing.get_context("fork")
            ready, release = context.Event(), context.Event()
            holder = context.Process(target=_hold_lineage_lock,
                args=(str(paths["lineage"]), ready, release))
            holder.start()
            lock_observation = "holder_failed"
            try:
                if ready.wait(5):
                    lock_observation = _assert_reject(lambda:
                        lineage.check_candidate_eligibility(
                            freeze_root=paths["freeze"],
                            lineage_root=paths["lineage"]))
            finally:
                release.set()
                holder.join(10)
                if holder.is_alive():
                    holder.terminate()
                    holder.join()
            cases.append(_record("concurrent_operation_fails_closed",
                "candidate_lineage_operation_already_in_progress",
                lock_observation))
        finally:
            _restore_candidate_verifier(original)

    root = Path(__file__).resolve().parents[1]
    digestor = hashlib.sha256()
    for relative in _IMPLEMENTATION_FILES:
        digestor.update(relative.encode("utf-8"))
        digestor.update(b"\0")
        digestor.update((root / relative).read_bytes())
        digestor.update(b"\0")
    body = {
        "schema_version": "sentientos.candidate_correction_lineage_qualification:v1",
        "status": "passed" if all(case["passed"] for case in cases) else "failed",
        "case_count": len(cases),
        "passed_case_count": sum(case["passed"] for case in cases),
        "cases": cases,
        "implementation_files": list(_IMPLEMENTATION_FILES),
        "implementation_digest": "sha256:" + digestor.hexdigest(),
        "synthetic_evaluator_artifacts_only": True,
        "target_fixture_read": False, "answer_key_read": False,
        "model_inference_performed": False, "gpu_used": False,
        "candidate_authority": False, "execution_authority": False,
        "resident_integration": False,
        "external_head_anchor_qualified": False,
    }
    return {**body, "qualification_digest": lineage._digest(body)}


def main() -> int:
    report = qualify()
    print(_canonical(report).decode("utf-8"))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
