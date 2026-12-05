from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import tempfile
from typing import Callable

GOAL_GRAPH_PATH = Path("glow/forge/goals/goal_graph.json")
GOAL_STATE_PATH = Path("glow/forge/goals/goal_state.json")
MAX_GOAL_PERSISTENCE_BYTES = 2 * 1024 * 1024
_WINDOWS_FILE_ATTRIBUTE_REPARSE_POINT = 0x400


class GoalPersistenceError(ValueError):
    """Raised when durable goal state cannot be safely read or written."""


def _unique_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise GoalPersistenceError("goal_persistence_duplicate_json_key")
        result[key] = value
    return result


def _reject_json_constant(value: str) -> None:
    raise GoalPersistenceError("goal_persistence_nonfinite_json_number")


def _finite_number(value: object) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(float(value))
    except (OverflowError, ValueError):
        return False


def _is_redirected_path_entry(entry: os.stat_result) -> bool:
    return (stat.S_ISLNK(entry.st_mode)
        or (os.name == "nt" and bool(getattr(entry, "st_file_attributes", 0)
            & _WINDOWS_FILE_ATTRIBUTE_REPARSE_POINT)))


def _is_safe_goal_file_entry(entry: os.stat_result) -> bool:
    """Accept only a single-link regular file as durable goal input."""
    return (not _is_redirected_path_entry(entry)
        and stat.S_ISREG(entry.st_mode) and entry.st_nlink == 1)


def _open_goal_parent(root: Path, path: Path, *, label: str,
        create: bool = False) -> tuple[int, str]:
    """Open a goal file's parent through directory handles on POSIX."""
    try:
        parts = path.relative_to(root).parts
    except ValueError as exc:
        raise GoalPersistenceError(f"{label}_path_outside_repository") from exc
    if not parts:
        raise GoalPersistenceError(f"{label}_path_invalid")
    if os.name != "posix":
        raise GoalPersistenceError(f"{label}_descriptor_relative_unsupported")
    required = ("O_NOFOLLOW", "O_DIRECTORY", "O_CLOEXEC")
    dir_fd_operations = (os.open, os.mkdir, os.rename, os.stat, os.unlink)
    if (any(not hasattr(os, item) for item in required)
            or any(operation not in os.supports_dir_fd
                for operation in dir_fd_operations)
            or os.stat not in os.supports_follow_symlinks):
        raise GoalPersistenceError(f"{label}_descriptor_relative_unsupported")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    if not root.is_absolute():
        raise GoalPersistenceError(f"{label}_repository_root_invalid")
    try:
        descriptor = os.open(root.anchor, flags)
    except OSError as exc:
        raise GoalPersistenceError(f"{label}_repository_root_invalid") from exc
    try:
        for component in (*root.parts[1:], *parts[:-1]):
            if create:
                try:
                    os.mkdir(component, 0o700, dir_fd=descriptor)
                except FileExistsError:
                    pass
                else:
                    try:
                        os.fsync(descriptor)
                    except OSError as exc:
                        raise GoalPersistenceError(
                            f"{label}_directory_sync_failed_after_mkdir") from exc
            try:
                child = os.open(component, flags, dir_fd=descriptor)
            except FileNotFoundError as exc:
                if create:
                    raise GoalPersistenceError(f"{label}_directory_unavailable") from exc
                raise GoalPersistenceError(f"{label}_parent_missing") from exc
            except OSError as exc:
                raise GoalPersistenceError(f"{label}_symlinked_directory") from exc
            os.close(descriptor)
            descriptor = child
        return descriptor, parts[-1]
    except Exception:
        os.close(descriptor)
        raise


