"""Shared registry for fixed variable-mapping task-family contracts."""
from __future__ import annotations

from types import MappingProxyType


ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY = (
    "rootless_integer_affine_transfer_low_range_v6")
ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY = (
    "rootless_integer_affine_transfer_wide_range_v7")
ROOTLESS_INTEGER_AFFINE_NOVEL_TRANSFER_TASK_FAMILY = (
    "rootless_integer_affine_transfer_novel_range_v8")
ROOTLESS_INTEGER_AFFINE_SOURCE_NEAR_TRANSFER_TASK_FAMILY = (
    "rootless_integer_affine_transfer_source_near_v9")
ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY = (
    "rootless_integer_affine_transfer_secondary_mapping_v1")

# v5 is intentionally absent: that historical identifier was reused for
# independently randomized mappings and is quarantined from rule reuse.
FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS = MappingProxyType({
    ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY: (2, 1),
    ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY: (2, 1),
    ROOTLESS_INTEGER_AFFINE_NOVEL_TRANSFER_TASK_FAMILY: (2, 1),
    ROOTLESS_INTEGER_AFFINE_SOURCE_NEAR_TRANSFER_TASK_FAMILY: (2, 1),
    ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY: (3, -2),
})

FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES = MappingProxyType({
    ROOTLESS_INTEGER_AFFINE_TRANSFER_TASK_FAMILY: ((2, 5), (6, 9)),
    ROOTLESS_INTEGER_AFFINE_WIDE_TRANSFER_TASK_FAMILY: ((2, 9), (10, 1000)),
    ROOTLESS_INTEGER_AFFINE_NOVEL_TRANSFER_TASK_FAMILY: (
        (1001, 10000), (10001, 1000000)),
    ROOTLESS_INTEGER_AFFINE_SOURCE_NEAR_TRANSFER_TASK_FAMILY: ((10, 1000),),
    ROOTLESS_INTEGER_AFFINE_SECOND_RULE_TASK_FAMILY: ((2, 9), (10, 1000)),
})


def is_registered_fixed_affine_transfer_family(task_family_id: object) -> bool:
    """Return true only for exact, currently registered transfer families."""
    return (isinstance(task_family_id, str)
        and task_family_id in FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS
        and task_family_id in FIXED_OBJECTIVE_TASK_FAMILY_PROBE_RANGES)
