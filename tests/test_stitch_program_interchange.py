from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest

from sentientos.experimental_procedural_skill import (
    build_experimental_procedure,
    build_target_validated_procedure_from_skill,
    validate_experimental_procedure,
)
from sentientos.experimental_procedural_skill_archive import (
    build_experimental_procedure_archive,
)
from tools.stitch_program_interchange import (
    StitchInterchangeError,
    build_stitch_program_packet,
    decode_stitch_program,
    encode_stitch_program,
    expand_stitch_program,
    run_stitch_program_abstraction_search,
    verify_stitch_program_packet,
    verify_stitch_program_rewrite,
    _digest,
    _scalar,
)
from tools.stitch_program_candidate_search import (
    build_stitch_program_template_inventory,
    extract_stitch_program_templates,
    propose_stitch_program_template_candidate,
    verify_stitch_program_template_inventory,
)
from tools.search_boolean_procedure_cycle_candidates import (
    ACQUISITION_SCHEMA,
    as_program_response,
)


pytestmark = pytest.mark.no_legacy_skip


def _program():
    return [
        {"op": "text_replace_after_token", "preceding_token": "α (before)",
            "target_token": "sentientos_json_array_nil", "replacement": "x"},
        {"op": "sequence_map_text", "nested": [True, None, -0.0,
            {"unicode": "λ\n", "integer": 7, "fraction": 1.25}]},
    ]


def _verified_archive():
    procedures = []
    for index, value in enumerate(("x", "q"), start=1):
        context = "ctx_" + f"{index:064x}"
        source = build_experimental_procedure(
            skill_id=f"stitch-interchange-source-{index}",
            task_family_id="stitch-interchange-fixture",
            input_type="text", output_type="boolean",
            program=[{"op": "text_contains_literal", "value": value}],
            source_bindings=[{"source_id": "fixture",
                "source_digest": "sha256:" + str(index) * 64}],
            recurrence_context_id=context)
        receipt = validate_experimental_procedure(skill=source,
            acquisition_examples=[{"input": value, "expected_output": True,
                "recurrence_context_id": context}],
            validation_examples=[
                {"input": "y", "expected_output": False,
                    "recurrence_context_id": context},
                {"input": "z", "expected_output": False,
                    "recurrence_context_id": context},
            ])
        procedures.append(build_target_validated_procedure_from_skill(
            skill=source, validation_receipt=receipt,
            skill_id=f"stitch-interchange-source-{index}-qualified"))
    return build_experimental_procedure_archive(
        archive_id="stitch-interchange-source-archive",
        procedures=procedures, source_protocol_digest="sha256:" + "d" * 64)


def _target_release():
    semantic = {
        "schema_version": ACQUISITION_SCHEMA,
        "task_digest": "sha256:" + "e" * 64,
        "examples": [
            {"probe_id": "support-1", "input": "x target",
                "expected_output": True},
            {"probe_id": "support-2", "input": "q target",
                "expected_output": False},
            {"probe_id": "support-3", "input": "blank",
                "expected_output": False},
        ],
        "qualification_answers_released": False,
        "heldout_answers_released": False,
        "authority": False,
    }
    return {**semantic, "release_digest": _digest(semantic)}


def test_program_round_trips_through_stitch_surface_term_without_json_loss():
    program = _program()

    expression = encode_stitch_program(program=program)

    assert "(" in expression and ")" in expression
    assert "α" not in expression
    assert decode_stitch_program(expression=expression) == program


def test_packet_binds_round_trip_to_source_digests_without_inheriting_qualification():
    archive = _verified_archive()
    skill_digest = archive["procedures"][0]["skill_digest"]
    packet = build_stitch_program_packet(
        source_archive=archive, source_skill_digest=skill_digest)

    verified = verify_stitch_program_packet(packet=packet,
        source_archive=archive)

    assert verified["program"] == archive["procedures"][0]["program"]
    assert verified["target_qualification_status"] == "unqualified"
    assert verified["qualification_inherited"] is False
    assert verified["authority"] is False


@pytest.mark.parametrize("program", [[], {}, ["not an operation"],
    [{"op": "bad", "value": float("nan")}],
    [{"op": "bad", "value": "\ud800"}]])
