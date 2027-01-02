from __future__ import annotations

import hashlib
import json

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import tools.boolean_procedure_cycle_treatment_runner as treatment_runner
from tools.run_boolean_procedure_cycle_treatment_runner import (
    _SLUGS as TREATMENT_PROCESS_SLUGS,
)
from tools.boolean_procedure_cycle_library import (
    _SELECTION_RULE,
    _SELECTION_RULE_V2,
)
from tools.boolean_procedure_cycle_treatment_binding import (
    TREATMENT_BINDING_SCHEMA_V3,
    TREATMENT_BINDING_SCHEMA_V4,
    TREATMENT_BINDING_SCHEMA_V5,
    TREATMENT_BINDING_SCHEMA_V6,
    TREATMENT_BINDING_SCHEMA_V2,
    build_cycle_treatment_binding,
    create_cycle_treatment_attestation,
)
from tools.boolean_procedure_cycle_treatment_lifecycle import (
    CycleTreatmentLifecycleError,
    apply_treatment_qualification_receipt,
    load_cycle_treatment_state,
    new_cycle_treatment_state,
    record_treatment_proposal,
    save_cycle_treatment_state,
)
from tools.boolean_procedure_cycle_treatment_runner import (
    CycleTreatmentRunnerError,
    current_treatment_search_implementation_digest,
    propose_treatment_candidate,
)
from tools.prepare_cognition_cycle_cohort import prepare_cognition_cycle_cohort
from tools.score_boolean_procedure_cycle_independent import (
    CYCLE_CONDITIONS,
    create_boolean_procedure_score_attestation,
    release_boolean_procedure_acquisition_examples,
    score_boolean_procedure_cycle_qualification,
)
from tools.search_boolean_procedure_cycle_candidates import (
    as_program_response,
    propose_next_cycle_candidate,
)
from tools.stitch_procedure_template import build_text_rewrite_template

SOURCE_ARCHIVE_DIGEST = "sha256:" + "d" * 64
SCORER_DIGEST = "sha256:" + "e" * 64
KEY_ID = "cycle-oracle-test"


@pytest.mark.no_legacy_skip
@pytest.mark.parametrize(("treatment_id", "slug"), [
    ("failure_conflict_cached", "fail-conflict-cache-v6"),
    ("failure_conflict_uncached", "fc-uncached-v6"),
])
def test_v6_treatment_process_accepts_provisioned_runner_identity(
        treatment_id: str, slug: str):
    assert TREATMENT_PROCESS_SLUGS[treatment_id] == slug


def _digest(value):
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False).encode("utf-8")
    return "sha256:" + hashlib.sha256(canonical).hexdigest()


def _release():
    semantic = {
        "schema_version": "sentientos.boolean_procedure_acquisition_examples:v1",
        "task_digest": "sha256:" + "a" * 64,
        "examples": [
            {"probe_id": "a", "input": ["alpha"], "expected_output": True},
            {"probe_id": "b", "input": ["beta", "gamma"],
                "expected_output": False},
            {"probe_id": "c", "input": ["delta"], "expected_output": True},
        ],
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False,
    }
    return {**semantic, "release_digest": _digest(semantic)}


def _signed_binding(treatment_id, *, material_digest=None, release=None,
        schema_version=None):
    release = _release() if release is None else release
    binding = build_cycle_treatment_binding(
        treatment_id=treatment_id,
        task_digest=release["task_digest"],
        protocol_digest="sha256:" + "b" * 64,
        source_archive_digest=SOURCE_ARCHIVE_DIGEST,
        search_implementation_digest=(
            current_treatment_search_implementation_digest()),
        max_candidate_evaluations=100,
        authorized_material_digest=material_digest,
        **({"schema_version": schema_version}
            if schema_version is not None else {}))
    key = Ed25519PrivateKey.generate()
    public = key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, signer=key.sign)
    return binding, attestation, public