def _read_goal_json(root: Path, path: Path, *, label: str) -> object:
    if os.name == "posix":
        parent_fd, name = _open_goal_parent(root, path, label=label)
        fd: int | None = None
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC,
                dir_fd=parent_fd)
            if not _is_safe_goal_file_entry(os.fstat(fd)):
                raise GoalPersistenceError(f"{label}_not_regular_file")
            with os.fdopen(fd, "rb") as handle:
                fd = None
                raw = handle.read(MAX_GOAL_PERSISTENCE_BYTES + 1)
        except GoalPersistenceError:
            raise
        except OSError as exc:
            raise GoalPersistenceError(f"{label}_read_failed") from exc
        finally:
            if fd is not None:
                os.close(fd)
            os.close(parent_fd)
    elif os.name == "nt":
        from .windows_handle_custody import (WindowsHandleCustodyError,
            read_explicit_file)
        try:
            raw = read_explicit_file(path,
                max_bytes=MAX_GOAL_PERSISTENCE_BYTES + 1)
        except WindowsHandleCustodyError as exc:
            raise GoalPersistenceError(f"{label}_read_failed") from exc
    else:
        fd: int | None = None
        try:
            flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
            flags |= getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(path, flags)
            if not _is_safe_goal_file_entry(os.fstat(fd)):
                raise GoalPersistenceError(f"{label}_not_regular_file")
            with os.fdopen(fd, "rb") as handle:
                fd = None
                raw = handle.read(MAX_GOAL_PERSISTENCE_BYTES + 1)
        except GoalPersistenceError:
            raise
        except OSError as exc:
            raise GoalPersistenceError(f"{label}_read_failed") from exc
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                except OSError:
                    pass
    if len(raw) > MAX_GOAL_PERSISTENCE_BYTES:
        raise GoalPersistenceError(f"{label}_too_large")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_json_object,
            parse_constant=_reject_json_constant)
    except GoalPersistenceError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError, ValueError) as exc:
        raise GoalPersistenceError(f"{label}_invalid_json") from exc


def _validate_goal_parent_chain(root: Path, path: Path, *, label: str,
        create: bool = False) -> bool:
    """Reject redirected path components beneath the trusted repository root."""
    try:
        relative_parent = path.parent.relative_to(root)
    except ValueError as exc:
        raise GoalPersistenceError(f"{label}_path_outside_repository") from exc
    current = root
    if not current.is_dir() or current.is_symlink():
        raise GoalPersistenceError(f"{label}_repository_root_invalid")
    for component in relative_parent.parts:
        current = current / component
        try:
            entry = current.lstat()
        except FileNotFoundError:
            if not create:
                return False
            try:
                current.mkdir()
                entry = current.lstat()
            except OSError as exc:
                raise GoalPersistenceError(
                    f"{label}_directory_unavailable") from exc
        except OSError as exc:
            raise GoalPersistenceError(
                f"{label}_presence_unavailable") from exc
        if _is_redirected_path_entry(entry):
            raise GoalPersistenceError(f"{label}_symlinked_directory")
        if not stat.S_ISDIR(entry.st_mode):
            raise GoalPersistenceError(f"{label}_directory_invalid")
    return True


def _goal_file_present(root: Path, path: Path, *, label: str) -> bool:
    """Treat only a genuinely missing directory entry as absent state."""
    if not _validate_goal_parent_chain(root, path, label=label):
        return False
    try:
        entry = path.lstat()
    except FileNotFoundError:
        return False
    except OSError as exc:
        raise GoalPersistenceError(f"{label}_presence_unavailable") from exc
    if not _is_safe_goal_file_entry(entry):
        raise GoalPersistenceError(f"{label}_not_regular_file")
    return True


def _sync_goal_parent_directory(path: Path, *, label: str) -> None:
    """Persist a POSIX rename after its file contents have been synced."""
    if os.name != "posix":
        return
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    try:
        directory_fd = os.open(path.parent, flags)
    except OSError as exc:
        raise GoalPersistenceError(
            f"{label}_directory_sync_failed_after_replace") from exc
    try:
        os.fsync(directory_fd)
    except OSError as exc:
        raise GoalPersistenceError(
            f"{label}_directory_sync_failed_after_replace") from exc
    finally:
        try:
            os.close(directory_fd)
        except OSError:
            pass


def _validate_goal_dependency_references(goals: tuple[Goal, ...] | list[Goal]) -> None:
    goal_ids = {goal.goal_id for goal in goals}
    for goal in goals:
        missing = sorted(set(goal.dependencies) - goal_ids)
        if missing:
            raise GoalPersistenceError(
                f"goal_graph_dependencies_missing:{goal.goal_id}:{','.join(missing)}")


