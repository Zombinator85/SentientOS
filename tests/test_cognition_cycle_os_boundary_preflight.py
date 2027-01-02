from tools.cognition_cycle_os_boundary_contract import (
    BASELINE_ARMS,
    FAILURE_CONFLICT_V3_ARMS,
    FAILURE_CONFLICT_CACHE_V6_ARMS,
    FAIL_FAST_V4_ARMS,
    LIBRARY_ARMS,
    PROCEDURE_HISTORY_V2_ARMS,
    SOURCE_RESPONSE_GROUP,
    TREATMENT_ARMS,
    valid_custodian_response_group_membership,
)


def test_custodian_can_read_only_source_archive_response_group() -> None:
    assert valid_custodian_response_group_membership({
        "sentient-cycle-sealed", SOURCE_RESPONSE_GROUP,
    })
    assert not valid_custodian_response_group_membership(set())
    assert not valid_custodian_response_group_membership({
        SOURCE_RESPONSE_GROUP, "sc-out-lib-none",
    })


def test_four_arm_baseline_uses_distinct_isolated_runner_slugs() -> None:
    assert set(BASELINE_ARMS) == {
        "no-history", "static-relevant", "cumulative-relevant",
        "irrelevant-history"}
    assert len(set(BASELINE_ARMS.values())) == 4
    assert not set(BASELINE_ARMS.values()).intersection({
        "nolib-none", "lib-none", "nolib-static", "lib-static",
        "nolib-cum", "lib-cum", "exposure"})
    assert all(slug.startswith("baseline-")
        for slug in BASELINE_ARMS.values())


def test_stitch_treatments_use_distinct_runner_identities_and_library_scope():
    assert set(TREATMENT_ARMS) == {
        "primitive", "retained_procedure", "stitch_abstraction"}
    assert len(set(TREATMENT_ARMS.values())) == 3
    assert not set(TREATMENT_ARMS.values()).intersection({
        "nolib-none", "lib-none", "nolib-static", "lib-static",
        "nolib-cum", "lib-cum", "exposure", *BASELINE_ARMS.values()})
    assert (TREATMENT_ARMS["retained_procedure"].startswith("lib-")
        and not TREATMENT_ARMS["primitive"].startswith("lib-")
        and not TREATMENT_ARMS["stitch_abstraction"].startswith("lib-"))


def test_v2_procedure_history_arms_have_distinct_isolated_identities():
    assert PROCEDURE_HISTORY_V2_ARMS == {
        "retained_static": "treat-static-v2",
        "retained_cumulative": "treat-cumulative-v2",
    }
    assert len(set(PROCEDURE_HISTORY_V2_ARMS.values())) == 2
    assert not set(PROCEDURE_HISTORY_V2_ARMS.values()).intersection({
        *TREATMENT_ARMS.values(), *BASELINE_ARMS.values(),
        *LIBRARY_ARMS.values(), "nolib-none", "nolib-static",
        "nolib-cum", "exposure"})


def test_v3_failure_conflict_uses_a_separate_runner_identity():
    assert FAILURE_CONFLICT_V3_ARMS == {
        "failure_conflict": "fail-conflict-v3"}
    assert not set(FAILURE_CONFLICT_V3_ARMS.values()).intersection({
        *TREATMENT_ARMS.values(), *PROCEDURE_HISTORY_V2_ARMS.values(),
        *BASELINE_ARMS.values(), *LIBRARY_ARMS.values()})


def test_v4_fail_fast_uses_a_separate_least_privilege_runner_identity():
    assert FAIL_FAST_V4_ARMS == {"fail_fast": "fail-fast-v4"}
    assert not set(FAIL_FAST_V4_ARMS.values()).intersection({
        *TREATMENT_ARMS.values(), *PROCEDURE_HISTORY_V2_ARMS.values(),
        *FAILURE_CONFLICT_V3_ARMS.values(), *BASELINE_ARMS.values(),
        *LIBRARY_ARMS.values()})


def test_main_library_arms_have_distinct_inventory_directories():
    assert LIBRARY_ARMS == {
        "library-no-history": "lib-none",
        "library-static-history": "lib-static",
        "library-cumulative-history": "lib-cum",
    }
    assert len(set(LIBRARY_ARMS.values())) == 3
    assert all(slug.startswith("lib-") for slug in LIBRARY_ARMS.values())


def test_v6_failure_conflict_cache_arms_are_provisioned_and_isolated():
    from tools.provision_cognition_cycle_os_boundary import RUNNER_ARMS

    assert FAILURE_CONFLICT_CACHE_V6_ARMS == {
        "failure_conflict_cached": "fail-conflict-cache-v6",
        "failure_conflict_uncached": "fc-uncached-v6",
    }
    assert all(RUNNER_ARMS[condition] == slug
        for condition, slug in FAILURE_CONFLICT_CACHE_V6_ARMS.items())
    assert len(set(RUNNER_ARMS.values())) == len(RUNNER_ARMS)
    assert all(len("sc-runner-" + slug) <= 32
        for slug in FAILURE_CONFLICT_CACHE_V6_ARMS.values())
