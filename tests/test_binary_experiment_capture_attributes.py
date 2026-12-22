from __future__ import annotations

import subprocess
from pathlib import Path

import pytest


pytestmark = pytest.mark.no_legacy_skip


def test_archived_recall_captures_are_not_text_normalized() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    paths = (
        "artifacts/experiments/ordinary-chat-retention-20261125/"
        "cuda-hermes-recall-example/complete-capture.tar.gz",
        "artifacts/experiments/ordinary-chat-retention-20261125/"
        "cuda-hermes-recall-example/nested/complete-capture.tar.gz",
        "artifacts/experiments/ordinary-chat-retention-20261125/"
        "cuda-hermes-recall-example/nested/deeper/complete-capture.tar.gz",
    )
    result = subprocess.run(
        ["git", "check-attr", "text", "eol", "--", *paths],
        cwd=repo_root,
        check=True,
        capture_output=True,
        text=True,
    )

    expected = {
        f"{path}: {attribute}: unset"
        for path in paths
        for attribute in ("text", "eol")
    }
    assert set(result.stdout.splitlines()) == expected