def _atomic_write_goal_json(root: Path, path: Path,
        payload: dict[str, object], *, label: str) -> None:
    try:
        encoded = (json.dumps(payload, indent=2, sort_keys=True,
            allow_nan=False) + "\n").encode("utf-8")
        if len(encoded) > MAX_GOAL_PERSISTENCE_BYTES:
            raise GoalPersistenceError(f"{label}_too_large")
    except GoalPersistenceError:
        raise
    except (TypeError, ValueError) as exc:
        raise GoalPersistenceError(f"{label}_payload_invalid") from exc
    try:
        # A direct writer must not silently replace a symlink or other special
        # entry that the corresponding reader would reject.
        _goal_file_present(root, path, label=label)
        if os.name != "posix":
            _validate_goal_parent_chain(root, path, label=label, create=True)
    except OSError as exc:
        raise GoalPersistenceError(f"{label}_directory_unavailable") from exc
    parent_fd: int | None = None
    temporary_name: str | None = None
    try:
        if os.name == "posix":
            parent_fd, name = _open_goal_parent(root, path, label=label, create=True)
            try:
                destination = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
            except FileNotFoundError:
                destination = None
            except OSError as exc:
                raise GoalPersistenceError(f"{label}_presence_unavailable") from exc
            if (destination is not None
                    and not _is_safe_goal_file_entry(destination)):
                raise GoalPersistenceError(f"{label}_not_regular_file")
            temporary_name = f".{name}.{os.getpid()}.{os.urandom(8).hex()}.tmp"
            fd = os.open(temporary_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=parent_fd)
        else:
            parent_fd = None
            fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.",
                suffix=".tmp", dir=str(path.parent))
    except OSError as exc:
        if parent_fd is not None:
            os.close(parent_fd)
        raise GoalPersistenceError(f"{label}_temporary_file_failed") from exc
    except GoalPersistenceError:
        if parent_fd is not None:
            os.close(parent_fd)
        raise
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        if parent_fd is not None:
            os.rename(temporary_name, name, src_dir_fd=parent_fd, dst_dir_fd=parent_fd)
            try:
                os.fsync(parent_fd)
            except OSError as exc:
                raise GoalPersistenceError(
                    f"{label}_directory_sync_failed_after_replace") from exc
        else:
            os.replace(temporary_name, path)
            _sync_goal_parent_directory(path, label=label)
    except GoalPersistenceError:
        raise
    except OSError as exc:
        raise GoalPersistenceError(f"{label}_write_failed") from exc
    finally:
        try:
            if parent_fd is not None and temporary_name is not None:
                try:
                    os.unlink(temporary_name, dir_fd=parent_fd)
                except FileNotFoundError:
                    pass
                os.close(parent_fd)
            elif parent_fd is None and temporary_name is not None:
                os.unlink(temporary_name)
        except OSError:
            pass


@dataclass(frozen=True, slots=True)
class Goal:
    goal_id: str
    description: str
    weight: float
    priority: int
    dependencies: tuple[str, ...]
    completion_check: str
    risk_cost_estimate: int
    throughput_cost_estimate: int
    tags: tuple[str, ...]
    enabled: bool = True
    milestone_checks: tuple[str, ...] = ()

    @property
    def completion_check_name(self) -> str:
        return self.completion_check



    def to_dict(self) -> dict[str, object]:
        payload = asdict(self)
        payload["dependencies"] = list(self.dependencies)
        payload["tags"] = list(self.tags)
        payload["completion_check"] = self.completion_check
        payload["completion_check_name"] = self.completion_check
        payload["milestone_checks"] = list(self.milestone_checks)
        return payload


@dataclass(frozen=True, slots=True)
class GoalGraph:
    schema_version: int
    goals: tuple[Goal, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": self.schema_version,
            "goals": [goal.to_dict() for goal in self.goals],
        }