def test_invalid_programs_fail_closed(program):
    with pytest.raises(StitchInterchangeError):
        encode_stitch_program(program=program)


@pytest.mark.parametrize("expression", ["", "()", "(sentientos_json_array_nil",
    "sentientos_json_array_cons", "(unknown thing)",
    "(sentientos_scalar_7b7d)", "(sentientos_json_array_cons x y)"])
def test_invalid_or_noncanonical_terms_fail_closed(expression):
    with pytest.raises(StitchInterchangeError):
        decode_stitch_program(expression=expression)


def test_packet_digest_and_source_archive_membership_are_checked():
    archive = _verified_archive()
    skill_digest = archive["procedures"][0]["skill_digest"]
    packet = build_stitch_program_packet(
        source_archive=archive, source_skill_digest=skill_digest)
    changed = copy.deepcopy(packet)
    changed["source_skill_digest"] = "sha256:" + "c" * 64
    changed["packet_digest"] = _digest({key: value
        for key, value in changed.items() if key != "packet_digest"})

    with pytest.raises(StitchInterchangeError,
            match="stitch_packet_binding_invalid"):
        verify_stitch_program_packet(packet=changed,
            source_archive=archive)

    with pytest.raises(StitchInterchangeError,
            match="stitch_packet_binding_invalid"):
        verify_stitch_program_packet(packet=packet,
            source_archive=build_experimental_procedure_archive(
                archive_id="stitch-interchange-other-archive",
                procedures=archive["procedures"],
                source_protocol_digest="sha256:" + "e" * 64))


def test_stitch_abstraction_expansion_restores_source_program():
    program = [{"op": "text_replace_after_token",
        "preceding_token": "before", "target_token": "x",
        "replacement": "a"}]
    replacement = _scalar("a")
    preceding = _scalar("before")
    source = encode_stitch_program(program=program)
    body = source.replace(replacement, "#0").replace(preceding, "#1")
    rewritten = f"(fn_0 {replacement} {preceding})"
    abstractions = [{"name": "fn_0", "arity": 2, "body": body}]

    expanded = expand_stitch_program(expression=rewritten,
        abstractions=abstractions)

    assert expanded == program


def test_stitch_abstraction_expansion_supports_overapplied_function_results():
    program = [{"op": "fixture_operation", "value": "x"}]
    source = encode_stitch_program(program=program)
    constructor = "sentientos_json_array_cons"
    rewritten = source.replace("(" + constructor + " ",
        "(fn_1 " + constructor + " ", 1)
    abstractions = [
        {"name": "fn_0", "arity": 1, "body": "#0"},
        {"name": "fn_1", "arity": 1, "body": "(fn_0 #0)"},
    ]

    expanded = expand_stitch_program(expression=rewritten,
        abstractions=abstractions)

    assert expanded == program

    malformed = rewritten[:-1] + " " + _scalar("extra") + ")"
    with pytest.raises(StitchInterchangeError,
            match="stitch_program_constructor_invalid"):
        expand_stitch_program(expression=malformed,
            abstractions=abstractions)


def test_stitch_hierarchical_abstractions_expand_in_dependency_order():
    program = [{"op": "fixture_operation", "value": "x"}]
    value = _scalar("x")
    source = encode_stitch_program(program=program)
    abstractions = [
        {"name": "fn_0", "arity": 1, "body": value},
        {"name": "fn_1", "arity": 0,
            "body": source.replace(value, f"(fn_0 {value})")},
    ]

    expanded = expand_stitch_program(expression="fn_1",
        abstractions=abstractions)

    assert expanded == program


def test_stitch_expansion_accepts_bounded_deeper_abstraction_chains():
    program = [{"op": "text_contains_literal", "value": "fixture"}]
    depth = 80
    abstractions = [
        {"name": f"fn_{index}", "arity": 0,
            "body": f"(fn_{index + 1})"}
        for index in range(depth)
    ]
    abstractions.append({"name": f"fn_{depth}", "arity": 0,
        "body": encode_stitch_program(program=program)})

    expanded = expand_stitch_program(expression="(fn_0)",
        abstractions=abstractions)

    assert expanded == program