def _template():
    semantic = {
        "schema_version": "sentientos.stitch_executable_program_template:v1",
        "source_archive_digest": SOURCE_ARCHIVE_DIGEST,
        "source_skill_digests": ["sha256:" + "1" * 64,
            "sha256:" + "2" * 64],
        "source_input_type": "text",
        "source_output_type": "boolean",
        "stitch_version": "fixture-stitch",
        "abstraction_name": "fn_0",
        "abstraction_digest": "sha256:" + "3" * 64,
        "abstraction_arity": 1,
        "program_template": [{"op": "text_contains_literal",
            "value": {"sentientos_stitch_slot": 0}}],
        "slot_value_types": [["text"]],
        "source_use_count": 2,
        "source_qualification_inherited": False,
        "authority": False,
    }
    return {**semantic, "template_digest": _digest(semantic)}


def _sequence_release():
    semantic = {
        "schema_version": "sentientos.boolean_procedure_acquisition_examples:v1",
        "task_digest": "sha256:" + "a" * 64,
        "examples": [
            {"probe_id": "a", "input": ["a", "b"],
                "expected_output": True},
            {"probe_id": "b", "input": ["a", "c"],
                "expected_output": False},
            {"probe_id": "c", "input": ["z", "b"],
                "expected_output": False},
        ],
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False,
    }
    return {**semantic, "release_digest": _digest(semantic)}


def _text_release():
    semantic = {
        "schema_version": "sentientos.boolean_procedure_acquisition_examples:v1",
        "task_digest": "sha256:" + "a" * 64,
        "examples": [
            {"probe_id": "a", "input": "alpha token", "expected_output": True},
            {"probe_id": "b", "input": "beta only", "expected_output": False},
            {"probe_id": "c", "input": "gamma token", "expected_output": True},
        ],
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False,
    }
    return {**semantic, "release_digest": _digest(semantic)}


def _proposal_for_lifecycle(*, binding, release):
    search = propose_next_cycle_candidate(
        acquisition_release=release, max_candidate_evaluations=500)
    return {
        "status": search["status"],
        "treatment_id": "primitive",
        "arm_condition": "no-library-no-history",
        "treatment_binding_digest": binding["binding_digest"],
        "task_digest": release["task_digest"],
        "program_response": as_program_response(search_result=search),
        "proposal_digest": search["search_digest"],
        "candidate_program_digest": search["candidate_program_digest"],
        "candidate_evaluations": search["candidate_evaluations"],
        "candidate_example_evaluations": search[
            "candidate_example_evaluations"],
        "candidate_qualification_status": "unqualified",
        "qualification_answers_accessed": False,
        "heldout_answers_accessed": False,
        "authority": False,
    }


def _library_inventory():
    candidate_program = [
        {"op": "text_replace_after_token", "preceding_token": "a",
            "target_token": "b", "replacement": "x"},
        {"op": "text_suffix", "value": "!"},
    ]
    candidate = {
        "source_skill_id": "source-procedure-1",
        "source_skill_digest": "sha256:" + "1" * 64,
        "source_task_family_id": "source-family",
        "source_context_id": "ctx_" + "2" * 64,
        "candidate_program": candidate_program,
        "candidate_program_digest": _digest(candidate_program),
        "source_qualification_status": "target_validated",
        "target_applicability_established": False,
    }
    semantic = {
        "schema_version": "sentientos.boolean_procedure_cycle_library_candidates:v1",
        "procedure_archive_digest": SOURCE_ARCHIVE_DIGEST,
        "input_type": "text", "output_type": "text",
        "selection_rule": _SELECTION_RULE,
        "archive_procedure_count": 1,
        "skipped_uninlinable_skill_ids": [],
        "candidate_count": 1, "candidates": [candidate],
        "source_receipts_included": False,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "target_applicability_established": False,
        "authority": False,
    }
    return {**semantic, "inventory_digest": _digest(semantic)}


