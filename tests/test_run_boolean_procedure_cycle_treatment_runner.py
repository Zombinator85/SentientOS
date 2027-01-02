from __future__ import annotations

from pathlib import Path

import pytest

import tools.run_boolean_procedure_cycle_treatment_runner as process


pytestmark = pytest.mark.no_legacy_skip


@pytest.mark.parametrize("treatment_id,cache_enabled", [
    ("failure_conflict_cached", True),
    ("failure_conflict_uncached", False),
])
@pytest.mark.parametrize("pending", [False, True])
def test_v6_treatment_packet_preserves_failure_work(
        monkeypatch, tmp_path: Path, treatment_id: str,
        cache_enabled: bool, pending: bool):
    task_digest = "sha256:" + "a" * 64
    binding = {"task_digest": task_digest,
        "binding_digest": "sha256:" + "b" * 64,
        "max_candidate_evaluations": 10}
    work = {
        "enabled": True, "explanations_derived": 1,
        "applicability_checks": 2, "candidate_programs_pruned": 1,
        "partial_operator_applications": 3,
        "partial_operator_application_budget": 128,
        "noop_cache_entries": 1 if cache_enabled else 0,
        "noop_cache_hits": 1 if cache_enabled else 0,
        "noop_cache_misses": 1 if cache_enabled else 0,
        "noop_cache_capacity_bypasses": 0,
        "noop_cache_capacity": 65536 if cache_enabled else 0,
        "budget_exhausted": False,
        "noop_cache_enabled": cache_enabled}
    release_digest = "sha256:" + "c" * 64
    request = {"action": "propose",
        "treatment_id": treatment_id,
        "acquisition_release_digest": release_digest,
        "acquisition_release": {"release_digest": release_digest},
        "treatment_attestation": {}}
    protocol_digest = "sha256:" + "d" * 64
    scorer_digest = "sha256:" + "e" * 64
    key_id = "cycle-oracle-test"
    captured = []
    inbox, responses, learners = (tmp_path / "inbox", tmp_path / "responses",
        tmp_path / "learners")
    for directory in (inbox, responses, learners):
        directory.mkdir()
    state_path = learners / (task_digest[7:] + "-" + treatment_id + ".json")

    monkeypatch.setattr(process, "_effective_treatment_paths",
        lambda: (treatment_id, inbox, responses, learners, 10, 20))
    monkeypatch.setattr(process, "_read_request",
        lambda **kwargs: dict(request))
    monkeypatch.setattr(process, "_validate_request",
        lambda **kwargs: (binding, dict(request), b"public-key",
            protocol_digest, scorer_digest, key_id))
    monkeypatch.setattr(process, "_publish_response",
        lambda *, path, payload, response_group: (
            captured.append(dict(payload)) or
            (path.name, "sha256:" + "f" * 64)))

    if pending:
        state_path.write_text("fixture")
        state = {"status": "qualification_pending",
            "state_digest": "sha256:" + "1" * 64,
            "pending_candidate": {
                "program_response": {"status": "candidate"},
                "search_status": "candidate_found",
                "proposal_digest": "sha256:" + "2" * 64,
                "candidate_program_digest": "sha256:" + "3" * 64,
                "candidate_evaluations": 4,
                "candidate_example_evaluations": 8,
                "failure_conflict_work": work}}
        monkeypatch.setattr(process, "load_cycle_treatment_state",
            lambda **kwargs: state)
    else:
        monkeypatch.setattr(process, "new_cycle_treatment_state",
            lambda **kwargs: {"status": "searching", "excluded_candidate_digests": []})
        monkeypatch.setattr(process, "propose_treatment_candidate",
            lambda **kwargs: {
                "program_response": {"status": "candidate"},
                "status": "candidate_found",
                "proposal_digest": "sha256:" + "2" * 64,
                "candidate_program_digest": "sha256:" + "3" * 64,
                "candidate_evaluations": 4,
                "candidate_example_evaluations": 8,
                "failure_conflict_work": work})
        monkeypatch.setattr(process, "record_treatment_proposal",
            lambda **kwargs: {"status": "qualification_pending",
                "state_digest": "sha256:" + "1" * 64})
        monkeypatch.setattr(process, "save_cycle_treatment_state",
            lambda **kwargs: None)

    result = process.run_treatment_request(request_name="task-p0.json")

    assert result["status"] == "qualification_pending"
    assert len(captured) == 1
    assert captured[0]["failure_conflict_work"] == work
