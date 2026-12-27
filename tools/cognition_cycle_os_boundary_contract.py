"""Portable group contract shared by the WSL cycle provisioner and preflight."""

SOURCE_RESPONSE_GROUP = "sc-out-nolib-none"

# The incremental-history baseline uses a separate set of runner identities
# and state directories. Reusing the older cycle identities would allow
# cross-cohort state or response access.
BASELINE_ARMS = {
    "no-history": "baseline-none",
    "static-relevant": "baseline-static",
    "cumulative-relevant": "baseline-cumulative",
    "irrelevant-history": "baseline-irrelevant",
}

# The Stitch transfer comparison uses separate identities and learner state
# from both the original cycle and the four-arm baseline. The retained arm is
# the only one that can read the qualified procedure archive; the Stitch arm
# receives its exact template packet through its own request inbox.
TREATMENT_ARMS = {
    "primitive": "treat-primitive",
    "retained_procedure": "lib-treat-retained",
    "stitch_abstraction": "treat-stitch",
}


def valid_custodian_response_group_membership(groups: set[str]) -> bool:
    """Allow custodian reads from the source archive response channel only."""
    return {group for group in groups if group.startswith("sc-out-")} == {
        SOURCE_RESPONSE_GROUP}
