"""Published experiment archives must stay outside resident cognition inputs."""
from __future__ import annotations

import ast
from pathlib import Path

import pytest


pytestmark = pytest.mark.no_legacy_skip


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_READER = "sentientos.native_codex_pilot_results"
ARCHIVE_READER_SOURCE = Path("sentientos/native_codex_pilot_results.py")
ARCHIVE_PATH_LITERAL = "artifacts/experiments/native_codex_unverified_pilot_20261031"
OFFLINE_VERIFIER = Path("scripts/verify_native_codex_pilot_results.py")


def _python_files(directory: Path) -> list[Path]:
    return sorted(directory.rglob("*.py"))


def _imports_module(path: Path, module_name: str) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(
                alias.name == module_name for alias in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module == module_name:
            return True
    return False


def test_experiment_archive_reader_stays_an_explicit_offline_audit_surface() -> None:
    package_files = _python_files(ROOT / "sentientos")
    archive_path_references = {
        path.relative_to(ROOT).as_posix()
        for path in package_files
        if ARCHIVE_PATH_LITERAL in path.read_text(encoding="utf-8")
    }
    assert archive_path_references == {"sentientos/native_codex_pilot_results.py"}

    resident_sources = [*package_files, ROOT / "sentientosd.py"]
    resident_mentions = [
        path.relative_to(ROOT).as_posix()
        for path in resident_sources
        if path.relative_to(ROOT) != ARCHIVE_READER_SOURCE
        and ARCHIVE_READER.rsplit(".", 1)[-1]
            in path.read_text(encoding="utf-8")
    ]
    assert resident_mentions == []
    resident_importers = [
        path.relative_to(ROOT).as_posix()
        for path in resident_sources
        if _imports_module(path, ARCHIVE_READER)
    ]
    assert resident_importers == []

    verifier = ROOT / OFFLINE_VERIFIER
    assert _imports_module(verifier, ARCHIVE_READER)
