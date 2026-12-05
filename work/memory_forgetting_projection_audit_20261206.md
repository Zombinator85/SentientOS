# Legacy memory forgetting and derived-summary audit

## Current source findings

- `purge_memory()` rebuilds summaries after purge while holding `_INDEX_LOCK` and `_vector_index_transaction()`.
- `apply_forgetting_curve()` deletes through `_apply_forgetting_curve_unlocked()` and rebuilds the same summaries before releasing that transaction. These are the only call sites for `_unlink_legacy_raw_fragment()` found in `memory_manager.py`.
- `_summarize_memory_unlocked()` derives day, topic, turn, and session files from current raw fragments. Each summary writer prunes stale generated files beneath its dedicated directory. Pruning is limited to those four directories, opens them relative to the held memory-root descriptor with `O_NOFOLLOW`, checks owner and private mode, and bounds traversal to depth 16 and 4096 entries.
- A tracked-source search found no consumers of `DAY_PATH`, `TOPIC_PATH`, `TURN_PATH`, or `SESSION_PATH` outside `memory_manager.py`. These files are projections; canonical raw fragments remain the available source for cognition.
- `sentientos.canonical_memory` freezes `SENTIENTOS_DATA_DIR`, `SENTIENTOS_DATA_ROOT`, and `MEMORY_DIR` at module import. `memory_manager.MEMORY_DIR` is also derived once at import. This keeps the legacy manager and chat service on one process-wide root; environment changes take effect after process restart, not mid-request.

## Boundary of this audit

The summary writers update multiple files and prune afterward; they are not a single atomic multi-file transaction. If a process stops midway, some derived files may be stale until the next successful rebuild. The repository search found no resident reader for these projections, so this audit found no path for stale summaries to re-enter cognition. This is a source-level review only: no tests ran and no user-memory files or runtime state were accessed.

The earlier continuation note's stale-summary item is implemented in the current source. A distinct follow-up would be needed before supporting hot root reconfiguration; the present code deliberately uses process-frozen roots.
