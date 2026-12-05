from __future__ import annotations

import json
from pathlib import Path

from sentientos.orchestrator import OrchestratorTickLockError, tick


def main() -> int:
    try:
        result = tick(Path.cwd())
    except OrchestratorTickLockError as exc:
        print(f"orchestrator_tick_failed reason={exc}")
        return 1
    print(
        json.dumps(
            {
                "mode": result.operating_mode,
                "pressure": result.integrity_pressure_level,
                "remediation": result.remediation_status,
                "index_path": result.index_path,
                "tick_report_path": result.tick_report_path,
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