@dataclass(frozen=True, slots=True)
class GoalStateRecord:
    schema_version: int
    progress: float
    status: str
    last_attempt_at: str | None
    last_result: str | None
    last_evidence_paths: tuple[str, ...]
    blocked_reason: str | None
    failure_count: int
    last_work_run_id: str | None = None
    last_work_run_digest: str | None = None


    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "schema_version": self.schema_version,
            "progress": self.progress,
            "status": self.status,
            "last_attempt_at": self.last_attempt_at,
            "last_result": self.last_result,
            "last_evidence_paths": list(self.last_evidence_paths),
            "blocked_reason": self.blocked_reason,
            "failure_count": self.failure_count,
        }
        if self.schema_version >= 2:
            payload["last_work_run_id"] = self.last_work_run_id
            payload["last_work_run_digest"] = self.last_work_run_digest
        return payload


def default_goal_state_record() -> GoalStateRecord:
    return GoalStateRecord(
        schema_version=1,
        progress=0.0,
        status="active",
        last_attempt_at=None,
        last_result=None,
        last_evidence_paths=(),
        blocked_reason=None,
        failure_count=0,
    )


def load_goal_graph(repo_root: Path) -> GoalGraph:
    path = repo_root.resolve() / GOAL_GRAPH_PATH
    if not _goal_file_present(repo_root.resolve(), path, label="goal_graph"):
        graph = GoalGraph(schema_version=1, goals=())
        persist_goal_graph(repo_root, graph)
        return graph
    payload = _read_goal_json(repo_root.resolve(), path, label="goal_graph")
    if (not isinstance(payload, dict)
            or set(payload) - {"schema_version", "goals"}
            or type(payload.get("schema_version", 1)) is not int
            or payload.get("schema_version", 1) != 1):
        raise GoalPersistenceError("goal_graph_schema_invalid")
    rows = payload.get("goals")
    if not isinstance(rows, list):
        raise GoalPersistenceError("goal_graph_rows_invalid")
    goals: list[Goal] = []
    seen_ids: set[str] = set()
    allowed_goal_fields = {"goal_id", "description", "weight", "priority",
        "dependencies", "completion_check", "completion_check_name",
        "risk_cost_estimate", "throughput_cost_estimate", "tags", "enabled",
        "milestone_checks"}
    for row in rows:
        if not isinstance(row, dict) or set(row) - allowed_goal_fields:
            raise GoalPersistenceError("goal_graph_row_invalid")
        goal_id = row.get("goal_id")
        if not isinstance(goal_id, str) or not goal_id.strip():
            raise GoalPersistenceError("goal_graph_goal_id_invalid")
        if goal_id in seen_ids:
            raise GoalPersistenceError("goal_graph_duplicate_goal_id")
        seen_ids.add(goal_id)
        description = row.get("description", "")
        weight = row.get("weight", 0.0)
        priority = row.get("priority", 0)
        dependencies_raw = row.get("dependencies", [])
        tags_raw = row.get("tags", [])
        completion_check_raw = row.get("completion_check_name",
            row.get("completion_check", ""))
        if ("completion_check_name" in row and "completion_check" in row
                and row["completion_check_name"] != row["completion_check"]):
            raise GoalPersistenceError(
                "goal_graph_completion_check_alias_conflict")
        risk = row.get("risk_cost_estimate", 0)
        throughput = row.get("throughput_cost_estimate", 0)
        enabled = row.get("enabled", True)
        milestones_raw = row.get("milestone_checks", [])
        if (not isinstance(description, str)
                or not _finite_number(weight)
                or type(priority) is not int
                or not isinstance(dependencies_raw, list)
                or any(not isinstance(item, str) or not item
                    for item in dependencies_raw)
                or not isinstance(tags_raw, list)
                or any(not isinstance(item, str) or not item.strip()
                    for item in tags_raw)
                or not isinstance(completion_check_raw, str)
                or type(risk) is not int or risk < 0
                or type(throughput) is not int or throughput < 0
                or type(enabled) is not bool
                or not isinstance(milestones_raw, list)
                or any(not isinstance(item, str) or not item.strip()
                    for item in milestones_raw)):
            raise GoalPersistenceError("goal_graph_goal_fields_invalid")
        dependencies = tuple(dependencies_raw)
        tags = tuple(sorted({item.strip().lower() for item in tags_raw}))
        completion_check_name = completion_check_raw.strip()
        if not completion_check_name:
            completion_check_name = default_completion_check_for_tags(tags)
        milestone_checks = tuple(sorted({item.strip() for item in milestones_raw}))
        goals.append(
            Goal(
                goal_id=goal_id,
                description=description,
                weight=float(weight),
                priority=priority,
                dependencies=dependencies,
                completion_check=completion_check_name,
                risk_cost_estimate=risk,
                throughput_cost_estimate=throughput,
                tags=tags,
                enabled=enabled,
                milestone_checks=milestone_checks,
            )
        )
    _validate_goal_dependency_references(goals)
    graph = GoalGraph(schema_version=1, goals=tuple(goals))
    return GoalGraph(schema_version=1, goals=tuple(order_goals_deterministic(graph.goals)))


