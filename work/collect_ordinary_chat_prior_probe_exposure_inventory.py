"""Inventory prior probe inputs for the ordinary-chat transfer family.

The inventory combines committed experiment JSON under ``artifacts/experiments``
with optional inventories for resident history and unretained prior targets.
The source manifest keeps all provenance components distinct and does not
claim independent authentication or complete exposure coverage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Mapping

from sentientos.local_model_authority import digest_payload

TASK_FAMILY_ID = "rootless_integer_affine_transfer_novel_range_v8"
SCHEMA = "sentientos.ordinary_chat_prior_probe_exposure_inventory:v1"
PROBE_FIELDS = frozenset({"probe_input", "probe_inputs"})
_HEX_SHA256 = re.compile(r"(?:sha256:)?[0-9a-f]{64}")


def _canonical_digest(value: Any) -> str:
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def _verified_resident_history_inventory(value: object) -> dict[str, Any] | None:
    """Validate the owner's self-contained inventory digest and probe set."""
    if value is None:
        return None
    fields = {
        "schema_version", "history_state_digest", "record_count",
        "record_refs_digest", "probe_inputs", "probe_inputs_digest",
        "owner_verified", "authority", "inventory_digest",
    }
    if not isinstance(value, Mapping) or set(value) != fields:
        raise ValueError("resident history probe inventory fields are invalid")
    inventory = dict(value)
    probes = inventory.get("probe_inputs")
    hex_digests = ("history_state_digest", "record_refs_digest",
        "probe_inputs_digest", "inventory_digest")
    if (inventory.get("schema_version") !=
            "sentientos.resident_history_probe_input_inventory:v1"
            or type(inventory.get("record_count")) is not int
            or inventory["record_count"] < 0
            or not isinstance(probes, list)
            or probes != sorted(set(probes))
            or any(type(probe) is not int or not 0 <= probe <= 1_000_000
                for probe in probes)
            or inventory.get("owner_verified") is not True
            or inventory.get("authority") is not False
            or any(not isinstance(inventory.get(key), str)
                or len(inventory[key]) != 64
                or any(char not in "0123456789abcdef"
                    for char in inventory[key])
                for key in hex_digests)
            or inventory["probe_inputs_digest"] != digest_payload({
                "probe_inputs": probes})
            or inventory["inventory_digest"] != digest_payload({
                key: item for key, item in inventory.items()
                if key != "inventory_digest"})):
        raise ValueError("resident history probe inventory binding is invalid")
    return inventory


def build_prior_target_exposure_inventory(*, probe_inputs: list[int],
        source_artifacts: list[dict[str, Any]],
        task_family_id: str = TASK_FAMILY_ID) -> dict[str, Any]:
    """Bind prior targets to caller-supplied plan and completion fingerprints.

    This does not open or independently authenticate private source files. It
    binds each target plan, completion artifact, completion-to-plan digest, and
    input list into a canonical handoff for later plans and verification.
    """
    if (not isinstance(task_family_id, str) or not task_family_id.strip()
            or not isinstance(probe_inputs, list)
            or any(type(probe) is not int or not 0 <= probe <= 1_000_000
                for probe in probe_inputs)
            or probe_inputs != sorted(set(probe_inputs))
            or not isinstance(source_artifacts, list) or not source_artifacts):
        raise ValueError("prior target exposure inventory inputs are invalid")
    normalized_artifacts: list[dict[str, Any]] = []
    for row in source_artifacts:
        if (not isinstance(row, Mapping)
                or set(row) != {"source_id", "source_artifact_sha256",
                    "completion_artifact_sha256", "completion_plan_digest",
                    "probe_inputs"}):
            raise ValueError("prior target source artifact fields are invalid")
        values = row["probe_inputs"]
        if (not isinstance(values, list)
                or any(type(probe) is not int or not 0 <= probe <= 1_000_000
                    for probe in values)
                or values != sorted(set(values))):
            raise ValueError("prior target source artifact probes are invalid")
        normalized_artifacts.append({
            "source_id": row["source_id"],
            "source_artifact_sha256": row["source_artifact_sha256"],
            "completion_artifact_sha256": row["completion_artifact_sha256"],
            "completion_plan_digest": row["completion_plan_digest"],
            "probe_inputs": values,
            "distinct_probe_input_count": len(values),
            "probe_input_values_digest": _canonical_digest(values),
        })
    normalized_artifacts.sort(key=lambda row: row["source_id"]
        if isinstance(row["source_id"], str) else "")
    artifact_union = sorted({probe for row in normalized_artifacts
        for probe in row["probe_inputs"]})
    if artifact_union != probe_inputs:
        raise ValueError("prior target probes must equal the source artifact union")
    body = {
        "schema_version": "sentientos.prior_target_probe_exposure_inventory:v2",
        "task_family_id": task_family_id,
        "probe_inputs": probe_inputs,
        "probe_inputs_digest": _canonical_digest(probe_inputs),
        "source_artifacts": normalized_artifacts,
        "source_artifacts_digest": _canonical_digest(normalized_artifacts),
    }
    inventory = {**body, "inventory_digest": _canonical_digest(body)}
    verified = _verified_prior_target_inventory(inventory,
        task_family_id=task_family_id)
    if verified is None:
        raise AssertionError("constructed prior target inventory was not verified")
    return verified


