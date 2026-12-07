"""Freeze one fresh scored variable-mapping target outside candidate custody.

The public request contains only the answer-free task descriptor. Oracle
coefficients, nonce, and expected outputs are written to a sibling private
scoring-key directory that candidate-prompt tooling never reads.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sentientos.developmental_model_replacement_experiment import (
    ObjectivePredictionTask,
    VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
)
from sentientos.resident_developmental_cognition import objective_request_payload
from work.negative_guidance_intervention import digest
from work.verify_variable_mapping_experience_packet import (
    verify as verify_variable_mapping_source_packet,
)

_SOURCE_CYCLES = (
    "rootless-cognition-cycle-d04e27eaa26d8b3b97b9",
    "rootless-cognition-cycle-09090489b737ec4fab9b",
    "rootless-cognition-cycle-4a93ead8d23016e8934a",
)
_PROBE_COUNT = 12
_PROBE_MIN = 100
_PROBE_MAX = 10_000
_FORBIDDEN_PUBLIC_FIELDS = {
    "multiplier", "offset", "expected_probe_outputs", "answer_key",
    "support_outputs_by_run", "synthetic_training_observations",
    "commitment_nonce", "task_commitment_nonce", "nonce",
}


def _canonical(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True,
        separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8")


def _private_dir(path: Path, *, parent: Path | None = None) -> Path:
    if path.exists() or path.is_symlink():
        raise ValueError("heldout_output_path_must_be_new")
    if parent is not None:
        path.mkdir(mode=0o700)
    else:
        path.mkdir(parents=True, mode=0o700)
    os.chmod(path, 0o700)
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("heldout_directory_not_private")
    return path.resolve(strict=True)


def _write_private(path: Path, value: Any) -> str:
    raw = _canonical(value)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
        | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise
    if path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        path.unlink(missing_ok=True)
        raise ValueError("heldout_file_not_private")
    return hashlib.sha256(raw).hexdigest()


def _source_bindings(archive_root: Path, *,
        source_cycles: tuple[str, ...] = _SOURCE_CYCLES,
        expected_source_rows: list[dict[str, Any]] | None = None
        ) -> tuple[set[int], set[tuple[int, int]], list[dict[str, Any]]]:
    inputs: set[int] = set()
    mappings: set[tuple[int, int]] = set()
    bindings = []
    if (not source_cycles or len(source_cycles) != len(set(source_cycles))
            or any(not isinstance(name, str)
                or not name.startswith("rootless-cognition-cycle-")
                for name in source_cycles)):
        raise ValueError("heldout_source_cycle_set_invalid")
    for cycle_name in source_cycles:
        cycle = archive_root / cycle_name
        if cycle.is_symlink() or not cycle.is_dir() or (
                cycle.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
            raise ValueError("heldout_source_cycle_not_private")
        score = json.loads((cycle / "variable-mapping-source-task-score.json"
            ).read_text(encoding="utf-8"))
        run_id = score.get("objective_run_id")
        if not isinstance(run_id, str) or not run_id.startswith("devexp-run-"):
            raise ValueError("heldout_source_run_binding_invalid")
        run_path = cycle / "resident-cognition" / "state" \
            / "developmental_experiments" / "runs" / (run_id + ".json")
        run = json.loads(run_path.read_text(encoding="utf-8"))
        protocol = run.get("protocol")
        protocol_id = (protocol.get("protocol_id")
            if isinstance(protocol, dict) else None)
        if not isinstance(protocol_id, str):
            raise ValueError("heldout_source_protocol_invalid")
        plan_path = cycle / "resident-cognition" / "state" \
            / "developmental_experiments" / "protocols" \
            / ("objective-task-plan-" + protocol_id + ".json")
        task_plan = json.loads(plan_path.read_text(encoding="utf-8"))
        task = task_plan.get("task")
        if not isinstance(task, dict) or task.get("task_family_id") != \
                VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY:
            raise ValueError("heldout_source_task_invalid")
        probes = task.get("probe_inputs")
        multiplier, offset = task.get("multiplier"), task.get("offset")
        if (not isinstance(probes, list) or not probes
                or any(type(value) is not int for value in probes)
                or len(set(probes)) != len(probes)
                or type(multiplier) is not int or type(offset) is not int):
            raise ValueError("heldout_source_task_parameters_invalid")
        if expected_source_rows is not None:
            expected = next((row for row in expected_source_rows
                if row.get("source_cycle_directory") == cycle_name), None)
            if (not isinstance(expected, dict)
                    or expected.get("source_run_id") != run_id
                    or expected.get("source_task_digest") !=
                        protocol.get("objective_task_digest")
                    or expected.get("source_run_digest") != run.get("run_digest")
                    or expected.get("source_run_file_sha256") !=
                        hashlib.sha256(run_path.read_bytes()).hexdigest()):
                raise ValueError("heldout_source_audit_binding_mismatch")
        inputs.update(probes)
        mappings.add((multiplier, offset))
        bindings.append({
            "source_task_digest": protocol.get("objective_task_digest"),
            "source_run_digest": run.get("run_digest"),
            "source_probe_count": len(probes),
        })
    if (len(bindings) != len(source_cycles)
            or len({row["source_task_digest"] for row in bindings})
                != len(source_cycles)
            or len({row["source_run_digest"] for row in bindings})
                != len(source_cycles)):
        raise ValueError("heldout_source_task_set_not_independent")
    return inputs, mappings, bindings


def _prior_target_bindings(archive_root: Path) -> tuple[set[int],
        list[dict[str, Any]]]:
    """Collect held-out probes from prior blocks without opening their keys."""
    rootless = archive_root.parent.resolve(strict=True)
    workspace = archive_root.parents[2].resolve(strict=True)
    candidates = set(rootless.glob("experience-induction-target-*/target-request/target-request.json"))
    candidates.update(workspace.glob("experience-induction-heldout-*/target-request/target-request.json"))
    inputs: set[int] = set()
    bindings = []
    for path in sorted(candidates):
        request_dir = path.parent
        if (request_dir.is_symlink() or not request_dir.is_dir()
                or request_dir.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
                or path.is_symlink() or not path.is_file()
                or path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)):
            raise ValueError("heldout_prior_target_custody_invalid")
        try:
            request = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError("heldout_prior_target_request_invalid") from exc
        descriptor = request.get("task_descriptor") if isinstance(request, dict) else None
        if (not isinstance(descriptor, dict)
                or descriptor.get("task_family_id")
                    != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY):
            continue
        probes = descriptor.get("probe_inputs")
        if (not isinstance(probes, list) or len(probes) != _PROBE_COUNT
                or any(type(value) is not int for value in probes)
                or len(set(probes)) != len(probes)):
            raise ValueError("heldout_prior_target_probe_set_invalid")
        inputs.update(probes)
        bindings.append({
            "target_task_digest": descriptor.get("task_digest"),
            "target_request_file_sha256": hashlib.sha256(
                path.read_bytes()).hexdigest(),
            "target_probe_count": len(probes),
        })
    return inputs, bindings


def prepare(*, archive_root: Path, output_root: Path,
        source_packet_digest: str,
        source_packet_path: Path | None = None,
        source_context_path: Path | None = None,
        source_intake_path: Path | None = None) -> dict[str, Any]:
    if (not isinstance(source_packet_digest, str)
            or len(source_packet_digest) != 71
            or not source_packet_digest.startswith("sha256:")
            or any(char not in "0123456789abcdef"
                for char in source_packet_digest[7:])):
        raise ValueError("heldout_source_packet_digest_invalid")
    archive_root = archive_root.resolve(strict=True)
    source_audit = None
    source_cycles = _SOURCE_CYCLES
    supplied_source_paths = (source_packet_path, source_context_path,
        source_intake_path)
    if any(path is not None for path in supplied_source_paths):
        if any(path is None for path in supplied_source_paths):
            raise ValueError("heldout_source_packet_manifest_incomplete")
        if any(path.is_symlink() for path in supplied_source_paths):
            raise ValueError("heldout_source_manifest_symlink_forbidden")
        source_packet_path = source_packet_path.resolve(strict=True)
        source_context_path = source_context_path.resolve(strict=True)
        source_intake_path = source_intake_path.resolve(strict=True)
        if any(path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO)
                for path in (source_packet_path, source_context_path,
                    source_intake_path)):
            raise ValueError("heldout_source_packet_manifest_not_private")
        source_audit = verify_variable_mapping_source_packet(
            archive_root=archive_root, packet_path=source_packet_path,
            context_path=source_context_path, intake_path=source_intake_path)
        if source_audit.get("packet_digest") != source_packet_digest:
            raise ValueError("heldout_source_packet_digest_mismatch")
        source_rows = source_audit["source_run_score_bindings"]
        source_cycles = tuple(row["source_cycle_directory"] for row in
            source_rows)
    else:
        source_rows = None
    source_inputs, source_mappings, source_bindings = _source_bindings(
        archive_root, source_cycles=source_cycles,
        expected_source_rows=source_rows)
    prior_target_inputs, prior_target_bindings = _prior_target_bindings(
        archive_root)
    forbidden_inputs = source_inputs | prior_target_inputs
    output_root = _private_dir(output_root)
    request_dir = _private_dir(output_root / "target-request",
        parent=output_root)
    key_dir = _private_dir(output_root / "scoring-key", parent=output_root)

    mapping_space = [(multiplier, offset)
        for multiplier in (-3, -2, -1, 1, 2, 3)
        for offset in range(-15, 16)
        if not (multiplier == 1 and offset == 0)
        and (multiplier, offset) not in source_mappings]
    if not mapping_space:
        raise ValueError("heldout_fresh_mapping_space_exhausted")
    rng = secrets.SystemRandom()
    multiplier, offset = rng.choice(mapping_space)
    available = [value for value in range(_PROBE_MIN, _PROBE_MAX + 1)
        if value not in forbidden_inputs]
    probe_inputs = tuple(rng.sample(available, _PROBE_COUNT))
    small_support_pairs = [(0, 1), (1, 2), (-1, 0), (2, 3),
        (-2, -1), (3, 4), (-3, -2)]
    support_pair = next((pair for pair in small_support_pairs
        if not set(pair).intersection(forbidden_inputs)
        and not set(pair).intersection(probe_inputs)), None)
    if support_pair is None:
        support_pair = next(((value, value + 1) for value in range(-64, 64)
            if value not in forbidden_inputs and value + 1 not in forbidden_inputs
            and value not in probe_inputs and value + 1 not in probe_inputs), None)
    if support_pair is None:
        raise ValueError("heldout_small_disjoint_support_pair_unavailable")
    support_inputs = tuple(support_pair)
    support_examples = [{"probe_input": value,
        "observed_answer": multiplier * value + offset,
        "evaluator_correct": True} for value in support_inputs]
    if ((support_examples[1]["observed_answer"]
            - support_examples[0]["observed_answer"])
            % (support_examples[1]["probe_input"] - support_examples[0]["probe_input"])
            != 0):
        raise ValueError("heldout_support_examples_do_not_identify_integer_affine_mapping")
    task = ObjectivePredictionTask(
        multiplier=multiplier, offset=offset,
        probe_input=probe_inputs[0], additional_probe_inputs=probe_inputs[1:],
        task_family_id=VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY,
        requires_task_family_history=True, family_contract_version=4,
        commitment_nonce=secrets.token_hex(32))
    descriptor = task.public_descriptor()
    if (_FORBIDDEN_PUBLIC_FIELDS.intersection(descriptor)
            or descriptor.get("probe_count") != _PROBE_COUNT
            or descriptor.get("task_family_id")
                != VARIABLE_MAPPING_OBJECTIVE_TASK_FAMILY
            or descriptor.get("requires_task_family_history") is not True):
        raise ValueError("heldout_public_descriptor_contains_private_data")

    public_request = {
        "schema_version": "sentientos.experience_induction_heldout_request:v1",
        "task_descriptor": descriptor,
        "target_support_examples": support_examples,
        "target_probes_included": True,
        "answer_keys_included": False,
        "candidate_authority": False,
        "resident_integration": False,
    }
    request_bytes_digest = _write_private(request_dir / "target-request.json",
        public_request)
    answer_key = {
        "schema_version": "sentientos.experience_induction_heldout_key:v1",
        "task_digest": descriptor["task_digest"],
        "commitment_nonce": task.commitment_nonce,
        "multiplier": multiplier,
        "offset": offset,
        "probe_inputs": list(probe_inputs),
        "expected_probe_outputs": [multiplier * value + offset
            for value in probe_inputs],
        "oracle_scope": "deterministic_fixture_not_physical_measurement",
    }
    key_bytes_digest = _write_private(key_dir / "answer-key.json", answer_key)
    objective_payload = objective_request_payload(
        request_id="experience-induction-heldout-target-v1", task=task)
    plan_body = {
        "schema_version": "sentientos.experience_induction_heldout_plan:v1",
        "family_contract_version": 4,
        "task_digest": descriptor["task_digest"],
        "source_packet_digest": source_packet_digest,
        "source_verification_audit_digest": (source_audit.get("audit_digest")
            if source_audit is not None else None),
        "source_task_count": len(source_bindings),
        "source_task_bindings": source_bindings,
        "source_probe_count": len(source_inputs),
        "source_target_probe_overlap_count": len(
            source_inputs.intersection(probe_inputs)),
        "prior_target_block_count": len(prior_target_bindings),
        "prior_target_probe_count": len(prior_target_inputs),
        "prior_target_probe_set_digest": digest(sorted(prior_target_inputs)),
        "prior_target_probe_overlap_count": len(
            prior_target_inputs.intersection(probe_inputs)),
        "prior_target_bindings": prior_target_bindings,
        "source_support_probe_overlap_count": len(
            source_inputs.intersection(support_inputs)),
        "target_probe_count": len(probe_inputs),
        "target_probe_set_digest": digest(sorted(probe_inputs)),
        "target_support_example_count": len(support_examples),
        "target_support_example_digest": digest(support_examples),
        "support_target_probe_overlap_count": len(
            set(support_inputs).intersection(probe_inputs)),
        "answer_function_identifiability": "two_distinct_affine_support_pairs",
        "target_public_request_file_sha256": request_bytes_digest,
        "private_key_file_sha256": key_bytes_digest,
        "private_task_request_digest": objective_payload["request_digest"],
        "target_keys_separate_from_request": True,
        "target_request_exposed_to_candidate_induction": False,
        "inference_performed": False,
        "candidate_authority": False,
        "heldout_evaluation_performed": False,
    }
    plan = {**plan_body, "plan_digest": digest(plan_body)}
    plan_digest = _write_private(output_root / "heldout-plan.json", plan)
    return {
        "status": "private_heldout_block_frozen",
        "task_digest": descriptor["task_digest"],
        "target_probe_count": len(probe_inputs),
        "target_support_example_count": len(support_examples),
        "answer_function_identifiable": True,
        "source_task_count": len(source_bindings),
        "source_probe_overlap_count": 0,
        "target_request_digest": request_bytes_digest,
        "answer_key_digest": key_bytes_digest,
        "plan_file_sha256": plan_digest,
        "answer_key_separate": True,
        "answer_key_values_disclosed": False,
        "target_request_exposed_to_candidate_induction": False,
        "inference_performed": False,
        "output_root": str(output_root),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--source-packet-digest", required=True)
    parser.add_argument("--source-packet", type=Path)
    parser.add_argument("--source-context", type=Path)
    parser.add_argument("--source-intake", type=Path)
    parser.add_argument("--output-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = prepare(archive_root=args.archive_root,
            output_root=args.output_root,
            source_packet_digest=args.source_packet_digest,
            source_packet_path=args.source_packet,
            source_context_path=args.source_context,
            source_intake_path=args.source_intake)
    except (OSError, TypeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