def persist_goal_graph(repo_root: Path, graph: GoalGraph) -> None:
    path = repo_root.resolve() / GOAL_GRAPH_PATH
    if (not isinstance(graph, GoalGraph)
            or type(graph.schema_version) is not int or graph.schema_version != 1
            or not isinstance(graph.goals, tuple)):
        raise GoalPersistenceError("goal_graph_record_invalid")
    seen_ids: set[str] = set()
    for goal in graph.goals:
        if not isinstance(goal, Goal):
            raise GoalPersistenceError("goal_graph_goal_record_invalid")
        if (not isinstance(goal.goal_id, str) or not goal.goal_id.strip()
                or goal.goal_id in seen_ids):
            raise GoalPersistenceError("goal_graph_goal_id_invalid")
        seen_ids.add(goal.goal_id)
        if (not isinstance(goal.description, str)
                or not _finite_number(goal.weight)
                or type(goal.priority) is not int
                or not isinstance(goal.dependencies, tuple)
                or any(not isinstance(item, str) or not item
                    for item in goal.dependencies)
                or not isinstance(goal.completion_check, str)
                or type(goal.risk_cost_estimate) is not int
                or goal.risk_cost_estimate < 0
                or type(goal.throughput_cost_estimate) is not int
                or goal.throughput_cost_estimate < 0
                or not isinstance(goal.tags, tuple)
                or any(not isinstance(item, str) or not item.strip()
                    for item in goal.tags)
                or type(goal.enabled) is not bool
                or not isinstance(goal.milestone_checks, tuple)
                or any(not isinstance(item, str) or not item.strip()
                    for item in goal.milestone_checks)):
            raise GoalPersistenceError("goal_graph_goal_fields_invalid")
    _validate_goal_dependency_references(graph.goals)
    payload = {
        "schema_version": 1,
        "goals": [goal.to_dict() for goal in order_goals_deterministic(graph.goals)],
    }
    _atomic_write_goal_json(repo_root.resolve(), path, payload, label="goal_graph")


