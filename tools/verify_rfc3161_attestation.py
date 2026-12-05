#!/usr/bin/env python3
"""Verify an RFC 3161 timestamp over exact preregistration or execution-plan bytes.

This CPU-only verifier authenticates the timestamp response against the pinned
DigiCert Trusted G4 root and 2025 timestamping intermediate. A valid timestamp
proves that the exact bytes were timestamped; it does not authorize a run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Sequence

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROOT_CERT = ROOT / "docs/development/evidence/trust/digicert_trusted_root_g4.pem"
DEFAULT_INTERMEDIATE_CERT = ROOT / "docs/development/evidence/trust/digicert_trusted_g4_timestamping_2025_ca1.pem"
PINNED_ROOT_FINGERPRINT = "33846b545a49c9be4903c60e01713c1bd4e4ef31ea65cd95d69e62794f30b941"
PINNED_INTERMEDIATE_FINGERPRINT = "ca0b1554ecd901ea19dcad8749e9f2648c8d6dfcea1add9d2c2109415bb82ccd"
MAX_PLAN_BYTES = 1_000_000
MAX_RESPONSE_BYTES = 1_000_000


class TimestampVerificationError(ValueError):
    """A timestamp or its pinned trust inputs failed verification."""


def _safe_file(path: Path, *, max_bytes: int, code: str) -> bytes:
    if path.is_symlink() or not path.is_file():
        raise TimestampVerificationError(code + "_missing_or_unsafe")
    try:
        resolved = path.resolve(strict=True)
        if resolved != path.absolute() or path.stat().st_size > max_bytes:
            raise TimestampVerificationError(code + "_missing_or_unsafe")
        return path.read_bytes()
    except OSError as exc:
        raise TimestampVerificationError(code + "_unreadable") from exc


def _fingerprint(path: Path) -> str:
    _safe_file(path, max_bytes=256_000, code="timestamp_certificate")
    try:
        result = subprocess.run(
            ["openssl", "x509", "-in", str(path), "-noout", "-fingerprint", "-sha256"],
            check=True, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        raise TimestampVerificationError("timestamp_certificate_inspection_failed") from exc
    match = re.search(r"Fingerprint=([0-9A-Fa-f:]{95})", result.stdout)
    if match is None:
        raise TimestampVerificationError("timestamp_certificate_fingerprint_invalid")
    return match.group(1).replace(":", "").lower()


def verify_timestamp_bytes(*, plan_bytes: bytes, response_bytes: bytes,
        root_certificate: Path = DEFAULT_ROOT_CERT,
        intermediate_certificate: Path = DEFAULT_INTERMEDIATE_CERT,
        normalize_line_endings: bool = False) -> dict[str, str | bool]:
    """Verify one immutable snapshot of a timestamped plan and response."""
    if (not isinstance(plan_bytes, bytes) or len(plan_bytes) > MAX_PLAN_BYTES
            or not isinstance(response_bytes, bytes)
            or len(response_bytes) > MAX_RESPONSE_BYTES):
        raise TimestampVerificationError("timestamp_input_missing_or_unsafe")
    if type(normalize_line_endings) is not bool:
        raise TimestampVerificationError("timestamp_normalization_flag_invalid")
    if normalize_line_endings:
        plan_bytes = plan_bytes.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    root_bytes = _safe_file(root_certificate, max_bytes=256_000,
        code="timestamp_certificate")
    intermediate_bytes = _safe_file(intermediate_certificate, max_bytes=256_000,
        code="timestamp_certificate")
    with tempfile.TemporaryDirectory(
            prefix="sentientos-timestamp-verification-") as directory:
        temporary_root = Path(directory)
        plan_file = temporary_root / "plan.bin"
        response_file = temporary_root / "response.tsr"
        root_file = temporary_root / "root.pem"
        intermediate_file = temporary_root / "intermediate.pem"
        plan_file.write_bytes(plan_bytes)
        response_file.write_bytes(response_bytes)
        root_file.write_bytes(root_bytes)
        intermediate_file.write_bytes(intermediate_bytes)
        root_fingerprint = _fingerprint(root_file)
        intermediate_fingerprint = _fingerprint(intermediate_file)
        if root_fingerprint != PINNED_ROOT_FINGERPRINT:
            raise TimestampVerificationError("timestamp_root_fingerprint_mismatch")
        if intermediate_fingerprint != PINNED_INTERMEDIATE_FINGERPRINT:
            raise TimestampVerificationError(
                "timestamp_intermediate_fingerprint_mismatch")
        try:
            result = subprocess.run(
                ["openssl", "ts", "-verify", "-data", str(plan_file),
                    "-in", str(response_file), "-CAfile", str(root_file),
                    "-untrusted", str(intermediate_file), "-partial_chain"],
                check=True, capture_output=True, text=True, timeout=30)
        except subprocess.CalledProcessError as exc:
            raise TimestampVerificationError(
                "timestamp_signature_verification_failed") from exc
        except (OSError, subprocess.SubprocessError) as exc:
            raise TimestampVerificationError("timestamp_verifier_unavailable") from exc
        if "Verification: OK" not in (result.stdout + result.stderr):
            raise TimestampVerificationError("timestamp_verification_result_missing")
    return {
        "schema_version": "sentientos.rfc3161_timestamp_verification:v1",
        "plan_sha256": hashlib.sha256(plan_bytes).hexdigest(),
        "timestamp_response_sha256": hashlib.sha256(response_bytes).hexdigest(),
        "root_certificate_sha256_fingerprint": root_fingerprint,
        "intermediate_certificate_sha256_fingerprint": intermediate_fingerprint,
        "verified": True,
        "launch_authorized": False,
    }


def verify_timestamp(*, plan_path: Path, response_path: Path,
        root_certificate: Path = DEFAULT_ROOT_CERT,
        intermediate_certificate: Path = DEFAULT_INTERMEDIATE_CERT,
        normalize_line_endings: bool = False) -> dict[str, str | bool]:
    plan_bytes = _safe_file(plan_path, max_bytes=MAX_PLAN_BYTES,
        code="timestamp_plan")
    response_bytes = _safe_file(response_path, max_bytes=MAX_RESPONSE_BYTES,
        code="timestamp_response")
    return verify_timestamp_bytes(plan_bytes=plan_bytes,
        response_bytes=response_bytes, root_certificate=root_certificate,
        intermediate_certificate=intermediate_certificate,
        normalize_line_endings=normalize_line_endings)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True,
        help="Exact preregistration or execution-plan file that was timestamped")
    parser.add_argument("--response", type=Path, required=True,
        help="RFC 3161 timestamp response (.tsr)")
    parser.add_argument("--root-certificate", type=Path, default=DEFAULT_ROOT_CERT)
    parser.add_argument("--intermediate-certificate", type=Path,
        default=DEFAULT_INTERMEDIATE_CERT)
    parser.add_argument("--normalize-line-endings", action="store_true",
        help="Canonicalize a tracked text plan to LF before verifying its timestamp")
    args = parser.parse_args(argv)
    report = verify_timestamp(plan_path=args.plan, response_path=args.response,
        root_certificate=args.root_certificate,
        intermediate_certificate=args.intermediate_certificate,
        normalize_line_endings=args.normalize_line_endings)
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
