from __future__ import annotations

import hashlib
import json

import pytest

from scripts import preflight_resident_strategy_inclusion_pair as cli
pytestmark = pytest.mark.no_legacy_skip

from work.strategy_preflight_publication import (
    StrategyPreflightPairError,
    publish_fresh_private_bytes,
    verify_report_receipt_pair,
)


def _pair():
    report = {
        "task_digest": "sha256:" + "1" * 64,
        "protocol_digest": "sha256:" + "2" * 64,
        "private_task_plan_digest": "sha256:" + "3" * 64,
        "source_receipt_id": "receipt-123",
        "source_receipt_digest": "sha256:" + "4" * 64,
        "source_model_identity_digest": "sha256:" + "5" * 64,
        "strategy_pair_protocol": {"exact_pair_verified": True},
        "model_invoked": False,
        "model_loaded": False,
        "authority": False,
        "learning_established": False,
    }
    raw = (json.dumps(report, sort_keys=True, indent=2) + "\n").encode()
    verification = {
        "preflight_report_digest": "sha256:" + hashlib.sha256(raw).hexdigest(),
        **{key: report[key] for key in (
            "task_digest", "protocol_digest", "private_task_plan_digest",
            "source_receipt_id", "source_receipt_digest",
            "source_model_identity_digest")},
        "private_task_plan_reloaded": True,
        "selected_history_records_verified": True,
        "source_receipt_verified": True,
        "source_identity_migration_verified": True,
        "strategy_protocol_reloaded": True,
        "model_invoked": False,
        "model_loaded": False,
        "authority": False,
        "learning_established": False,
    }
    return raw, (json.dumps(verification, sort_keys=True) + "\n").encode()


def test_admits_exact_report_receipt_pair():
    report, verification = _pair()
    admission = verify_report_receipt_pair(report, verification)
    assert admission["status"] == "verified_exact_report_receipt_pair"
    assert admission["preflight_report_sha256"] == hashlib.sha256(report).hexdigest()
    assert admission["inference_performed"] is False


def test_rejects_wrong_report_digest():
    report, verification = _pair()
    verifier = json.loads(verification)
    verifier["preflight_report_digest"] = "sha256:" + "0" * 64
    with pytest.raises(StrategyPreflightPairError,
            match="preflight_verification_report_digest_mismatch"):
        verify_report_receipt_pair(report,
            json.dumps(verifier).encode())


def test_rejects_mismatched_source_binding():
    report, verification = _pair()
    verifier = json.loads(verification)
    verifier["source_receipt_id"] = "other-receipt"
    with pytest.raises(StrategyPreflightPairError,
            match="preflight_verification_binding_mismatch"):
        verify_report_receipt_pair(report,
            json.dumps(verifier).encode())


def test_rejects_incomplete_verification():
    report, verification = _pair()
    verifier = json.loads(verification)
    verifier["source_receipt_verified"] = False
    with pytest.raises(StrategyPreflightPairError,
            match="preflight_verification_incomplete"):
        verify_report_receipt_pair(report,
            json.dumps(verifier).encode())


def test_rejects_duplicate_json_keys():
    with pytest.raises(StrategyPreflightPairError,
            match="preflight_pair_duplicate_json_key"):
        verify_report_receipt_pair(b'{"task_digest":"a","task_digest":"b"}', b"{}")


def test_fresh_publication_refuses_collision_and_preserves_bytes(tmp_path):
    output = tmp_path / "report.json"
    digest = publish_fresh_private_bytes(output, b"original", max_bytes=100)
    assert digest == hashlib.sha256(b"original").hexdigest()
    with pytest.raises(StrategyPreflightPairError,
            match="preflight_output_path_already_exists"):
        publish_fresh_private_bytes(output, b"replacement", max_bytes=100)
    assert output.read_bytes() == b"original"


def test_cli_refuses_existing_output_before_build(tmp_path, monkeypatch):
    output = tmp_path / "report.json"
    output.write_bytes(b"preserve")
    monkeypatch.setattr("sys.argv", ["preflight", "--cycle-root", str(tmp_path),
        "--output", str(output)])
    def build_must_not_run(**_kwargs):
        raise AssertionError("build_preflight ran before collision check")
    monkeypatch.setattr(cli, "build_preflight", build_must_not_run)
    with pytest.raises(StrategyPreflightPairError,
            match="preflight_output_path_already_exists"):
        cli.main()
    assert output.read_bytes() == b"preserve"


def test_cli_refuses_reserved_output_before_build(tmp_path, monkeypatch):
    output = tmp_path / "report.json"
    reservation = output.with_name("." + output.name + ".capture-reservation")
    reservation.write_bytes(b"another capture owns this destination")
    monkeypatch.setattr("sys.argv", ["preflight", "--cycle-root", str(tmp_path),
        "--output", str(output)])

    def build_must_not_run(**_kwargs):
        raise AssertionError("build_preflight ran before destination reservation")

    monkeypatch.setattr(cli, "build_preflight", build_must_not_run)
    with pytest.raises(StrategyPreflightPairError,
            match="preflight_output_destination_reserved"):
        cli.main()
    assert not output.exists()
    assert reservation.read_bytes() == b"another capture owns this destination"