def _text_boolean_inventory(*, source_skill_id_allowlist=None):
    candidate_program = [{"op": "text_contains_literal", "value": "token"}]
    candidate = {
        "source_skill_id": "source-text-predicate-1",
        "source_skill_digest": "sha256:" + "1" * 64,
        "source_task_family_id": "source-text-family",
        "source_context_id": "ctx_" + "2" * 64,
        "candidate_program": candidate_program,
        "candidate_program_digest": _digest(candidate_program),
        "source_qualification_status": "target_validated",
        "target_applicability_established": False,
    }
    filtered = source_skill_id_allowlist is not None
    semantic = {
        "schema_version": ("sentientos.boolean_procedure_cycle_library_candidates:v2"
            if filtered else
            "sentientos.boolean_procedure_cycle_library_candidates:v1"),
        "procedure_archive_digest": SOURCE_ARCHIVE_DIGEST,
        "input_type": "text", "output_type": "boolean",
        "selection_rule": _SELECTION_RULE_V2 if filtered else _SELECTION_RULE,
        "archive_procedure_count": 1,
        "skipped_uninlinable_skill_ids": [],
        "candidate_count": 1, "candidates": [candidate],
        "source_receipts_included": False,
        "answer_values_recorded": False,
        "heldout_answers_accessed": False,
        "target_applicability_established": False,
        "authority": False,
    }
    if filtered:
        semantic["source_skill_id_allowlist"] = sorted(
            source_skill_id_allowlist)
    return {**semantic, "inventory_digest": _digest(semantic)}


def test_primitive_treatment_uses_attested_scope_and_returns_unqualified_proposal():
    binding, attestation, public = _signed_binding("primitive")
    proposal = propose_treatment_candidate(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=_release(),
        max_candidate_evaluations=100)
    assert proposal["treatment_id"] == "primitive"
    assert proposal["program_response"]["status"] == "candidate"
    assert proposal["candidate_qualification_status"] == "unqualified"
    assert proposal["authority"] is False


def test_stitch_treatment_requires_bound_verified_template():
    template = _template()
    release = _text_release()
    binding, attestation, public = _signed_binding(
        "stitch_abstraction", material_digest=template["template_digest"],
        release=release)
    proposal = propose_treatment_candidate(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        stitch_template=template, max_candidate_evaluations=100)
    assert proposal["treatment_id"] == "stitch_abstraction"
    assert proposal["program_response"]["status"] == "candidate"
    assert proposal["strategy_id"] == "stitch_abstraction_template"
    assert proposal["candidate_qualification_status"] == "unqualified"

    with pytest.raises(CycleTreatmentRunnerError,
            match="cycle_treatment_runner_template_invalid"):
        propose_treatment_candidate(
            treatment_binding=binding, treatment_attestation=attestation,
            public_key=public, scorer_software_digest=SCORER_DIGEST,
            signing_key_id=KEY_ID, acquisition_release=release,
            stitch_template={**template, "template_digest":
                "sha256:" + "4" * 64}, max_candidate_evaluations=100)

    changed_semantic = {key: value for key, value in template.items()
        if key != "template_digest"}
    changed_semantic["abstraction_name"] = "fn_1"
    changed_template = {**changed_semantic,
        "template_digest": _digest(changed_semantic)}
    with pytest.raises(CycleTreatmentRunnerError,
            match="cycle_treatment_runner_material_digest_invalid"):
        propose_treatment_candidate(
            treatment_binding=binding, treatment_attestation=attestation,
            public_key=public, scorer_software_digest=SCORER_DIGEST,
            signing_key_id=KEY_ID, acquisition_release=release,
            stitch_template=changed_template, max_candidate_evaluations=100)