def _verified_prior_target_inventory(value: object, *,
        task_family_id: str = TASK_FAMILY_ID) -> dict[str, Any] | None:
    """Validate a separately supplied inventory of unretained prior targets.

    Source artifact digests are structurally bound here, but this collector does
    not reopen those private source artifacts. The result therefore preserves
    their provenance without claiming independent authentication.
    """
    if value is None:
        return None
    fields = {"schema_version", "task_family_id", "probe_inputs",
        "probe_inputs_digest", "source_artifacts", "source_artifacts_digest",
        "inventory_digest"}
    if not isinstance(value, Mapping) or set(value) != fields:
        raise ValueError("prior target exposure inventory fields are invalid")
    inventory = dict(value)
    probes = inventory.get("probe_inputs")
    artifacts = inventory.get("source_artifacts")
    if (inventory.get("schema_version") !=
            "sentientos.prior_target_probe_exposure_inventory:v2"
            or inventory.get("task_family_id") != task_family_id
            or not isinstance(probes, list)
            or any(type(probe) is not int or not 0 <= probe <= 1_000_000
                for probe in probes)
            or probes != sorted(set(probes))
            or not isinstance(artifacts, list) or not artifacts
            or any(not isinstance(row, Mapping)
                or set(row) != {"source_id", "source_artifact_sha256",
                    "completion_artifact_sha256", "completion_plan_digest",
                    "probe_inputs", "distinct_probe_input_count",
                    "probe_input_values_digest"}
                or not isinstance(row.get("source_id"), str)
                or not row["source_id"].strip()
                or not isinstance(row.get("source_artifact_sha256"), str)
                or len(row["source_artifact_sha256"]) != 64
                or any(char not in "0123456789abcdef"
                    for char in row["source_artifact_sha256"])
                or not isinstance(row.get("completion_artifact_sha256"), str)
                or len(row["completion_artifact_sha256"]) != 64
                or any(char not in "0123456789abcdef"
                    for char in row["completion_artifact_sha256"])
                or not isinstance(row.get("completion_plan_digest"), str)
                or _HEX_SHA256.fullmatch(row["completion_plan_digest"]) is None
                or not isinstance(row.get("probe_inputs"), list)
                or any(type(probe) is not int or not 0 <= probe <= 1_000_000
                    for probe in row["probe_inputs"])
                or row["probe_inputs"] != sorted(set(row["probe_inputs"]))
                or type(row.get("distinct_probe_input_count")) is not int
                or row["distinct_probe_input_count"] != len(row["probe_inputs"])
                or not isinstance(row.get("probe_input_values_digest"), str)
                or row["probe_input_values_digest"] != _canonical_digest(
                    row["probe_inputs"])
                for row in artifacts)
            or [row["source_id"] for row in artifacts]
                != sorted({row["source_id"] for row in artifacts})
            or inventory.get("probe_inputs_digest") != _canonical_digest(probes)
            or inventory.get("source_artifacts_digest")
                != _canonical_digest(artifacts)
            or sorted({probe for row in artifacts
                for probe in row["probe_inputs"]}) != probes
            or inventory.get("inventory_digest") != _canonical_digest({
                key: item for key, item in inventory.items()
                if key != "inventory_digest"})):
        raise ValueError("prior target exposure inventory binding is invalid")
    return inventory


