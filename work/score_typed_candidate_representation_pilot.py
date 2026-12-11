"""Verify and independently score a completed private typed-candidate pilot."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any

_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

_ARMS = (
    "no_history", "raw_experience", "sham_memory", "proposition",
    "prescription", "conditional_prescription", "full_typed",
)
_BLOCKS = (
    "typed-candidate-block-02", "typed-candidate-block-03",
    "typed-candidate-block-04", "typed-candidate-block-05",
)


def _read_json(path: Path, *, maximum: int = 8_000_000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("typed_candidate_score_input_invalid")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("typed_candidate_score_input_json_invalid") from None
    if not isinstance(value, dict):
        raise ValueError("typed_candidate_score_input_json_invalid")
    return value


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def _write_private(path: Path, value: Any) -> None:
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def score(*, cohort_root: Path, run_root: Path) -> dict[str, Any]:
    workspace = Path(os.environ.get(
        "SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE", "/workspace"))
    os.environ["SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE"] = str(workspace)
    from sentientos.local_runtime_provisioning import semantic_digest
    from sentientos.rootless_experimental_local_model import (
        EXPERIMENT_ROOT, verify_private_experiment_directory,
    )
    from sentientos.rootless_experimental_ollama_epistemic_session import (
        verify_rootless_historical_invocation_receipt,
    )
    from sentientos.developmental_model_replacement_experiment import (
        _objective_score,
    )
    from work.contrastive_candidate_induction import digest as cohort_digest_fn
    from work.run_typed_candidate_representation_pilot import (
        _output_schema_for_contract, _MAX_NEW_TOKENS, _CONTEXT_TOKENS,
    )

    cohort_root = cohort_root.resolve(strict=True)
    run_root = run_root.resolve(strict=True)
    verify_private_experiment_directory(cohort_root)
    verify_private_experiment_directory(run_root)
    run_root.relative_to(EXPERIMENT_ROOT.resolve(strict=True))
    cohort = _read_json(cohort_root / "preregistration.json")
    output_schema = _output_schema_for_contract(
        cohort.get("response_contract_version"))
    run = _read_json(run_root / "run-receipt.json")
    run_body = dict(run)
    run_digest = run_body.pop("run_digest", None)
    if (run_digest != semantic_digest(run_body)
            or run.get("status") != "all_28_fresh_block_calls_completed"
            or run.get("planned_call_count") != 28
            or run.get("blocks") != 4
            or run.get("arms") != list(_ARMS)
            or run.get("answer_keys_read") is not False
            or run.get("scoring_performed") is not False
            or run.get("excluded_exposed_block_id") !=
                "typed-candidate-block-01"
            or run.get("cohort_preregistration_digest") !=
                cohort.get("preregistration_digest")):
        raise ValueError("typed_candidate_score_run_binding_invalid")
    if (Path(run.get("run_directory", "")).resolve(strict=True)
            != run_root):
        raise ValueError("typed_candidate_score_run_root_mismatch")
    bound = _read_json(run_root / "preregistration-bound.json")
    bound_body = dict(bound)
    bound_digest = bound_body.pop("preregistration_digest", None)
    settings = bound.get("settings")
    if (bound_digest != semantic_digest(bound_body)
            or bound_digest != run.get("run_preregistration_digest")
            or bound.get("cohort_preregistration_digest") !=
                run.get("cohort_preregistration_digest")
            or bound.get("block_count") != 4
            or not isinstance(settings, dict)
            or settings.get("excluded_exposed_block_id") !=
                "typed-candidate-block-01"
            or settings.get("supersedes_incomplete_run_digest") !=
                run.get("supersedes_incomplete_run_digest")
            or bound.get("active_model_identity") != run.get("model_identity")
            or settings.get("model_context_tokens") != _CONTEXT_TOKENS
            or settings.get("max_new_tokens") != _MAX_NEW_TOKENS
            or (settings.get("response_contract_version") is not None
                and settings.get("response_contract_version") !=
                    cohort.get("response_contract_version"))
            or (cohort.get("response_contract_version") == 3
                and settings.get("response_contract_version") != 3)
            or settings.get("output_schema_digest") !=
                semantic_digest(output_schema)):
        raise ValueError("typed_candidate_score_bound_preregistration_invalid")

    prereg_body = dict(cohort)
    cohort_digest = prereg_body.pop("preregistration_digest", None)
    if cohort_digest != cohort_digest_fn(prereg_body):
        raise ValueError("typed_candidate_score_cohort_digest_invalid")
    cohort_blocks = {row["block_id"]: row for row in cohort.get("blocks", [])
        if isinstance(row, dict)}
    calls = run.get("call_receipts")
    if not isinstance(calls, list) or len(calls) != 28:
        raise ValueError("typed_candidate_score_call_count_invalid")

    # Complete all receipt and run-integrity checks before opening any key.
    verified: dict[tuple[str, str], dict[str, Any]] = {}
    for row in calls:
        if not isinstance(row, dict):
            raise ValueError("typed_candidate_score_call_record_invalid")
        key = (row.get("block_id"), row.get("arm"))
        if key in verified or key[0] not in _BLOCKS or key[1] not in _ARMS:
            raise ValueError("typed_candidate_score_call_roster_invalid")
        expected = cohort_blocks.get(key[0])
        if (not isinstance(expected, dict)
                or row.get("target_request_digest") != expected.get("request_digest")
                or row.get("task_digest") != expected.get("task_digest")
                or row.get("receipt_status") != "admitted_completed"
                or row.get("output_truncated") is not False
                or row.get("fallback_occurred") is not False):
            raise ValueError("typed_candidate_score_call_binding_invalid")
        block_filename = key[0].rsplit("-", 1)[1] + ".json"
        request_record = _read_json(cohort_root / "target-requests" /
            ("block-" + block_filename), maximum=262_144)
        if (_sha256_file(cohort_root / "target-requests" /
                ("block-" + block_filename)) != expected.get(
                    "request_file_digest")
                or request_record.get("request_digest") !=
                    expected.get("request_digest")
                or request_record.get("task_descriptor", {}).get(
                    "task_digest") != expected.get("task_digest")):
            raise ValueError("typed_candidate_score_target_request_digest_invalid")
        call_path = run_root / (row["call_id"] + "-call.json")
        call = _read_json(call_path, maximum=524_288)
        if (call.get("receipt_id") != row.get("receipt_id")
                or call.get("receipt_digest") != row.get("receipt_digest")
                or call.get("request_id") != row.get("request_id")
                or call.get("request_digest") != row.get("request_digest")):
            raise ValueError("typed_candidate_score_call_file_binding_invalid")
        receipt = verify_rootless_historical_invocation_receipt(
            cycle_root=run_root / "session-1",
            receipt_id=row["receipt_id"],
            receipt_digest=row["receipt_digest"],
            expected_request_id=row["request_id"],
            expected_request_digest=row["request_digest"],
            expected_active_model_identity=run["model_identity"])
        request = receipt.get("request")
        linkage = request.get("linkage") if isinstance(request, dict) else None
        if (not isinstance(request, dict) or not isinstance(linkage, dict)
                or semantic_digest(request.get("structured_output_schema"))
                    != semantic_digest(output_schema)
                or linkage.get("block_id") != key[0]
                or linkage.get("representation_arm") != key[1]
                or linkage.get("target_request_digest") !=
                    row["target_request_digest"]
                or linkage.get("prompt_digest") != row["prompt_digest"]
                or linkage.get("answer_keys_included") is not False):
            raise ValueError("typed_candidate_score_receipt_linkage_invalid")
        verified[key] = {"row": row, "receipt": receipt, "request": request,
            "task_descriptor": request_record["task_descriptor"]}
    if len(verified) != 28 or set(verified) != {
            (block, arm) for block in _BLOCKS for arm in _ARMS}:
        raise ValueError("typed_candidate_score_complete_roster_required")

    # The held keys are first opened below, after every inference receipt passed.
    score_rows: list[dict[str, Any]] = []
    for block in _BLOCKS:
        block_record = cohort_blocks[block]
        block_filename = block.rsplit("-", 1)[1] + ".json"
        key_path = cohort_root / "scoring-keys" / ("block-" + block_filename)
        if _sha256_file(key_path) != block_record.get("scoring_key_file_digest"):
            raise ValueError("typed_candidate_score_key_digest_invalid")
        answer_key = _read_json(key_path, maximum=262_144)
        descriptor = verified[(block, _ARMS[0])]["task_descriptor"]
        if (answer_key.get("task_digest") != block_record.get("task_digest")
                or answer_key.get("request_digest") != block_record.get(
                    "request_digest")
                or answer_key.get("probe_inputs") != descriptor.get(
                    "probe_inputs")
                or answer_key.get("task_specification", {}).get(
                    "probe_inputs") != descriptor.get("probe_inputs")):
            raise ValueError("typed_candidate_score_answer_key_task_binding_invalid")
        for arm in _ARMS:
            call = verified[(block, arm)]
            receipt = call["receipt"]
            output = receipt.get("output_text")
            task_descriptor = call["task_descriptor"]
            task_specification = answer_key["task_specification"]
            scoring_plan_body = {
                "schema_version": "sentientos.typed_candidate_representation_scoring_plan:v1",
                "run_digest": run_digest,
                "block_id": block,
                "target_request_digest": block_record["request_digest"],
                "task_digest": block_record["task_digest"],
                "task_descriptor_digest": semantic_digest(task_descriptor),
                "task_specification_digest": semantic_digest(task_specification),
                "scoring_key_file_digest": block_record[
                    "scoring_key_file_digest"],
            }
            plan = {"task": answer_key.get("task_specification"),
                "task_descriptor": task_descriptor,
                "plan_digest": semantic_digest(scoring_plan_body)}
            scored = _objective_score(plan, output, receipt.get("output_digest"),
                output_truncated=receipt.get("output_truncated", False))
            score_rows.append({
                "block_id": block,
                "arm": arm,
                "receipt_id": call["row"]["receipt_id"],
                "receipt_digest": call["row"]["receipt_digest"],
                "output_digest": receipt.get("output_digest"),
                "score": scored,
            })

    by_pair = {(row["block_id"], row["arm"]): row["score"]
        for row in score_rows}
    scoreable_statuses = {"correct", "incorrect", "selective"}
    aggregate: dict[str, dict[str, Any]] = {}
    for arm in _ARMS:
        scores = [by_pair[(block, arm)] for block in _BLOCKS]
        probe_results = [item for row in scores
            for item in row.get("probe_results", [])]
        aggregate[arm] = {
            "block_count": len(scores),
            "correct_answers": sum(item.get("correct") is True
                for item in probe_results),
            "scored_answers": sum(item.get("correct") is True
                or item.get("correct") is False for item in probe_results),
            "answered": sum(item.get("observed_answer") is not None
                for item in probe_results),
            "abstentions": sum(item.get("abstained") is True
                for item in probe_results),
            "invalid_or_unscored_blocks": sum(row.get("status") not in {
                "correct", "incorrect", "selective"} for row in scores),
            "block_statuses": {block: by_pair[(block, arm)].get("status")
                for block in _BLOCKS},
            "block_correct_counts": {
                block: by_pair[(block, arm)].get("correct_count")
                for block in _BLOCKS},
        }
    comparisons: dict[str, dict[str, int]] = {}
    for arm in _ARMS:
        if arm == "no_history":
            continue
        comparisons[arm] = {}
        for baseline in ("no_history", "raw_experience"):
            counts = {"win": 0, "tie": 0, "loss": 0,
                "unscorable_pair": 0}
            for block in _BLOCKS:
                left_score = by_pair[(block, arm)]
                right_score = by_pair[(block, baseline)]
                left = left_score.get("correct_count")
                right = right_score.get("correct_count")
                if (left_score.get("status") not in scoreable_statuses
                        or right_score.get("status") not in scoreable_statuses
                        or not isinstance(left, int) or not isinstance(right, int)):
                    counts["unscorable_pair"] += 1
                    continue
                counts["win" if left > right else "loss" if left < right
                    else "tie"] += 1
            comparisons[arm][baseline] = counts

    private_body = {
        "schema_version": "sentientos.typed_candidate_representation_pilot_score:v2",
        "status": "independently_scored_receipt_bound_four_block_pilot",
        "run_digest": run_digest,
        "cohort_preregistration_digest": cohort_digest,
        "source_packet_digest": run.get("source_packet_digest"),
        "candidate_digest": run.get("candidate_digest"),
        "block_ids": list(_BLOCKS),
        "arm_names": list(_ARMS),
        "scoring_key_digests": {block: cohort_blocks[block][
            "scoring_key_file_digest"] for block in _BLOCKS},
        "scores": score_rows,
        "aggregate": aggregate,
        "paired_task_comparisons": comparisons,
        "production_authority": False,
        "resident_integration": False,
    }
    private_root = run_root / "independent-scoring-v2"
    summary = {
        "schema_version": "sentientos.typed_candidate_representation_pilot_score_summary:v2",
        "status": private_body["status"],
        "supersedes_score_summary": "v1_pair_comparison_counted_invalid_as_zero",
        "run_digest": run_digest,
        "score_digest": semantic_digest(private_body),
        "block_count": len(_BLOCKS),
        "probe_count_per_block": 12,
        "arm_aggregates": aggregate,
        "paired_task_comparisons": comparisons,
        "keys_opened_after_complete_receipt_verification": True,
        "candidate_authority": False,
        "resident_integration": False,
    }
    if private_root.exists() or private_root.is_symlink():
        verify_private_experiment_directory(private_root)
        private_path = private_root / "score-private-v2.json"
        summary_path = private_root / "score-summary-v2.json"
        expected_private = (json.dumps(private_body, ensure_ascii=False,
            sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("utf-8")
        expected_summary = (json.dumps(summary, ensure_ascii=False,
            sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("utf-8")
        if (private_path.is_symlink() or summary_path.is_symlink()
                or not private_path.is_file() or not summary_path.is_file()
                or private_path.read_bytes() != expected_private
                or summary_path.read_bytes() != expected_summary):
            raise ValueError("typed_candidate_score_existing_output_mismatch")
    else:
        private_root.mkdir(mode=0o700)
        os.chmod(private_root, 0o700)
        verify_private_experiment_directory(private_root)
        _write_private(private_root / "score-private-v2.json", private_body)
        _write_private(private_root / "score-summary-v2.json", summary)
    return {"status": summary["status"], "score_digest": summary["score_digest"],
        "run_digest": run_digest, "aggregate": aggregate,
        "paired_task_comparisons": comparisons,
        "private_score_path": str(private_root / "score-private-v2.json")}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cohort-root", type=Path, required=True)
    parser.add_argument("--run-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = score(cohort_root=args.cohort_root, run_root=args.run_root)
    except (OSError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