def test_stitch_treatment_accepts_typed_text_rewrite_for_sequence_tasks():
    release_semantic = {
        "schema_version": "sentientos.boolean_procedure_acquisition_examples:v1",
        "task_digest": "sha256:" + "a" * 64,
        "examples": [
            {"probe_id": "a", "input": ["before target"],
                "expected_output": True},
            {"probe_id": "b", "input": ["before other"],
                "expected_output": False},
            {"probe_id": "c", "input": ["inert", "x"],
                "expected_output": False},
        ],
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False,
    }
    release = {**release_semantic,
        "release_digest": _digest(release_semantic)}
    template = build_text_rewrite_template(
        source_archive_digest=SOURCE_ARCHIVE_DIGEST,
        abstract_program=[{"op": "text_replace_after_token",
            "preceding_token": {"slot": 0}, "target_token": "target",
            "replacement": {"slot": 1}}],
        source_use_count=3, stitch_version="0.1.29")
    binding, attestation, public = _signed_binding(
        "stitch_abstraction", material_digest=template["template_digest"],
        release=release)

    proposal = propose_treatment_candidate(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        stitch_template=template, max_candidate_evaluations=100)

    assert proposal["treatment_id"] == "stitch_abstraction"
    assert proposal["status"] == "candidate_found"
    assert proposal["strategy_id"] == "stitch_parameter_template"
    assert proposal["program_response"]["status"] == "candidate"
    assert proposal["program_response"]["candidate_program"][0]["op"] == (
        "sequence_map_text_template")
    assert proposal["candidate_qualification_status"] == "unqualified"
    assert proposal["qualification_answers_accessed"] is False
    assert proposal["heldout_answers_accessed"] is False


def test_stitch_budget_exhaustion_returns_explicit_abstention(monkeypatch):
    release = _sequence_release()
    template = build_text_rewrite_template(
        source_archive_digest=SOURCE_ARCHIVE_DIGEST,
        abstract_program=[{"op": "text_replace_after_token",
            "preceding_token": {"slot": 0}, "target_token": "b",
            "replacement": {"slot": 1}}],
        source_use_count=2, stitch_version="0.1.29")
    binding, attestation, public = _signed_binding(
        "stitch_abstraction", material_digest=template["template_digest"],
        release=release)

    def budget_exhausted(**_kwargs):
        return {"status": "search_budget_exceeded",
            "search_digest": "sha256:" + "5" * 64,
            "candidate_programs_enumerated": 101,
            "candidate_evaluations": 100,
            "candidate_example_evaluations": 300,
            "candidate_program_digest": None,
            "strategy_id": "stitch_parameter_template"}

    monkeypatch.setattr(treatment_runner,
        "propose_sequence_stitch_template_candidate", budget_exhausted)
    proposal = treatment_runner.propose_treatment_candidate(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        stitch_template=template, max_candidate_evaluations=100)

    assert proposal["status"] == "search_budget_exceeded"
    assert proposal["program_response"]["status"] == "abstained"
    assert proposal["program_response"]["candidate_program"] is None


def test_retained_procedure_treatment_uses_only_digest_bound_inventory():
    release = _sequence_release()
    inventory = _library_inventory()
    binding, attestation, public = _signed_binding(
        "retained_procedure", material_digest=inventory["inventory_digest"],
        release=release)
    proposal = propose_treatment_candidate(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        library_inventory=inventory, max_candidate_evaluations=100)
    assert proposal["treatment_id"] == "retained_procedure"
    assert proposal["program_response"]["status"] == "candidate"
    assert proposal["candidate_qualification_status"] == "unqualified"

    altered_inventory = {**inventory, "inventory_digest":
        "sha256:" + "f" * 64}
    with pytest.raises(CycleTreatmentRunnerError,
            match="cycle_treatment_runner_library_invalid"):
        propose_treatment_candidate(
            treatment_binding=binding, treatment_attestation=attestation,
            public_key=public, scorer_software_digest=SCORER_DIGEST,
            signing_key_id=KEY_ID, acquisition_release=release,
            library_inventory=altered_inventory, max_candidate_evaluations=100)


