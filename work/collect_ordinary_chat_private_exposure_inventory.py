"""Collect private v8 probe exposures without publishing answer material.

The completed v8 source cycles are validated by the receipt/score auditor.
Answer-free CPU preflights are rebound to their journaled private task plans;
only public task descriptors and probe inputs enter the resulting inventory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Any

from sentientos.developmental_history_intervention_experiment import (
    DevelopmentalExperimentStore,
)
from work.audit_novel_range_failure_patterns import audit as audit_v8_sources
from work.collect_ordinary_chat_prior_probe_exposure_inventory import (
    _collect_scoped,
)
from work.historical_examples_intervention import HistoricalExamplesPairJournal


FAMILY = "rootless_integer_affine_transfer_novel_range_v8"
SCHEMA = "sentientos.ordinary_chat_private_probe_exposure_inventory:v1"


def _digest(value: Any) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _read(path: Path, *, maximum: int = 8_000_000) -> dict[str, Any]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("private_exposure_input_invalid")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("private_exposure_json_invalid")
    return value


def _private_root(path: Path) -> Path:
    if path.is_symlink():
        raise ValueError("private_exposure_root_invalid")
    resolved = path.resolve(strict=True)
    if not resolved.is_dir() or path.absolute() != resolved:
        raise ValueError("private_exposure_root_invalid")
    current = resolved
    while current != current.parent:
        if not current.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
            return resolved
        current = current.parent
    raise ValueError("private_exposure_root_invalid")


def _inputs(descriptor: dict[str, Any]) -> list[int]:
    values = descriptor.get("probe_inputs")
    if (descriptor.get("task_family_id") != FAMILY
            or not isinstance(values, list) or not values
            or any(type(value) is not int or not 0 <= value <= 1_000_000
                for value in values)
            or len(values) != len(set(values))
            or descriptor.get("probe_count") != len(values)):
        raise ValueError("private_exposure_task_descriptor_invalid")
    return values


def _related_plan_inputs(plan: dict[str, Any]) -> list[int]:
    """Collect probes from earlier affine transfer plans across family versions."""
    if (not isinstance(plan.get("schema"), str)
            or not plan["schema"].startswith(
                "sentientos.ordinary_chat_transfer_distance_ladder_execution_plan:")
            or not isinstance(plan.get("task_family_id"), str)
            or not plan["task_family_id"].startswith(
                "rootless_integer_affine_transfer_")
            or not isinstance(plan.get("tiers"), dict)
            or set(plan.get("tiers", {})) != {"near", "middle", "far"}):
        raise ValueError("private_exposure_related_plan_invalid")
    values: list[int] = []
    for tier in ("near", "middle", "far"):
        row = plan["tiers"].get(tier)
        probes = row.get("probe_inputs") if isinstance(row, dict) else None
        if (not isinstance(probes, list) or not probes
                or any(type(value) is not int or not 0 <= value <= 1_000_000
                    for value in probes)
                or len(probes) != len(set(probes))):
            raise ValueError("private_exposure_related_plan_probes_invalid")
        values.extend(probes)
    return values


def collect(*, archive_root: Path, preflight_roots: list[Path],
        related_plan_root: Path, marker_path_list: Path
        ) -> dict[str, Any]:
    archive_root = _private_root(archive_root)
    audit = audit_v8_sources(archive_root)
    if (audit.get("task_family_id") != FAMILY
            or audit.get("source_task_count") != 2
            or audit.get("condition_output_count") != 6
            or audit.get("probe_answer_pair_count") != 18
            or audit.get("receipt_and_score_bindings_verified") is not True):
        raise ValueError("private_exposure_source_audit_incomplete")

    cycles_root = archive_root / "developmental-cognition-cycles"
    cycle_rows: list[dict[str, Any]] = []
    inputs: set[int] = set()
    for cycle in sorted(cycles_root.glob("rootless-cognition-cycle-*")):
        plans_root = cycle / "resident-cognition" / "state" \
            / "developmental_experiments" / "protocols"
        if not plans_root.is_dir() or plans_root.is_symlink():
            continue
        for plan_path in sorted(plans_root.glob("objective-task-plan-*.json")):
            plan = _read(plan_path)
            task = plan.get("task")
            descriptor = plan.get("task_descriptor")
            if not isinstance(task, dict) or not isinstance(descriptor, dict):
                raise ValueError("private_exposure_source_plan_invalid")
            if task.get("task_family_id") != FAMILY:
                continue
            cycle_inputs = _inputs(descriptor)
            inputs.update(cycle_inputs)
            cycle_rows.append({
                "cycle_id": cycle.name,
                "plan_digest": plan.get("plan_digest"),
                "task_digest": descriptor.get("task_digest"),
                "probe_count": len(cycle_inputs),
                "probe_inputs_digest": _digest(sorted(cycle_inputs)),
                "plan_file_sha256": hashlib.sha256(
                    plan_path.read_bytes()).hexdigest(),
            })
    if (len(cycle_rows) != 2
            or sum(row["probe_count"] for row in cycle_rows) != 6):
        raise ValueError("private_exposure_source_plan_roster_invalid")

    preflight_rows: list[dict[str, Any]] = []
    seen_plan_digests: set[str] = set()
    for root in preflight_roots:
        root = _private_root(root)
        preflight_path = root / "preflight.json"
        preflight = _read(preflight_path)
        task_digest = preflight.get("task_digest")
        task_plan_digest = preflight.get("private_task_plan_digest")
        if (preflight.get("task_family_id") != FAMILY
                or preflight.get("model_invoked") is not False
                or preflight.get("private_task_plan_persisted") is not True
                or not isinstance(task_digest, str)
                or not isinstance(task_plan_digest, str)
                or task_plan_digest in seen_plan_digests):
            raise ValueError("private_exposure_preflight_binding_invalid")
        journal = HistoricalExamplesPairJournal(store=
            DevelopmentalExperimentStore(root / "journal"))
        task = journal.load_private_task_plan(task_digest=task_digest,
            task_plan_digest=task_plan_digest)
        descriptor = task.public_descriptor()
        preflight_inputs = _inputs(descriptor)
        if descriptor.get("task_digest") != task_digest:
            raise ValueError("private_exposure_preflight_task_digest_mismatch")
        inputs.update(preflight_inputs)
        seen_plan_digests.add(task_plan_digest)
        preflight_rows.append({
            "preflight_root_id": root.name,
            "preflight_sha256": hashlib.sha256(
                preflight_path.read_bytes()).hexdigest(),
            "private_task_plan_digest": task_plan_digest,
            "task_digest": task_digest,
            "probe_count": len(preflight_inputs),
            "probe_inputs_digest": _digest(sorted(preflight_inputs)),
        })
    if len(preflight_rows) != 2:
        raise ValueError("private_exposure_preflight_roster_invalid")

    related_plan_root = _private_root(related_plan_root)
    related_plan_rows: list[dict[str, Any]] = []
    for plan_path in sorted(related_plan_root.rglob("plan.json")):
        if plan_path.is_symlink() or not plan_path.is_file():
            raise ValueError("private_exposure_related_plan_path_invalid")
        plan = _read(plan_path)
        plan_inputs = _related_plan_inputs(plan)
        inputs.update(plan_inputs)
        related_plan_rows.append({
            "relative_path": plan_path.relative_to(related_plan_root).as_posix(),
            "plan_sha256": hashlib.sha256(plan_path.read_bytes()).hexdigest(),
            "schema": plan["schema"],
            "task_family_id": plan["task_family_id"],
            "probe_count": len(plan_inputs),
            "probe_inputs_digest": _digest(sorted(plan_inputs)),
        })
    if not related_plan_rows:
        raise ValueError("private_exposure_related_plan_roster_empty")

    if marker_path_list.is_symlink() or not marker_path_list.is_file():
        raise ValueError("private_exposure_marker_path_list_invalid")
    if marker_path_list.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise ValueError("private_exposure_marker_path_list_not_private")
    marker_rows: list[dict[str, Any]] = []
    marker_paths = sorted(set(marker_path_list.read_text(
        encoding="utf-8").splitlines()))
    if (not marker_paths or len(marker_paths) > 20_000
            or marker_path_list.read_text(encoding="utf-8").count("\n")
                != len(marker_paths)):
        raise ValueError("private_exposure_marker_roster_invalid")
    marker_bytes = 0
    unscoped_probe_artifact_count = 0
    for raw_path in marker_paths:
        path = Path(raw_path)
        if path.is_symlink() or not path.is_file():
            raise ValueError("private_exposure_marker_artifact_invalid")
        resolved = path.resolve(strict=True)
        if archive_root not in resolved.parents or resolved.stat().st_size > 8_000_000:
            raise ValueError("private_exposure_marker_artifact_out_of_scope")
        marker_bytes += resolved.stat().st_size
        if marker_bytes > 1_073_741_824:
            raise ValueError("private_exposure_marker_source_over_limit")
        raw = resolved.read_bytes()
        try:
            document = json.loads(raw.decode("utf-8", errors="strict"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("private_exposure_marker_json_invalid") from None
        values, scoped_count, family_literal = _collect_scoped(document)
        if not family_literal and (
                b'"probe_input"' in raw or b'"probe_inputs"' in raw):
            unscoped_probe_artifact_count += 1
        inputs.update(values)
        marker_rows.append({
            "relative_path": resolved.relative_to(archive_root).as_posix(),
            "artifact_sha256": hashlib.sha256(raw).hexdigest(),
            "scoped_object_count": scoped_count,
            "family_literal_bound_in_json": family_literal,
            "distinct_probe_input_count": len(values),
            "probe_inputs_digest": _digest(sorted(values)),
        })

    body = {
        "schema": SCHEMA,
        "status": "verified_private_v8_and_related_affine_inputs_collected",
        "task_family_id": FAMILY,
        "v8_source_audit_digest": audit["audit_digest"],
        "v8_source_task_count": len(cycle_rows),
        "v8_source_probe_count": sum(row["probe_count"] for row in cycle_rows),
        "source_cycles": cycle_rows,
        "cpu_preflight_count": len(preflight_rows),
        "cpu_preflight_probe_count": sum(
            row["probe_count"] for row in preflight_rows),
        "cpu_preflights": preflight_rows,
        "related_transfer_plan_count": len(related_plan_rows),
        "related_transfer_probe_count": sum(
            row["probe_count"] for row in related_plan_rows),
        "related_transfer_plans": related_plan_rows,
        "family_marker_artifact_count": len(marker_rows),
        "family_scoped_artifacts": marker_rows,
        "family_marker_scan_bytes": marker_bytes,
        "unscoped_family_probe_artifact_count": unscoped_probe_artifact_count,
        "private_probe_inputs": sorted(inputs),
        "private_probe_input_count": len(inputs),
        "private_probe_inputs_digest": _digest(sorted(inputs)),
        "answers_or_answer_keys_included": False,
        "model_inference_performed": False,
        "authority": False,
    }
    return {**body, "inventory_digest": _digest(body)}


def _write_private(path: Path, document: dict[str, Any]) -> None:
    if path.exists() or path.is_symlink():
        raise ValueError("private_exposure_output_must_be_new")
    parent = _private_root(path.parent)
    path = parent / path.name
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write((json.dumps(document, ensure_ascii=False,
                sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
        directory_fd = os.open(parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
            | getattr(os, "O_NOFOLLOW", 0))
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive-root", type=Path, required=True)
    parser.add_argument("--preflight-root", type=Path, action="append",
        required=True, help="repeat once for each private CPU preflight")
    parser.add_argument("--related-plan-root", type=Path, required=True,
        help="private root of earlier affine transfer plan variants")
    parser.add_argument("--marker-path-list", type=Path, required=True,
        help="owner-only path list from a private v8 family-marker scan")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if os.name == "nt":
        parser.error("private exposure inventory requires POSIX custody")
    inventory = collect(archive_root=args.archive_root,
        preflight_roots=args.preflight_root,
        related_plan_root=args.related_plan_root,
        marker_path_list=args.marker_path_list)
    _write_private(args.output, inventory)
    print(json.dumps({key: inventory[key] for key in (
        "status", "v8_source_task_count", "v8_source_probe_count",
        "cpu_preflight_count", "cpu_preflight_probe_count",
        "related_transfer_plan_count", "related_transfer_probe_count",
        "family_marker_artifact_count", "family_marker_scan_bytes",
        "unscoped_family_probe_artifact_count",
        "private_probe_input_count", "private_probe_inputs_digest",
        "v8_source_audit_digest", "inventory_digest",
        "answers_or_answer_keys_included", "model_inference_performed")},
        sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
