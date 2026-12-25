from __future__ import annotations

import pytest

from tools.cognition_cycle_custodian_action import (
    CognitionCycleCustodianActionError,
    _check_request,
)


pytestmark = pytest.mark.no_legacy_skip


def test_custodian_action_accepts_only_exact_source_preparation_fields():
    request = {
        "action": "prepare_source",
        "source_design_digest": "sha256:" + "a" * 64,
        "protocol_digest": "sha256:" + "b" * 64,
        "signing_key_id": "cycle-oracle-0123456789abcdef",
    }

    assert _check_request(request=request) == "prepare_source"

    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_action_fields_invalid"):
        _check_request(request={**request, "private_answer_path": "/tmp/key"})


def test_custodian_action_rejects_invalid_public_key_material():
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_action_public_key_invalid"):
        _check_request(request={"action": "build_archive",
            "oracle_public_key_hex": "not-a-public-key"})


def test_custodian_action_rejects_unknown_action_and_wrong_digest():
    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_action_fields_invalid"):
        _check_request(request={"action": "execute_shell"})

    with pytest.raises(CognitionCycleCustodianActionError,
            match="cycle_custodian_action_digest_invalid"):
        _check_request(request={"action": "prepare_source",
            "source_design_digest": "sha256:short",
            "protocol_digest": "sha256:" + "b" * 64,
            "signing_key_id": "cycle-oracle-0123456789abcdef"})