@pytest.mark.parametrize("treatment_id,arm_condition", [
    ("retained_static", "library-no-history"),
    ("retained_cumulative", "ordinary-exposure"),
])
def test_v2_procedure_arms_use_exact_digest_bound_inventory(
        treatment_id, arm_condition):
    release = _text_release()
    inventory = _text_boolean_inventory()
    binding, attestation, public = _signed_binding(
        treatment_id, material_digest=inventory["inventory_digest"],
        release=release, schema_version=TREATMENT_BINDING_SCHEMA_V2)

    proposal = propose_treatment_candidate(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        library_inventory=inventory, max_candidate_evaluations=100)

    assert proposal["treatment_id"] == treatment_id
    assert proposal["arm_condition"] == arm_condition
    assert proposal["program_response"]["candidate_program"] == inventory[
        "candidates"][0]["candidate_program"]
    assert proposal["candidate_qualification_status"] == "unqualified"
    state = new_cycle_treatment_state(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release)
    pending = record_treatment_proposal(state=state, proposal=proposal)
    assert pending["arm_condition"] == arm_condition
    assert pending["treatment_id"] == treatment_id

    altered_inventory = {**inventory, "inventory_digest":
        "sha256:" + "f" * 64}
    with pytest.raises(CycleTreatmentRunnerError,
            match="cycle_treatment_runner_library_invalid"):
        propose_treatment_candidate(
            treatment_binding=binding, treatment_attestation=attestation,
            public_key=public, scorer_software_digest=SCORER_DIGEST,
            signing_key_id=KEY_ID, acquisition_release=release,
            library_inventory=altered_inventory,
            max_candidate_evaluations=100)


def test_v3_failure_conflict_arm_is_bound_and_reports_search_control_work():
    release = _text_release()
    binding, attestation, public = _signed_binding(
        "failure_conflict", release=release,
        schema_version=TREATMENT_BINDING_SCHEMA_V3)

    proposal = propose_treatment_candidate(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        max_candidate_evaluations=100)

    assert proposal["treatment_id"] == "failure_conflict"
    assert proposal["arm_condition"] == "no-library-no-history"
    assert proposal["failure_conflict_work"]["enabled"] is True
    assert proposal["failure_conflict_work"]["partial_operator_applications"] >= 0
    assert proposal["failure_conflict_work"][
        "partial_operator_application_budget"] > 0
    assert proposal["candidate_qualification_status"] == "unqualified"
    state = new_cycle_treatment_state(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release)
    pending = record_treatment_proposal(state=state, proposal=proposal)
    assert pending["pending_candidate"]["failure_conflict_work"] == proposal[
        "failure_conflict_work"]




@pytest.mark.parametrize("treatment_id,expected_cache", [
    ("failure_conflict_cached", True),
    ("failure_conflict_uncached", False),
])
def test_v6_failure_conflict_cache_arms_report_exact_cache_mode(
        treatment_id, expected_cache):
    release = _text_release()
    binding, attestation, public = _signed_binding(
        treatment_id, release=release,
        schema_version=TREATMENT_BINDING_SCHEMA_V6)
    proposal = propose_treatment_candidate(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        max_candidate_evaluations=100)
    work = proposal["failure_conflict_work"]
    assert work["noop_cache_enabled"] is expected_cache
    if expected_cache:
        assert work["noop_cache_capacity"] > 0
        assert work["noop_cache_hits"] + work["noop_cache_misses"] == work[
            "applicability_checks"]
    else:
        assert work["noop_cache_capacity"] == 0
        assert work["noop_cache_entries"] == 0
        assert work["noop_cache_hits"] == 0
        assert work["noop_cache_misses"] == 0
        assert work["noop_cache_capacity_bypasses"] == 0
    state = new_cycle_treatment_state(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release)
    pending = record_treatment_proposal(state=state, proposal=proposal)
    assert pending["pending_candidate"]["failure_conflict_work"] == work

