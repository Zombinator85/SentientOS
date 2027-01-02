"""Portable group contract shared by the WSL cycle provisioner and preflight."""
from __future__ import annotations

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

# The v2 procedure-history pilot keeps its two library treatments under
# separate runner identities. Primitive search reuses the existing isolated
# ``treat-primitive`` identity; these new identities have no access to each
# other's state or request/response directories.
PROCEDURE_HISTORY_V2_ARMS = {
    "retained_static": "treat-static-v2",
    "retained_cumulative": "treat-cumulative-v2",
}

# The native failure-conflict arm has its own inbox, response channel, process
# identity, and learner state. It reads the same released task examples as the
# primitive baseline and cannot access oracle answer material.
FAILURE_CONFLICT_V3_ARMS = {
    "failure_conflict": "fail-conflict-v3",
}

# Cache-on and cache-off use separate worker identities and state for the V6
# matched ablation; neither can read custodian material.
FAILURE_CONFLICT_CACHE_V6_ARMS = {
    "failure_conflict_cached": "fail-conflict-cache-v6",
    "failure_conflict_uncached": "fail-conflict-uncached-v6",
}

# The fail-fast baseline gets a separate least-privilege identity, request
# inbox, response channel, and learner state from the full-row primitive arm.
FAIL_FAST_V4_ARMS = {
    "fail_fast": "fail-fast-v4",
}

# The shared-prefix treatment gets its own request/response channel, process
# identity, and learner state for the matched v5 search-control comparison.
SHARED_PREFIX_V5_ARMS = {
    "shared_prefix": "shared-prefix-v5",
}

# Main-cycle library arms receive one answer-free inventory each. The
# per-arm subdirectory is owned by the custodian and grouped to that arm's
# existing sc-in identity; library arms do not gain cross-arm file access.
LIBRARY_ARMS = {
    "library-no-history": "lib-none",
    "library-static-history": "lib-static",
    "library-cumulative-history": "lib-cum",
}


def valid_custodian_response_group_membership(groups: set[str]) -> bool:
    """Allow custodian reads from the source archive response channel only."""
    return {group for group in groups if group.startswith("sc-out-")} == {
        SOURCE_RESPONSE_GROUP}
