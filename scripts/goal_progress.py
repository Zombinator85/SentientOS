from __future__ import annotations

import argparse
import json
from pathlib import Path

from sentientos.goal_completion import CompletionContext, eval_check
from sentientos.goal_graph import (GOAL_GRAPH_PATH, GOAL_STATE_PATH,
    GoalPersistenceError, load_goal_graph, load_goal_state)


def main() -> int:
    parser = argparse.ArgumentParser(description="Show goal state + completion check status")
    parser.add_argument("--repo-root", default=".")
    args = parser.parse_args()

    root = Path(args.repo_root).resolve()
    try:
        graph = load_goal_graph(root)
    except GoalPersistenceError as exc:
        print(f"goal_graph_invalid path={root / GOAL_GRAPH_PATH} reason={exc}")
        return 1
    try:
        state = load_goal_state(root)
    except GoalPersistenceError as exc:
        print(f"goal_state_invalid path={root / GOAL_STATE_PATH} reason={exc}")
        return 1
    goals: list[dict[str, object]] = []
    for goal in graph.goals:
        record = state.get(goal.goal_id)
        ctx = CompletionContext(root, goal.goal_id, "normal", 0, "balanced", False, {})
        check = eval_check(goal.completion_check_name, ctx)
        goals.append(
            {
                "goal_id": goal.goal_id,
                "state": record.to_dict() if record is not None else None,
                "completion_check": goal.completion_check_name,
                "completion": check.to_dict(),
            }
        )
    out: dict[str, object] = {"goals": goals}
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
