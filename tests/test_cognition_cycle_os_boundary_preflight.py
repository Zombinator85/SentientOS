from tools.cognition_cycle_os_boundary_contract import (
    SOURCE_RESPONSE_GROUP,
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