def _input_values(value: Any, *, scalar: bool) -> list[int]:
    values: list[int] = []
    def visit(item: Any) -> None:
        if type(item) is int:
            values.append(item)
        elif isinstance(item, list):
            for child in item:
                visit(child)
        elif isinstance(item, dict):
            if scalar:
                raise ValueError("scalar probe_input field is not an integer")
            for child in item.values():
                visit(child)
        else:
            raise ValueError("probe input field contains a noninteger value")
    visit(value)
    return values


def _collect_scoped(document: Any, *,
        task_family_id: str = TASK_FAMILY_ID) -> tuple[set[int], int, bool]:
    values: set[int] = set()
    scoped_objects = 0
    family_literal = False

    def visit(item: Any, active: bool = False) -> None:
        nonlocal scoped_objects, family_literal
        if isinstance(item, dict):
            family = item.get("task_family_id")
            family_list = item.get("task_family_ids")
            has_family = (family == task_family_id
                or isinstance(family_list, list) and task_family_id in family_list)
            family_literal |= has_family
            active = active or has_family
            if active:
                scoped_objects += 1
                for key, value in item.items():
                    if key in PROBE_FIELDS:
                        raw_values = _input_values(value, scalar=key == "probe_input")
                        if any(abs(number) > 1_000_000 for number in raw_values):
                            raise ValueError("published probe input exceeds task bounds")
                        values.update(raw_values)
            for child in item.values():
                visit(child, active)
        elif isinstance(item, list):
            for child in item:
                visit(child, active)

    visit(document)
    return values, scoped_objects, family_literal


def _committed_json_artifacts(repository_root: Path
        ) -> tuple[str, list[tuple[str, bytes]]]:
    """Read experiment JSON from one immutable Git tree, never the index/worktree."""
    revision = subprocess.run(["git", "rev-parse", "--verify", "HEAD^{commit}"],
        cwd=repository_root, check=True, capture_output=True,
        text=True).stdout.strip()
    tree = subprocess.run(["git", "ls-tree", "-r", "-z", "--full-tree",
        revision, "--", "artifacts/experiments"], cwd=repository_root,
        check=True, capture_output=True).stdout
    objects: list[tuple[str, str, str]] = []
    for entry in tree.split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, object_type, object_id = metadata.decode("ascii").split()
        if not raw_path.lower().endswith(b".json"):
            continue
        if object_type != "blob" or mode not in {"100644", "100755"}:
            raise ValueError("committed experiment JSON is not a regular blob")
        objects.append((object_id, raw_path.decode("utf-8"), mode))

    if not objects:
        return revision, []
    batch = subprocess.run(["git", "cat-file", "--batch"], cwd=repository_root,
        input="".join(f"{object_id}\n" for object_id, _path, _mode
            in objects).encode("ascii"), check=True, capture_output=True).stdout
    result: list[tuple[str, bytes]] = []
    cursor = 0
    for expected_id, path, _mode in objects:
        header_end = batch.find(b"\n", cursor)
        if header_end < 0:
            raise ValueError("committed artifact object header is truncated")
        header = batch[cursor:header_end].decode("ascii").split()
        if len(header) != 3 or header[0] != expected_id or header[1] != "blob":
            raise ValueError("committed artifact object identity is invalid")
        try:
            size = int(header[2])
        except ValueError as exc:
            raise ValueError("committed artifact object size is invalid") from exc
        payload_start = header_end + 1
        payload_end = payload_start + size
        if (size < 0 or payload_end >= len(batch)
                or batch[payload_end:payload_end + 1] != b"\n"):
            raise ValueError("committed artifact object payload is truncated")
        result.append((path, batch[payload_start:payload_end]))
        cursor = payload_end + 1
    if cursor != len(batch):
        raise ValueError("committed artifact object batch has trailing data")
    return revision, result


