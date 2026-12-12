#  _____  _             _
# |  __ \| |           (_)
# | |__) | |_   _  __ _ _ _ __   __ _
# |  ___/| | | | |/ _` | | '_ \ / _` |
# | |    | | |_| | (_| | | | | | (_| |
# |_|    |_\__,_|\__, |_|_| |_|\__, |
#                  __/ |         __/ |
#                 |___/         |___/

from __future__ import annotations

"""Invoke the V8 stages under the frozen V7 fresh-input-range profile.

This dispatcher changes only the source-pinned target-range globals before
loading a stage. It does not run inference unless explicitly called with the
``run`` subcommand.
"""

import importlib
import sys
from typing import Sequence

from work.context_bound_history_v8_transfer_v7_profile import install_v7_profile


_COMMANDS = {
    "prompt-pairs": "work.prepare_context_bound_history_v8_prompt_pairs",
    "prompt-fit": "work.audit_context_bound_history_v8_prompt_fit",
    "freeze-plan": "work.freeze_context_bound_history_v8_execution_plan",
    "run": "work.run_context_bound_history_v8",
    "score": "work.score_context_bound_history_v8",
}


def main(argv: Sequence[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if not arguments or arguments[0] not in _COMMANDS:
        raise SystemExit("expected one of: " + ", ".join(_COMMANDS))
    command, *forwarded = arguments
    install_v7_profile()
    module_name = _COMMANDS[command]
    module = importlib.import_module(module_name)
    prior_argv = sys.argv
    try:
        sys.argv = [module_name, *forwarded]
        return int(module.main())
    finally:
        sys.argv = prior_argv


if __name__ == "__main__":
    raise SystemExit(main())
