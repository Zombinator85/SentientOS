"""Read or quietly watch an answer-free cognition-cycle progress snapshot."""
from __future__ import annotations

import argparse
import os
import sys
import time

from tools.cognition_cycle_paths import cycle_run_id
from tools.cognition_cycle_public_progress import read_public_progress


def _format(progress: dict[str, object]) -> str:
    generation = progress.get("generation_index")
    arm = progress.get("arm_condition")
    completed = progress.get("completed_targets_in_arm")
    target_count = progress.get("target_count_in_arm")
    return (
        f"status={progress.get('status')} generation={generation} arm={arm} "
        f"target_attempts={completed}/{target_count} "
        f"elapsed_seconds={progress.get('elapsed_seconds')} "
        f"last_transition={progress.get('last_successful_stage_transition')}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id",
        help="read this per-run public progress snapshot")
    parser.add_argument("--watch", action="store_true",
        help="print only when the public snapshot changes")
    parser.add_argument("--poll-seconds", type=float, default=5.0)
    parser.add_argument("--stale-seconds", type=float, default=300.0,
        help="report possible stall after this long without a snapshot change")
    args = parser.parse_args(argv)
    if args.poll_seconds <= 0 or args.stale_seconds <= 0:
        parser.error("poll and stale intervals must be positive")
    if args.run_id is not None:
        os.environ["SENTIENT_CYCLE_RUN_ID"] = args.run_id
        cycle_run_id()

    last_updated: int | None = None
    last_change = time.monotonic()
    missing_since = last_change
    missing_reported = False
    stale_reported = False
    while True:
        progress = read_public_progress()
        now = time.monotonic()
        if progress is None:
            if last_updated is None:
                print("waiting for public progress snapshot", flush=True)
            if not args.watch:
                return 1
            if (not missing_reported
                    and now - missing_since >= args.stale_seconds):
                print("no public progress snapshot appeared; run state unknown",
                    file=sys.stderr, flush=True)
                missing_reported = True
        else:
            updated = progress["updated_at_unix_ns"]
            if updated != last_updated:
                print(_format(progress), flush=True)
                last_updated = updated
                last_change = now
                missing_reported = False
                stale_reported = False
            if progress["status"] == "completed":
                return 0
            if progress["status"] == "failed":
                return 1
            if not args.watch:
                return 0
            if (not stale_reported
                    and now - last_change >= args.stale_seconds):
                print("snapshot has not advanced; run may be blocked or stopped",
                    file=sys.stderr, flush=True)
                stale_reported = True
        time.sleep(args.poll_seconds)


if __name__ == "__main__":
    raise SystemExit(main())
