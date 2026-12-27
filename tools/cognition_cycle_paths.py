"""Resolve the isolated filesystem root for one cognition cycle run.

The default root preserves the original single-run layout. A run ID selects a
dedicated, fixed child of that root so a new protocol cannot overwrite or
resume another cohort's private files.
"""
from __future__ import annotations

import os
import re
from pathlib import Path


BASE_ROOT = Path("/var/lib/sentient-cycle")
RUN_ID_ENV = "SENTIENT_CYCLE_RUN_ID"
_RUN_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,47}\Z")


def cycle_run_id() -> str | None:
    """Return the validated optional run ID from the process environment."""
    run_id = os.environ.get(RUN_ID_ENV)
    if run_id is None:
        return None
    if _RUN_ID.fullmatch(run_id) is None:
        raise ValueError("cycle_run_id_invalid")
    return run_id


def cycle_root() -> Path:
    """Return the default root or one validated per-run namespace."""
    run_id = cycle_run_id()
    if run_id is None:
        return BASE_ROOT
    return BASE_ROOT / "runs" / run_id


def cycle_run_environment() -> dict[str, str]:
    """Return the minimal run identity to propagate into an isolated child."""
    run_id = cycle_run_id()
    return {} if run_id is None else {RUN_ID_ENV: run_id}
