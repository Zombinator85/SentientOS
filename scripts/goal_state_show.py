from __future__ import annotations

import argparse
import json
from pathlib import Path

from sentientos.goal_graph import (GOAL_STATE_PATH, GoalPersistenceError,
    load_goal_state)


def main() -> int:
    parser = argparse.ArgumentParser(description="Show goal state summary")
    parser.add_argument("--repo-root", default=".")
    args = parser.parse_args()

    root = Path(args.repo_root).resolve()
    try:
        state = load_goal_state(root)
    except GoalPersistenceError as exc:
        print(f"goal_state_invalid path={root / GOAL_STATE_PATH} reason={exc}")
        return 1
    summary = {"active": 0, "blocked": 0, "completed": 0}
    for record in state.values():
        if record.status in summary:
            summary[record.status] += 1
    print(json.dumps({"summary": summary, "goals": {k: v.to_dict() for k, v in sorted(state.items())}}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