def test_v4_fail_fast_arm_is_signed_and_costs_executed_support_rows():
    release = _text_release()
    primitive_binding, primitive_attestation, primitive_public = _signed_binding(
        "primitive", release=release,
        schema_version=TREATMENT_BINDING_SCHEMA_V3)
    fast_binding, fast_attestation, fast_public = _signed_binding(
        "fail_fast", release=release,
        schema_version=TREATMENT_BINDING_SCHEMA_V4)

    primitive = propose_treatment_candidate(
        treatment_binding=primitive_binding,
        treatment_attestation=primitive_attestation,
        public_key=primitive_public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        max_candidate_evaluations=100)
    fast = propose_treatment_candidate(
        treatment_binding=fast_binding, treatment_attestation=fast_attestation,
        public_key=fast_public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        max_candidate_evaluations=100)

    assert fast["treatment_id"] == "fail_fast"
    assert fast["arm_condition"] == primitive["arm_condition"]
    assert fast["program_response"] == primitive["program_response"]
    assert fast["candidate_evaluations"] == primitive["candidate_evaluations"]
    assert fast["candidate_example_evaluations"] < primitive[
        "candidate_example_evaluations"]
    assert fast["proposal_digest"] != primitive["proposal_digest"]
    state = new_cycle_treatment_state(
        treatment_binding=fast_binding, treatment_attestation=fast_attestation,
        public_key=fast_public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release)
    pending = record_treatment_proposal(state=state, proposal=fast)
    assert pending["pending_candidate"]["candidate_example_evaluations"] == fast[
        "candidate_example_evaluations"]


def test_v5_shared_prefix_arm_is_signed_and_persists_execution_costs():
    release = _text_release()
    fast_binding, fast_attestation, fast_public = _signed_binding(
        "fail_fast", release=release,
        schema_version=TREATMENT_BINDING_SCHEMA_V5)
    shared_binding, shared_attestation, shared_public = _signed_binding(
        "shared_prefix", release=release,
        schema_version=TREATMENT_BINDING_SCHEMA_V5)

    fast = propose_treatment_candidate(
        treatment_binding=fast_binding, treatment_attestation=fast_attestation,
        public_key=fast_public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        max_candidate_evaluations=100)
    shared = propose_treatment_candidate(
        treatment_binding=shared_binding,
        treatment_attestation=shared_attestation, public_key=shared_public,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        acquisition_release=release, max_candidate_evaluations=100)

    assert shared["treatment_id"] == "shared_prefix"
    assert shared["program_response"] == fast["program_response"]
    assert shared["candidate_evaluations"] == fast["candidate_evaluations"]
    assert shared["candidate_example_evaluations"] == fast[
        "candidate_example_evaluations"]
    assert shared["shared_prefix_work"]["enabled"] is True
    assert shared["shared_prefix_work"]["cache_capacity"] == 8192
    assert (shared["shared_prefix_work"]["operator_applications"]
        + shared["shared_prefix_work"]["operator_applications_avoided"] > 0)
    state = new_cycle_treatment_state(
        treatment_binding=shared_binding,
        treatment_attestation=shared_attestation, public_key=shared_public,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=KEY_ID,
        acquisition_release=release)
    pending = record_treatment_proposal(state=state, proposal=shared)
    assert pending["pending_candidate"]["shared_prefix_work"] == shared[
        "shared_prefix_work"]


def test_text_treatment_uses_text_to_boolean_retained_procedure():
    release = _text_release()
    inventory = _text_boolean_inventory()
    binding, attestation, public = _signed_binding(
        "retained_procedure", material_digest=inventory["inventory_digest"],
        release=release)

    proposal = propose_treatment_candidate(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        library_inventory=inventory, max_candidate_evaluations=100)

    assert proposal["status"] == "candidate_found"
    assert proposal["strategy_id"] == "retained_procedure"
    assert proposal["program_response"]["candidate_program"] == inventory[
        "candidates"][0]["candidate_program"]
    assert proposal["candidate_evaluations"] == 1
    assert proposal["candidate_qualification_status"] == "unqualified"


def test_text_treatment_accepts_v2_allowlisted_inventory():
    release = _text_release()
    inventory = _text_boolean_inventory(
        source_skill_id_allowlist=["source-text-predicate-1"])
    binding, attestation, public = _signed_binding(
        "retained_procedure", material_digest=inventory["inventory_digest"],
        release=release)

    proposal = propose_treatment_candidate(
        treatment_binding=binding, treatment_attestation=attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=KEY_ID, acquisition_release=release,
        library_inventory=inventory, max_candidate_evaluations=100)

    assert proposal["status"] == "candidate_found"
    assert proposal["program_response"]["candidate_program"] == inventory[
        "candidates"][0]["candidate_program"]
    assert proposal["candidate_qualification_status"] == "unqualified"


