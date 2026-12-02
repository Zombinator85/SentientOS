"""Pure vote-eligibility rule shared by federation admission and its bounded model."""

from __future__ import annotations

from collections.abc import Collection


def peer_quorum_vote_eligible(
    *,
    trusted_peer: bool,
    quorum_eligible: bool,
    epoch_status: str,
    compatibility_category: str,
    allowed_categories: Collection[str],
) -> bool:
    """Return whether this peer event may add one vote for its action key."""
    return (
        trusted_peer is True
        and quorum_eligible is True
        and epoch_status == "expected"
        and compatibility_category in allowed_categories
        and compatibility_category != "locally_restricted"
    )