def collect_inventory(repository_root: Path, *,
        resident_history_inventory: Mapping[str, Any] | None = None,
        prior_target_inventory: Mapping[str, Any] | None = None,
        task_family_id: str = TASK_FAMILY_ID,
        ) -> dict[str, Any]:
    if not isinstance(task_family_id, str) or not task_family_id.strip():
        raise ValueError("task family id must be a nonempty string")
    root = repository_root.resolve(strict=True)
    revision, artifact_blobs = _committed_json_artifacts(root)
    history_inventory = _verified_resident_history_inventory(
        resident_history_inventory)
    target_inventory = _verified_prior_target_inventory(prior_target_inventory,
        task_family_id=task_family_id)
    resident_inputs = (history_inventory["probe_inputs"]
        if history_inventory is not None else [])
    prior_target_inputs = (target_inventory["probe_inputs"]
        if target_inventory is not None else [])
    artifact_blobs.sort(key=lambda row: row[0])
    entries: list[dict[str, Any]] = []
    published_inputs: set[int] = set()
    literal_file_count = 0
    unscoped_literal_file_count = 0
    recognized_value_count = 0

    for artifact_path, raw in artifact_blobs:
        try:
            family_literal = task_family_id.encode("ascii")
        except UnicodeEncodeError as exc:
            raise ValueError("task family id must be ASCII") from exc
        if family_literal not in raw:
            continue
        literal_file_count += 1
        try:
            document = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError("published family artifact is not valid JSON") from exc
        values, scoped_objects, has_family_literal = _collect_scoped(document,
            task_family_id=task_family_id)
        has_probe_fields = any(field.encode("ascii") in raw
            for field in PROBE_FIELDS)
        if has_probe_fields and (not has_family_literal or not scoped_objects):
            unscoped_literal_file_count += 1
        ordered = sorted(values)
        recognized_value_count += len(ordered)
        published_inputs.update(values)
        entries.append({
            "artifact": artifact_path,
            "artifact_sha256": "sha256:" + hashlib.sha256(raw).hexdigest(),
            "scoped_object_count": scoped_objects,
            "distinct_probe_input_count": len(ordered),
            "probe_input_values_digest": _canonical_digest(ordered),
        })

    all_inputs = published_inputs | set(resident_inputs) | set(prior_target_inputs)
    ordered_published_inputs = sorted(published_inputs)
    ordered_resident_inputs = sorted(resident_inputs)
    ordered_prior_target_inputs = sorted(prior_target_inputs)
    ordered_all_inputs = sorted(all_inputs)
    recognized_value_count += (len(ordered_resident_inputs)
        + len(ordered_prior_target_inputs))
    resident_history_source = {
        "status": ("not_supplied" if history_inventory is None else
            "owner_inventory_digest_validated_not_independently_authenticated"),
        "inventory_digest": (history_inventory.get("inventory_digest")
            if history_inventory is not None else None),
        "history_state_digest": (history_inventory.get("history_state_digest")
            if history_inventory is not None else None),
        "record_refs_digest": (history_inventory.get("record_refs_digest")
            if history_inventory is not None else None),
        "record_count": (history_inventory.get("record_count")
            if history_inventory is not None else 0),
        "distinct_probe_input_count": len(ordered_resident_inputs),
        "probe_input_values_digest": _canonical_digest(ordered_resident_inputs),
    }
    prior_target_source = {
        "status": ("not_supplied" if target_inventory is None else
            "caller_asserted_source_artifact_digests_not_independently_authenticated"),
        "inventory_digest": (target_inventory.get("inventory_digest")
            if target_inventory is not None else None),
        "source_artifacts_digest": (target_inventory.get(
            "source_artifacts_digest") if target_inventory is not None else None),
        "source_artifact_count": (len(target_inventory["source_artifacts"])
            if target_inventory is not None else 0),
        "distinct_probe_input_count": len(ordered_prior_target_inputs),
        "probe_input_values_digest": _canonical_digest(
            ordered_prior_target_inputs),
        "source_artifact_bindings": ([{
            "source_id": row["source_id"],
            "source_artifact_sha256": row["source_artifact_sha256"],
            "completion_artifact_sha256": row["completion_artifact_sha256"],
            "completion_plan_digest": row["completion_plan_digest"],
            "distinct_probe_input_count": row["distinct_probe_input_count"],
            "probe_input_values_digest": row["probe_input_values_digest"],
        } for row in target_inventory["source_artifacts"]]
            if target_inventory is not None else []),
    }
    source_manifest = {
        "schema": "sentientos.ordinary_chat_prior_probe_exposure_source_manifest:v1",
        "task_family_id": task_family_id,
        "collector_script_sha256": "sha256:" + hashlib.sha256(
            Path(__file__).read_bytes()).hexdigest(),
        "repository_revision": revision,
        "artifact_root": "artifacts/experiments",
        "tracked_json_artifact_count": len(artifact_blobs),
        "family_literal_artifact_count": literal_file_count,
        "unscoped_literal_artifact_count": unscoped_literal_file_count,
        "published_distinct_probe_input_count": len(ordered_published_inputs),
        "published_probe_input_values_digest": _canonical_digest(
            ordered_published_inputs),
        "resident_history_inventory": resident_history_source,
        "prior_target_inventory": prior_target_source,
        "recognized_probe_input_value_count_definition": (
            "published_occurrences_plus_one_per_distinct_external_input_source:v1"),
        "recognized_probe_input_value_count_with_repeats": recognized_value_count,
        "unique_prior_probe_input_count": len(ordered_all_inputs),
        "unique_prior_probe_inputs_digest": _canonical_digest(ordered_all_inputs),
        "source_artifacts": entries,
    }
    return {
        "schema": SCHEMA,
        "status": ("committed_artifacts_retained_history_and_prior_targets_bound"
            if history_inventory is not None and target_inventory is not None else
            "committed_artifacts_and_retained_history_digest_bound"
            if history_inventory is not None else
            "committed_artifacts_and_prior_targets_digest_bound"
            if target_inventory is not None else
            "committed_repository_artifacts_only_resident_history_not_scanned"),
        **source_manifest,
        "source_manifest": source_manifest,
        "source_manifest_digest": _canonical_digest(source_manifest),
        "published_unique_prior_probe_inputs": ordered_published_inputs,
        "resident_history_probe_inputs": ordered_resident_inputs,
        "prior_target_probe_inputs": ordered_prior_target_inputs,
        "recognized_probe_input_value_count_with_repeats": recognized_value_count,
        "unique_prior_probe_input_count": len(ordered_all_inputs),
        "unique_prior_probe_inputs": ordered_all_inputs,
        "unique_prior_probe_inputs_digest": _canonical_digest(ordered_all_inputs),
        "source_artifacts": entries,
    }


