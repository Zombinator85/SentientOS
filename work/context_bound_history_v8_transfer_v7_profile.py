"""Source-bound input-range profile for transfer replication V7."""
from __future__ import annotations

TARGET_INPUT_RANGE = [510_001, 540_001]
PRIOR_EXPOSED_RANGES = [
    [20_001, 30_001], [30_001, 60_001], [50_001, 60_001],
    [60_001, 70_001], [60_001, 90_001], [70_001, 80_001],
    [79_923, 100_001], [90_001, 120_001], [120_001, 150_001],
    [150_001, 180_001], [180_001, 210_001], [210_001, 240_001],
    [240_001, 270_001], [270_001, 300_001], [300_001, 330_001],
    [330_001, 360_001], [360_001, 390_001], [390_001, 420_001],
    [420_001, 450_001], [450_001, 480_001], [480_001, 510_001],
]


def install_v7_profile() -> None:
    """Set range globals before importing a V8 stage that captures them."""
    from work import context_bound_history_v8_protocol as protocol
    from work import freeze_context_bound_history_v8_precommit as freezer
    from work import prepare_context_bound_history_v8_targets as target_builder

    protocol.TARGET_INPUT_RANGE = list(TARGET_INPUT_RANGE)
    protocol.PRIOR_EXPOSED_TARGET_PROBE_RANGES = [
        list(bounds) for bounds in PRIOR_EXPOSED_RANGES]
    freezer.TARGET_INPUT_RANGE = list(TARGET_INPUT_RANGE)
    freezer.PRIOR_EXPOSED_TARGET_PROBE_RANGES = [
        list(bounds) for bounds in PRIOR_EXPOSED_RANGES]
    target_builder.TARGET_INPUT_RANGE = list(TARGET_INPUT_RANGE)
    target_builder.PRIOR_EXPOSED_TARGET_PROBE_RANGES = [
        list(bounds) for bounds in PRIOR_EXPOSED_RANGES]
