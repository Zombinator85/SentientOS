from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.serialization import load_pem_public_key


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_BASE = "docs/development/evidence/native_pair_source_metered_cycle_cpu_v3"
SIGNED_BYTE_PATHS = (
    EVIDENCE_BASE + "_summary.json",
    EVIDENCE_BASE + "_summary.sig",
    EVIDENCE_BASE + "_audit.json",
    EVIDENCE_BASE + "_audit.sig",
)
PUBLIC_KEY_PATH = EVIDENCE_BASE + ".pub"


@pytest.mark.no_legacy_skip
def test_raw_ed25519_signature_survives_autocrlf_checkout(tmp_path: Path) -> None:
    prefix = str(tmp_path).replace("\\", "/") + "/"
    checked_out: dict[str, bytes] = {}
    for path in SIGNED_BYTE_PATHS + (PUBLIC_KEY_PATH,):
        blob = subprocess.check_output(
            ["git", "cat-file", "blob", f"HEAD:{path}"],
            cwd=REPOSITORY_ROOT,
        )
        subprocess.run(
            [
                "git",
                "-c",
                "core.autocrlf=true",
                "checkout-index",
                "--force",
                f"--prefix={prefix}",
                "--",
                path,
            ],
            cwd=REPOSITORY_ROOT,
            check=True,
        )
        data = (tmp_path / path).read_bytes()
        checked_out[path] = data
        if path != PUBLIC_KEY_PATH:
            assert data == blob

    public_key = load_pem_public_key(checked_out[PUBLIC_KEY_PATH])
    public_key.verify(
        checked_out[EVIDENCE_BASE + "_summary.sig"],
        checked_out[EVIDENCE_BASE + "_summary.json"],
    )
    public_key.verify(
        checked_out[EVIDENCE_BASE + "_audit.sig"],
        checked_out[EVIDENCE_BASE + "_audit.json"],
    )
