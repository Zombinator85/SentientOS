"""Retire an exact-scope executable candidate after scored counterevidence.

This workbench lineage is non-authoritative. It accepts only a counterexample
receipt emitted beside a completed target score, rechecks its bindings, and
appends a private hash-chained event. The chain detects content changes,
missing interior events, and partial writes. Without an external head anchor it
cannot detect deletion of the newest tail event; it is not a signature or
protection against its owner rewriting the entire private store.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from typing import Any, Iterator

# Direct script invocation sets sys.path[0] to work/, not the repository root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from work import experience_induction_target_evaluation as target

_RECEIPT_SCHEMA = "sentientos.executable_candidate_counterexample_receipt:v1"
_EVENT_SCHEMA = "sentientos.executable_candidate_correction_event:v1"
_RECEIPT_FIELDS = frozenset({
    "schema_version", "status", "issuer", "target_task_digest",
    "target_request_digest", "run_digest", "target_score_digest",
    "candidate_score_digest", "candidate_digest",
    "preparation_receipt_digest", "candidate_answer_digest",
    "correct_count", "probe_count", "incorrect_count", "counterexample_scope",
    "answer_values_included", "answer_vectors_included", "candidate_authority",
    "execution_authority", "resident_integration", "receipt_digest",
})
_EVENT_FIELDS = frozenset({
    "schema_version", "status", "sequence", "previous_event_digest",
    "candidate_digest", "target_task_digest", "counterexample_receipt",
    "candidate_authority", "execution_authority", "resident_integration",
    "event_digest",
})


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest(value: Any) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _private_dir(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("candidate_lineage_directory_invalid")
    resolved = path.resolve(strict=True)
    if (not resolved.is_dir()
            or resolved.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
        raise ValueError("candidate_lineage_directory_invalid")
    return resolved


def _ensure_private_dir(path: Path) -> Path:
    if path.exists() or path.is_symlink():
        return _private_dir(path)
    parent = _private_dir(path.parent)
    os.mkdir(parent / path.name, 0o700)
    _fsync_directory(parent)
    return _private_dir(parent / path.name)


@contextmanager
def _lineage_lock(lineage_root: Path) -> Iterator[None]:
    """Serialize cooperating event appends and candidate executions locally.

    The persistent sibling lock file is protected by a kernel advisory lock;
    process exit releases the lock without leaving a stale-lock condition.
    """
    parent = _private_dir(lineage_root.parent)
    if lineage_root.exists() or lineage_root.is_symlink():
        _private_dir(lineage_root)
    lock_path = parent / (lineage_root.name + ".lock")
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(lock_path, flags, 0o600)
    except OSError as exc:
        raise ValueError("candidate_lineage_lock_path_invalid") from exc
    locked = False
    try:
        metadata = os.fstat(descriptor)
        if (not stat.S_ISREG(metadata.st_mode)
                or metadata.st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
            raise ValueError("candidate_lineage_lock_file_invalid")
        try:
            import fcntl
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError("candidate_lineage_operation_already_in_progress") from exc
        except ImportError as exc:
            raise ValueError("candidate_lineage_process_lock_unavailable") from exc
        locked = True
        yield
    finally:
        if locked:
            import fcntl
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def _fsync_directory(path: Path) -> None:
    """Persist directory-entry changes before reporting durable lineage."""
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(
        os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _read(path: Path, *, maximum: int = 8_000_000) -> dict[str, Any]:
    return target._read(path, maximum=maximum)


def _verified_counterexample(*, heldout_root: Path, freeze_root: Path,
        run_root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    """Rebind the receipt to the target score, run, candidate, and request."""
    heldout_root = _private_dir(heldout_root)
    freeze_root = _private_dir(freeze_root)
    run_root = _private_dir(run_root)
    freeze = _read(freeze_root / "freeze.json")
    candidate_pair = target._verify_frozen_executable_candidate(freeze_root, freeze)
    if candidate_pair is None:
        raise ValueError("candidate_lineage_candidate_missing")
    candidate, request = candidate_pair
    plan = _read(heldout_root / "heldout-plan.json")
    plan_body = dict(plan)
    plan_digest = plan_body.pop("plan_digest", None)
    request_path = heldout_root / "target-request" / "target-request.json"
    heldout_request = _read(request_path)
    freeze_body = dict(freeze)
    freeze_digest = freeze_body.pop("freeze_digest", None)
    run = _read(run_root / "run-receipt.json")
    run_body = dict(run)
    run_digest = run_body.pop("run_digest", None)
    score = _read(run_root / "target-score.json")
    score_body = dict(score)
    score_digest = score_body.pop("score_digest", None)
    candidate_score = score.get("executable_candidate")
    if not isinstance(candidate_score, dict):
        raise ValueError("candidate_lineage_candidate_score_missing")
    candidate_score_body = dict(candidate_score)
    candidate_score_digest = candidate_score_body.pop("score_digest", None)
    receipt_path = run_root / "executable-candidate-counterexample-receipt.json"
    receipt = _read(receipt_path)
    receipt_body = dict(receipt)
    receipt_digest = receipt_body.pop("receipt_digest", None)
    binding = freeze.get("executable_candidate_binding")
    descriptor = request.get("task_descriptor", {})
    if not isinstance(binding, dict):
        raise ValueError("candidate_lineage_candidate_binding_invalid")
    from work.executable_developmental_candidate import execute
    expected_result = execute(candidate, request=request,
        task_family_id=descriptor.get("task_family_id"),
        task_digest=descriptor.get("task_digest"),
        probe_inputs=descriptor.get("probe_inputs", []))

    from sentientos.local_runtime_provisioning import semantic_digest

    if (expected_result.get("status") != "candidate_executed_for_bound_task"
            or expected_result.get("applicability") != "PASS"
            or plan_digest != target._digest(plan_body)
            or freeze_digest != target._digest(freeze_body)
            or plan.get("task_digest") != descriptor.get("task_digest")
            or hashlib.sha256(request_path.read_bytes()).hexdigest()
                != plan.get("target_public_request_file_sha256")
            or target._digest({key: value for key, value in heldout_request.items()
                if key != "request_digest"})
                != target._digest({key: value for key, value in request.items()
                    if key != "request_digest"})
            or freeze.get("heldout_plan_digest") != plan_digest
            or freeze.get("target_task_digest") != plan.get("task_digest")
            or freeze.get("executable_candidate_required") is not True
            or plan.get("heldout_evaluation_performed") is not False
            or plan.get("target_keys_separate_from_request") is not True
            or run_digest != semantic_digest(run_body)
            or run.get("status") != "all_ten_target_calls_completed"
            or run.get("answer_key_read") is not False
            or run.get("scoring_performed") is not False
            or run.get("candidate_authority") is not False
            or run.get("resident_integration") is not False
            or run.get("freeze_digest") != freeze.get("freeze_digest")
            or run.get("target_request_digest") != binding.get("request_digest")
            or run.get("target_task_digest") != plan.get("task_digest")
            or candidate_score.get("run_preregistration_digest")
                != run.get("run_preregistration_digest")
            or score_digest != semantic_digest(score_body)
            or score.get("status") != "ten_arm_target_scored_after_receipt_verification"
            or score.get("run_digest") != run_digest
            or score.get("target_task_digest") != plan.get("task_digest")
            or score.get("answer_key_opened_after_receipt_verification") is not True
            or score.get("candidate_authority") is not False
            or score.get("resident_integration") is not False
            or candidate_score_digest != semantic_digest(candidate_score_body)
            or candidate_score.get("status")
                != "preinference_candidate_scored_after_model_receipt_verification"
            or candidate_score.get("candidate_digest")
                != candidate.get("candidate_digest")
            or candidate_score.get("target_request_digest")
                != binding.get("request_digest")
            or candidate_score.get("target_task_digest") != plan.get("task_digest")
            or candidate_score.get("run_digest") != run_digest
            or candidate_score.get("preparation_receipt_digest")
                != binding.get("preparation_receipt_digest")
            or candidate_score.get("answer_digest")
                != expected_result.get("answer_digest")
            or type(candidate_score.get("correct_count")) is not int
            or type(candidate_score.get("probe_count")) is not int
            or candidate_score.get("probe_count")
                != len(descriptor.get("probe_inputs", []))
            or candidate_score.get("candidate_authority") is not False
            or candidate_score.get("execution_authority") is not False
            or candidate_score.get("resident_integration") is not False
            or receipt_digest != semantic_digest(receipt_body)
            or set(receipt) != _RECEIPT_FIELDS
            or receipt.get("schema_version") != _RECEIPT_SCHEMA
            or receipt.get("status")
                != "evaluator_verified_counterexample_for_bound_candidate"
            or receipt.get("issuer")
                != "experience_induction_target_evaluation.score"
            or receipt.get("target_task_digest") != plan.get("task_digest")
            or receipt.get("target_request_digest") != binding.get("request_digest")
            or receipt.get("run_digest") != run_digest
            or receipt.get("target_score_digest") != score_digest
            or receipt.get("candidate_score_digest") != candidate_score_digest
            or receipt.get("candidate_digest") != candidate.get("candidate_digest")
            or receipt.get("preparation_receipt_digest")
                != binding.get("preparation_receipt_digest")
            or receipt.get("candidate_answer_digest")
                != candidate_score.get("answer_digest")
            or type(receipt.get("correct_count")) is not int
            or type(receipt.get("probe_count")) is not int
            or receipt.get("correct_count")
                != candidate_score.get("correct_count")
            or receipt.get("probe_count") != candidate_score.get("probe_count")
            or not 0 <= receipt["correct_count"] < receipt["probe_count"]
            or type(receipt.get("incorrect_count")) is not int
            or receipt.get("incorrect_count")
                != receipt["probe_count"] - receipt["correct_count"]
            or receipt.get("counterexample_scope")
                != "at_least_one_error_within_bound_task_probe_set"
            or receipt.get("answer_values_included") is not False
            or receipt.get("answer_vectors_included") is not False
            or receipt.get("candidate_authority") is not False
            or receipt.get("execution_authority") is not False
            or receipt.get("resident_integration") is not False):
        raise ValueError("candidate_lineage_counterexample_binding_invalid")
    return candidate, receipt


def _load_chain(lineage_root: Path) -> list[dict[str, Any]]:
    if lineage_root.is_symlink():
        raise ValueError("candidate_lineage_directory_invalid")
    if not lineage_root.exists():
        return []
    lineage_root = _private_dir(lineage_root)
    files = sorted(lineage_root.iterdir(), key=lambda path: path.name)
    events: list[dict[str, Any]] = []
    previous = None
    from sentientos.local_runtime_provisioning import semantic_digest
    for index, path in enumerate(files, 1):
        expected_name = f"{index:08d}.json"
        if path.name != expected_name or path.is_symlink() or not path.is_file():
            raise ValueError("candidate_lineage_event_roster_invalid")
        event = _read(path, maximum=256_000)
        body = dict(event)
        recorded = body.pop("event_digest", None)
        receipt = body.get("counterexample_receipt")
        if not isinstance(receipt, dict):
            raise ValueError("candidate_lineage_event_receipt_missing")
        receipt_body = dict(receipt)
        receipt_digest = receipt_body.pop("receipt_digest", None)
        if (recorded != _digest(body)
                or set(event) != _EVENT_FIELDS
                or event.get("schema_version") != _EVENT_SCHEMA
                or type(event.get("sequence")) is not int
                or event.get("sequence") != index
                or event.get("previous_event_digest") != previous
                or event.get("status") != "candidate_retired_by_verified_counterexample"
                or event.get("candidate_authority") is not False
                or event.get("execution_authority") is not False
                or event.get("resident_integration") is not False
                or receipt_digest != semantic_digest(receipt_body)
                or set(receipt) != _RECEIPT_FIELDS
                or receipt.get("schema_version") != _RECEIPT_SCHEMA
                or receipt.get("status")
                    != "evaluator_verified_counterexample_for_bound_candidate"
                or receipt.get("issuer")
                    != "experience_induction_target_evaluation.score"
                or type(receipt.get("correct_count")) is not int
                or type(receipt.get("probe_count")) is not int
                or not 0 <= receipt["correct_count"] < receipt["probe_count"]
                or type(receipt.get("incorrect_count")) is not int
                or receipt.get("incorrect_count")
                    != receipt["probe_count"] - receipt["correct_count"]
                or receipt.get("counterexample_scope")
                    != "at_least_one_error_within_bound_task_probe_set"
                or receipt.get("answer_values_included") is not False
                or receipt.get("answer_vectors_included") is not False
                or receipt.get("candidate_authority") is not False
                or receipt.get("execution_authority") is not False
                or receipt.get("resident_integration") is not False
                or event.get("candidate_digest") != receipt.get("candidate_digest")
                or event.get("target_task_digest") != receipt.get("target_task_digest")):
            raise ValueError("candidate_lineage_event_chain_invalid")
        events.append(event)
        previous = recorded
    return events


def append_counterexample_event(*, heldout_root: Path, freeze_root: Path,
        run_root: Path, lineage_root: Path) -> dict[str, Any]:
    """Append a retirement event only after rechecking the evaluator receipt."""
    with _lineage_lock(lineage_root):
        lineage_root = _ensure_private_dir(lineage_root)
        candidate, receipt = _verified_counterexample(
            heldout_root=heldout_root, freeze_root=freeze_root,
            run_root=run_root)
        events = _load_chain(lineage_root)
        if any(row.get("counterexample_receipt", {}).get("receipt_digest")
                == receipt.get("receipt_digest") for row in events):
            raise ValueError("candidate_lineage_receipt_already_consumed")
        previous = events[-1].get("event_digest") if events else None
        body = {
            "schema_version": _EVENT_SCHEMA,
            "status": "candidate_retired_by_verified_counterexample",
            "sequence": len(events) + 1,
            "previous_event_digest": previous,
            "candidate_digest": candidate["candidate_digest"],
            "target_task_digest": receipt["target_task_digest"],
            "counterexample_receipt": receipt,
            "candidate_authority": False,
            "execution_authority": False,
            "resident_integration": False,
        }
        event = {**body, "event_digest": _digest(body)}
        destination = lineage_root / f"{len(events) + 1:08d}.json"
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL
            | getattr(os, "O_NOFOLLOW", 0), 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(_canonical(event) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        _fsync_directory(lineage_root)
    return {"status": body["status"], "candidate_digest": body["candidate_digest"],
        "event_digest": event["event_digest"], "sequence": body["sequence"],
        "answer_values_included": False, "candidate_authority": False,
        "resident_integration": False}


def check_candidate_eligibility(*, freeze_root: Path,
        lineage_root: Path) -> dict[str, Any]:
    """Fail closed for a retired candidate; otherwise check exact task scope."""
    with _lineage_lock(lineage_root):
        return _check_candidate_eligibility_locked(freeze_root=freeze_root,
            lineage_root=lineage_root)


def _check_candidate_eligibility_locked(*, freeze_root: Path,
        lineage_root: Path) -> dict[str, Any]:
    """Read eligibility while the caller owns the lineage lock."""
    freeze_root = _private_dir(freeze_root)
    freeze = _read(freeze_root / "freeze.json")
    candidate_pair = target._verify_frozen_executable_candidate(freeze_root, freeze)
    if candidate_pair is None:
        raise ValueError("candidate_lineage_candidate_missing")
    candidate, request = candidate_pair
    events = _load_chain(lineage_root)
    matches = [event for event in events
        if event.get("candidate_digest") == candidate.get("candidate_digest")]
    if matches:
        latest = matches[-1]
        return {"decision": "FAIL", "reason": "candidate_retired",
            "candidate_digest": candidate["candidate_digest"],
            "retirement_event_digest": latest["event_digest"],
            "retirement_event_count": len(matches),
            "candidate_authority": False, "resident_integration": False}
    descriptor = request["task_descriptor"]
    applicability = target_candidate_applicability(candidate, request=request,
        family=descriptor["task_family_id"], task_digest=descriptor["task_digest"],
        probes=descriptor["probe_inputs"])
    return {**applicability, "candidate_digest": candidate["candidate_digest"],
        "lineage_event_count": len(events), "candidate_authority": False,
        "resident_integration": False}


def execute_candidate_with_lineage(*, freeze_root: Path,
        lineage_root: Path) -> dict[str, Any]:
    """Provide a workbench execution path that consumes retirement state."""
    with _lineage_lock(lineage_root):
        eligibility = _check_candidate_eligibility_locked(
            freeze_root=freeze_root, lineage_root=lineage_root)
        if eligibility.get("decision") != "PASS":
            return {"status": "candidate_execution_withheld",
                "decision": eligibility.get("decision"),
                "reason": eligibility.get("reason"),
                "candidate_digest": eligibility.get("candidate_digest"),
                "candidate_authority": False, "resident_integration": False}
        freeze_root = _private_dir(freeze_root)
        freeze = _read(freeze_root / "freeze.json")
        candidate_pair = target._verify_frozen_executable_candidate(
            freeze_root, freeze)
        if candidate_pair is None:
            raise ValueError("candidate_lineage_candidate_missing")
        candidate, request = candidate_pair
        descriptor = request["task_descriptor"]
        from work.executable_developmental_candidate import execute
        result = execute(candidate, request=request,
            task_family_id=descriptor["task_family_id"],
            task_digest=descriptor["task_digest"],
            probe_inputs=descriptor["probe_inputs"])
        if (result.get("status") != "candidate_executed_for_bound_task"
                or result.get("applicability") != "PASS"):
            raise ValueError("candidate_lineage_execution_after_pass_invalid")
        return {"status": "candidate_executed_after_lineage_check",
            "candidate_digest": candidate["candidate_digest"],
            "answer_digest": result["answer_digest"],
            "probe_count": len(result["answers"]),
            "eligibility_event_count": eligibility.get("lineage_event_count", 0),
            "candidate_authority": False, "execution_authority": False,
            "resident_integration": False}


def target_candidate_applicability(candidate: dict[str, Any], *,
        request: dict[str, Any], family: str,
        task_digest: str, probes: list[int]) -> dict[str, Any]:
    from work.executable_developmental_candidate import applicability
    return applicability(candidate, request=request, task_family_id=family,
        task_digest=task_digest, probe_inputs=probes)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    append = sub.add_parser("append-counterexample")
    append.add_argument("--heldout-root", type=Path, required=True)
    append.add_argument("--freeze-root", type=Path, required=True)
    append.add_argument("--run-root", type=Path, required=True)
    append.add_argument("--lineage-root", type=Path, required=True)
    eligibility = sub.add_parser("check-eligibility")
    eligibility.add_argument("--freeze-root", type=Path, required=True)
    eligibility.add_argument("--lineage-root", type=Path, required=True)
    execute = sub.add_parser("execute-bound-candidate")
    execute.add_argument("--freeze-root", type=Path, required=True)
    execute.add_argument("--lineage-root", type=Path, required=True)
    args = parser.parse_args()
    if args.action == "append-counterexample":
        result = append_counterexample_event(heldout_root=args.heldout_root,
            freeze_root=args.freeze_root, run_root=args.run_root,
            lineage_root=args.lineage_root)
    elif args.action == "check-eligibility":
        result = check_candidate_eligibility(freeze_root=args.freeze_root,
            lineage_root=args.lineage_root)
    else:
        result = execute_candidate_with_lineage(freeze_root=args.freeze_root,
            lineage_root=args.lineage_root)
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