def _write_private(path: Path, document: dict[str, Any]) -> None:
    if path.exists() or path.is_symlink():
        raise ValueError("inventory output must be a new file")
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(document, sort_keys=True, indent=2) + "\n"
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(path, flags, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(payload)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-root", type=Path,
        default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True,
        help="new private JSON file outside the repository")
    parser.add_argument("--resident-history-inventory", type=Path,
        help="JSON output from ordinary_chat_developmental_history_probe_input_inventory")
    parser.add_argument("--prior-target-inventory", type=Path,
        help="separately typed inventory of prior target probes that were not retained")
    parser.add_argument("--task-family-id", default=TASK_FAMILY_ID,
        help="registered task family to scan (defaults to the V8 transfer family)")
    args = parser.parse_args()
    root = args.repository_root.resolve(strict=True)
    output = args.output.absolute()
    if output == root or root in output.parents:
        raise ValueError("inventory output must remain outside the repository")
    resident_history_inventory = None
    if args.resident_history_inventory is not None:
        resident_history_inventory = json.loads(
            args.resident_history_inventory.read_text(encoding="utf-8"))
    prior_target_inventory = None
    if args.prior_target_inventory is not None:
        prior_target_inventory = json.loads(
            args.prior_target_inventory.read_text(encoding="utf-8"))
    result = collect_inventory(root,
        resident_history_inventory=resident_history_inventory,
        prior_target_inventory=prior_target_inventory,
        task_family_id=args.task_family_id)
    _write_private(output, result)
    print(json.dumps({key: result[key] for key in (
        "status", "repository_revision", "tracked_json_artifact_count",
        "family_literal_artifact_count", "unscoped_literal_artifact_count",
        "recognized_probe_input_value_count_with_repeats",
        "unique_prior_probe_input_count",
        "resident_history_inventory",
        "prior_target_inventory",
        "source_manifest_digest",
        "unique_prior_probe_inputs_digest")}, sort_keys=True))


if __name__ == "__main__":
    main()
