from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from work import prepare_context_bound_executable_strategy_targets_v5 as v5
from work.context_bound_history_v8_source_bundle import (
    SCHEMA as SOURCE_BUNDLE_SCHEMA,
    build_source_archive,
    manifest_digest,
)
from work.negative_guidance_intervention import digest


pytestmark = pytest.mark.no_legacy_skip


def _private_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    path.chmod(0o700)
    return path


def _private_file(path: Path, raw: bytes) -> Path:
    path.write_bytes(raw)
    path.chmod(0o600)
    return path


@pytest.mark.skipif(os.name != "posix" or not hasattr(os, "O_NOFOLLOW"),
    reason="successor source custody requires POSIX no-follow opens")
@pytest.mark.parametrize("tamper_bundle", [False, True])
def test_v5_verifies_outer_source_bundle_before_score_gate(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        tamper_bundle: bool) -> None:
    workspace = _private_dir(tmp_path / "workspace")
    data_root = _private_dir(workspace / "sentientos-data")
    custody = _private_dir(data_root / "rootless-experimental")
    target_parent = _private_dir(custody / "cohort")
    target_root = target_parent / "targets"
    precommit_path = target_parent / "outer-precommit.json"
    outputs = v5._output_paths(precommit_path=precommit_path,
        target_root=target_root)

    source_root = _private_dir(tmp_path / "implementation")
    source_file = _private_file(source_root / "candidate.py",
        b"VALUE = 42\n")
    relative_source = "candidate.py"
    source_hash = hashlib.sha256(source_file.read_bytes()).hexdigest()
    implementation_hashes = {relative_source: source_hash}
    monkeypatch.setattr(v5, "_source_hashes",
        lambda _repository: implementation_hashes)
    archive, source_manifest = build_source_archive(source_root,
        [relative_source])
    archive_path = Path(outputs["outer_implementation_source_bundle_path"])
    _private_file(archive_path, archive)
    source_bundle = {
        "schema_version": SOURCE_BUNDLE_SCHEMA,
        "archive_path": str(archive_path),
        "archive_sha256": hashlib.sha256(archive).hexdigest(),
        "archive_size_bytes": len(archive),
        "files": source_manifest,
        "manifest_digest": manifest_digest(source_manifest),
    }
    if tamper_bundle:
        archive_path.write_bytes(archive + b"changed")
        archive_path.chmod(0o600)

    input_bytes = {
        "source_plan": b"plan",
        "source_roster": b"roster",
        "source_key": b"key",
        "candidate_audit": b"audit",
        "score_receipt": b"score",
    }
    input_paths: dict[str, str] = {}
    input_hashes: dict[str, str] = {}
    for name, raw in input_bytes.items():
        if name == "candidate_audit":
            path = _private_file(data_root / "candidate-audit.json", raw)
        else:
            path = _private_file(custody / f"{name}.json", raw)
        input_paths[name] = str(path)
        input_hashes[name] = hashlib.sha256(raw).hexdigest()

    body = {
        "schema_version": v5.SCHEMA,
        "status": "r9_score_verified_successor_v5_frozen_before_target_generation",
        "workspace_path": str(workspace),
        "output_paths": outputs,
        "input_paths": input_paths,
        "input_file_sha256": input_hashes,
        "implementation_sha256": implementation_hashes,
        "implementation_source_bundle": source_bundle,
        "successor_design": {
            "target_input_range_exclusive": v5.TARGET_INPUT_RANGE,
            "prior_exposed_ranges_exclusive": v5.PRIOR_EXPOSED_RANGES,
            "probe_sampling": v5.TARGET_PROBE_SAMPLING,
            "all_target_task_probe_sets_disjoint": True,
        },
        "pre_generation_invariants": {
            "target_files_created": False,
            "score_receipt_verified_before_any_target_file": True,
        },
    }
    precommit = {**body, "precommit_digest": digest(body)}
    _private_file(precommit_path, v5._canonical(precommit) + b"\n")

    score_calls: list[Path] = []

    def score_gate(path: Path) -> dict[str, object]:
        score_calls.append(path)
        raise RuntimeError("score_gate_reached")

    monkeypatch.setattr(v5.execution_issuer,
        "_verify_v8_score_receipt", score_gate)

    if tamper_bundle:
        with pytest.raises(ValueError, match="archive_binding_invalid"):
            v5.prepare_targets(outer_precommit_path=precommit_path)
        assert score_calls == []
    else:
        with pytest.raises(RuntimeError, match="score_gate_reached"):
            v5.prepare_targets(outer_precommit_path=precommit_path)
        assert score_calls == [Path(input_paths["score_receipt"])]

    assert not target_root.exists()
    assert not Path(outputs["score_gate_receipt_path"]).exists()
