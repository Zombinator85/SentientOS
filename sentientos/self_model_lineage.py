"""Canonical validation and ordering for explicit self-model revision links."""
from __future__ import annotations

from typing import Any, Mapping, Sequence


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


__all__ = ["SelfModelLineageError", "explicit_lineage_components"]