def test_treatment_runner_rejects_bad_attestation_and_heldout_type():
    binding, attestation, public = _signed_binding("primitive")
    with pytest.raises(CycleTreatmentRunnerError,
            match="cycle_treatment_runner_attestation_invalid"):
        propose_treatment_candidate(
            treatment_binding=binding, treatment_attestation=attestation,
            public_key=bytes(32), scorer_software_digest=SCORER_DIGEST,
            signing_key_id=KEY_ID, acquisition_release=_release(),
            max_candidate_evaluations=100)
    text_release = _text_release()
    text_release["examples"] = [
        {"probe_id": "x", "input": "text", "expected_output": True},
        {"probe_id": "y", "input": ["mixed"], "expected_output": False},
    ]
    semantic = {key: value for key, value in text_release.items()
        if key != "release_digest"}
    text_release["release_digest"] = _digest(semantic)
    with pytest.raises(CycleTreatmentRunnerError,
            match="cycle_treatment_runner_release_invalid"):
        propose_treatment_candidate(
            treatment_binding=binding, treatment_attestation=attestation,
            public_key=public, scorer_software_digest=SCORER_DIGEST,
            signing_key_id=KEY_ID, acquisition_release=text_release,
            max_candidate_evaluations=100)


def test_treatment_lifecycle_requires_and_consumes_independent_receipt(tmp_path):
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "a" * 64)
    task = cohort["generations"][0]["tasks_by_condition"][
        CYCLE_CONDITIONS[0]][0]
    release = release_boolean_procedure_acquisition_examples(task=task)
    protocol_digest = "sha256:" + "b" * 64
    key_id = "cycle-oracle-lifecycle-test"
    private_key = Ed25519PrivateKey.generate()
    public = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    binding = build_cycle_treatment_binding(
        treatment_id="primitive", task_digest=release["task_digest"],
        protocol_digest=protocol_digest,
        source_archive_digest=SOURCE_ARCHIVE_DIGEST,
        search_implementation_digest=(
            current_treatment_search_implementation_digest()),
        max_candidate_evaluations=500)
    binding_attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=key_id, signer=private_key.sign)
    state = new_cycle_treatment_state(
        treatment_binding=binding,
        treatment_attestation=binding_attestation, public_key=public,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=key_id,
        acquisition_release=release)
    proposal = _proposal_for_lifecycle(binding=binding, release=release)
    pending = record_treatment_proposal(state=state, proposal=proposal)
    assert pending["status"] == "qualification_pending"
    assert pending["pending_candidate"]["response_digest"] == _digest(
        proposal["program_response"])
    state_path = tmp_path / (release["task_digest"][7:]
        + "-primitive.json")
    save_cycle_treatment_state(path=state_path, state=pending)
    pending = load_cycle_treatment_state(path=state_path,
        expected_treatment_id="primitive",
        expected_task_digest=release["task_digest"],
        expected_acquisition_release_digest=release["release_digest"],
        expected_protocol_digest=protocol_digest,
        expected_scorer_software_digest=SCORER_DIGEST,
        expected_signing_key_id=key_id,
        expected_treatment_binding_digest=binding["binding_digest"])

    score = score_boolean_procedure_cycle_qualification(
        task=task, response=proposal["program_response"])
    receipt = create_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=key_id,
        score=score, signer=private_key.sign)
    qualified, result = apply_treatment_qualification_receipt(
        state=pending, score=score, attestation=receipt, public_key=public)
    assert result["status"] in {"qualified", "rejected_and_excluded"}
    assert qualified["status"] == (
        "qualified" if score["candidate_qualified"] else "searching")
    assert qualified["state_digest"] != pending["state_digest"]

    with pytest.raises(CycleTreatmentLifecycleError,
            match="cycle_treatment_no_pending_candidate"):
        apply_treatment_qualification_receipt(
            state=qualified, score=score, attestation=receipt, public_key=public)

    if not score["candidate_qualified"]:
        assert result["candidate_program_digest"] in qualified[
            "excluded_candidate_digests"]