def test_packet_verifier_accepts_only_exactly_expanded_archived_program():
    archive = _verified_archive()
    skill = archive["procedures"][0]
    packet = build_stitch_program_packet(source_archive=archive,
        source_skill_digest=skill["skill_digest"])
    source = skill["program"]
    value = _scalar("x")
    body = encode_stitch_program(program=source).replace(value, "#0")
    rewritten = f"(fn_0 {value})"

    result = verify_stitch_program_rewrite(packet=packet,
        source_archive=archive, rewritten_expression=rewritten,
        abstractions=[{"name": "fn_0", "arity": 1, "body": body}])

    assert result["program"] == source
    assert result["target_qualification_status"] == "unqualified"
    assert result["qualification_inherited"] is False


def test_source_abstraction_search_packet_verifies_all_exact_rewrites():
    archive = _verified_archive()
    packets = [build_stitch_program_packet(source_archive=archive,
        source_skill_digest=skill["skill_digest"])
        for skill in archive["procedures"]]
    first_expression = packets[0]["stitch_expression"]
    first_program_value = archive["procedures"][0]["program"][0]["value"]
    body = first_expression.replace(_scalar(first_program_value), "#0")
    rewritten = [f"(fn_0 {_scalar(skill['program'][0]['value'])})"
        for skill in archive["procedures"]]

    def fake_compress(programs, *, iterations, max_arity, silent,
            rewritten_intermediates):
        assert programs == [packet["stitch_expression"] for packet in packets]
        assert iterations == 1 and max_arity == 3
        assert silent is True and rewritten_intermediates is True
        return SimpleNamespace(
            abstractions=[SimpleNamespace(name="fn_0", arity=1, body=body)],
            rewritten=rewritten,
            json={"original_cost": 12, "final_cost": 8,
                "compression_ratio": 1.5})

    result = run_stitch_program_abstraction_search(packets=packets,
        stitch_compress=fake_compress, stitch_version="fixture-1")

    assert result["all_source_round_trips_verified"] is True
    assert result["source_skill_digests"] == [
        skill["skill_digest"] for skill in archive["procedures"]]
    assert result["stitch_cost_summary"] == {
        "original_cost": 12, "final_cost": 8, "compression_ratio": 1.5}
    assert result["qualification_inherited"] is False
    assert result["authority"] is False


def test_extracted_stitch_template_builds_input_only_unqualified_candidate():
    archive = _verified_archive()
    packets = [build_stitch_program_packet(source_archive=archive,
        source_skill_digest=skill["skill_digest"])
        for skill in archive["procedures"]]
    first = archive["procedures"][0]["program"]
    first_value = first[0]["value"]
    body = encode_stitch_program(program=first).replace(
        _scalar(first_value), "#0")
    rewritten = [f"(fn_0 {_scalar(skill['program'][0]['value'])})"
        for skill in archive["procedures"]]

    def fake_compress(programs, *, iterations, max_arity, silent,
            rewritten_intermediates):
        return SimpleNamespace(
            abstractions=[SimpleNamespace(name="fn_0", arity=1, body=body)],
            rewritten=rewritten,
            json={"original_cost": 10, "final_cost": 5,
                "compression_ratio": 2.0})

    search_result = run_stitch_program_abstraction_search(packets=packets,
        stitch_compress=fake_compress, stitch_version="fixture-1")
    inventory = build_stitch_program_template_inventory(result=search_result,
        source_packets=packets)
    inventory = verify_stitch_program_template_inventory(
        inventory=inventory,
        expected_archive_digest=archive["archive_digest"],
        expected_source_result_digest=search_result["result_digest"])

    assert inventory["template_count"] == 1
    assert inventory["qualification_inherited"] is False
    assert inventory["qualification_answers_accessed"] is False
    template = inventory["templates"][0]
    assert template["program_template"] == [{"op": "text_contains_literal",
        "value": {"sentientos_stitch_slot": 0}}]
    assert template["slot_value_types"] == [["text"]]
    assert template["source_use_count"] == 2

    candidate = propose_stitch_program_template_candidate(
        template=template, acquisition_release=_target_release())

    assert candidate["strategy_id"] == "stitch_abstraction_template"
    assert candidate["status"] == "candidate_found"
    assert candidate["candidate_program"] == [{
        "op": "text_contains_literal", "value": "x"}]
    assert candidate["candidate_qualification_status"] == "unqualified"
    assert candidate["qualification_answers_accessed"] is False
    assert candidate["heldout_answers_accessed"] is False

    response = as_program_response(search_result=candidate)

    assert response["schema_version"] == (
        "sentientos.boolean_procedure_cycle_program_response:v1")
    assert response["task_digest"] == candidate["task_digest"]
    assert response["candidate_program"] == candidate["candidate_program"]

    tampered = copy.deepcopy(inventory)
    tampered["templates"][0]["source_use_count"] += 1
    with pytest.raises(ValueError,
            match="stitch_template_invalid|stitch_template_inventory"):
        verify_stitch_program_template_inventory(inventory=tampered,
            expected_archive_digest=archive["archive_digest"])