def load_goal_state(repo_root: Path) -> dict[str, GoalStateRecord]:
    path = repo_root.resolve() / GOAL_STATE_PATH
    if not _goal_file_present(repo_root.resolve(), path, label="goal_state"):
        return {}
    payload = _read_goal_json(repo_root.resolve(), path, label="goal_state")
    if (not isinstance(payload, dict)
            or set(payload) - {"schema_version", "goals"}
            or type(payload.get("schema_version", 1)) is not int
            or payload.get("schema_version", 1) not in {1, 2}):
        raise GoalPersistenceError("goal_state_schema_invalid")
    rows = payload.get("goals")
    if not isinstance(rows, dict):
        raise GoalPersistenceError("goal_state_rows_invalid")
    result: dict[str, GoalStateRecord] = {}
    for goal_id, raw in rows.items():
        if not isinstance(goal_id, str) or not goal_id or not isinstance(raw, dict):
            raise GoalPersistenceError("goal_state_row_invalid")
        row_version = raw.get("schema_version", 1)
        if type(row_version) is not int or row_version not in {1, 2}:
            raise GoalPersistenceError("goal_state_row_schema_invalid")
        allowed_state_fields = {"schema_version", "progress", "status",
            "last_attempt_at", "last_result", "last_evidence_paths",
            "blocked_reason", "failure_count"}
        if row_version == 2:
            allowed_state_fields.update({"last_work_run_id", "last_work_run_digest"})
        if set(raw) - allowed_state_fields:
            raise GoalPersistenceError("goal_state_row_fields_invalid")
        run_id = raw.get("last_work_run_id")
        run_digest = raw.get("last_work_run_digest")
        progress = raw.get("progress", 0.0)
        status = raw.get("status", "active")
        last_attempt_at = raw.get("last_attempt_at")
        last_result = raw.get("last_result")
        evidence_paths = raw.get("last_evidence_paths", [])
        blocked_reason = raw.get("blocked_reason")
        failure_count = raw.get("failure_count", 0)
        if (not _finite_number(progress)
                or not 0.0 <= float(progress) <= 1.0
                or not isinstance(status, str)
                or status not in {"active", "blocked", "completed"}
                or any(value is not None and not isinstance(value, str)
                    for value in (last_attempt_at, last_result, blocked_reason))
                or not isinstance(evidence_paths, list)
                or any(not isinstance(item, str) for item in evidence_paths)
                or type(failure_count) is not int or failure_count < 0):
            raise GoalPersistenceError("goal_state_fields_invalid")
        if row_version == 2 and (not isinstance(run_id, str) or not run_id
                or len(run_id) > 128 or not isinstance(run_digest, str)
                or len(run_digest) != 71 or not run_digest.startswith("sha256:")
                or any(character not in "0123456789abcdef"
                    for character in run_digest[7:])):
            # A v2 failure streak without its immutable source identity cannot
            # be safely continued after restart.
            raise GoalPersistenceError("goal_state_work_run_identity_invalid")
        result[goal_id] = GoalStateRecord(
            schema_version=row_version,
            progress=float(progress),
            status=status,
            last_attempt_at=last_attempt_at,
            last_result=last_result,
            last_evidence_paths=tuple(evidence_paths),
            blocked_reason=blocked_reason,
            failure_count=failure_count,
            last_work_run_id=run_id if isinstance(run_id, str) else None,
            last_work_run_digest=run_digest if isinstance(run_digest, str) else None,
        )
    return result


def persist_goal_state(repo_root: Path, state: dict[str, GoalStateRecord]) -> None:
    path = repo_root.resolve() / GOAL_STATE_PATH
    if not isinstance(state, dict):
        raise GoalPersistenceError("goal_state_records_invalid")
    for goal_id, record in state.items():
        if (not isinstance(goal_id, str) or not goal_id
                or not isinstance(record, GoalStateRecord)
                or type(record.schema_version) is not int
                or record.schema_version not in {1, 2}
                or not _finite_number(record.progress)
                or not 0.0 <= float(record.progress) <= 1.0
                or not isinstance(record.status, str)
                or record.status not in {"active", "blocked", "completed"}
                or any(value is not None and not isinstance(value, str)
                    for value in (record.last_attempt_at, record.last_result,
                        record.blocked_reason))
                or not isinstance(record.last_evidence_paths, tuple)
                or any(not isinstance(item, str)
                    for item in record.last_evidence_paths)
                or type(record.failure_count) is not int or record.failure_count < 0):
            raise GoalPersistenceError("goal_state_record_invalid")
        if record.schema_version == 2 and (
                not isinstance(record.last_work_run_id, str)
                or not record.last_work_run_id or len(record.last_work_run_id) > 128
                or not isinstance(record.last_work_run_digest, str)
                or len(record.last_work_run_digest) != 71
                or not record.last_work_run_digest.startswith("sha256:")
                or any(character not in "0123456789abcdef"
                    for character in record.last_work_run_digest[7:])):
            raise GoalPersistenceError("goal_state_work_run_identity_invalid")
    payload = {
        "schema_version": 2,
        "goals": {goal_id: record.to_dict() for goal_id, record in sorted(state.items(), key=lambda item: item[0])},
    }
    _atomic_write_goal_json(repo_root.resolve(), path, payload, label="goal_state")


