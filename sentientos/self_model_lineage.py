"""Canonical validation and ordering for explicit self-model revision links."""
from __future__ import annotations

from typing import Any, Mapping, Sequence

from .local_model_authority import digest_payload


LINEAGE_ORDERING_RULE = (
    "explicit_supersedes_topological;ties_by_claim_id;groups_by_ordered_claim_ids:v1")


class SelfModelLineageError(ValueError):
    """A malformed, inconsistent, or cyclic explicit revision relation."""


def explicit_lineage_components(
        claims: Sequence[Mapping[str, Any]]) -> tuple[tuple[str, ...], ...]:
    """Return stable topological components for links whose endpoints are present.

    Missing endpoints remain opaque references on their claim. They are not
    reconstructed or used to infer membership. When both endpoints are present,
    links must agree in both directions and share a claim key.
    """
    by_id: dict[str, Mapping[str, Any]] = {}
    for claim in claims:
        if not isinstance(claim, Mapping):
            raise SelfModelLineageError("self_model_supersession_claim_invalid")
        claim_id = claim.get("claim_id")
        if (not isinstance(claim_id, str) or not claim_id or len(claim_id) > 256
                or claim_id in by_id):
            raise SelfModelLineageError("self_model_supersession_claim_identity_invalid")
        by_id[claim_id] = claim

    neighbors: dict[str, set[str]] = {claim_id: set() for claim_id in by_id}
    successors: dict[str, set[str]] = {claim_id: set() for claim_id in by_id}
    references_by_id: dict[str, dict[str, tuple[str, ...]]] = {}
    for claim_id, claim in by_id.items():
        references: dict[str, tuple[str, ...]] = {}
        for field in ("supersedes", "superseded_by"):
            raw_ids = claim.get(field, ())
            if (not isinstance(raw_ids, (list, tuple))
                    or any(not isinstance(item, str) or not item or len(item) > 256
                        for item in raw_ids)
                    or len(set(raw_ids)) != len(raw_ids)
                    or claim_id in raw_ids):
                raise SelfModelLineageError(
                    "self_model_supersession_link_invalid")
            references[field] = tuple(raw_ids)
        references_by_id[claim_id] = references

    for claim_id, claim in by_id.items():
        references = references_by_id[claim_id]
        for predecessor_id in references["supersedes"]:
            predecessor = by_id.get(predecessor_id)
            if predecessor is None:
                continue
            if (not isinstance(claim.get("claim_key"), str)
                    or not claim.get("claim_key")
                    or predecessor.get("claim_key") != claim.get("claim_key")
                    or claim_id not in references_by_id[predecessor_id]["superseded_by"]):
                raise SelfModelLineageError(
                    "self_model_supersession_link_invalid")
            neighbors[claim_id].add(predecessor_id)
            neighbors[predecessor_id].add(claim_id)
            successors[predecessor_id].add(claim_id)
        for successor_id in references["superseded_by"]:
            successor = by_id.get(successor_id)
            if successor is None:
                continue
            if (not isinstance(claim.get("claim_key"), str)
                    or not claim.get("claim_key")
                    or successor.get("claim_key") != claim.get("claim_key")
                    or claim_id not in references_by_id[successor_id]["supersedes"]):
                raise SelfModelLineageError(
                    "self_model_supersession_link_invalid")
            neighbors[claim_id].add(successor_id)
            neighbors[successor_id].add(claim_id)
            successors[claim_id].add(successor_id)

    groups: list[tuple[str, ...]] = []
    unvisited = set(by_id)
    while unvisited:
        first = min(unvisited)
        unvisited.remove(first)
        component = {first}
        pending = [first]
        while pending:
            current = pending.pop()
            for neighbor in neighbors[current] & unvisited:
                unvisited.remove(neighbor)
                component.add(neighbor)
                pending.append(neighbor)
        if len(component) < 2:
            continue

        indegree = {claim_id: 0 for claim_id in component}
        for claim_id in component:
            for successor_id in successors[claim_id] & component:
                indegree[successor_id] += 1
        ready = sorted(claim_id for claim_id, degree in indegree.items()
            if degree == 0)
        ordered: list[str] = []
        while ready:
            current = ready.pop(0)
            ordered.append(current)
            for successor_id in sorted(successors[current] & component):
                indegree[successor_id] -= 1
                if indegree[successor_id] == 0:
                    ready.append(successor_id)
                    ready.sort()
        if len(ordered) != len(component):
            raise SelfModelLineageError("self_model_supersession_cycle")
        groups.append(tuple(ordered))
    return tuple(groups)