def test_treatment_lifecycle_accepts_budget_exhaustion_as_abstention():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "a" * 64)
    task = cohort["generations"][0]["tasks_by_condition"][
        CYCLE_CONDITIONS[0]][0]
    release = release_boolean_procedure_acquisition_examples(task=task)
    protocol_digest = "sha256:" + "b" * 64
    key_id = "cycle-oracle-budget-lifecycle-test"
    private_key = Ed25519PrivateKey.generate()
    public = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    binding = build_cycle_treatment_binding(
        treatment_id="primitive", task_digest=release["task_digest"],
        protocol_digest=protocol_digest,
        source_archive_digest=SOURCE_ARCHIVE_DIGEST,
        search_implementation_digest=(
            current_treatment_search_implementation_digest()),
        max_candidate_evaluations=500)
    binding_attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=key_id, signer=private_key.sign)
    state = new_cycle_treatment_state(
        treatment_binding=binding, treatment_attestation=binding_attestation,
        public_key=public, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=key_id, acquisition_release=release)
    proposal = _proposal_for_lifecycle(binding=binding, release=release)
    proposal["status"] = "search_budget_exceeded"
    proposal["candidate_program_digest"] = None
    proposal["program_response"] = {
        "schema_version": "sentientos.boolean_procedure_cycle_program_response:v1",
        "task_digest": release["task_digest"], "status": "abstained",
        "candidate_program": None}

    pending = record_treatment_proposal(state=state, proposal=proposal)
    score = score_boolean_procedure_cycle_qualification(
        task=task, response=proposal["program_response"])
    receipt = create_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=key_id,
        score=score, signer=private_key.sign)
    updated, result = apply_treatment_qualification_receipt(
        state=pending, score=score, attestation=receipt, public_key=public)

    assert result["status"] == "rejected_and_excluded"
    assert result["candidate_program_digest"] is None
    assert updated["status"] == "searching"


def test_treatment_lifecycle_rejects_receipt_for_another_candidate():
    cohort, _ = prepare_cognition_cycle_cohort(
        cycle_design_digest="sha256:" + "a" * 64)
    task = cohort["generations"][0]["tasks_by_condition"][
        CYCLE_CONDITIONS[0]][0]
    release = release_boolean_procedure_acquisition_examples(task=task)
    protocol_digest = "sha256:" + "b" * 64
    key_id = "cycle-oracle-lifecycle-test"
    private_key = Ed25519PrivateKey.generate()
    public = private_key.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    binding = build_cycle_treatment_binding(
        treatment_id="primitive", task_digest=release["task_digest"],
        protocol_digest=protocol_digest,
        source_archive_digest=SOURCE_ARCHIVE_DIGEST,
        search_implementation_digest=(
            current_treatment_search_implementation_digest()),
        max_candidate_evaluations=500)
    binding_attestation = create_cycle_treatment_attestation(
        binding=binding, scorer_software_digest=SCORER_DIGEST,
        signing_key_id=key_id, signer=private_key.sign)
    state = new_cycle_treatment_state(
        treatment_binding=binding,
        treatment_attestation=binding_attestation, public_key=public,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=key_id,
        acquisition_release=release)
    proposal = _proposal_for_lifecycle(binding=binding, release=release)
    pending = record_treatment_proposal(state=state, proposal=proposal)
    foreign_response = {**proposal["program_response"], "status": "abstained",
        "candidate_program": None}
    foreign_score = score_boolean_procedure_cycle_qualification(
        task=task, response=foreign_response)
    foreign_receipt = create_boolean_procedure_score_attestation(
        protocol_digest=protocol_digest,
        scorer_software_digest=SCORER_DIGEST, signing_key_id=key_id,
        score=foreign_score, signer=private_key.sign)
    with pytest.raises(CycleTreatmentLifecycleError,
            match="cycle_treatment_qualification_receipt_invalid"):
        apply_treatment_qualification_receipt(state=pending,
            score=foreign_score, attestation=foreign_receipt, public_key=public)