def test_extracted_stitch_template_preserves_context_around_nested_abstraction():
    archive = _verified_archive()
    packets = [build_stitch_program_packet(source_archive=archive,
        source_skill_digest=skill["skill_digest"])
        for skill in archive["procedures"]]
    rewritten = []
    for packet, skill in zip(packets, archive["procedures"], strict=True):
        program = skill["program"]
        value = program[0]["value"]
        expression = packet["stitch_expression"].replace(
            _scalar(value), f"(fn_0 {_scalar(value)})")
        rewritten.append(expression)

    def fake_compress(programs, *, iterations, max_arity, silent,
            rewritten_intermediates):
        return SimpleNamespace(
            abstractions=[SimpleNamespace(name="fn_0", arity=1, body="#0")],
            rewritten=rewritten,
            json={"original_cost": 15, "final_cost": 14,
                "compression_ratio": 15 / 14})

    search_result = run_stitch_program_abstraction_search(packets=packets,
        stitch_compress=fake_compress, stitch_version="fixture-1")
    templates = extract_stitch_program_templates(result=search_result,
        source_packets=packets)

    assert len(templates) == 1
    assert templates[0]["program_template"] == [{
        "op": "text_contains_literal",
        "value": {"sentientos_stitch_slot": 0}}]
    assert templates[0]["source_use_count"] == len(packets)


def test_stitch_template_inventory_preserves_a_verified_null_result():
    archive = _verified_archive()
    packets = [build_stitch_program_packet(source_archive=archive,
        source_skill_digest=skill["skill_digest"])
        for skill in archive["procedures"]]

    def fake_compress(programs, *, iterations, max_arity, silent,
            rewritten_intermediates):
        return SimpleNamespace(abstractions=[], rewritten=list(programs),
            json={"original_cost": 10, "final_cost": 10,
                "compression_ratio": 1.0})

    result = run_stitch_program_abstraction_search(packets=packets,
        stitch_compress=fake_compress, stitch_version="fixture-1")
    inventory = build_stitch_program_template_inventory(result=result,
        source_packets=packets)
    checked = verify_stitch_program_template_inventory(inventory=inventory,
        expected_archive_digest=archive["archive_digest"])

    assert checked["template_count"] == 0
    assert checked["templates"] == []
    assert checked["all_source_round_trips_verified"] is True
    assert checked["qualification_inherited"] is False


@pytest.mark.parametrize("expression,abstractions,error", [
    ("(fn_0 sentientos_scalar_227822)",
        [{"name": "fn_0", "arity": 2, "body": "#0"}],
        "stitch_abstraction_arity_mismatch"),
    ("(fn_9 sentientos_scalar_227822)", [],
        "stitch_abstraction_unknown"),
    ("fn_0", [{"name": "fn_0", "arity": 0, "body": "fn_0"}],
        "stitch_abstraction_cycle_invalid"),
    ("(sentientos_json_array_cons #0 sentientos_json_array_nil)", [],
        "stitch_abstraction_variable_invalid"),
])
def test_stitch_abstraction_expansion_rejects_bad_definitions(
        expression, abstractions, error):
    with pytest.raises(StitchInterchangeError, match=error):
        expand_stitch_program(expression=expression,
            abstractions=abstractions)