def build_lineage_manifest(
        claims: Sequence[Mapping[str, Any]]) -> tuple[dict[str, Any], ...]:
    """Describe every claim, including isolated and externally linked claims.

    Linked components use the canonical topological order from
    :func:`explicit_lineage_components`; ties are ordered by claim ID. Claims
    with no in-scope linked endpoint are represented as singleton entries so
    the inventory is complete. Their original opaque references remain on the
    claim records themselves.
    """
    components = explicit_lineage_components(claims)
    by_id = {str(claim["claim_id"]): claim for claim in claims}
    linked_ids = {claim_id for component in components for claim_id in component}
    groups: list[dict[str, Any]] = []
    for component in components:
        groups.append(_manifest_group(component, by_id, "linked_component"))
    for claim_id in sorted(set(by_id) - linked_ids):
        claim = by_id[claim_id]
        has_opaque_references = bool(claim.get("supersedes") or claim.get("superseded_by"))
        component_type = ("opaque_external_link_claim" if has_opaque_references
            else "isolated_claim")
        groups.append(_manifest_group((claim_id,), by_id, component_type))
    groups.sort(key=lambda group: tuple(group["claim_ids"]))
    return tuple(groups)


def _manifest_group(component: Sequence[str], by_id: Mapping[str, Mapping[str, Any]],
        component_type: str) -> dict[str, Any]:
    claim_ids = list(component)
    claim_digests = [by_id[claim_id].get("semantic_digest") for claim_id in claim_ids]
    if any(not isinstance(value, str) or len(value) != 71
            or not value.startswith("sha256:")
            or any(character not in "0123456789abcdef" for character in value[7:])
            for value in claim_digests):
        raise SelfModelLineageError("self_model_lineage_semantic_digest_invalid")
    semantic = {"component_type": component_type, "claim_ids": claim_ids,
        "claim_digests": claim_digests, "ordering_rule": LINEAGE_ORDERING_RULE}
    return {**semantic, "group_digest": "sha256:" + digest_payload(semantic)}


def valid_projection_lineage_omission(value: Any) -> bool:
    """Validate one digest-bound linked component omitted by the projection cap."""
    if not isinstance(value, Mapping) or set(value) != {
            "claim_ids", "claim_digests", "reason", "group_digest"}:
        return False
    claim_ids = value.get("claim_ids")
    claim_digests = value.get("claim_digests")
    reason = value.get("reason")
    group_digest = value.get("group_digest")
    if (not isinstance(claim_ids, (list, tuple)) or not 2 <= len(claim_ids) <= 256
            or any(not isinstance(item, str) or not item or len(item) > 256
                for item in claim_ids)
            or len(set(claim_ids)) != len(claim_ids)
            or not isinstance(claim_digests, (list, tuple))
            or len(claim_digests) != len(claim_ids)
            or any(not isinstance(item, str) or len(item) != 71
                or not item.startswith("sha256:")
                or any(character not in "0123456789abcdef" for character in item[7:])
                for item in claim_digests)
            or reason != "projection_claim_limit"
            or not isinstance(group_digest, str) or len(group_digest) != 71
            or not group_digest.startswith("sha256:")
            or any(character not in "0123456789abcdef" for character in group_digest[7:])):
        return False
    semantic = {"claim_ids": list(claim_ids),
        "claim_digests": list(claim_digests), "reason": reason}
    return group_digest == "sha256:" + digest_payload(semantic)


def valid_projection_claim_omission(value: Any) -> bool:
    """Validate one digest-bound singleton omitted by the projection cap."""
    if not isinstance(value, Mapping) or set(value) != {
            "claim_id", "claim_digest", "reason", "omission_digest"}:
        return False
    claim_id = value.get("claim_id")
    claim_digest = value.get("claim_digest")
    reason = value.get("reason")
    if (not isinstance(claim_id, str) or not claim_id or len(claim_id) > 256
            or not isinstance(claim_digest, str) or len(claim_digest) != 71
            or not claim_digest.startswith("sha256:")
            or any(character not in "0123456789abcdef" for character in claim_digest[7:])
            or reason != "projection_claim_limit"):
        return False
    semantic = {"claim_id": claim_id, "claim_digest": claim_digest,
        "reason": reason}
    return value.get("omission_digest") == "sha256:" + digest_payload(semantic)


__all__ = ["LINEAGE_ORDERING_RULE", "SelfModelLineageError",
    "build_lineage_manifest", "explicit_lineage_components",
    "valid_projection_claim_omission", "valid_projection_lineage_omission"]