def order_goals_deterministic(goals: tuple[Goal, ...] | list[Goal]) -> list[Goal]:
    return sorted(
        goals,
        key=lambda goal: (
            -int(goal.priority),
            -float(goal.weight),
            int(goal.risk_cost_estimate),
            int(goal.throughput_cost_estimate),
            str(goal.goal_id),
        ),
    )


def detect_dependency_cycles(graph: GoalGraph) -> list[list[str]]:
    node_ids = {goal.goal_id for goal in graph.goals}
    adjacency: dict[str, set[str]] = {node_id: set() for node_id in node_ids}
    reverse: dict[str, set[str]] = {node_id: set() for node_id in node_ids}
    for goal in graph.goals:
        for dep in goal.dependencies:
            if dep in node_ids:
                adjacency[dep].add(goal.goal_id)
                reverse[goal.goal_id].add(dep)
    ordered_adjacency = {node_id: sorted(neighbors)
        for node_id, neighbors in adjacency.items()}

    # Iterative Kosaraju traversal reports each strongly connected cycle
    # separately and excludes downstream nodes that merely depend on a cycle.
    visited: set[str] = set()
    finish_order: list[str] = []
    for root in sorted(node_ids):
        if root in visited:
            continue
        visited.add(root)
        stack: list[tuple[str, int]] = [(root, 0)]
        while stack:
            node_id, neighbor_index = stack[-1]
            neighbors = ordered_adjacency[node_id]
            if neighbor_index < len(neighbors):
                neighbor = neighbors[neighbor_index]
                stack[-1] = (node_id, neighbor_index + 1)
                if neighbor not in visited:
                    visited.add(neighbor)
                    stack.append((neighbor, 0))
            else:
                stack.pop()
                finish_order.append(node_id)

    assigned: set[str] = set()
    cycles: list[list[str]] = []
    for root in reversed(finish_order):
        if root in assigned:
            continue
        component: list[str] = []
        stack = [root]
        assigned.add(root)
        while stack:
            node_id = stack.pop()
            component.append(node_id)
            for neighbor in sorted(reverse[node_id], reverse=True):
                if neighbor not in assigned:
                    assigned.add(neighbor)
                    stack.append(neighbor)
        if len(component) > 1 or root in adjacency[root]:
            cycles.append(sorted(component))
    return sorted(cycles, key=lambda component: tuple(component))


def dependency_unmet(goal: Goal, completed_ids: set[str], goal_ids: set[str]) -> bool:
    for dependency in goal.dependencies:
        # A dangling graph reference is unresolved, not implicitly complete.
        # Dependencies may still be satisfied by an externally verified ID.
        if dependency not in completed_ids:
            return True
    return False


def goal_graph_hash(graph: GoalGraph) -> str:
    canonical = json.dumps(
        {
            "schema_version": 1,
            "goals": [goal.to_dict() for goal in order_goals_deterministic(graph.goals)],
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def completion_registry_default() -> dict[str, Callable[[Goal], bool]]:
    return {}


def default_completion_check_for_tags(tags: tuple[str, ...]) -> str:
    lowered = {item.strip().lower() for item in tags}
    if lowered & {"integrity", "stability"}:
        return "check_integrity_baseline_ok"
    if lowered & {"federation", "peer"}:
        return "check_federation_ok"
    if lowered & {"witness", "anchors"}:
        return "check_witnesses_ok"
    if lowered & {"tooling", "mypy", "typecheck"}:
        return "check_mypy_forge_ok"
    return "check_forge_last_run_ok"


__all__ = [
    "GOAL_GRAPH_PATH",
    "GOAL_STATE_PATH",
    "GoalPersistenceError",
    "Goal",
    "GoalGraph",
    "GoalStateRecord",
    "completion_registry_default",
    "default_completion_check_for_tags",
    "default_goal_state_record",
    "dependency_unmet",
    "detect_dependency_cycles",
    "goal_graph_hash",
    "load_goal_graph",
    "load_goal_state",
    "order_goals_deterministic",
    "persist_goal_graph",
    "persist_goal_state",
]
