"""Portable group contract shared by the WSL cycle provisioner and preflight."""

SOURCE_RESPONSE_GROUP = "sc-out-nolib-none"


def valid_custodian_response_group_membership(groups: set[str]) -> bool:
    """Allow custodian reads from the source archive response channel only."""
    return {group for group in groups if group.startswith("sc-out-")} == {
        SOURCE_RESPONSE_GROUP}
