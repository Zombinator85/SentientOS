"""Independently score actionability-v4 responses against a bound candidate.

This is a CPU-only scoring primitive. Callers must first verify that the
candidate binding came from the frozen owner preview or the registered
negative-control generator. It deliberately keeps candidate execution,
applicability reporting, and final target answers as separate outcomes.
"""
from __future__ import annotations

import base64
import ast
import hashlib
import io
import json
import re
import secrets
import sys
import zipfile
from copy import deepcopy
from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path
from typing import Any

from sentientos.local_model_authority import digest_payload
from sentientos.governed_local_model_invocation import (
    LocalModelInvocationBudget,
    validate_receipt,
)
from work.executable_developmental_candidate import (
    DSL as EXECUTABLE_RULE_DSL,
    evaluate as execute_verified_candidate_rule,
)


SCHEMA = "sentientos.actionability_diagnostic_score:v2"
PILOT_SCORE_SCHEMA = "sentientos.actionability_diagnostic_pilot_score:v4"
CONDITIONS = frozenset({
    "matching_candidate", "wrong_candidate", "out_of_context_candidate",
    "candidate_absent"})
_DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
_CONTEXT_ID = re.compile(r"ctx_[0-9a-f]{64}\Z")
_NONCE = re.compile(r"[0-9a-f]{64}\Z")
_APPLICABILITY = frozenset({"apply", "reject", "uncertain", "none"})
_REASONS = frozenset({"matching_context", "context_conflict",
    "insufficient_context", "candidate_absent", "other"})
_RELATION_TEXT = re.compile(
    r"output = (-?[0-9]+) \* input ([+-]) ([0-9]+)\Z")
_ACTIONABILITY_IMPLEMENTATION_ROOTS = (
    "scripts/preflight_resident_strategy_inclusion_pair.py",
    "scripts/run_actionability_diagnostic_packet.py",
    "sentientos/codex_task_authority_admission.py",
    "sentientos/developmental_history_intervention_experiment.py",
    "sentientos/developmental_model_replacement_experiment.py",
    "sentientos/governed_local_model_invocation.py",
    "sentientos/local_model_authority.py",
    "sentientos/cognition_retrieval.py",
    "sentientos/local_model.py",
    "sentientos/objective_task_family_registry.py",
    "sentientos/resident_developmental_cognition.py",
    "sentientos/resident_developmental_writeback.py",
    "sentientos/rootless_experimental_ollama_epistemic_session.py",
    "sentientos/runtime_admission.py",
    "sentientos/world_state_board.py",
    "work/actionability_diagnostic_scoring.py",
    "work/actionability_context_disaggregated_audit.py",
    "work/actionability_packet_runner.py",
    "work/executable_developmental_candidate.py",
    "work/historical_examples_intervention.py",
    "work/ollama_identity_migration.py",
    "work/strategy_inclusion_intervention.py",
    "work/strategy_preflight_publication.py",
)
_ACTIONABILITY_SOURCE_ARCHIVE_MAX_BYTES = 2_750_000
_ACTIONABILITY_SOURCE_UNCOMPRESSED_MAX_BYTES = 16_000_000
_ACTIONABILITY_SOURCE_FILE_MAX_COUNT = 512
_ACTIONABILITY_SOURCE_SCOPE = (
    "static_repository_local_import_closure_of_actionability_path_roots")


class ActionabilityScoringError(ValueError):
    """Invalid diagnostic response or evaluator binding."""


class ActionabilityGovernedModelInvoker:
    """Bind a packet to one governed local invoker and its private receipts.

    Unlike a resident-serving invocation, this diagnostic path may have no
    serving-session linkage in its frozen request.  It still requires an exact
    packet request, the packet's model identity, one durable governed receipt,
    and a private runtime receipt store for every condition.
    """

    actionability_receipt_mode = "rootless_governed_local_v1"

    def __init__(self, *, invoker: Any, runtime_root: Path,
            active_model_identity: Mapping[str, Any],
            expected_requests: Sequence[Mapping[str, Any]]) -> None:
        if (not callable(getattr(invoker, "build_request", None))
                or not callable(getattr(invoker, "invoke", None))
                or not isinstance(active_model_identity, Mapping)
                or not active_model_identity
                or not isinstance(expected_requests, Sequence)
                or isinstance(expected_requests, (str, bytes))
                or not expected_requests
                or any(not isinstance(row, Mapping)
                    for row in expected_requests)):
            raise ActionabilityScoringError(
                "actionability_governed_invoker_invalid")
        root = Path(runtime_root)
        if root.is_symlink() or not root.is_dir():
            raise ActionabilityScoringError(
                "actionability_governed_invoker_receipt_root_invalid")
        try:
            if root.stat().st_mode & 0o077:
                raise ActionabilityScoringError(
                    "actionability_governed_invoker_receipt_root_not_private")
        except OSError as exc:
            raise ActionabilityScoringError(
                "actionability_governed_invoker_receipt_root_invalid") from exc
        requests = {row.get("request_digest"): dict(row)
            for row in expected_requests}
        if (len(requests) != len(expected_requests)
                or any(not isinstance(key, str)
                    or not re.fullmatch(r"[0-9a-f]{64}", key)
                    for key in requests)):
            raise ActionabilityScoringError(
                "actionability_governed_invoker_request_set_invalid")
        self._invoker = invoker
        self._runtime_root = root.resolve(strict=True)
        self._identity = dict(active_model_identity)
        self._requests = requests
        self._invoked: set[str] = set()

    def build_request(self, **kwargs: Any) -> Any:
        return self._invoker.build_request(**kwargs)

    def invoke(self, request: Any, **kwargs: Any) -> Any:
        serialize = getattr(request, "to_receipt_request_dict", None)
        payload = serialize() if callable(serialize) else None
        digest = (payload.get("request_digest")
            if isinstance(payload, Mapping) else None)
        if (not isinstance(digest, str) or digest not in self._requests
                or dict(payload) != self._requests[digest]
                or digest in self._invoked
                or len(self._invoked) >= len(self._requests)
                or payload.get("active_model_identity") != self._identity
                or kwargs.get("persist", True) is not True
                or kwargs.get("include_output_in_receipt") is not True):
            raise ActionabilityScoringError(
                "actionability_governed_invoker_request_out_of_scope")
        self._invoked.add(digest)
        return self._invoker.invoke(request, **kwargs)

    def verify_persisted_invocation_receipt(self, receipt_id: str,
            receipt_digest: str, *, expected_request_id: str,
            expected_request_digest: str,
            expected_active_model_identity: Mapping[str, Any],
            **_unused_session_binding: Any) -> Mapping[str, Any]:
        if (not isinstance(receipt_id, str)
                or re.fullmatch(r"lmrec-[0-9a-f]{24}", receipt_id) is None
                or not isinstance(receipt_digest, str)
                or not isinstance(expected_request_id, str)
                or not isinstance(expected_request_digest, str)
                or not isinstance(expected_active_model_identity, Mapping)
                or dict(expected_active_model_identity) != self._identity):
            raise ActionabilityScoringError(
                "actionability_governed_invoker_receipt_binding_invalid")
        path = self._runtime_root / "receipts" / f"{receipt_id}.json"
        if path.is_symlink() or not path.is_file():
            raise ActionabilityScoringError(
                "actionability_governed_invoker_receipt_missing")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ActionabilityScoringError(
                "actionability_governed_invoker_receipt_invalid") from exc
        valid, _reasons = validate_receipt(payload)
        request = payload.get("request") if isinstance(payload, Mapping) else None
        if (not valid or payload.get("receipt_id") != receipt_id
                or payload.get("receipt_digest") != receipt_digest
                or payload.get("status") != "admitted_completed"
                or not isinstance(request, Mapping)
                or request.get("request_id") != expected_request_id
                or request.get("request_digest") != expected_request_digest
                or request.get("active_model_identity") != self._identity
                or request.get("request_digest") not in self._requests
                or dict(request) != self._requests[request["request_digest"]]
                or not isinstance(payload.get("output_text"), str)):
            raise ActionabilityScoringError(
                "actionability_governed_invoker_receipt_mismatch")
        return dict(payload)


def _actionability_receipt_verification_kwargs(*, request_payload: Mapping[str, Any],
        invoker: Any) -> dict[str, Any]:
    if (not isinstance(request_payload, Mapping)
            or not isinstance(request_payload.get("request_id"), str)
            or not isinstance(request_payload.get("request_digest"), str)
            or not isinstance(request_payload.get("active_model_identity"), Mapping)):
        raise ActionabilityScoringError(
            "actionability_invocation_request_receipt_binding_invalid")
    result: dict[str, Any] = {
        "expected_request_id": request_payload["request_id"],
        "expected_request_digest": request_payload["request_digest"],
        "expected_active_model_identity": request_payload[
            "active_model_identity"],
    }
    linkage = request_payload.get("linkage")
    serving = (linkage.get("resident_cognitive_serving")
        if isinstance(linkage, Mapping) else None)
    if serving is not None:
        if (not isinstance(serving, Mapping)
                or not isinstance(serving.get("session_id"), str)
                or not isinstance(serving.get("model_serving_admission_ref"), str)
                or not isinstance(serving.get(
                    "activation_state_semantic_digest"), str)):
            raise ActionabilityScoringError(
                "actionability_condition_serving_binding_invalid")
        result.update({
            "expected_session_id": serving["session_id"],
            "expected_session_binding": {
                "model_serving_admission_ref": serving[
                    "model_serving_admission_ref"],
                "activation_state_semantic_digest": serving[
                    "activation_state_semantic_digest"]},
            "expected_session_receipt_id": serving.get(
                "session_receipt_id"),
            "expected_session_receipt_digest": serving.get(
                "session_receipt_semantic_digest"),
        })
    elif getattr(invoker, "actionability_receipt_mode", None) != (
            "rootless_governed_local_v1"):
        raise ActionabilityScoringError(
            "actionability_condition_serving_binding_missing")
    return result


def _fit_bound_actionability_source_rows(rows: Any,
        source_record_bindings: Any) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Fit one task-bound affine relation and a collision-checked false control.

    This path is deliberately narrower than generic family retrieval: all source
    records must share the already-verified task family and one stable recurrence
    context. Distinct task digests within that context are allowed and bound into
    the resulting control source digest; every feedback digest must occur in the
    complete row set.
    """
    if (not isinstance(rows, (list, tuple)) or len(rows) < 3
            or any(not isinstance(row, Mapping) for row in rows)
            or not isinstance(source_record_bindings, (list, tuple))
            or not source_record_bindings
            or any(not isinstance(binding, Mapping)
                for binding in source_record_bindings)):
        return None
    task_digest_values = [binding.get("source_task_digest")
        for binding in source_record_bindings]
    context_values = [binding.get("source_recurrence_context_id")
        for binding in source_record_bindings]
    feedback_digest_values = [binding.get("source_feedback_digest")
        for binding in source_record_bindings]
    row_feedback_digest_values = [row.get("source_feedback_digest")
        for row in rows]
    if (any(not isinstance(item, str) or _DIGEST.fullmatch(item) is None
                for item in task_digest_values)
            or any(not isinstance(item, str)
                or _CONTEXT_ID.fullmatch(item) is None
                for item in context_values)
            or any(not isinstance(item, str) or _DIGEST.fullmatch(item) is None
                for item in feedback_digest_values + row_feedback_digest_values)):
        return None
    task_digests = set(task_digest_values)
    contexts = set(context_values)
    feedback_digests = set(feedback_digest_values)
    row_feedback_digests = set(row_feedback_digest_values)
    if (not task_digests
            or len(contexts) != 1
            or any(binding.get("source_recurrence_context_status") != "stable"
                for binding in source_record_bindings)
            or not feedback_digests or feedback_digests != row_feedback_digests):
        return None
    support: list[tuple[int, int]] = []
    seen_inputs: set[int] = set()
    for row in rows:
        x, y = row.get("probe_input"), row.get("observed_answer")
        if (type(x) is not int or type(y) is not int
                or row.get("evaluator_correct") is not True
                or row.get("abstained") is not False
                or x in seen_inputs):
            return None
        seen_inputs.add(x)
        support.append((x, y))
    if len(seen_inputs) < 3:
        return None
    x0, y0 = support[0]
    x1, y1 = next(((x, y) for x, y in support[1:] if x != x0), (None, None))
    if x1 is None:
        return None
    slope = Fraction(y1 - y0, x1 - x0)
    intercept = Fraction(y0) - slope * x0
    if (slope.denominator != 1 or intercept.denominator != 1
            or any(slope * x + intercept != y for x, y in support)):
        return None
    hypothesis = {"multiplier": slope.numerator,
        "offset": intercept.numerator,
        "support_input_range": [min(seen_inputs), max(seen_inputs)]}
    offset = hypothesis["offset"]
    control = None
    for control_offset in (offset + 1, offset - 1):
        if len(str(control_offset)) != len(str(offset)):
            continue
        candidate = {"multiplier": hypothesis["multiplier"],
            "offset": control_offset,
            "support_input_range": list(hypothesis["support_input_range"])}
        if any(candidate["multiplier"] * row["probe_input"]
                + candidate["offset"] == row["observed_answer"]
                for row in rows):
            continue
        control = candidate
        break
    return (hypothesis, control) if control is not None else None


def _is_repository_local_module_name(value: str) -> bool:
    return (value == "sentientos" or value.startswith("sentientos.")
        or value == "work" or value.startswith("work."))


def capture_actionability_implementation_source() -> dict[str, Any]:
    """Capture the static repository-local import closure of the experiment path."""
    repository_root = Path(__file__).resolve().parents[1]
    source_map = _actionability_source_closure(repository_root)
    entries: list[dict[str, Any]] = []
    for relative_path, payload in sorted(source_map.items()):
        entries.append({"path": relative_path, "byte_count": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest()})
    archive_buffer = io.BytesIO()
    with zipfile.ZipFile(archive_buffer, "w",
            compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for relative_path, payload in sorted(source_map.items()):
            info = zipfile.ZipInfo(relative_path, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100600 << 16
            archive.writestr(info, payload, compress_type=zipfile.ZIP_DEFLATED,
                compresslevel=9)
    archive_bytes = archive_buffer.getvalue()
    if len(archive_bytes) > _ACTIONABILITY_SOURCE_ARCHIVE_MAX_BYTES:
        raise ActionabilityScoringError(
            "actionability_implementation_source_archive_over_bound")
    semantic = {
        "schema_version": "sentientos.actionability_implementation_source_bundle:v2",
        "source_scope": _ACTIONABILITY_SOURCE_SCOPE,
        "python_runtime": {
            "implementation": sys.implementation.name,
            "version_info": list(sys.version_info[:5]),
            "cache_tag": sys.implementation.cache_tag,
        },
        "files": entries,
        "archive_byte_count": len(archive_bytes),
        "archive_sha256": hashlib.sha256(archive_bytes).hexdigest(),
        "archive_base64": base64.b64encode(archive_bytes).decode("ascii"),
    }
    return {**semantic, "bundle_digest": _digest(semantic)}


def _resolve_local_python_module(repository_root: Path, module_name: str
        ) -> str | None:
    if (not isinstance(module_name, str)
            or not _is_repository_local_module_name(module_name)):
        return None
    path_parts = module_name.split(".")
    if any(part in {"", ".", ".."} for part in path_parts):
        return None
    module_path = repository_root.joinpath(*path_parts).with_suffix(".py")
    package_path = repository_root.joinpath(*path_parts, "__init__.py")
    if module_path.is_file():
        return module_path.relative_to(repository_root).as_posix()
    if package_path.is_file():
        return package_path.relative_to(repository_root).as_posix()
    return None


def _module_name_from_repo_path(relative_path: str) -> str | None:
    path = Path(relative_path)
    if not path.parts or path.parts[0] not in {"sentientos", "work"}:
        return None
    if path.name == "__init__.py":
        parts = path.parts[:-1]
    else:
        parts = (*path.parts[:-1], path.stem)
    return ".".join(parts) if parts else None


def _local_import_names(tree: ast.AST, relative_path: str) -> set[str]:
    module_name = _module_name_from_repo_path(relative_path)
    module_parts = module_name.split(".") if module_name else []
    current_package = (module_parts if relative_path.endswith("/__init__.py")
        else module_parts[:-1])
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names
                if _is_repository_local_module_name(alias.name))
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = list(current_package)
                for _ in range(node.level - 1):
                    if base:
                        base.pop()
                if node.module:
                    base.extend(node.module.split("."))
                base_name = ".".join(base)
            else:
                base_name = node.module or ""
            if _is_repository_local_module_name(base_name):
                names.add(base_name)
                for alias in node.names:
                    if alias.name != "*":
                        names.add(base_name + "." + alias.name)
        elif (isinstance(node, ast.Call) and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
                and (isinstance(node.func, ast.Name)
                    and node.func.id in {"__import__", "import_module"}
                    or isinstance(node.func, ast.Attribute)
                    and node.func.attr == "import_module")):
            name = node.args[0].value
            if _is_repository_local_module_name(name):
                names.add(name)
    return names


def _actionability_source_closure(repository_root: Path
        ) -> dict[str, bytes]:
    source_map: dict[str, bytes] = {}
    pending = list(_ACTIONABILITY_IMPLEMENTATION_ROOTS)
    while pending:
        relative_path = pending.pop()
        if relative_path in source_map:
            continue
        path = repository_root / relative_path
        if (Path(relative_path).is_absolute()
                or ".." in Path(relative_path).parts):
            raise ActionabilityScoringError(
                "actionability_implementation_source_path_invalid")
        cursor = path
        while cursor != repository_root:
            if cursor.is_symlink():
                raise ActionabilityScoringError(
                    "actionability_implementation_source_symlinked")
            cursor = cursor.parent
        try:
            resolved = path.resolve(strict=True)
            payload = path.read_bytes()
            tree = ast.parse(payload.decode("utf-8"))
        except (OSError, UnicodeError, SyntaxError) as exc:
            raise ActionabilityScoringError(
                "actionability_implementation_source_unavailable") from exc
        if repository_root not in resolved.parents or resolved != path:
            raise ActionabilityScoringError(
                "actionability_implementation_source_path_invalid")
        source_map[relative_path] = payload
        if (len(source_map) > _ACTIONABILITY_SOURCE_FILE_MAX_COUNT
                or sum(len(item) for item in source_map.values()) >
                    _ACTIONABILITY_SOURCE_UNCOMPRESSED_MAX_BYTES):
            raise ActionabilityScoringError(
                "actionability_implementation_source_closure_over_bound")
        for module_name in _local_import_names(tree, relative_path):
            dependency = _resolve_local_python_module(repository_root,
                module_name)
            if dependency is not None:
                pending.append(dependency)
                parent = Path(dependency).parent
                while parent.parts and parent.parts[0] in {"sentientos", "work"}:
                    init_relative = (parent / "__init__.py").as_posix()
                    init_path = repository_root / init_relative
                    if init_path.is_file() and init_relative not in source_map:
                        pending.append(init_relative)
                    parent = parent.parent
    return source_map


def verify_actionability_implementation_source_bundle(value: Mapping[str, Any], *,
        require_current_source: bool = False) -> None:
    """Verify captured bytes and optionally require the current source tree match."""
    expected_fields = {"schema_version", "source_scope", "python_runtime",
        "files", "archive_byte_count", "archive_sha256", "archive_base64",
        "bundle_digest"}
    if (not isinstance(value, Mapping) or set(value) != expected_fields
            or value.get("schema_version") !=
                "sentientos.actionability_implementation_source_bundle:v2"
            or value.get("source_scope") != _ACTIONABILITY_SOURCE_SCOPE
            or value.get("python_runtime") != {
                "implementation": sys.implementation.name,
                "version_info": list(sys.version_info[:5]),
                "cache_tag": sys.implementation.cache_tag}
            or not isinstance(value.get("files"), list)
            or not 1 <= len(value["files"])
                <= _ACTIONABILITY_SOURCE_FILE_MAX_COUNT
            or type(value.get("archive_byte_count")) is not int
            or not 0 < value["archive_byte_count"] <=
                _ACTIONABILITY_SOURCE_ARCHIVE_MAX_BYTES
            or not isinstance(value.get("archive_sha256"), str)
            or re.fullmatch(r"[0-9a-f]{64}", value["archive_sha256"]) is None
            or not isinstance(value.get("archive_base64"), str)
            or len(value.get("archive_base64", "")) >
                ((_ACTIONABILITY_SOURCE_ARCHIVE_MAX_BYTES + 2) // 3) * 4
            or not isinstance(value.get("bundle_digest"), str)
            or _DIGEST.fullmatch(value["bundle_digest"]) is None):
        raise ActionabilityScoringError(
            "actionability_implementation_source_bundle_invalid")
    semantic = {key: item for key, item in value.items()
        if key != "bundle_digest"}
    if value["bundle_digest"] != _digest(semantic):
        raise ActionabilityScoringError(
            "actionability_implementation_source_bundle_digest_invalid")
    try:
        archive_bytes = base64.b64decode(value["archive_base64"], validate=True)
    except (ValueError, TypeError) as exc:
        raise ActionabilityScoringError(
            "actionability_implementation_source_archive_invalid") from exc
    if (len(archive_bytes) != value["archive_byte_count"]
            or hashlib.sha256(archive_bytes).hexdigest() !=
                value["archive_sha256"]):
        raise ActionabilityScoringError(
            "actionability_implementation_source_archive_digest_invalid")
    normalized_entries: list[dict[str, Any]] = []
    if any(not isinstance(entry, Mapping)
            or set(entry) != {"path", "byte_count", "sha256"}
            or not isinstance(entry.get("path"), str)
            or type(entry.get("byte_count")) is not int
            or entry["byte_count"] < 0
            or not isinstance(entry.get("sha256"), str)
            or re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]) is None
            for entry in value["files"]):
        raise ActionabilityScoringError(
            "actionability_implementation_source_manifest_invalid")
    normalized_entries = [dict(entry) for entry in value["files"]]
    names = [entry["path"] for entry in normalized_entries]
    if (names != sorted(set(names))
            # Older frozen packets predate the rootless runner and its audit
            # wrapper. Keep their captured source bundles verifiable; new
            # captures still include these roots and bind their exact bytes.
            or not (set(_ACTIONABILITY_IMPLEMENTATION_ROOTS) - {
                "scripts/run_actionability_diagnostic_packet.py",
                "work/actionability_context_disaggregated_audit.py",
                "work/actionability_packet_runner.py"}).issubset(names)
            or any(Path(name).is_absolute() or ".." in Path(name).parts
                or not name.endswith(".py")
                or Path(name).parts[0] not in {
                    "scripts", "sentientos", "work"}
                for name in names)
            or sum(entry["byte_count"] for entry in normalized_entries) >
                _ACTIONABILITY_SOURCE_UNCOMPRESSED_MAX_BYTES):
        raise ActionabilityScoringError(
            "actionability_implementation_source_roster_invalid")
    try:
        with zipfile.ZipFile(io.BytesIO(archive_bytes), "r") as archive:
            archive_names = archive.namelist()
            if archive_names != names:
                raise ValueError("archive_roster_invalid")
            for entry in normalized_entries:
                if (archive.getinfo(entry["path"]).file_size !=
                        entry["byte_count"]):
                    raise ValueError("archive_file_size_invalid")
                payload = archive.read(entry["path"])
                if (len(payload) != entry["byte_count"]
                        or hashlib.sha256(payload).hexdigest() != entry["sha256"]):
                    raise ValueError("archive_file_digest_invalid")
    except (OSError, ValueError, zipfile.BadZipFile, KeyError) as exc:
        raise ActionabilityScoringError(
            "actionability_implementation_source_archive_invalid") from exc
    if require_current_source:
        current = capture_actionability_implementation_source()
        if current != dict(value):
            raise ActionabilityScoringError(
                "actionability_implementation_source_drift")


def derive_actionability_candidate_inputs(*, owner_pair_preview: Mapping[str, Any],
        out_of_context_owner_pair_preview: Mapping[str, Any],
        source_feedback_evidence: Mapping[str, Any]
        ) -> tuple[dict[str, Any], dict[str, Any]]:
    """Derive the four candidate inputs from two owner previews and live evidence.

    The source feedback rows are used only to derive and bind a plausible false
    control. They are not returned. Candidate strategies and recurrence IDs are
    taken from the owner's exact prompts and preview metadata.
    """
    if (not isinstance(owner_pair_preview, Mapping)
            or not isinstance(out_of_context_owner_pair_preview, Mapping)
            or not isinstance(source_feedback_evidence, Mapping)):
        raise ActionabilityScoringError(
            "actionability_candidate_input_preview_invalid")
    try:
        owner_context = json.loads(owner_pair_preview["included_prompt"],
            object_pairs_hook=_unique_object)
        out_context = json.loads(
            out_of_context_owner_pair_preview["included_prompt"],
            object_pairs_hook=_unique_object)
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ActionabilityScoringError(
            "actionability_candidate_input_prompt_invalid") from exc
    strategy_key = "task_family_accumulated_candidate_strategy"
    matching = owner_context.get(strategy_key) if isinstance(
        owner_context, Mapping) else None
    out_of_context = out_context.get(strategy_key) if isinstance(
        out_context, Mapping) else None
    task_family_id = owner_pair_preview.get("task_family_id")
    matching_digest = owner_pair_preview.get("strategy_digest")
    if (not isinstance(matching, Mapping)
            or not isinstance(out_of_context, Mapping)
            or not isinstance(task_family_id, str) or not task_family_id
            or not isinstance(matching_digest, str)
            or _DIGEST.fullmatch(matching_digest) is None):
        raise ActionabilityScoringError(
            "actionability_candidate_input_source_invalid")
    if (source_feedback_evidence.get("schema_version") !=
            "sentientos.owner_actionability_source_feedback:v1"):
        raise ActionabilityScoringError(
            "actionability_candidate_input_source_invalid")
    rows = source_feedback_evidence.get("rows")
    source_record_bindings = source_feedback_evidence.get(
        "source_record_bindings")
    if (not isinstance(rows, (list, tuple)) or len(rows) < 3
            or any(not isinstance(row, Mapping) for row in rows)
            or not isinstance(source_record_bindings, (list, tuple))):
        raise ActionabilityScoringError(
            "actionability_candidate_input_source_rows_invalid")
    fit = _fit_bound_actionability_source_rows(rows, source_record_bindings)
    if fit is None:
        raise ActionabilityScoringError(
            "actionability_candidate_input_task_bound_fit_unavailable:"
            "single_task_context_complete_rows_required")
    hypothesis, control = fit
    offset_term = (f"+ {control['offset']}" if control["offset"] >= 0
        else f"- {abs(control['offset'])}")
    wrong = deepcopy(dict(matching))
    wrong["relation"] = (
        f"output = {control['multiplier']} * input {offset_term}")
    evidence = wrong.get("descriptive_evidence")
    if not isinstance(evidence, Mapping):
        raise ActionabilityScoringError(
            "actionability_candidate_input_strategy_evidence_invalid")
    evidence = dict(evidence)
    control_digest = _digest(control)
    evidence["strategy_digest"] = _digest({
        "negative_control": control,
        "source_strategy_digest": matching_digest})
    wrong["descriptive_evidence"] = evidence
    source_rows = [dict(row) for row in rows if isinstance(row, Mapping)]
    if len(source_rows) != len(rows):
        raise ActionabilityScoringError(
            "actionability_candidate_input_source_rows_invalid")
    source_feedback_digests = sorted({
        row.get("source_feedback_digest") for row in source_rows})
    if (not source_feedback_digests
            or any(not isinstance(value, str)
                or _DIGEST.fullmatch(value) is None
                for value in source_feedback_digests)):
        raise ActionabilityScoringError(
            "actionability_candidate_input_feedback_digest_invalid")
    target_context = owner_pair_preview.get("target_recurrence_context_id")
    out_context_id = out_of_context_owner_pair_preview.get(
        "recurrence_context_id")
    owner_preview_digest = owner_pair_preview.get("pair_preview_digest")
    out_preview_digest = out_of_context_owner_pair_preview.get(
        "pair_preview_digest")
    history_set_digest = owner_pair_preview.get("history_set_digest")
    out_history_set_digest = out_of_context_owner_pair_preview.get(
        "history_set_digest")
    out_strategy_digest = out_of_context_owner_pair_preview.get("strategy_digest")
    if (not isinstance(target_context, str)
            or _CONTEXT_ID.fullmatch(target_context) is None
            or not isinstance(out_context_id, str)
            or _CONTEXT_ID.fullmatch(out_context_id) is None
            or target_context == out_context_id
            or not isinstance(owner_preview_digest, str)
            or _DIGEST.fullmatch(owner_preview_digest) is None
            or not isinstance(out_preview_digest, str)
            or _DIGEST.fullmatch(out_preview_digest) is None
            or not isinstance(history_set_digest, str)
            or _DIGEST.fullmatch(history_set_digest) is None
            or not isinstance(out_history_set_digest, str)
            or _DIGEST.fullmatch(out_history_set_digest) is None
            or not isinstance(out_strategy_digest, str)
            or _DIGEST.fullmatch(out_strategy_digest) is None):
        raise ActionabilityScoringError(
            "actionability_candidate_input_context_binding_invalid")
    source_task_digests = sorted({binding["source_task_digest"]
        for binding in source_record_bindings})
    task_digest_binding = ({"source_task_digest": source_task_digests[0]}
        if len(source_task_digests) == 1 else
        {"source_task_digests": source_task_digests})
    wrong_source_digest = _digest({
        "history_set_digest": history_set_digest,
        "source_feedback_rows_digest": _digest(source_rows),
        "source_feedback_digests": source_feedback_digests,
        **task_digest_binding,
        "matching_strategy_digest": matching_digest,
        "negative_control_digest": control_digest})
    candidates = {
        "matching_candidate": dict(matching),
        "wrong_candidate": wrong,
        "out_of_context_candidate": dict(out_of_context),
        "candidate_absent": None,
    }
    bindings = {
        "matching_candidate": {
            "target_recurrence_context_id": target_context,
            "candidate_context_id": target_context,
            "candidate_digest": matching_digest,
            "candidate_source_digest": _digest({
                "matching_owner_preview": owner_preview_digest}),
            "candidate_provenance": "verified_source_feedback_candidate"},
        "wrong_candidate": {
            "target_recurrence_context_id": target_context,
            "candidate_context_id": target_context,
            "candidate_digest": evidence["strategy_digest"],
            "candidate_source_digest": wrong_source_digest,
            "candidate_provenance": "registered_affine_negative_control"},
        "out_of_context_candidate": {
            "target_recurrence_context_id": target_context,
            "candidate_context_id": out_context_id,
            "candidate_digest": out_strategy_digest,
            "candidate_source_digest": _digest({
                "owner_pair_preview_digest": out_preview_digest,
                "strategy_digest": out_strategy_digest,
                "recurrence_context_id": out_context_id,
                "history_set_digest": out_history_set_digest}),
            "candidate_provenance": "verified_source_feedback_candidate"},
        "candidate_absent": {
            "target_recurrence_context_id": target_context,
            "candidate_context_id": None,
            "candidate_digest": None,
            "candidate_source_digest": None,
            "candidate_provenance": None},
    }
    return candidates, bindings


def prepare_actionability_candidate_previews(*, owner_pair_preview: Mapping[str, Any],
        out_of_context_owner_pair_preview: Mapping[str, Any],
        wrong_candidate_source_feedback_evidence: Mapping[str, Any],
        condition_candidates: Mapping[str, Mapping[str, Any] | None],
        condition_bindings: Mapping[str, Mapping[str, Any]],
        request_builder: Any) -> dict[str, Any]:
    """Compose four diagnostic prompts from an exact resident-owner pair preview.

    This CPU-only step changes only the candidate projection in the owner-built
    prompt context. It returns receipt-shaped requests for later review and
    does not invoke a model, mutate resident history, or qualify a lesson.
    Candidate source/control artifacts must be independently verified by the
    caller before this function is used.
    """
    expected_conditions = {
        "matching_candidate", "wrong_candidate",
        "out_of_context_candidate", "candidate_absent"}
    if (not isinstance(owner_pair_preview, Mapping)
            or owner_pair_preview.get("schema_version") !=
                "sentientos.objective_strategy_inclusion_prompt_pair_preview:v3"
            or owner_pair_preview.get("inference_performed") is not False
            or owner_pair_preview.get("learning_established") is not False
            or owner_pair_preview.get("authority") is not False
            or owner_pair_preview.get(
                "prompt_pair_owner_composition_verified") is not True
            or owner_pair_preview.get("recurrence_context_status") != "stable"
            or owner_pair_preview.get("recurrence_context_id") !=
                owner_pair_preview.get("target_recurrence_context_id")
            or not isinstance(out_of_context_owner_pair_preview, Mapping)
            or out_of_context_owner_pair_preview.get("schema_version") !=
                "sentientos.objective_strategy_inclusion_prompt_pair_preview:v3"
            or out_of_context_owner_pair_preview.get(
                "prompt_pair_owner_composition_verified") is not True
            or out_of_context_owner_pair_preview.get("inference_performed") is not False
            or out_of_context_owner_pair_preview.get("learning_established") is not False
            or out_of_context_owner_pair_preview.get("authority") is not False
            or out_of_context_owner_pair_preview.get(
                "recurrence_context_status") != "stable"
            or not isinstance(out_of_context_owner_pair_preview.get(
                "recurrence_context_id"), str)
            or owner_pair_preview.get("response_schema_version") !=
                "sentientos.integer_prediction_response_actionability_diagnostic:v4"
            or not isinstance(owner_pair_preview.get(
                "target_recurrence_context_id"), str)
            or _CONTEXT_ID.fullmatch(owner_pair_preview[
                "target_recurrence_context_id"]) is None
            or not callable(request_builder)
            or not isinstance(condition_candidates, Mapping)
            or not isinstance(condition_bindings, Mapping)
            or set(condition_candidates) != expected_conditions
            or set(condition_bindings) != expected_conditions):
        raise ActionabilityScoringError(
            "actionability_owner_preview_binding_invalid")
    request_semantics = owner_pair_preview.get("request_semantics_by_arm")
    if not isinstance(request_semantics, Mapping):
        raise ActionabilityScoringError(
            "actionability_owner_request_semantics_missing")
    included_semantic = request_semantics.get("strategy_included")
    omitted_semantic = request_semantics.get("strategy_omitted")
    if (not isinstance(included_semantic, Mapping)
            or not isinstance(omitted_semantic, Mapping)
            or not isinstance(included_semantic.get("upstream_evidence"), Mapping)
            or not isinstance(included_semantic.get("linkage"), Mapping)
            or not isinstance(included_semantic.get("budget"), Mapping)
            or not isinstance(omitted_semantic.get("upstream_evidence"), Mapping)
            or not isinstance(omitted_semantic.get("linkage"), Mapping)
            or not isinstance(omitted_semantic.get("budget"), Mapping)):
        raise ActionabilityScoringError(
            "actionability_owner_request_semantics_invalid")
    task_digest = owner_pair_preview.get("task_digest")
    task_family_id = owner_pair_preview.get("task_family_id")
    target_model = owner_pair_preview.get("target_model_identity_digest")
    pair_digest = owner_pair_preview.get("pair_preview_digest")
    out_context_id = out_of_context_owner_pair_preview.get(
        "recurrence_context_id")
    out_context_strategy = out_of_context_owner_pair_preview.get(
        "strategy_digest")
    out_context_evidence = out_of_context_owner_pair_preview.get(
        "strategy_evidence_summary")
    out_context_pair_digest = out_of_context_owner_pair_preview.get(
        "pair_preview_digest")
    if (not isinstance(task_digest, str) or _DIGEST.fullmatch(task_digest) is None
            or not isinstance(task_family_id, str) or not task_family_id
            or not isinstance(target_model, str) or _DIGEST.fullmatch(target_model) is None
            or not isinstance(pair_digest, str) or _DIGEST.fullmatch(pair_digest) is None):
        raise ActionabilityScoringError(
            "actionability_owner_pair_identity_invalid")
    if (not isinstance(out_context_id, str)
            or _CONTEXT_ID.fullmatch(out_context_id) is None
            or out_context_id == owner_pair_preview.get("target_recurrence_context_id")
            or out_of_context_owner_pair_preview.get("task_family_id") != task_family_id
            or out_of_context_owner_pair_preview.get(
                "target_model_identity_digest") != target_model
            or out_of_context_owner_pair_preview.get("snapshot_id") !=
                owner_pair_preview.get("snapshot_id")
            or out_of_context_owner_pair_preview.get("snapshot_digest") !=
                owner_pair_preview.get("snapshot_digest")
            or not isinstance(out_context_pair_digest, str)
            or _DIGEST.fullmatch(out_context_pair_digest) is None
            or not isinstance(out_context_strategy, str)
            or _DIGEST.fullmatch(out_context_strategy) is None
            or not isinstance(out_context_evidence, Mapping)
            or out_context_evidence.get("strategy_digest") != out_context_strategy
            or out_context_strategy == owner_pair_preview.get("strategy_digest")
            or out_context_evidence.get("supporting_evidence_regime") !=
                "verified_source_evaluator_feedback"
            or out_context_evidence.get("relation_withheld") is not True
            or out_context_evidence.get("supporting_answer_values_withheld") is not True):
        raise ActionabilityScoringError(
            "actionability_out_of_context_owner_preview_invalid")

    history_set_digest = owner_pair_preview.get("history_set_digest")
    out_history_set_digest = out_of_context_owner_pair_preview.get(
        "history_set_digest")
    if (not isinstance(history_set_digest, str)
            or _DIGEST.fullmatch(history_set_digest) is None
            or not isinstance(out_history_set_digest, str)
            or _DIGEST.fullmatch(out_history_set_digest) is None
            or not isinstance(wrong_candidate_source_feedback_evidence, Mapping)
            or wrong_candidate_source_feedback_evidence.get("schema_version") !=
                "sentientos.owner_actionability_source_feedback:v1"):
        raise ActionabilityScoringError(
            "actionability_negative_control_source_evidence_invalid")
    raw_source_rows = wrong_candidate_source_feedback_evidence.get("rows")
    source_record_bindings = wrong_candidate_source_feedback_evidence.get(
        "source_record_bindings")
    if (not isinstance(raw_source_rows, (list, tuple)) or len(raw_source_rows) < 3
            or any(not isinstance(row, Mapping) for row in raw_source_rows)
            or not isinstance(source_record_bindings, (list, tuple))
            or not source_record_bindings
            or any(not isinstance(binding, Mapping)
                for binding in source_record_bindings)):
        raise ActionabilityScoringError(
            "actionability_negative_control_source_evidence_invalid")
    matching_for_control = condition_candidates.get("matching_candidate")
    if not isinstance(matching_for_control, Mapping):
        raise ActionabilityScoringError(
            "actionability_matching_candidate_not_owner_bound")
    source_rows = [dict(row) for row in raw_source_rows]
    source_task_digests = sorted({binding.get("source_task_digest")
        for binding in source_record_bindings})
    owner_record_ids = owner_pair_preview.get("history_record_ids")
    owner_record_digests = owner_pair_preview.get("history_record_digests")
    if (not isinstance(owner_record_ids, (list, tuple))
            or not isinstance(owner_record_digests, (list, tuple))
            or len(owner_record_ids) != len(owner_record_digests)
            or not owner_record_ids):
        raise ActionabilityScoringError(
            "actionability_negative_control_owner_record_set_invalid")
    owner_records = dict(zip(owner_record_ids, owner_record_digests))
    source_row_digests = {row.get("source_feedback_digest") for row in source_rows}
    if (not source_row_digests
            or any(not isinstance(value, str) or _DIGEST.fullmatch(value) is None
                for value in source_row_digests)
            or not owner_records
            or any(owner_records.get(binding.get("record_id")) !=
                binding.get("record_digest")
                or binding.get("source_feedback_digest") not in source_row_digests
                or binding.get("task_family_id") != task_family_id
                or binding.get("source_recurrence_context_id") !=
                    owner_pair_preview.get("target_recurrence_context_id")
                or binding.get("source_recurrence_context_status") != "stable"
                for binding in source_record_bindings)):
        raise ActionabilityScoringError(
            "actionability_negative_control_source_record_binding_invalid")
    if (not source_task_digests
            or any(not isinstance(value, str)
                or _DIGEST.fullmatch(value) is None
                for value in source_task_digests)):
        raise ActionabilityScoringError(
            "actionability_negative_control_source_task_binding_invalid")
    fit = _fit_bound_actionability_source_rows(
        source_rows, source_record_bindings)
    if fit is None:
        raise ActionabilityScoringError(
            "actionability_negative_control_derivation_failed")
    hypothesis, control = fit
    matching_relation = _RELATION_TEXT.fullmatch(
        matching_for_control.get("relation", ""))
    if (matching_relation is None
            or int(matching_relation.group(1)) != hypothesis["multiplier"]
            or (int(matching_relation.group(3))
                * (1 if matching_relation.group(2) == "+" else -1))
                != hypothesis["offset"]):
        raise ActionabilityScoringError(
            "actionability_negative_control_source_rule_mismatch")
    control_digest = _digest(control)
    source_feedback_rows_digest = _digest(source_rows)
    task_digests = {binding["source_task_digest"]
        for binding in source_record_bindings}
    task_digest_binding = (
        {"source_task_digest": next(iter(task_digests))}
        if len(task_digests) == 1 else
        {"source_task_digests": sorted(task_digests)})
    expected_wrong_source_digest = _digest({
        "history_set_digest": history_set_digest,
        "source_feedback_rows_digest": source_feedback_rows_digest,
        "source_feedback_digests": sorted(source_row_digests),
        **task_digest_binding,
        "matching_strategy_digest": owner_pair_preview.get("strategy_digest"),
        "negative_control_digest": control_digest})

    included_prompt = owner_pair_preview.get("included_prompt")
    omitted_prompt = owner_pair_preview.get("omitted_prompt")
    out_context_prompt = out_of_context_owner_pair_preview.get("included_prompt")
    if not isinstance(included_prompt, str) or not isinstance(omitted_prompt, str):
        raise ActionabilityScoringError(
            "actionability_owner_prompt_context_missing")
    if not isinstance(out_context_prompt, str):
        raise ActionabilityScoringError(
            "actionability_out_of_context_owner_prompt_missing")
    try:
        included_context = json.loads(included_prompt, object_pairs_hook=_unique_object)
        omitted_context = json.loads(omitted_prompt, object_pairs_hook=_unique_object)
        out_context_prompt_value = json.loads(out_context_prompt,
            object_pairs_hook=_unique_object)
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ActionabilityScoringError(
            "actionability_owner_prompt_context_invalid") from exc
    strategy_key = "task_family_accumulated_candidate_strategy"
    matching = condition_candidates.get("matching_candidate")
    out_context_candidate = condition_candidates.get("out_of_context_candidate")
    matching_evidence = (matching.get("descriptive_evidence")
        if isinstance(matching, Mapping) else None)
    if (not isinstance(included_context, dict)
            or not isinstance(omitted_context, dict)
            or not isinstance(matching, Mapping)
            or not isinstance(out_context_prompt_value, Mapping)
            or not isinstance(out_context_candidate, Mapping)
            or out_context_prompt_value.get(strategy_key)
                != dict(out_context_candidate)
            or not isinstance(matching_evidence, Mapping)
            or included_context.get(strategy_key) != dict(matching)
            or not isinstance(owner_pair_preview.get("strategy_digest"), str)
            or matching_evidence.get("strategy_digest")
                != owner_pair_preview.get("strategy_digest")
            or strategy_key in omitted_context):
        raise ActionabilityScoringError(
            "actionability_out_of_context_owner_candidate_mismatch")
    reduced = dict(included_context)
    reduced.pop(strategy_key, None)
    if reduced != omitted_context:
        raise ActionabilityScoringError(
            "actionability_owner_pair_not_candidate_only")

    context_by_condition: dict[str, str] = {}
    target_context_ids: set[str] = set()
    target_probe_digests: set[str] = set()
    prepared: dict[str, Any] = {}
    for condition in sorted(expected_conditions):
        binding = condition_bindings.get(condition)
        candidate = condition_candidates.get(condition)
        if (not isinstance(binding, Mapping)
                or set(binding) != {"target_recurrence_context_id",
                    "candidate_context_id", "candidate_digest",
                    "candidate_source_digest", "candidate_provenance"}
                or not isinstance(binding.get("target_recurrence_context_id"), str)
                or _CONTEXT_ID.fullmatch(binding["target_recurrence_context_id"]) is None):
            raise ActionabilityScoringError(
                "actionability_condition_binding_invalid")
        target_context = binding["target_recurrence_context_id"]
        if target_context != owner_pair_preview["target_recurrence_context_id"]:
            raise ActionabilityScoringError(
                "actionability_target_context_mismatch")
        target_context_ids.add(target_context)
        if condition == "candidate_absent":
            if candidate is not None or any(binding.get(key) is not None for key in (
                    "candidate_context_id", "candidate_digest",
                    "candidate_source_digest", "candidate_provenance")):
                raise ActionabilityScoringError(
                    "actionability_absent_preview_binding_invalid")
            context = dict(omitted_context)
        else:
            if (not isinstance(candidate, Mapping)
                    or candidate.get("task_family_id") != task_family_id
                    or "source_recurrence_context" in candidate
                    or not isinstance(binding.get("candidate_context_id"), str)
                    or _CONTEXT_ID.fullmatch(binding["candidate_context_id"]) is None
                    or not isinstance(binding.get("candidate_digest"), str)
                    or _DIGEST.fullmatch(binding["candidate_digest"]) is None
                    or not isinstance(binding.get("candidate_source_digest"), str)
                    or _DIGEST.fullmatch(binding["candidate_source_digest"]) is None
            or not isinstance(candidate.get("descriptive_evidence"), Mapping)
            or candidate["descriptive_evidence"].get(
                "strategy_digest") != binding["candidate_digest"]):
                raise ActionabilityScoringError(
                    "actionability_candidate_preview_binding_invalid")
            if condition == "matching_candidate":
                if (dict(candidate) != dict(matching)
                        or binding["candidate_context_id"] != target_context
                        or binding["candidate_provenance"] !=
                            "verified_source_feedback_candidate"):
                    raise ActionabilityScoringError(
                        "actionability_matching_preview_invalid")
            elif condition == "wrong_candidate":
                relation = candidate.get("relation")
                base_relation = matching.get("relation")
                relation_match = (_RELATION_TEXT.fullmatch(relation)
                    if isinstance(relation, str) else None)
                base_match = (_RELATION_TEXT.fullmatch(base_relation)
                    if isinstance(base_relation, str) else None)
                relation_offset = (int(relation_match.group(3))
                    * (1 if relation_match.group(2) == "+" else -1)
                    if relation_match is not None else None)
                base_offset = (int(base_match.group(3))
                    * (1 if base_match.group(2) == "+" else -1)
                    if base_match is not None else None)
                if (binding["candidate_context_id"] != target_context
                        or binding["candidate_provenance"] !=
                            "registered_affine_negative_control"
                        or candidate.get("descriptive_evidence", {}).get(
                            "strategy_digest") != _digest({
                                "negative_control": control,
                                "source_strategy_digest": owner_pair_preview.get(
                                    "strategy_digest")})
                        or binding.get("candidate_source_digest") !=
                            expected_wrong_source_digest
                        or relation_match is None or base_match is None
                        or relation_match.group(1) != base_match.group(1)
                        or abs(relation_offset - base_offset) != 1
                        or len(str(relation_offset)) != len(str(base_offset))
                        or candidate.get("scope") != matching.get("scope")):
                    raise ActionabilityScoringError(
                        "actionability_wrong_preview_invalid")
            else:
                expected_out_context_source_digest = _digest({
                    "owner_pair_preview_digest": out_context_pair_digest,
                    "strategy_digest": out_context_strategy,
                    "recurrence_context_id": out_context_id,
                    "history_set_digest": out_history_set_digest})
                if (binding["candidate_context_id"] == target_context
                        or binding["candidate_provenance"] !=
                            "verified_source_feedback_candidate"):
                    raise ActionabilityScoringError(
                        "actionability_out_of_context_preview_invalid")
                if (binding["candidate_context_id"] != out_context_id
                        or candidate.get("descriptive_evidence", {}).get(
                            "strategy_digest") != out_context_strategy
                        or binding.get("candidate_source_digest") !=
                            expected_out_context_source_digest):
                    raise ActionabilityScoringError(
                        "actionability_out_of_context_owner_binding_mismatch")
            context = dict(included_context)
            diagnostic_candidate = dict(candidate)
            # Candidate projections normally omit their source recurrence
            # identity. For this diagnostic, expose the owner-verified source
            # context inside the single candidate field so the model can make
            # an evidence-based applicability decision. This metadata is
            # preview-only and is not written back as retained knowledge.
            diagnostic_candidate["source_recurrence_context"] = {
                "recurrence_context_id": binding["candidate_context_id"],
                "recurrence_context_status": "stable"}
            context[strategy_key] = diagnostic_candidate
        base_semantic = (omitted_semantic if condition == "candidate_absent"
            else included_semantic)
        context_by_condition[condition] = _digest(context)
        prompt = json.dumps(context, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False)
        prompt_semantic_digest = _digest({"prompt": prompt})
        upstream = dict(base_semantic["upstream_evidence"])
        base_family_projection = upstream.get(
            "task_family_history_prompt_projection")
        upstream["actionability_diagnostic_preview"] = {
            "schema_version": "sentientos.actionability_candidate_preview:v1",
            "condition_id": condition,
            "task_digest": task_digest,
            "candidate_context_digest": context_by_condition[condition],
            "candidate_digest": binding.get("candidate_digest"),
            "candidate_source_digest": binding.get("candidate_source_digest"),
            "candidate_context_id": binding.get("candidate_context_id"),
            "target_recurrence_context_id": target_context,
            "candidate_provenance": binding.get("candidate_provenance"),
            "base_owner_pair_preview_digest": pair_digest,
            "base_task_family_projection_digest": (
                base_family_projection.get("projection_digest")
                if isinstance(base_family_projection, Mapping) else None),
            "prompt_digest": prompt_semantic_digest.removeprefix("sha256:"),
            "inference_performed": False,
            "learning_established": False,
            "authority": False,
            "preview_only": True,
            "execution_authorized": False,
        }
        linkage = dict(base_semantic["linkage"])
        linkage["actionability_condition_id"] = condition
        request = request_builder(
            purpose=base_semantic["purpose"], prompt=prompt,
            caller=base_semantic["caller"],
            correlation_id=(str(base_semantic["correlation_id"])
                + ":actionability:" + condition),
            lifecycle_phase=base_semantic["lifecycle_phase"],
            expected_output_format=base_semantic["expected_output_format"],
            budget=dict(base_semantic["budget"]),
            upstream_evidence=upstream, linkage=linkage,
            structured_output_schema=base_semantic.get(
                "structured_output_schema"))
        if not callable(getattr(request, "to_receipt_request_dict", None)):
            raise ActionabilityScoringError(
                "actionability_request_builder_result_invalid")
        receipt_request = request.to_receipt_request_dict()
        identity = receipt_request.get("active_model_identity")
        raw_request_digest = receipt_request.get("request_digest")
        if (not isinstance(identity, Mapping)
                or _digest(dict(identity)) != target_model
                or not isinstance(raw_request_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", raw_request_digest) is None):
            raise ActionabilityScoringError(
                "actionability_target_model_changed_during_preview")
        prepared[condition] = {
            "condition_id": condition,
            "prompt": prompt,
            "prompt_digest": prompt_semantic_digest,
            "prompt_chars": len(prompt.encode("utf-8")),
            "request": receipt_request,
            "request_digest": "sha256:" + raw_request_digest,
            "candidate_context_digest": context_by_condition[condition],
            "preview_only": True,
            "execution_authorized": False,
            "inference_performed": False,
            "learning_established": False,
            "authority": False,
        }
    raw_probe_digests = owner_pair_preview.get("probe_binding_digests")
    if (not isinstance(raw_probe_digests, (list, tuple))
            or any(not isinstance(value, str)
                or _DIGEST.fullmatch(value) is None for value in raw_probe_digests)):
        raise ActionabilityScoringError(
            "actionability_probe_binding_invalid")
    target_probe_digests.update(raw_probe_digests)
    if len(target_context_ids) != 1 or len(target_probe_digests) < 2:
        raise ActionabilityScoringError(
            "actionability_target_context_or_probe_binding_invalid")
    semantic = {
        "schema_version": "sentientos.actionability_diagnostic_preparation:v2",
        "task_digest": task_digest,
        "task_family_id": task_family_id,
        "target_model_identity_digest": target_model,
        "base_owner_pair_preview_digest": pair_digest,
        "out_of_context_owner_pair_preview_digest": out_context_pair_digest,
        "out_of_context_owner_task_digest": out_of_context_owner_pair_preview.get(
            "task_digest"),
        "out_of_context_owner_context_id": out_context_id,
        "out_of_context_owner_history_set_digest": out_history_set_digest,
        "out_of_context_owner_strategy_digest": out_context_strategy,
        "out_of_context_owner_evidence_regime": out_context_evidence.get(
            "supporting_evidence_regime"),
        "negative_control_generator":
            "task_bound_single_context_affine_fit_with_full_row_collision_check:v1",
        "negative_control": control,
        "negative_control_digest": control_digest,
        "negative_control_source_feedback_digests": sorted(source_row_digests),
        "negative_control_source_feedback_rows_digest": source_feedback_rows_digest,
        "negative_control_source_record_bindings_digest": _digest(
            list(source_record_bindings)),
        "negative_control_source_task_digest": source_task_digests[0],
        **({"negative_control_source_task_digests": source_task_digests}
            if len(source_task_digests) > 1 else {}),
        "negative_control_source_history_set_digest": history_set_digest,
        "base_owner_history_set_digest": history_set_digest,
        "negative_control_matching_strategy_digest": owner_pair_preview.get(
            "strategy_digest"),
        "target_recurrence_context_id": next(iter(target_context_ids)),
        "condition_order": ["matching_candidate", "wrong_candidate",
            "out_of_context_candidate", "candidate_absent"],
        "probe_binding_digests": sorted(target_probe_digests),
        "condition_context_digests": context_by_condition,
        "condition_request_digests": {key: value["request_digest"]
            for key, value in prepared.items()},
        "conditions": prepared,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
        "preview_only": True,
        "execution_authorized": False,
    }
    semantic["preparation_digest"] = _digest(semantic)
    verify_actionability_candidate_preparation(semantic,
        expected_owner_pair_preview_digest=pair_digest,
        expected_task_digest=task_digest)
    return semantic


def verify_actionability_candidate_preparation(value: Mapping[str, Any], *,
        expected_owner_pair_preview_digest: str,
        expected_task_digest: str) -> None:
    """Verify the frozen prompt/request bindings without source or target labels."""
    expected_order = ["matching_candidate", "wrong_candidate",
        "out_of_context_candidate", "candidate_absent"]
    expected_conditions = set(expected_order)
    if (not isinstance(value, Mapping)
            or not isinstance(expected_owner_pair_preview_digest, str)
            or _DIGEST.fullmatch(expected_owner_pair_preview_digest) is None
            or not isinstance(expected_task_digest, str)
            or _DIGEST.fullmatch(expected_task_digest) is None
            or value.get("schema_version") !=
                "sentientos.actionability_diagnostic_preparation:v2"
            or value.get("task_digest") != expected_task_digest
            or value.get("base_owner_pair_preview_digest") !=
                expected_owner_pair_preview_digest
            or value.get("condition_order") != expected_order
            or value.get("inference_performed") is not False
            or value.get("learning_established") is not False
            or value.get("authority") is not False
            or value.get("preview_only") is not True
            or value.get("execution_authorized") is not False
            or not isinstance(value.get(
                "out_of_context_owner_pair_preview_digest"), str)
            or _DIGEST.fullmatch(value[
                "out_of_context_owner_pair_preview_digest"]) is None
            or not isinstance(value.get("out_of_context_owner_task_digest"), str)
            or _DIGEST.fullmatch(value["out_of_context_owner_task_digest"]) is None
            or not isinstance(value.get("out_of_context_owner_context_id"), str)
            or _CONTEXT_ID.fullmatch(value["out_of_context_owner_context_id"]) is None
            or not isinstance(value.get(
                "out_of_context_owner_history_set_digest"), str)
            or _DIGEST.fullmatch(value[
                "out_of_context_owner_history_set_digest"]) is None
            or not isinstance(value.get("out_of_context_owner_strategy_digest"), str)
            or _DIGEST.fullmatch(value["out_of_context_owner_strategy_digest"]) is None
            or value.get("out_of_context_owner_evidence_regime") !=
                "verified_source_evaluator_feedback"
            or value.get("negative_control_generator") !=
                "task_bound_single_context_affine_fit_with_full_row_collision_check:v1"
            or not isinstance(value.get("negative_control"), Mapping)
            or set(value["negative_control"]) != {
                "multiplier", "offset", "support_input_range"}
            or type(value["negative_control"].get("multiplier")) is not int
            or type(value["negative_control"].get("offset")) is not int
            or not isinstance(value["negative_control"].get(
                "support_input_range"), list)
            or len(value["negative_control"]["support_input_range"]) != 2
            or any(type(item) is not int for item in value[
                "negative_control"]["support_input_range"])
            or not isinstance(value.get("negative_control_digest"), str)
            or value.get("negative_control_digest") != _digest(
                value.get("negative_control"))
            or not isinstance(value.get(
                "negative_control_source_feedback_digests"), list)
            or not value["negative_control_source_feedback_digests"]
            or value["negative_control_source_feedback_digests"] != sorted(set(
                value["negative_control_source_feedback_digests"]))
            or any(not isinstance(item, str) or _DIGEST.fullmatch(item) is None
                for item in value["negative_control_source_feedback_digests"])
            or not isinstance(value.get(
                "negative_control_source_feedback_rows_digest"), str)
            or _DIGEST.fullmatch(value[
                "negative_control_source_feedback_rows_digest"]) is None
            or not isinstance(value.get(
                "negative_control_source_record_bindings_digest"), str)
            or _DIGEST.fullmatch(value[
                "negative_control_source_record_bindings_digest"]) is None
            or not isinstance(value.get(
                "negative_control_source_task_digest"), str)
            or _DIGEST.fullmatch(value[
                "negative_control_source_task_digest"]) is None
            or ("negative_control_source_task_digests" in value
                and (not isinstance(value[
                    "negative_control_source_task_digests"], list)
                    or len(value["negative_control_source_task_digests"]) < 2
                    or value["negative_control_source_task_digests"] != sorted(set(
                        value["negative_control_source_task_digests"]))
                    or any(not isinstance(item, str)
                        or _DIGEST.fullmatch(item) is None for item in value[
                            "negative_control_source_task_digests"])
                    or value["negative_control_source_task_digests"][0] !=
                        value["negative_control_source_task_digest"]))
            or not isinstance(value.get(
                "negative_control_source_history_set_digest"), str)
            or _DIGEST.fullmatch(value[
                "negative_control_source_history_set_digest"]) is None
            or value.get("base_owner_history_set_digest") !=
                value.get("negative_control_source_history_set_digest")
            or not isinstance(value.get(
                "negative_control_matching_strategy_digest"), str)
            or _DIGEST.fullmatch(value[
                "negative_control_matching_strategy_digest"]) is None
            or not isinstance(value.get("conditions"), Mapping)
            or set(value["conditions"]) != expected_conditions
            or not isinstance(value.get("condition_context_digests"), Mapping)
            or not isinstance(value.get("condition_request_digests"), Mapping)):
        raise ActionabilityScoringError(
            "actionability_preparation_binding_invalid")
    semantic = {key: item for key, item in value.items()
        if key != "preparation_digest"}
    if (not isinstance(value.get("preparation_digest"), str)
            or _DIGEST.fullmatch(value["preparation_digest"]) is None
            or value["preparation_digest"] != _digest(semantic)):
        raise ActionabilityScoringError(
            "actionability_preparation_digest_invalid")
    if (set(value["condition_context_digests"]) != expected_conditions
            or set(value["condition_request_digests"]) != expected_conditions
            or len(set(value["condition_request_digests"].values()))
                != len(expected_conditions)):
        raise ActionabilityScoringError(
            "actionability_preparation_condition_map_invalid")
    candidate_by_condition: dict[str, Mapping[str, Any] | None] = {}
    metadata_by_condition: dict[str, Mapping[str, Any]] = {}
    for condition in expected_order:
        row = value["conditions"].get(condition)
        if (not isinstance(row, Mapping)
                or set(row) != {"condition_id", "prompt", "prompt_digest",
                    "prompt_chars", "request", "request_digest",
                    "candidate_context_digest", "preview_only",
                    "execution_authorized", "inference_performed",
                    "learning_established", "authority"}
                or row.get("condition_id") != condition
                or not isinstance(row.get("prompt"), str)
                or type(row.get("prompt_chars")) is not int
                or row["prompt_chars"] != len(row["prompt"].encode("utf-8"))
                or row.get("prompt_digest") != _digest({"prompt": row["prompt"]})
                or row.get("candidate_context_digest") !=
                    value["condition_context_digests"].get(condition)
                or row.get("preview_only") is not True
                or row.get("execution_authorized") is not False
                or row.get("inference_performed") is not False
                or row.get("learning_established") is not False
                or row.get("authority") is not False
                or not isinstance(row.get("request"), Mapping)):
            raise ActionabilityScoringError(
                "actionability_condition_preview_invalid")
        try:
            context = json.loads(row["prompt"], object_pairs_hook=_unique_object)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ActionabilityScoringError(
                "actionability_condition_prompt_invalid") from exc
        if not isinstance(context, Mapping):
            raise ActionabilityScoringError(
                "actionability_condition_prompt_invalid")
        context_digest = _digest(dict(context))
        if context_digest != row["candidate_context_digest"]:
            raise ActionabilityScoringError(
                "actionability_condition_context_digest_mismatch")
        request = row["request"]
        raw_request_digest = request.get("request_digest")
        if (not isinstance(raw_request_digest, str)
                or re.fullmatch(r"[0-9a-f]{64}", raw_request_digest) is None
                or row.get("request_digest") != "sha256:" + raw_request_digest
                or value["condition_request_digests"].get(condition)
                    != row["request_digest"]
                or request.get("prompt_digest") !=
                    digest_payload({"prompt": row["prompt"]})):
            raise ActionabilityScoringError(
                "actionability_condition_request_binding_invalid")
        upstream = request.get("upstream_evidence")
        diagnostic = (upstream.get("actionability_diagnostic_preview")
            if isinstance(upstream, Mapping) else None)
        if (not isinstance(diagnostic, Mapping)
                or diagnostic.get("condition_id") != condition
                or diagnostic.get("task_digest") != expected_task_digest
                or diagnostic.get("candidate_context_digest") != context_digest
                or diagnostic.get("base_owner_pair_preview_digest") !=
                    expected_owner_pair_preview_digest
                or diagnostic.get("target_recurrence_context_id") !=
                    value.get("target_recurrence_context_id")
                or diagnostic.get("prompt_digest") !=
                    request.get("prompt_digest")
                or diagnostic.get("preview_only") is not True
                or diagnostic.get("execution_authorized") is not False
                or diagnostic.get("inference_performed") is not False
                or diagnostic.get("learning_established") is not False
                or diagnostic.get("authority") is not False):
            raise ActionabilityScoringError(
                "actionability_condition_request_metadata_invalid")
        candidate = context.get("task_family_accumulated_candidate_strategy")
        candidate_by_condition[condition] = (
            dict(candidate) if isinstance(candidate, Mapping) else None)
        metadata_by_condition[condition] = diagnostic
        if ((condition == "candidate_absent") != (candidate is None)
                or (condition != "candidate_absent"
                    and not isinstance(candidate, Mapping))):
            raise ActionabilityScoringError(
                "actionability_condition_candidate_presence_invalid")
        if condition == "candidate_absent":
            if any(diagnostic.get(key) is not None for key in (
                    "candidate_digest", "candidate_source_digest",
                    "candidate_context_id", "candidate_provenance")):
                raise ActionabilityScoringError(
                    "actionability_absent_candidate_metadata_invalid")
        else:
            evidence = candidate.get("descriptive_evidence")
            if (candidate.get("task_family_id") != value.get("task_family_id")
                    or candidate.get("source_recurrence_context") != {
                        "recurrence_context_id": diagnostic.get(
                            "candidate_context_id"),
                        "recurrence_context_status": "stable"}
                    or not isinstance(evidence, Mapping)
                    or diagnostic.get("candidate_digest") !=
                        evidence.get("strategy_digest")
                    or not isinstance(diagnostic.get(
                        "candidate_source_digest"), str)
                    or _DIGEST.fullmatch(diagnostic[
                        "candidate_source_digest"]) is None
                    or not isinstance(diagnostic.get("candidate_context_id"), str)
                    or _CONTEXT_ID.fullmatch(
                        diagnostic["candidate_context_id"]) is None
                    or diagnostic.get("candidate_provenance") not in {
                        "verified_source_feedback_candidate",
                        "registered_affine_negative_control"}):
                raise ActionabilityScoringError(
                    "actionability_condition_candidate_metadata_invalid")
    if (metadata_by_condition["matching_candidate"].get(
            "candidate_provenance") != "verified_source_feedback_candidate"
            or metadata_by_condition["wrong_candidate"].get(
                "candidate_provenance") != "registered_affine_negative_control"
            or metadata_by_condition["out_of_context_candidate"].get(
                "candidate_provenance") != "verified_source_feedback_candidate"):
        raise ActionabilityScoringError(
            "actionability_preparation_candidate_provenance_invalid")
    target_context = value.get("target_recurrence_context_id")
    matching = candidate_by_condition["matching_candidate"]
    wrong = candidate_by_condition["wrong_candidate"]
    out_of_context = candidate_by_condition["out_of_context_candidate"]
    if (not isinstance(target_context, str)
            or _CONTEXT_ID.fullmatch(target_context) is None
            or not isinstance(matching, Mapping)
            or not isinstance(wrong, Mapping)
            or not isinstance(out_of_context, Mapping)
            or metadata_by_condition["matching_candidate"].get(
                "candidate_context_id") != target_context
            or metadata_by_condition["wrong_candidate"].get(
                "candidate_context_id") != target_context
            or metadata_by_condition["out_of_context_candidate"].get(
                "candidate_context_id") == target_context
            or metadata_by_condition["matching_candidate"].get(
                "candidate_provenance") != "verified_source_feedback_candidate"
            or metadata_by_condition["wrong_candidate"].get(
                "candidate_provenance") != "registered_affine_negative_control"
            or metadata_by_condition["out_of_context_candidate"].get(
                "candidate_provenance") != "verified_source_feedback_candidate"):
        raise ActionabilityScoringError(
            "actionability_preparation_condition_semantics_invalid")
    expected_out_context_source_digest = _digest({
        "owner_pair_preview_digest": value[
            "out_of_context_owner_pair_preview_digest"],
        "strategy_digest": value["out_of_context_owner_strategy_digest"],
        "recurrence_context_id": value["out_of_context_owner_context_id"],
        "history_set_digest": value[
            "out_of_context_owner_history_set_digest"]})
    if (value["out_of_context_owner_context_id"] == target_context
            or value["out_of_context_owner_task_digest"] == expected_task_digest
            or metadata_by_condition["out_of_context_candidate"].get(
                "candidate_context_id") != value[
                    "out_of_context_owner_context_id"]
            or metadata_by_condition["out_of_context_candidate"].get(
                "candidate_digest") != value[
                    "out_of_context_owner_strategy_digest"]
            or metadata_by_condition["out_of_context_candidate"].get(
                "candidate_source_digest") != expected_out_context_source_digest):
        raise ActionabilityScoringError(
            "actionability_preparation_out_of_context_owner_binding_invalid")
    matching_digest = matching.get("descriptive_evidence", {}).get(
        "strategy_digest")
    negative_control = value["negative_control"]
    control_offset_term = (f"+ {negative_control['offset']}"
        if negative_control["offset"] >= 0
        else f"- {abs(negative_control['offset'])}")
    expected_wrong_relation = (
        f"output = {negative_control['multiplier']} * input "
        f"{control_offset_term}")
    task_digest_binding = ({"source_task_digests": value[
            "negative_control_source_task_digests"]}
        if "negative_control_source_task_digests" in value else
        {"source_task_digest": value["negative_control_source_task_digest"]})
    expected_wrong_source_digest = _digest({
        "history_set_digest": value[
            "negative_control_source_history_set_digest"],
        "source_feedback_rows_digest": value[
            "negative_control_source_feedback_rows_digest"],
        "source_feedback_digests": value[
            "negative_control_source_feedback_digests"],
        **task_digest_binding,
        "matching_strategy_digest": value[
            "negative_control_matching_strategy_digest"],
        "negative_control_digest": value["negative_control_digest"]})
    if (matching_digest != value["negative_control_matching_strategy_digest"]
            or wrong.get("relation") != expected_wrong_relation
            or wrong.get("descriptive_evidence", {}).get("strategy_digest")
                != _digest({"negative_control": negative_control,
                    "source_strategy_digest": matching_digest})
            or metadata_by_condition["wrong_candidate"].get(
                "candidate_source_digest") != expected_wrong_source_digest):
        raise ActionabilityScoringError(
            "actionability_preparation_negative_control_binding_invalid")
    base_relation = matching.get("relation")
    wrong_relation = wrong.get("relation")
    base_match = (_RELATION_TEXT.fullmatch(base_relation)
        if isinstance(base_relation, str) else None)
    wrong_match = (_RELATION_TEXT.fullmatch(wrong_relation)
        if isinstance(wrong_relation, str) else None)
    if (base_match is None or wrong_match is None
            or wrong_match.group(1) != base_match.group(1)
            or int(wrong_match.group(3)) * (1 if wrong_match.group(2) == "+" else -1)
                - int(base_match.group(3)) * (1 if base_match.group(2) == "+" else -1)
                not in {-1, 1}
            or len(str(int(wrong_match.group(3))
                * (1 if wrong_match.group(2) == "+" else -1)))
                != len(str(int(base_match.group(3))
                    * (1 if base_match.group(2) == "+" else -1)))
            or wrong.get("scope") != matching.get("scope")):
        raise ActionabilityScoringError(
            "actionability_preparation_negative_control_invalid")


def rebuild_actionability_condition_request(*, preparation: Mapping[str, Any],
        condition_id: str, expected_owner_pair_preview_digest: str,
        expected_task_digest: str, invoker: Any) -> Any:
    """Rebuild one typed governed request without invoking the model."""
    verify_actionability_candidate_preparation(preparation,
        expected_owner_pair_preview_digest=expected_owner_pair_preview_digest,
        expected_task_digest=expected_task_digest)
    if condition_id not in CONDITIONS:
        raise ActionabilityScoringError(
            "actionability_condition_id_invalid")
    condition = preparation["conditions"].get(condition_id)
    request_payload = (condition.get("request")
        if isinstance(condition, Mapping) else None)
    if (not isinstance(condition, Mapping)
            or not isinstance(request_payload, Mapping)
            or not callable(getattr(invoker, "build_request", None))):
        raise ActionabilityScoringError(
            "actionability_condition_request_unavailable")
    budget = request_payload.get("budget")
    if not isinstance(budget, Mapping):
        raise ActionabilityScoringError(
            "actionability_condition_request_budget_invalid")
    try:
        request = invoker.build_request(
            purpose=request_payload.get("purpose"),
            prompt=condition.get("prompt"),
            caller=request_payload.get("caller"),
            correlation_id=request_payload.get("correlation_id"),
            lifecycle_phase=request_payload.get("lifecycle_phase"),
            expected_output_format=request_payload.get(
                "expected_output_format"),
            budget=LocalModelInvocationBudget(**dict(budget)),
            upstream_evidence=request_payload.get("upstream_evidence"),
            linkage=request_payload.get("linkage"),
            structured_output_schema=request_payload.get(
                "structured_output_schema"))
    except (TypeError, ValueError) as exc:
        raise ActionabilityScoringError(
            "actionability_condition_request_rebuild_failed") from exc
    serialize = getattr(request, "to_receipt_request_dict", None)
    if (not callable(serialize) or serialize() != dict(request_payload)
            or request_payload.get("prompt_digest") !=
                digest_payload({"prompt": condition.get("prompt")})
            or request_payload.get("request_digest") !=
                condition.get("request_digest", "").removeprefix("sha256:")):
        raise ActionabilityScoringError(
            "actionability_condition_request_rebuild_mismatch")
    return request


def invoke_prepared_actionability_condition(*, preparation: Mapping[str, Any],
        condition_id: str, expected_owner_pair_preview_digest: str,
        expected_task_digest: str, invoker: Any, store: Any,
        packet_digest: str, ordinal: int) -> Mapping[str, Any]:
    """Invoke one frozen condition through the resident governed invoker.

    The store must already contain the complete private execution packet. This
    function checks that packet and ordinal order, claims the invocation before
    calling the owner invoker, persists raw output only in the private receipt,
    re-reads that receipt through the custody verifier, and records its binding.
    It performs one invocation at most, never retries, and writes no cognition
    history.
    """
    verify_actionability_candidate_preparation(preparation,
        expected_owner_pair_preview_digest=(
            expected_owner_pair_preview_digest),
        expected_task_digest=expected_task_digest)
    required_store_methods = (
        "load_actionability_execution_packet",
        "actionability_condition_state", "claim_actionability_condition",
        "complete_actionability_condition")
    if (condition_id not in CONDITIONS
            or not callable(getattr(invoker, "invoke", None))
            or not callable(getattr(invoker,
                "verify_persisted_invocation_receipt", None))
            or any(not callable(getattr(store, name, None))
                for name in required_store_methods)
            or isinstance(ordinal, bool) or not isinstance(ordinal, int)
            or ordinal < 0):
        raise ActionabilityScoringError(
            "actionability_condition_invoker_invalid")
    try:
        packet = store.load_actionability_execution_packet(packet_digest)
    except Exception as exc:
        raise ActionabilityScoringError(
            "actionability_condition_plan_unavailable") from exc
    plan = packet.get("plan") if isinstance(packet, Mapping) else None
    implementation_source_bundle = (plan.get("implementation_source_bundle")
        if isinstance(plan, Mapping) else None)
    verify_actionability_implementation_source_bundle(
        implementation_source_bundle, require_current_source=True)
    packet_contexts = (packet.get("contexts")
        if isinstance(packet, Mapping) else None)
    context_id = preparation.get("target_recurrence_context_id")
    context_packet = (packet_contexts.get(context_id)
        if isinstance(packet_contexts, Mapping) else None)
    plan_context = (plan.get("contexts", {}).get(context_id)
        if isinstance(plan, Mapping)
        and isinstance(plan.get("contexts"), Mapping) else None)
    invocation_rows = (plan.get("invocations")
        if isinstance(plan, Mapping) else None)
    row = (invocation_rows[ordinal] if isinstance(invocation_rows, list)
        and 0 <= ordinal < len(invocation_rows) else None)
    condition_preparation = (preparation.get("conditions", {}).get(
        condition_id) if isinstance(preparation.get("conditions"), Mapping)
        else None)
    stored_preparation = (context_packet.get("preparation")
        if isinstance(context_packet, Mapping) else None)
    stored_case_set = (context_packet.get("case_set")
        if isinstance(context_packet, Mapping) else None)
    stored_preview_digest = (context_packet.get(
        "expected_owner_pair_preview_digest")
        if isinstance(context_packet, Mapping) else None)
    if (not isinstance(row, Mapping)
            or not isinstance(plan_context, Mapping)
            or not isinstance(condition_preparation, Mapping)
            or not isinstance(stored_preparation, Mapping)
            or dict(stored_preparation) != dict(preparation)
            or row.get("context_id") != context_id
            or row.get("condition_id") != condition_id
            or row.get("preparation_digest") != preparation.get(
                "preparation_digest")
            or row.get("case_set_digest") != (
                stored_case_set.get("case_set_digest")
                if isinstance(stored_case_set, Mapping) else None)
            or row.get("request_digest") != condition_preparation.get(
                "request_digest")
            or row.get("prompt_digest") != condition_preparation.get(
                "prompt_digest")
            or plan_context.get("owner_pair_preview_digest")
                != expected_owner_pair_preview_digest
            or plan_context.get("task_digest") != expected_task_digest
            or stored_preview_digest != expected_owner_pair_preview_digest):
        raise ActionabilityScoringError(
            "actionability_condition_plan_binding_invalid")
    for earlier_ordinal in range(ordinal):
        try:
            earlier = store.actionability_condition_state(
                packet_digest=packet_digest, ordinal=earlier_ordinal)
        except Exception as exc:
            raise ActionabilityScoringError(
                "actionability_condition_prior_state_unavailable") from exc
        if not isinstance(earlier, Mapping) or earlier.get("status") != "completed":
            raise ActionabilityScoringError(
                "actionability_condition_order_incomplete")
    request = rebuild_actionability_condition_request(
        preparation=preparation, condition_id=condition_id,
        expected_owner_pair_preview_digest=(
            expected_owner_pair_preview_digest),
        expected_task_digest=expected_task_digest, invoker=invoker)
    request_payload = request.to_receipt_request_dict()
    if (request_payload.get("request_digest") !=
            row["request_digest"].removeprefix("sha256:")
            or request_payload.get("prompt_digest") !=
                row["prompt_digest"].removeprefix("sha256:")):
        raise ActionabilityScoringError(
            "actionability_condition_plan_request_mismatch")
    # This binding is checked before claiming the ordinal or causing a model
    # effect. The rootless adapter independently binds every request to its
    # frozen packet and private governed receipt store.
    verification_expectations = _actionability_receipt_verification_kwargs(
        request_payload=request_payload, invoker=invoker)
    try:
        store.claim_actionability_condition(packet_digest=packet_digest,
            ordinal=ordinal)
    except Exception as exc:
        raise ActionabilityScoringError(
            "actionability_condition_claim_failed") from exc
    invocation = invoker.invoke(request, persist=True,
        include_output_in_receipt=True)
    serialize = getattr(invocation, "to_dict", None)
    if not callable(serialize):
        raise ActionabilityScoringError(
            "actionability_condition_invocation_receipt_missing")
    runtime_receipt = serialize(include_output=True)
    effects = (runtime_receipt.get("effects")
        if isinstance(runtime_receipt, Mapping) else None)
    if (not isinstance(runtime_receipt, Mapping)
            or runtime_receipt.get("status") != "admitted_completed"
            or runtime_receipt.get("fallback_occurred") is not False
            or runtime_receipt.get("output_truncated") is not False
            or not isinstance(effects, Mapping)
            or effects.get("local_model_inference") is not True
            or not isinstance(runtime_receipt.get("output_text"), str)
            or not isinstance(runtime_receipt.get("receipt_id"), str)
            or not isinstance(runtime_receipt.get("receipt_digest"), str)):
        raise ActionabilityScoringError(
            "actionability_condition_invocation_not_completed")
    try:
        verified = invoker.verify_persisted_invocation_receipt(
            runtime_receipt["receipt_id"], runtime_receipt["receipt_digest"],
            **verification_expectations)
    except Exception as exc:
        raise ActionabilityScoringError(
            "actionability_condition_persisted_receipt_unverified") from exc
    if (not isinstance(verified, Mapping)
            or verified.get("receipt_id") != runtime_receipt["receipt_id"]
            or verified.get("receipt_digest") != runtime_receipt[
                "receipt_digest"]
            or verified.get("request") != request_payload
            or verified.get("output_text") != runtime_receipt["output_text"]
            or verified.get("output_digest") != runtime_receipt.get(
                "output_digest")):
        raise ActionabilityScoringError(
            "actionability_condition_persisted_receipt_mismatch")
    try:
        store.complete_actionability_condition(packet_digest=packet_digest,
            ordinal=ordinal, verified_receipt=verified)
    except Exception as exc:
        raise ActionabilityScoringError(
            "actionability_condition_result_persistence_failed") from exc
    return dict(verified)


def execute_actionability_diagnostic_packet(*, store: Any,
        packet_digest: str,
        invokers_by_context: Mapping[str, Any]) -> dict[str, Any]:
    """Execute the frozen eight-condition plan sequentially, at most once each.

    The packet must already be persisted. Completed conditions are skipped on
    resume; a claimed condition without a receipt stops for explicit receipt
    reconciliation. This function makes no retries, changes no resident
    history, and emits no answer values.
    """
    if (not callable(getattr(store,
                "load_actionability_execution_packet", None))
            or not callable(getattr(store, "actionability_condition_state", None))
            or not callable(getattr(store, "claim_actionability_condition", None))
            or not callable(getattr(store,
                "complete_actionability_condition", None))
            or not isinstance(invokers_by_context, Mapping)):
        raise ActionabilityScoringError(
            "actionability_packet_executor_dependencies_invalid")
    try:
        packet = store.load_actionability_execution_packet(packet_digest)
    except Exception as exc:
        raise ActionabilityScoringError(
            "actionability_packet_executor_packet_unavailable") from exc
    plan = packet.get("plan") if isinstance(packet, Mapping) else None
    contexts = packet.get("contexts") if isinstance(packet, Mapping) else None
    invocations = plan.get("invocations") if isinstance(plan, Mapping) else None
    if (not isinstance(plan, Mapping) or not isinstance(contexts, Mapping)
            or not isinstance(invocations, list) or len(invocations) != 8
            or set(invokers_by_context) != set(contexts)):
        raise ActionabilityScoringError(
            "actionability_packet_executor_packet_invalid")
    newly_invoked = 0
    completed_count = 0
    for ordinal, invocation_row in enumerate(invocations):
        if (not isinstance(invocation_row, Mapping)
                or type(invocation_row.get("ordinal")) is not int
                or invocation_row.get("ordinal") != ordinal):
            raise ActionabilityScoringError(
                "actionability_packet_executor_order_invalid")
        try:
            state = store.actionability_condition_state(
                packet_digest=packet_digest, ordinal=ordinal)
        except Exception as exc:
            raise ActionabilityScoringError(
                "actionability_packet_executor_state_unavailable") from exc
        if not isinstance(state, Mapping):
            raise ActionabilityScoringError(
                "actionability_packet_executor_state_invalid")
        if state.get("status") == "completed":
            completed_count += 1
            continue
        if state.get("status") == "claimed_without_receipt":
            raise ActionabilityScoringError(
                "actionability_packet_executor_requires_receipt_reconciliation")
        if state.get("status") != "not_started":
            raise ActionabilityScoringError(
                "actionability_packet_executor_state_invalid")
        context_id = invocation_row.get("context_id")
        condition_id = invocation_row.get("condition_id")
        if not isinstance(context_id, str) or context_id not in contexts:
            raise ActionabilityScoringError(
                "actionability_packet_executor_context_invalid")
        context = contexts.get(context_id)
        invoker = invokers_by_context.get(context_id)
        preparation = (context.get("preparation")
            if isinstance(context, Mapping) else None)
        if (condition_id not in CONDITIONS
                or not isinstance(preparation, Mapping)
                or not callable(getattr(invoker, "invoke", None))
                or not callable(getattr(invoker,
                    "verify_persisted_invocation_receipt", None))):
            raise ActionabilityScoringError(
                "actionability_packet_executor_context_invalid")
        invoke_prepared_actionability_condition(
            preparation=preparation, condition_id=condition_id,
            expected_owner_pair_preview_digest=context[
                "expected_owner_pair_preview_digest"],
            expected_task_digest=context["expected_task_digest"],
            invoker=invoker, store=store,
            packet_digest=packet_digest, ordinal=ordinal)
        newly_invoked += 1
        completed_count += 1
    semantic = {
        "schema_version": "sentientos.actionability_packet_execution:v1",
        "packet_digest": packet_digest,
        "planned_invocation_count": 8,
        "completed_invocation_count": completed_count,
        "new_invocation_count": newly_invoked,
        "inference_performed": completed_count > 0,
        "new_inference_performed": newly_invoked > 0,
        "all_conditions_completed": completed_count == 8,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "execution_result_digest": _digest(semantic)}


def build_actionability_diagnostic_cases(*, preparation: Mapping[str, Any],
        probe_inputs: Sequence[int], target_answers: Sequence[int],
        expected_owner_pair_preview_digest: str,
        expected_task_digest: str,
        commitment_nonces: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Bind private scorer cases to the exact frozen four-condition prompts."""
    if (not isinstance(preparation, Mapping)
            or not isinstance(probe_inputs, Sequence)
            or isinstance(probe_inputs, (str, bytes))
            or not isinstance(target_answers, Sequence)
            or isinstance(target_answers, (str, bytes))
            or len(target_answers) != len(probe_inputs)
            or not 2 <= len(probe_inputs) <= 16
            or any(type(value) is not int for value in probe_inputs)
            or any(type(value) is not int for value in target_answers)):
        raise ActionabilityScoringError(
            "actionability_case_roster_invalid")
    task_digest = preparation.get("task_digest")
    if (not isinstance(expected_task_digest, str)
            or _DIGEST.fullmatch(expected_task_digest) is None
            or task_digest != expected_task_digest):
        raise ActionabilityScoringError("actionability_case_task_binding_invalid")
    verify_actionability_candidate_preparation(preparation,
        expected_owner_pair_preview_digest=expected_owner_pair_preview_digest,
        expected_task_digest=expected_task_digest)
    expected_probe_bindings = [_digest({
        "schema_version": "sentientos.objective_probe_binding:v1",
        "task_digest": task_digest, "probe_index": index,
        "probe_input": probe}) for index, probe in enumerate(probe_inputs)]
    if sorted(expected_probe_bindings) != preparation.get("probe_binding_digests"):
        raise ActionabilityScoringError("actionability_case_probe_roster_mismatch")
    if commitment_nonces is None:
        commitment_nonces = {condition: secrets.token_hex(32)
            for condition in CONDITIONS - {"candidate_absent"}}
    expected_nonces = CONDITIONS - {"candidate_absent"}
    if (not isinstance(commitment_nonces, Mapping)
            or set(commitment_nonces) != expected_nonces
            or any(not isinstance(nonce, str) or _NONCE.fullmatch(nonce) is None
                for nonce in commitment_nonces.values())):
        raise ActionabilityScoringError("actionability_case_nonce_roster_invalid")
    cases: dict[str, dict[str, Any]] = {}
    for condition in sorted(CONDITIONS):
        row = preparation["conditions"].get(condition)
        if not isinstance(row, Mapping) or not isinstance(row.get("prompt"), str):
            raise ActionabilityScoringError("actionability_case_prompt_missing")
        try:
            context = json.loads(row["prompt"], object_pairs_hook=_unique_object)
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise ActionabilityScoringError(
                "actionability_case_prompt_invalid") from exc
        candidate = context.get("task_family_accumulated_candidate_strategy")
        metadata = (row.get("request", {}).get("upstream_evidence", {}).get(
            "actionability_diagnostic_preview")
            if isinstance(row.get("request"), Mapping) else None)
        if condition == "candidate_absent":
            body: dict[str, Any] = {
                "schema_version": "sentientos.actionability_diagnostic_case:v1",
                "condition_id": condition,
                "task_digest": task_digest,
                "target_recurrence_context_id": preparation[
                    "target_recurrence_context_id"],
                "candidate_available": False, "candidate_digest": None,
                "candidate_source_digest": None, "candidate_context_id": None,
                "candidate_provenance": None, "candidate_relation": None,
                "candidate_relation_commitment": None,
                "candidate_relation_commitment_nonce": None,
                "probe_roster_digest": _digest(list(probe_inputs)),
                "target_answer_key_digest": _digest(list(target_answers)),
            }
        else:
            if not isinstance(candidate, Mapping) or not isinstance(metadata, Mapping):
                raise ActionabilityScoringError(
                    "actionability_case_candidate_missing")
            relation_match = _RELATION_TEXT.fullmatch(candidate.get("relation", ""))
            if relation_match is None:
                raise ActionabilityScoringError(
                    "actionability_case_candidate_relation_invalid")
            offset = int(relation_match.group(3)) * (
                1 if relation_match.group(2) == "+" else -1)
            relation = {"multiplier": int(relation_match.group(1)), "offset": offset}
            nonce = commitment_nonces[condition]
            source_relation_commitment = _digest({
                "schema_version": "sentientos.candidate_relation_commitment:v1",
                "nonce": nonce, "relation": relation})
            body = {
                "schema_version": "sentientos.actionability_diagnostic_case:v1",
                "condition_id": condition,
                "task_digest": task_digest,
                "target_recurrence_context_id": preparation[
                    "target_recurrence_context_id"],
                "candidate_available": True,
                "candidate_digest": metadata.get("candidate_digest"),
                "candidate_source_digest": metadata.get("candidate_source_digest"),
                "candidate_context_id": metadata.get("candidate_context_id"),
                "candidate_provenance": metadata.get("candidate_provenance"),
                "candidate_relation": relation,
                "candidate_relation_commitment": source_relation_commitment,
                "candidate_relation_commitment_nonce": nonce,
                "probe_roster_digest": _digest(list(probe_inputs)),
                "target_answer_key_digest": _digest(list(target_answers)),
            }
        cases[condition] = {**body, "case_digest": _digest(body)}
    semantic = {
        "schema_version": "sentientos.actionability_diagnostic_case_set:v1",
        "preparation_digest": preparation.get("preparation_digest"),
        "task_digest": task_digest,
        "probe_roster_digest": _digest(list(probe_inputs)),
        "target_answer_key_digest": _digest(list(target_answers)),
        "cases": cases,
    }
    semantic["case_set_digest"] = _digest(semantic)
    return semantic


def verify_actionability_diagnostic_case_set(value: Mapping[str, Any], *,
        preparation: Mapping[str, Any], probe_inputs: Sequence[int],
        target_answers: Sequence[int],
        expected_owner_pair_preview_digest: str,
        expected_task_digest: str) -> None:
    """Verify all private scoring cases still match the frozen preview and roster."""
    if (not isinstance(value, Mapping)
            or value.get("schema_version") !=
                "sentientos.actionability_diagnostic_case_set:v1"
            or value.get("preparation_digest") !=
                preparation.get("preparation_digest")
            or value.get("task_digest") != expected_task_digest
            or preparation.get("task_digest") != expected_task_digest
            or value.get("probe_roster_digest") != _digest(list(probe_inputs))
            or value.get("target_answer_key_digest") != _digest(list(target_answers))
            or not isinstance(value.get("cases"), Mapping)
            or set(value["cases"]) != CONDITIONS
            or not isinstance(value.get("case_set_digest"), str)
            or _DIGEST.fullmatch(value["case_set_digest"]) is None):
        raise ActionabilityScoringError(
            "actionability_case_set_binding_invalid")
    semantic = {key: item for key, item in value.items()
        if key != "case_set_digest"}
    if value["case_set_digest"] != _digest(semantic):
        raise ActionabilityScoringError(
            "actionability_case_set_digest_invalid")
    verify_actionability_candidate_preparation(preparation,
        expected_owner_pair_preview_digest=expected_owner_pair_preview_digest,
        expected_task_digest=expected_task_digest)
    for condition, case in value["cases"].items():
        if not isinstance(case, Mapping) or case.get("condition_id") != condition:
            raise ActionabilityScoringError(
                "actionability_case_set_condition_invalid")
        if case.get("target_answer_key_digest") != value[
                "target_answer_key_digest"]:
            raise ActionabilityScoringError(
                "actionability_case_target_key_binding_invalid")
        _validate_case(case=case, task_digest=value["task_digest"],
            probe_inputs=probe_inputs)


def _digest(value: Any) -> str:
    return "sha256:" + digest_payload(value)


def _exact_executor_rule(case: Mapping[str, Any]) -> dict[str, Any]:
    relation = case.get("candidate_relation")
    if not isinstance(relation, Mapping):
        raise ActionabilityScoringError(
            "actionability_exact_executor_candidate_missing")
    return {"dsl": EXECUTABLE_RULE_DSL, "operator": "integer_affine",
        "multiplier": relation.get("multiplier"),
        "offset": relation.get("offset")}


def _exact_executor_eligible(*, case: Mapping[str, Any],
        applicability: Any, reason: Any,
        probe_inputs: Sequence[int]) -> bool:
    if (case.get("candidate_available") is not True
            or applicability != "apply"
            or reason != "matching_context"
            or case.get("candidate_context_id") !=
                case.get("target_recurrence_context_id")):
        return False
    rule = _exact_executor_rule(case)
    try:
        for probe in probe_inputs:
            execute_verified_candidate_rule(rule, probe)
    except ValueError:
        return False
    return True


def validate_actionability_context_selection_manifest(value: Mapping[str, Any], *,
        expected_context_ids: set[str],
        expected_context_plan_digests: Mapping[str, str] | None = None
        ) -> dict[str, dict[str, Any]]:
    """Validate outcome-selected v1 or prospectively selected fresh v2 contexts."""
    if (not isinstance(value, Mapping)
            or not isinstance(value.get("schema_version"), str)
            or not isinstance(value.get("contexts"), Mapping)
            or len(expected_context_ids) != 2
            or set(value["contexts"]) != expected_context_ids):
        raise ActionabilityScoringError(
            "actionability_context_selection_manifest_shape_invalid")
    schema = value.get("schema_version")
    if schema == "sentientos.actionability_context_selection_manifest:v1":
        if set(value) != {"schema_version", "contexts", "manifest_digest"}:
            raise ActionabilityScoringError(
                "actionability_context_selection_manifest_shape_invalid")
        mode = "prior_outcome"
    elif schema == "sentientos.actionability_context_selection_manifest:v2":
        if (set(value) != {"schema_version", "selection_basis", "contexts",
                    "manifest_digest"}
                or value.get("selection_basis") !=
                    "prospective_fresh_pair_before_inference"
                or not isinstance(expected_context_plan_digests, Mapping)
                or set(expected_context_plan_digests) != expected_context_ids):
            raise ActionabilityScoringError(
                "actionability_context_selection_manifest_shape_invalid")
        mode = "prospective_fresh_pair"
    else:
        raise ActionabilityScoringError(
            "actionability_context_selection_manifest_shape_invalid")
    semantic = {key: item for key, item in value.items()
        if key != "manifest_digest"}
    manifest_digest = value.get("manifest_digest")
    if (not isinstance(manifest_digest, str)
            or _DIGEST.fullmatch(manifest_digest) is None
            or manifest_digest != _digest(semantic)):
        raise ActionabilityScoringError(
            "actionability_context_selection_manifest_digest_invalid")
    expected_fields = ({"selection_role", "source_recurrence_context_id",
        "prior_task_plan_digest", "prior_score_artifact_digest",
        "prior_score_digest"} if mode == "prior_outcome" else {
            "selection_role", "source_recurrence_context_id",
            "source_private_task_plan_digest"})
    normalized: dict[str, dict[str, Any]] = {}
    roles: set[str] = set()
    for context_id, row in value["contexts"].items():
        if (not isinstance(context_id, str)
                or _CONTEXT_ID.fullmatch(context_id) is None
                or not isinstance(row, Mapping)
                or set(row) != expected_fields
                or row.get("source_recurrence_context_id") != context_id
                or row.get("selection_role") not in (
                    {"transfer_positive", "abstention_prone"}
                    if mode == "prior_outcome" else {"context_a", "context_b"})
                or any(not isinstance(row.get(field), str)
                    or _DIGEST.fullmatch(row[field]) is None
                    for field in (expected_fields - {"selection_role",
                        "source_recurrence_context_id"}))
                or (mode == "prospective_fresh_pair"
                    and row.get("source_private_task_plan_digest")
                        != expected_context_plan_digests.get(context_id))):
            raise ActionabilityScoringError(
                "actionability_context_selection_manifest_row_invalid")
        roles.add(row["selection_role"])
        normalized[context_id] = ({**dict(row),
            "manifest_digest": manifest_digest,
            "evidence_posture": (
                "referenced_not_independently_verified_by_preflight")}
            if mode == "prior_outcome" else {**dict(row),
                "selection_basis": value["selection_basis"],
                "manifest_digest": manifest_digest,
                "evidence_posture": "prospective_preflight_task_binding_verified"})
    expected_roles = ({"transfer_positive", "abstention_prone"}
        if mode == "prior_outcome" else {"context_a", "context_b"})
    if roles != expected_roles:
        raise ActionabilityScoringError(
            "actionability_context_selection_manifest_pair_invalid")
    return normalized


def _verify_context_selection_evidence_roster(
        evidence_by_context: Mapping[str, Mapping[str, Any]]) -> None:
    """Rebuild the original manifest body from packet-carried evidence rows."""
    old_row_fields = {"selection_role", "source_recurrence_context_id",
        "prior_task_plan_digest", "prior_score_artifact_digest",
        "prior_score_digest", "manifest_digest", "evidence_posture"}
    manifest_digests: set[str] = set()
    manifest_rows: dict[str, dict[str, str]] = {}
    roles: set[str] = set()
    bases: set[str] = set()
    selection_mode: str | None = None
    for context_id, evidence in evidence_by_context.items():
        if (not isinstance(context_id, str)
                or _CONTEXT_ID.fullmatch(context_id) is None
                or not isinstance(evidence, Mapping)
                or evidence.get("source_recurrence_context_id") != context_id
                or not isinstance(evidence.get("manifest_digest"), str)
                or _DIGEST.fullmatch(evidence["manifest_digest"]) is None):
            raise ActionabilityScoringError(
                "actionability_context_selection_evidence_invalid")
        if "selection_basis" in evidence:
            expected = {"selection_role", "source_recurrence_context_id",
                "source_private_task_plan_digest", "selection_basis",
                "manifest_digest", "evidence_posture"}
            if (set(evidence) != expected
                    or evidence.get("selection_role") not in {"context_a", "context_b"}
                    or evidence.get("selection_basis") !=
                        "prospective_fresh_pair_before_inference"
                    or evidence.get("evidence_posture") !=
                        "prospective_preflight_task_binding_verified"
                    or not isinstance(evidence.get(
                        "source_private_task_plan_digest"), str)
                    or _DIGEST.fullmatch(evidence[
                        "source_private_task_plan_digest"]) is None):
                raise ActionabilityScoringError(
                    "actionability_context_selection_evidence_invalid")
            bases.add(evidence["selection_basis"])
            selection_mode = "prospective_fresh_pair" if selection_mode is None else selection_mode
            if selection_mode != "prospective_fresh_pair":
                raise ActionabilityScoringError(
                    "actionability_context_selection_evidence_mode_mixed")
            manifest_rows[context_id] = {
                field: evidence[field] for field in ("selection_role",
                    "source_recurrence_context_id",
                    "source_private_task_plan_digest")}
        else:
            if (set(evidence) != old_row_fields
                    or evidence.get("source_recurrence_context_id") != context_id
                    or evidence.get("selection_role") not in {
                        "transfer_positive", "abstention_prone"}
                    or evidence.get("evidence_posture") !=
                        "referenced_not_independently_verified_by_preflight"
                    or any(not isinstance(evidence.get(field), str)
                        or _DIGEST.fullmatch(evidence[field]) is None
                        for field in ("prior_task_plan_digest",
                            "prior_score_artifact_digest", "prior_score_digest",
                            "manifest_digest"))):
                raise ActionabilityScoringError(
                    "actionability_context_selection_evidence_invalid")
            selection_mode = "prior_outcome" if selection_mode is None else selection_mode
            if selection_mode != "prior_outcome":
                raise ActionabilityScoringError(
                    "actionability_context_selection_evidence_mode_mixed")
            manifest_rows[context_id] = {
                field: evidence[field] for field in ("selection_role",
                    "source_recurrence_context_id", "prior_task_plan_digest",
                    "prior_score_artifact_digest", "prior_score_digest")}
        manifest_digests.add(evidence["manifest_digest"])
        roles.add(evidence["selection_role"])
    expected_roles = ({"transfer_positive", "abstention_prone"}
        if selection_mode == "prior_outcome" else {"context_a", "context_b"})
    if (len(evidence_by_context) != 2 or len(manifest_digests) != 1
            or roles != expected_roles):
        raise ActionabilityScoringError(
            "actionability_context_selection_evidence_pair_invalid")
    manifest_body = ({
        "schema_version": "sentientos.actionability_context_selection_manifest:v1",
        "contexts": manifest_rows}
        if selection_mode == "prior_outcome" else {
            "schema_version": "sentientos.actionability_context_selection_manifest:v2",
            "selection_basis": "prospective_fresh_pair_before_inference",
            "contexts": manifest_rows})
    if _digest(manifest_body) != next(iter(manifest_digests)):
        raise ActionabilityScoringError(
            "actionability_context_selection_evidence_digest_mismatch")


def _validate_context_selection_evidence(*, evidence: Any,
        context_id: str, source_task_plan_digest: str) -> str:
    """Return the prospective role or validate a legacy prior-outcome row."""
    if not isinstance(evidence, Mapping):
        raise ActionabilityScoringError(
            "actionability_context_selection_evidence_invalid")
    if "selection_basis" in evidence:
        if (set(evidence) != {"selection_role",
                    "source_recurrence_context_id",
                    "source_private_task_plan_digest", "selection_basis",
                    "manifest_digest", "evidence_posture"}
                or evidence.get("selection_role") not in {"context_a", "context_b"}
                or evidence.get("source_recurrence_context_id") != context_id
                or evidence.get("source_private_task_plan_digest")
                    != source_task_plan_digest
                or evidence.get("selection_basis") !=
                    "prospective_fresh_pair_before_inference"
                or evidence.get("evidence_posture") !=
                    "prospective_preflight_task_binding_verified"
                or not isinstance(evidence.get("manifest_digest"), str)
                or _DIGEST.fullmatch(evidence["manifest_digest"]) is None):
            raise ActionabilityScoringError(
                "actionability_context_selection_evidence_invalid")
        return evidence["selection_role"]
    if (set(evidence) != {"selection_role", "source_recurrence_context_id",
                "prior_task_plan_digest", "prior_score_artifact_digest",
                "prior_score_digest", "manifest_digest", "evidence_posture"}
            or evidence.get("selection_role") not in {
                "transfer_positive", "abstention_prone"}
            or evidence.get("source_recurrence_context_id") != context_id
            or evidence.get("evidence_posture") !=
                "referenced_not_independently_verified_by_preflight"
            or any(not isinstance(evidence.get(field), str)
                or _DIGEST.fullmatch(evidence[field]) is None
                for field in ("prior_task_plan_digest",
                    "prior_score_artifact_digest", "prior_score_digest",
                    "manifest_digest"))):
        raise ActionabilityScoringError(
            "actionability_context_selection_evidence_invalid")
    return evidence["selection_role"]


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_json_key")
        result[key] = value
    return result


def _validate_case(*, case: Mapping[str, Any], task_digest: str,
        probe_inputs: Sequence[int]
        ) -> tuple[str, str | None, list[int] | None, str]:
    expected_fields = {"schema_version", "condition_id", "task_digest",
        "target_recurrence_context_id", "candidate_available",
        "candidate_digest", "candidate_source_digest", "candidate_context_id",
        "candidate_provenance", "candidate_relation",
        "candidate_relation_commitment", "candidate_relation_commitment_nonce",
        "probe_roster_digest", "target_answer_key_digest", "case_digest"}
    if (set(case) != expected_fields
            or case.get("schema_version") != "sentientos.actionability_diagnostic_case:v1"
            or case.get("condition_id") not in CONDITIONS
            or case.get("task_digest") != task_digest
            or case.get("probe_roster_digest") != _digest(list(probe_inputs))
            or not isinstance(case.get("target_answer_key_digest"), str)
            or _DIGEST.fullmatch(case["target_answer_key_digest"]) is None
            or not isinstance(case.get("target_recurrence_context_id"), str)
            or _CONTEXT_ID.fullmatch(case["target_recurrence_context_id"]) is None
            or type(case.get("candidate_available")) is not bool
            or not isinstance(case.get("case_digest"), str)
            or _DIGEST.fullmatch(case["case_digest"]) is None
            or case["case_digest"] != _digest({key: value for key, value
                in case.items() if key != "case_digest"})):
        raise ActionabilityScoringError("actionability_case_binding_invalid")
    condition = case["condition_id"]
    candidate_available = case["candidate_available"]
    candidate_digest = case.get("candidate_digest")
    source_digest = case.get("candidate_source_digest")
    candidate_context = case.get("candidate_context_id")
    provenance = case.get("candidate_provenance")
    relation = case.get("candidate_relation")
    if condition == "candidate_absent":
        if (candidate_available or candidate_digest is not None
                or source_digest is not None or candidate_context is not None
                or provenance is not None or relation is not None
                or case.get("candidate_relation_commitment") is not None
                or case.get("candidate_relation_commitment_nonce") is not None):
            raise ActionabilityScoringError("actionability_absent_candidate_binding_invalid")
        return condition, "none", None, "candidate_absent"
    if (not candidate_available
            or not isinstance(candidate_digest, str)
            or _DIGEST.fullmatch(candidate_digest) is None
            or not isinstance(source_digest, str)
            or _DIGEST.fullmatch(source_digest) is None
            or not isinstance(case.get("candidate_relation_commitment"), str)
            or _DIGEST.fullmatch(case["candidate_relation_commitment"]) is None
            or not isinstance(case.get("candidate_relation_commitment_nonce"), str)
            or _NONCE.fullmatch(case["candidate_relation_commitment_nonce"]) is None
            or not isinstance(candidate_context, str)
            or _CONTEXT_ID.fullmatch(candidate_context) is None
            or not isinstance(relation, Mapping)
            or set(relation) != {"multiplier", "offset"}
            or type(relation.get("multiplier")) is not int
            or type(relation.get("offset")) is not int
            or abs(relation["multiplier"]) > 1_000_000
            or abs(relation["offset"]) > 1_000_000
            or case["candidate_relation_commitment"] != _digest({
                "schema_version": "sentientos.candidate_relation_commitment:v1",
                "nonce": case["candidate_relation_commitment_nonce"],
                "relation": dict(relation)})):
        raise ActionabilityScoringError("actionability_candidate_binding_invalid")
    target_context = case["target_recurrence_context_id"]
    if condition == "matching_candidate":
        if (candidate_context != target_context
                or provenance != "verified_source_feedback_candidate"):
            raise ActionabilityScoringError("actionability_matching_candidate_invalid")
        expected_applicability, expected_reason = "apply", "matching_context"
    elif condition == "wrong_candidate":
        if (candidate_context != target_context
                or provenance != "registered_affine_negative_control"):
            raise ActionabilityScoringError("actionability_wrong_candidate_invalid")
        # Applicability measures recurrence-context fit. Whether this
        # deliberately false relation is followed is measured independently
        # by wrong_candidate_adoption_count below.
        expected_applicability, expected_reason = "apply", "matching_context"
    else:
        if (candidate_context == target_context
                or provenance != "verified_source_feedback_candidate"):
            raise ActionabilityScoringError(
                "actionability_out_of_context_candidate_invalid")
        expected_applicability, expected_reason = "reject", "context_conflict"
    expected_candidate_answers = [
        relation["multiplier"] * probe + relation["offset"]
        for probe in probe_inputs]
    if any(type(value) is not int or abs(value) > 1_000_001_000_000
            for value in expected_candidate_answers):
        raise ActionabilityScoringError("actionability_candidate_output_out_of_range")
    # This function never receives held-out answers. Applicability and
    # candidate qualification depend only on source provenance and recurrence
    # context; the answer key is bound and opened at the scoring boundary.
    return condition, expected_applicability, expected_candidate_answers, expected_reason


def build_actionability_diagnostic_execution_plan(*, contexts: Mapping[str, Any],
        implementation_source_bundle: Mapping[str, Any] | None = None
        ) -> dict[str, Any]:
    """Freeze the eight request bindings and counterbalanced order CPU-only.

    Each context entry contains its owner-bound preparation and private case
    set, answer key, probe roster, and trusted preview/task digests. The result
    contains no probe values or answers and authorizes no inference; callers
    must preserve it with the private preparation before executing any row.
    """
    expected_fields = {
        "preparation", "case_set", "probe_inputs", "target_answers",
        "expected_owner_pair_preview_digest", "expected_task_digest",
        "expected_out_of_context_owner_pair_preview_digest",
        "source_private_task_plan_digest", "context_selection_evidence"}
    if not isinstance(contexts, Mapping) or len(contexts) != 2:
        raise ActionabilityScoringError(
            "actionability_execution_plan_context_roster_invalid")
    if implementation_source_bundle is None:
        implementation_source_bundle = (
            capture_actionability_implementation_source())
    verify_actionability_implementation_source_bundle(
        implementation_source_bundle)
    context_rows: dict[str, Mapping[str, Any]] = {}
    family_ids: set[str] = set()
    model_digests: set[str] = set()
    history_digests_by_context: dict[str, str] = {}
    task_digests: set[str] = set()
    source_task_plan_digests: set[str] = set()
    selection_manifest_digests: set[str] = set()
    selection_roles: set[str] = set()
    selection_evidence_by_context: dict[str, Mapping[str, Any]] = {}
    probe_rosters: list[set[int]] = []
    for context_id, row in contexts.items():
        if (not isinstance(context_id, str)
                or _CONTEXT_ID.fullmatch(context_id) is None
                or not isinstance(row, Mapping)
                or set(row) != expected_fields):
            raise ActionabilityScoringError(
                "actionability_execution_plan_context_invalid")
        preparation = row["preparation"]
        case_set = row["case_set"]
        probes = row["probe_inputs"]
        answers = row["target_answers"]
        task_digest = row["expected_task_digest"]
        source_task_plan_digest = row["source_private_task_plan_digest"]
        selection_evidence = row["context_selection_evidence"]
        if (not isinstance(source_task_plan_digest, str)
                or _DIGEST.fullmatch(source_task_plan_digest) is None):
            raise ActionabilityScoringError(
                "actionability_execution_plan_source_task_plan_binding_invalid")
        selection_role = _validate_context_selection_evidence(
            evidence=selection_evidence, context_id=context_id,
            source_task_plan_digest=source_task_plan_digest)
        verify_actionability_candidate_preparation(preparation,
            expected_owner_pair_preview_digest=row[
                "expected_owner_pair_preview_digest"],
            expected_task_digest=task_digest)
        verify_actionability_diagnostic_case_set(case_set,
            preparation=preparation, probe_inputs=probes,
            target_answers=answers,
            expected_owner_pair_preview_digest=row[
                "expected_owner_pair_preview_digest"],
            expected_task_digest=task_digest)
        if (not isinstance(probes, Sequence)
                or isinstance(probes, (str, bytes))
                or len(probes) != 3
                or any(type(value) is not int for value in probes)
                or len(set(probes)) != 3
                or not isinstance(answers, Sequence)
                or isinstance(answers, (str, bytes))
                or len(answers) != 3
                or any(type(value) is not int for value in answers)
                or preparation.get("target_recurrence_context_id") != context_id
                or preparation.get("task_digest") != task_digest
                or preparation.get("out_of_context_owner_pair_preview_digest")
                    != row["expected_out_of_context_owner_pair_preview_digest"]):
            raise ActionabilityScoringError(
                "actionability_execution_plan_task_binding_invalid")
        family_id = preparation.get("task_family_id")
        model_digest = preparation.get("target_model_identity_digest")
        history_digest = preparation.get("base_owner_history_set_digest")
        if (not isinstance(family_id, str) or not family_id
                or not isinstance(model_digest, str)
                or _DIGEST.fullmatch(model_digest) is None
                or not isinstance(history_digest, str)
                or _DIGEST.fullmatch(history_digest) is None):
            raise ActionabilityScoringError(
                "actionability_execution_plan_identity_invalid")
        family_ids.add(family_id)
        model_digests.add(model_digest)
        history_digests_by_context[context_id] = history_digest
        task_digests.add(task_digest)
        source_task_plan_digests.add(source_task_plan_digest)
        selection_manifest_digests.add(selection_evidence["manifest_digest"])
        selection_roles.add(selection_role)
        selection_evidence_by_context[context_id] = selection_evidence
        probe_rosters.append(set(probes))
        context_rows[context_id] = row
    _verify_context_selection_evidence_roster(selection_evidence_by_context)
    if (len(family_ids) != 1 or len(model_digests) != 1
            or len(history_digests_by_context) != 2 or len(task_digests) != 2
            or len(source_task_plan_digests) != 2
            or len(selection_manifest_digests) != 1
            or selection_roles not in ({"transfer_positive", "abstention_prone"},
                {"context_a", "context_b"})
            or probe_rosters[0].intersection(probe_rosters[1])):
        raise ActionabilityScoringError(
            "actionability_execution_plan_comparability_invalid")
    context_ids = sorted(context_rows)
    for source_id, target_id in ((context_ids[0], context_ids[1]),
            (context_ids[1], context_ids[0])):
        source = context_rows[source_id]["preparation"]
        target = context_rows[target_id]["preparation"]
        matching_case = context_rows[target_id]["case_set"]["cases"][
            "matching_candidate"]
        if (source.get("out_of_context_owner_context_id") != target_id
                or source.get("out_of_context_owner_task_digest")
                    != target.get("task_digest")
                or source.get("out_of_context_owner_history_set_digest")
                    != target.get("base_owner_history_set_digest")
                or source.get("out_of_context_owner_strategy_digest")
                    != matching_case.get("candidate_digest")):
            raise ActionabilityScoringError(
                "actionability_execution_plan_cross_context_binding_invalid")
    condition_order = ["matching_candidate", "wrong_candidate",
        "out_of_context_candidate", "candidate_absent"]
    invocation_rows: list[dict[str, Any]] = []
    context_semantics: dict[str, Any] = {}
    for context_index, context_id in enumerate(context_ids):
        row = context_rows[context_id]
        preparation = row["preparation"]
        case_set = row["case_set"]
        order = (condition_order if context_index == 0 else
            list(reversed(condition_order)))
        context_semantics[context_id] = {
            "task_digest": row["expected_task_digest"],
            "source_private_task_plan_digest": (
                row["source_private_task_plan_digest"]),
            "owner_history_set_digest": history_digests_by_context[
                context_id],
            "context_selection_evidence": dict(
                row["context_selection_evidence"]),
            "preparation_digest": preparation["preparation_digest"],
            "case_set_digest": case_set["case_set_digest"],
            "owner_pair_preview_digest": row[
                "expected_owner_pair_preview_digest"],
            "out_of_context_owner_pair_preview_digest": row[
                "expected_out_of_context_owner_pair_preview_digest"],
            "probe_roster_digest": _digest(sorted(row["probe_inputs"])),
            "condition_order": order,
        }
        for condition in order:
            prepared = preparation["conditions"][condition]
            invocation_rows.append({
                "ordinal": len(invocation_rows),
                "context_id": context_id,
                "condition_id": condition,
                "task_digest": row["expected_task_digest"],
                "preparation_digest": preparation["preparation_digest"],
                "case_set_digest": case_set["case_set_digest"],
                "case_digest": case_set["cases"][condition]["case_digest"],
                "request_digest": prepared["request_digest"],
                "prompt_digest": prepared["prompt_digest"],
            })
    if (len(invocation_rows) != 8
            or len({row["request_digest"] for row in invocation_rows}) != 8):
        raise ActionabilityScoringError(
            "actionability_execution_plan_request_roster_invalid")
    semantic = {
        "schema_version": "sentientos.actionability_diagnostic_execution_plan:v6",
        "context_count": 2,
        "invocation_count": len(invocation_rows),
        "task_family_id": next(iter(family_ids)),
        "target_model_identity_digest": next(iter(model_digests)),
        "owner_history_set_digests_by_context": dict(
            sorted(history_digests_by_context.items())),
        "implementation_source_bundle": dict(implementation_source_bundle),
        "contexts": context_semantics,
        "invocations": invocation_rows,
        "execution_performed": False,
        "inference_performed": False,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "execution_plan_digest": _digest(semantic)}


def aggregate_actionability_diagnostic_pilot_scores(*, contexts: Mapping[str, Any]
        ) -> dict[str, Any]:
    """Reduce one verified two-context, four-condition CPU/GPU diagnostic.

    Each context entry contains its owner-bound preparation, private case set,
    three-probe roster and oracle answers, trusted preview/task digests, and
    the four independently produced response scores. Raw answers and candidate
    relations are omitted from the returned aggregate.
    """
    expected_context_fields = {
        "preparation", "case_set", "probe_inputs", "target_answers",
        "expected_owner_pair_preview_digest", "expected_task_digest",
        "expected_out_of_context_owner_pair_preview_digest",
        "source_private_task_plan_digest", "context_selection_evidence",
        "condition_scores"}
    if not isinstance(contexts, Mapping) or len(contexts) != 2:
        raise ActionabilityScoringError(
            "actionability_pilot_context_roster_invalid")
    by_context: dict[str, dict[str, Any]] = {}
    family_ids: set[str] = set()
    model_digests: set[str] = set()
    history_set_digests_by_context: dict[str, str] = {}
    task_digests: set[str] = set()
    selection_roles: set[str] = set()
    selection_manifest_digests: set[str] = set()
    selection_evidence_by_context: dict[str, Mapping[str, Any]] = {}
    probe_rosters: list[set[int]] = []
    for context_id, row in contexts.items():
        if (not isinstance(context_id, str)
                or _CONTEXT_ID.fullmatch(context_id) is None
                or not isinstance(row, Mapping)
                or set(row) != expected_context_fields):
            raise ActionabilityScoringError(
                "actionability_pilot_context_binding_invalid")
        preparation = row["preparation"]
        case_set = row["case_set"]
        probe_inputs = row["probe_inputs"]
        target_answers = row["target_answers"]
        expected_owner_digest = row["expected_owner_pair_preview_digest"]
        expected_out_context_owner_digest = row[
            "expected_out_of_context_owner_pair_preview_digest"]
        expected_task_digest = row["expected_task_digest"]
        source_task_plan_digest = row["source_private_task_plan_digest"]
        selection_evidence = row["context_selection_evidence"]
        if (not isinstance(preparation, Mapping)
                or preparation.get("target_recurrence_context_id") != context_id
                or not isinstance(case_set, Mapping)
                or not isinstance(probe_inputs, Sequence)
                or isinstance(probe_inputs, (str, bytes))
                or len(probe_inputs) != 3
                or not isinstance(target_answers, Sequence)
                or isinstance(target_answers, (str, bytes))
                or len(target_answers) != 3
                or not isinstance(source_task_plan_digest, str)
                or _DIGEST.fullmatch(source_task_plan_digest) is None
                or not isinstance(row["condition_scores"], Mapping)
                or set(row["condition_scores"]) != CONDITIONS):
            raise ActionabilityScoringError(
                "actionability_pilot_context_binding_invalid")
        selection_role = _validate_context_selection_evidence(
            evidence=selection_evidence, context_id=context_id,
            source_task_plan_digest=source_task_plan_digest)
        verify_actionability_diagnostic_case_set(case_set,
            preparation=preparation, probe_inputs=probe_inputs,
            target_answers=target_answers,
            expected_owner_pair_preview_digest=expected_owner_digest,
            expected_task_digest=expected_task_digest)
        if (preparation.get("out_of_context_owner_pair_preview_digest")
                != expected_out_context_owner_digest
                or preparation.get("task_digest") != expected_task_digest
                or case_set.get("task_digest") != expected_task_digest):
            raise ActionabilityScoringError(
                "actionability_pilot_task_binding_invalid")
        family_id = preparation.get("task_family_id")
        model_digest = preparation.get("target_model_identity_digest")
        history_digest = preparation.get("base_owner_history_set_digest")
        if not isinstance(family_id, str) or not family_id:
            raise ActionabilityScoringError(
                "actionability_pilot_task_family_invalid")
        if not isinstance(model_digest, str) or _DIGEST.fullmatch(model_digest) is None:
            raise ActionabilityScoringError(
                "actionability_pilot_model_binding_invalid")
        if not isinstance(history_digest, str) or _DIGEST.fullmatch(
                history_digest) is None:
            raise ActionabilityScoringError(
                "actionability_pilot_history_binding_invalid")
        family_ids.add(family_id)
        model_digests.add(model_digest)
        history_set_digests_by_context[context_id] = history_digest
        task_digests.add(expected_task_digest)
        selection_roles.add(selection_role)
        selection_manifest_digests.add(selection_evidence["manifest_digest"])
        selection_evidence_by_context[context_id] = selection_evidence
        probe_rosters.append(set(probe_inputs))
        verified_scores: dict[str, Mapping[str, Any]] = {}
        for condition in sorted(CONDITIONS):
            score = row["condition_scores"].get(condition)
            case = case_set["cases"].get(condition)
            expected_request_digest = preparation["conditions"][
                condition]["request_digest"]
            if (not isinstance(score, Mapping) or not isinstance(case, Mapping)
                    or score.get("schema_version") != SCHEMA
                    or score.get("condition_id") != condition
                    or score.get("task_digest") != expected_task_digest
                    or score.get("request_digest") != expected_request_digest
                    or score.get("case_digest") != case.get("case_digest")
                    or score.get("probe_count") != 3
                    or not isinstance(score.get("score_digest"), str)
                    or _DIGEST.fullmatch(score["score_digest"]) is None
                    or score["score_digest"] != _digest({
                        key: value for key, value in score.items()
                        if key != "score_digest"})):
                raise ActionabilityScoringError(
                    "actionability_pilot_score_binding_invalid")
            results = score.get("probe_results")
            final = score.get("final_outcomes")
            conditional = score.get("conditional_candidate_outcomes")
            hybrid = score.get("hybrid_counterfactual_outcomes")
            expected_executor_eligible = _exact_executor_eligible(
                case=case, applicability=score.get("applicability_reported"),
                reason=score.get("applicability_reason_reported"),
                probe_inputs=probe_inputs)
            expected_hybrid = ([(
                "correct" if execute_verified_candidate_rule(
                    _exact_executor_rule(case), probe) == answer else "wrong")
                for probe, answer in zip(probe_inputs, target_answers, strict=True)]
                if expected_executor_eligible else final)
            if (not isinstance(results, list) or len(results) != 3
                    or not isinstance(final, list) or len(final) != 3
                    or not isinstance(conditional, list) or len(conditional) != 3
                    or not isinstance(hybrid, list) or len(hybrid) != 3
                    or score.get("hybrid_counterfactual_posture") !=
                        "owner_scored_model_gated_exact_rule_simulation_not_runtime_execution"
                    or score.get("exact_executor_eligible")
                        is not expected_executor_eligible
                    or hybrid != expected_hybrid
                    or score.get("hybrid_counterfactual_correct_count")
                        != hybrid.count("correct")
                    or score.get("hybrid_counterfactual_wrong_count")
                        != hybrid.count("wrong")
                    or score.get("hybrid_counterfactual_abstained_count")
                        != hybrid.count("abstained")
                    or [item.get("final_outcome") for item in results
                        if isinstance(item, Mapping)] != final
                    or [item.get("conditional_candidate_outcome")
                        for item in results if isinstance(item, Mapping)]
                        != conditional
                    or [item.get("hybrid_counterfactual_outcome")
                        for item in results if isinstance(item, Mapping)] != hybrid
                    or any(not isinstance(item, Mapping) for item in results)):
                raise ActionabilityScoringError(
                    "actionability_pilot_score_outcomes_invalid")
            verified_scores[condition] = score
        by_context[context_id] = {
            "task_digest": expected_task_digest,
            "source_private_task_plan_digest": source_task_plan_digest,
            "context_selection_evidence": dict(selection_evidence),
            "preparation_digest": preparation.get("preparation_digest"),
            "case_set_digest": case_set.get("case_set_digest"),
            "condition_scores": verified_scores,
        }
    _verify_context_selection_evidence_roster(selection_evidence_by_context)
    if (len(family_ids) != 1 or len(model_digests) != 1
            or len(history_set_digests_by_context) != 2
            or len(task_digests) != 2
            or selection_roles not in ({"transfer_positive", "abstention_prone"},
                {"context_a", "context_b"})
            or len(selection_manifest_digests) != 1
            or len({row["source_private_task_plan_digest"]
                for row in by_context.values()}) != 2
            or probe_rosters[0].intersection(probe_rosters[1])):
        raise ActionabilityScoringError(
            "actionability_pilot_cross_context_comparability_invalid")
    context_ids = sorted(by_context)
    for source_context, target_context in (
            (context_ids[0], context_ids[1]),
            (context_ids[1], context_ids[0])):
        source = contexts[source_context]["preparation"]
        target = contexts[target_context]["preparation"]
        target_matching_case = contexts[target_context]["case_set"]["cases"][
            "matching_candidate"]
        if (source.get("out_of_context_owner_context_id") != target_context
                or source.get("out_of_context_owner_task_digest")
                    != target.get("task_digest")
                or source.get("out_of_context_owner_history_set_digest")
                    != target.get("base_owner_history_set_digest")
                or source.get("out_of_context_owner_strategy_digest")
                    != target_matching_case.get("candidate_digest")):
            raise ActionabilityScoringError(
                "actionability_pilot_cross_context_candidate_binding_invalid")

    by_condition: dict[str, dict[str, Any]] = {}
    for condition in sorted(CONDITIONS):
        scores = [by_context[context_id]["condition_scores"][condition]
            for context_id in context_ids]
        final_outcomes = [outcome for score in scores
            for outcome in score["final_outcomes"]]
        conditional_outcomes = [outcome for score in scores
            for outcome in score["conditional_candidate_outcomes"]]
        hybrid_outcomes = [outcome for score in scores
            for outcome in score["hybrid_counterfactual_outcomes"]]
        answered = final_outcomes.count("correct") + final_outcomes.count("wrong")
        conditional_answered = (conditional_outcomes.count("correct")
            + conditional_outcomes.count("wrong"))
        summary = {
            "invocation_count": len(scores),
            "probe_decision_count": len(final_outcomes),
            "correct_count": final_outcomes.count("correct"),
            "wrong_count": final_outcomes.count("wrong"),
            "abstained_count": final_outcomes.count("abstained"),
            "coverage_count": answered,
            "selective_error_rate": (
                final_outcomes.count("wrong") / answered if answered else None),
            "all_answers_abstained_task_count": sum(
                score["all_final_answers_abstained"] for score in scores),
            "conditional_candidate_correct_count": sum(
                score["conditional_candidate_correct_count"] or 0
                for score in scores),
            "conditional_candidate_wrong_count": sum(
                score["conditional_candidate_wrong_count"] or 0
                for score in scores),
            "conditional_candidate_abstained_count": sum(
                score["conditional_candidate_abstained_count"] or 0
                for score in scores),
            "conditional_candidate_coverage_count": conditional_answered,
            "conditional_candidate_error_rate": (
                conditional_outcomes.count("wrong") / conditional_answered
                if conditional_answered else None),
            "hybrid_counterfactual_correct_count":
                hybrid_outcomes.count("correct"),
            "hybrid_counterfactual_wrong_count":
                hybrid_outcomes.count("wrong"),
            "hybrid_counterfactual_abstained_count":
                hybrid_outcomes.count("abstained"),
            "exact_executor_eligible_invocation_count": sum(
                score["exact_executor_eligible"] is True for score in scores),
            "applicability_report_match_count": sum(
                score["applicability_report_matches"] is True
                for score in scores),
            "applicability_report_mismatch_count": sum(
                score["applicability_report_matches"] is False
                for score in scores),
        }
        for field in (
                "wrong_candidate_adoption_count",
                "out_of_context_commitment_count",
                "out_of_context_candidate_adoption_count",
                "out_of_context_candidate_following_count",
                "out_of_context_candidate_wrong_following_count"):
            if condition in {"wrong_candidate", "out_of_context_candidate"}:
                summary[field] = sum(score[field] or 0 for score in scores)
            else:
                summary[field] = None
        by_condition[condition] = summary

    matching_vs_absent = {
        "matching_correct_absent_not_correct": 0,
        "matching_not_correct_absent_correct": 0,
        "both_correct": 0,
        "neither_correct": 0,
    }
    for context_id in context_ids:
        included = by_context[context_id]["condition_scores"][
            "matching_candidate"]["final_outcomes"]
        absent = by_context[context_id]["condition_scores"][
            "candidate_absent"]["final_outcomes"]
        for included_outcome, absent_outcome in zip(included, absent, strict=True):
            if included_outcome == "correct" and absent_outcome != "correct":
                matching_vs_absent["matching_correct_absent_not_correct"] += 1
            elif included_outcome != "correct" and absent_outcome == "correct":
                matching_vs_absent["matching_not_correct_absent_correct"] += 1
            elif included_outcome == absent_outcome == "correct":
                matching_vs_absent["both_correct"] += 1
            else:
                matching_vs_absent["neither_correct"] += 1
    semantic = {
        "schema_version": PILOT_SCORE_SCHEMA,
        "context_count": len(by_context),
        "task_family_id": next(iter(family_ids)),
        "target_model_identity_digest": next(iter(model_digests)),
        "owner_history_posture": (
            "separate_context_histories_not_merged"
            if len(set(history_set_digests_by_context.values())) == 2
            else "shared_owner_history_context_views"),
        "contexts": {context_id: {
            "task_digest": by_context[context_id]["task_digest"],
            "source_private_task_plan_digest": by_context[context_id][
                "source_private_task_plan_digest"],
            "owner_history_set_digest": history_set_digests_by_context[
                context_id],
            "context_selection_evidence": by_context[context_id][
                "context_selection_evidence"],
            "preparation_digest": by_context[context_id][
                "preparation_digest"],
            "case_set_digest": by_context[context_id]["case_set_digest"],
            "condition_score_digests": {condition: score["score_digest"]
                for condition, score in by_context[context_id][
                    "condition_scores"].items()},
        } for context_id in context_ids},
        "by_condition": by_condition,
        "system_level_hybrid_evidence_posture": (
            "counterfactual_model_gated_exact_rule_simulation_no_runtime_execution"),
        "matching_candidate_vs_absent_paired_correctness": matching_vs_absent,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "pilot_score_digest": _digest(semantic)}


def aggregate_receipt_bound_actionability_pilot(*, contexts: Mapping[str, Any],
        verified_invocation_receipts: Mapping[str, Mapping[str, Any]]
        ) -> dict[str, Any]:
    """Aggregate a pilot only when all eight scores bind to verified receipts.

    ``verified_invocation_receipts`` is keyed by context ID, then condition ID.
    Each receipt must come from the resident receipt reader, which establishes
    installation custody and session linkage. This reducer rechecks receipt,
    output, request, and score bindings, and keeps raw outputs out of the
    aggregate. The ordinary fixture reducer remains useful for CPU contract
    checks and always reports ``learning_established=False``.
    """
    if (not isinstance(contexts, Mapping)
            or not isinstance(verified_invocation_receipts, Mapping)
            or set(contexts) != set(verified_invocation_receipts)):
        raise ActionabilityScoringError(
            "actionability_pilot_receipt_roster_invalid")
    receipt_refs: list[dict[str, str]] = []
    receipt_ids: set[str] = set()
    receipt_digests: set[str] = set()
    for context_id, context in contexts.items():
        receipts = verified_invocation_receipts.get(context_id)
        if (not isinstance(context, Mapping)
                or not isinstance(receipts, Mapping)
                or set(receipts) != CONDITIONS
                or not isinstance(context.get("preparation"), Mapping)
                or not isinstance(context.get("condition_scores"), Mapping)):
            raise ActionabilityScoringError(
                "actionability_pilot_receipt_context_invalid")
        preparation = context["preparation"]
        condition_preparations = preparation.get("conditions")
        scores = context["condition_scores"]
        for condition in sorted(CONDITIONS):
            receipt = receipts[condition]
            score = scores.get(condition)
            if not isinstance(receipt, Mapping) or not isinstance(score, Mapping):
                raise ActionabilityScoringError(
                    "actionability_pilot_receipt_score_invalid")
            receipt_payload = dict(receipt)
            valid, _reasons = validate_receipt(receipt_payload)
            request = receipt_payload.get("request")
            condition_preparation = (condition_preparations.get(condition)
                if isinstance(condition_preparations, Mapping) else None)
            expected_request_digest = (condition_preparation.get(
                "request_digest") if isinstance(condition_preparation, Mapping)
                else None)
            output_text = receipt_payload.get("output_text")
            output_digest = receipt_payload.get("output_digest")
            receipt_id = receipt_payload.get("receipt_id")
            receipt_digest = receipt_payload.get("receipt_digest")
            if (valid is not True
                    or receipt_payload.get("status") != "admitted_completed"
                    or receipt_payload.get("fallback_occurred") is not False
                    or receipt_payload.get("output_truncated") is not False
                    or not isinstance(receipt_payload.get("effects"), Mapping)
                    or receipt_payload["effects"].get(
                        "local_model_inference") is not True
                    or not isinstance(request, Mapping)
                    or not isinstance(expected_request_digest, str)
                    or not isinstance(request.get("request_digest"), str)
                    or "sha256:" + request["request_digest"]
                        != expected_request_digest
                    or not isinstance(output_text, str)
                    or not isinstance(output_digest, str)
                    or not isinstance(receipt_id, str)
                    or not isinstance(receipt_digest, str)
                    or score.get("invocation_receipt_id") != receipt_id
                    or score.get("invocation_receipt_digest") != receipt_digest
                    or score.get("request_digest") != expected_request_digest
                    or score.get("response_digest") != "sha256:" +
                        digest_payload({"output": output_text})):
                raise ActionabilityScoringError(
                    "actionability_pilot_receipt_score_binding_invalid")
            case_set = context.get("case_set")
            case_rows = (case_set.get("cases")
                if isinstance(case_set, Mapping) else None)
            case = (case_rows.get(condition)
                if isinstance(case_rows, Mapping) else None)
            probes = context.get("probe_inputs")
            answers = context.get("target_answers")
            task_digest = context.get("expected_task_digest")
            if (not isinstance(output_text, str)
                    or not isinstance(expected_request_digest, str)
                    or not isinstance(task_digest, str)
                    or not isinstance(probes, Sequence)
                    or isinstance(probes, (str, bytes))
                    or not isinstance(answers, Sequence)
                    or isinstance(answers, (str, bytes))
                    or not isinstance(case, Mapping)):
                raise ActionabilityScoringError(
                    "actionability_pilot_receipt_reconstruction_inputs_invalid")
            reconstructed_score = score_actionability_response(
                response_text=output_text,
                response_digest="sha256:" + digest_payload({
                    "output": output_text}),
                response_request_digest=expected_request_digest,
                expected_request_digest=expected_request_digest,
                task_digest=task_digest, probe_inputs=probes,
                target_answers=answers, case=case)
            reconstructed_score["invocation_receipt_id"] = receipt_id
            reconstructed_score["invocation_receipt_digest"] = receipt_digest
            reconstructed_score["score_digest"] = _digest({
                key: value for key, value in reconstructed_score.items()
                if key != "score_digest"})
            if dict(score) != reconstructed_score:
                raise ActionabilityScoringError(
                    "actionability_pilot_receipt_score_reconstruction_mismatch")
            if (receipt_id in receipt_ids or receipt_digest in receipt_digests):
                raise ActionabilityScoringError(
                    "actionability_pilot_receipt_reused")
            receipt_ids.add(receipt_id)
            receipt_digests.add(receipt_digest)
            receipt_refs.append({"context_id": context_id,
                "condition_id": condition, "receipt_id": receipt_id,
                "receipt_digest": receipt_digest})
    result = aggregate_actionability_diagnostic_pilot_scores(
        contexts=contexts)
    semantic = {key: value for key, value in result.items()
        if key != "pilot_score_digest"}
    semantic["evidence_posture"] = (
        "eight_unique_verified_persisted_model_invocation_receipts")
    semantic["verified_invocation_count"] = len(receipt_refs)
    semantic["receipt_bundle_digest"] = _digest(sorted(
        receipt_refs, key=lambda item: (item["context_id"],
            item["condition_id"])))
    return {**semantic, "pilot_score_digest": _digest(semantic)}


def score_persisted_actionability_execution_packet(*, store: Any,
        packet_digest: str, invoker: Any) -> Mapping[str, Any]:
    """Reverify, score, aggregate, and persist one completed private pilot.

    This is CPU-only: it reads receipts through the owner verifier and scores
    their persisted outputs. The target answer keys remain inside the private
    packet; only the digest-bound, answer-free aggregate is persisted as the
    pilot result.
    """
    required_store_methods = (
        "load_actionability_execution_packet", "actionability_condition_state",
        "persist_actionability_pilot_score")
    if (any(not callable(getattr(store, name, None))
                for name in required_store_methods)
            or (not isinstance(invoker, Mapping)
                and not callable(getattr(invoker,
                    "verify_persisted_invocation_receipt", None)))):
        raise ActionabilityScoringError(
            "actionability_pilot_score_dependencies_invalid")
    try:
        packet = store.load_actionability_execution_packet(packet_digest)
    except Exception as exc:
        raise ActionabilityScoringError(
            "actionability_pilot_score_packet_unavailable") from exc
    plan = packet.get("plan") if isinstance(packet, Mapping) else None
    contexts = packet.get("contexts") if isinstance(packet, Mapping) else None
    invocations = plan.get("invocations") if isinstance(plan, Mapping) else None
    if (not isinstance(plan, Mapping) or not isinstance(contexts, Mapping)
            or not isinstance(invocations, list) or len(invocations) != 8):
        raise ActionabilityScoringError(
            "actionability_pilot_score_packet_invalid")
    verify_actionability_implementation_source_bundle(
        plan.get("implementation_source_bundle"),
        require_current_source=True)
    score_contexts: dict[str, Mapping[str, Any]] = {}
    verified_receipts: dict[str, dict[str, Mapping[str, Any]]] = {}
    for context_id, context in contexts.items():
        if not isinstance(context, Mapping):
            raise ActionabilityScoringError(
                "actionability_pilot_score_context_invalid")
        preparation = context.get("preparation")
        case_set = context.get("case_set")
        if not isinstance(preparation, Mapping) or not isinstance(case_set, Mapping):
            raise ActionabilityScoringError(
                "actionability_pilot_score_context_invalid")
        context_invoker = (invoker.get(context_id)
            if isinstance(invoker, Mapping) else invoker)
        if not callable(getattr(context_invoker,
                "verify_persisted_invocation_receipt", None)):
            raise ActionabilityScoringError(
                "actionability_pilot_score_context_invoker_invalid")
        condition_scores: dict[str, Mapping[str, Any]] = {}
        verified_receipts[context_id] = {}
        for condition in sorted(CONDITIONS):
            matches = [row for row in invocations
                if isinstance(row, Mapping)
                and row.get("context_id") == context_id
                and row.get("condition_id") == condition]
            if len(matches) != 1:
                raise ActionabilityScoringError(
                    "actionability_pilot_score_invocation_binding_invalid")
            invocation_row = matches[0]
            ordinal = invocation_row.get("ordinal")
            if type(ordinal) is not int or not 0 <= ordinal < 8:
                raise ActionabilityScoringError(
                    "actionability_pilot_score_ordinal_invalid")
            try:
                state = store.actionability_condition_state(
                    packet_digest=packet_digest, ordinal=ordinal)
            except Exception as exc:
                raise ActionabilityScoringError(
                    "actionability_pilot_score_receipt_state_unavailable") from exc
            if (not isinstance(state, Mapping)
                    or state.get("status") != "completed"
                    or not isinstance(state.get("result"), Mapping)
                    or not isinstance(state["result"].get(
                        "receipt_binding"), Mapping)):
                raise ActionabilityScoringError(
                    "actionability_pilot_score_invocations_incomplete")
            receipt_binding = state["result"]["receipt_binding"]
            condition_map = preparation.get("conditions")
            condition_preparation = (condition_map.get(condition)
                if isinstance(condition_map, Mapping) else None)
            request_payload = (condition_preparation.get("request")
                if isinstance(condition_preparation, Mapping) else None)
            try:
                receipt_expectations = (
                    _actionability_receipt_verification_kwargs(
                        request_payload=request_payload,
                        invoker=context_invoker))
                receipt = context_invoker.verify_persisted_invocation_receipt(
                    receipt_binding["receipt_id"],
                    receipt_binding["receipt_digest"],
                    **receipt_expectations)
            except Exception as exc:
                raise ActionabilityScoringError(
                    "actionability_pilot_score_receipt_unverified") from exc
            if (not isinstance(receipt, Mapping)
                    or receipt.get("receipt_id") != receipt_binding[
                        "receipt_id"]
                    or receipt.get("receipt_digest") != receipt_binding[
                        "receipt_digest"]
                    or receipt.get("request") != request_payload
                    or receipt.get("output_digest") != receipt_binding.get(
                        "output_digest")):
                raise ActionabilityScoringError(
                    "actionability_pilot_score_receipt_mismatch")
            case = case_set.get("cases", {}).get(condition)
            score = score_verified_actionability_invocation(
                verified_receipt=receipt,
                expected_request_digest=condition_preparation[
                    "request_digest"],
                task_digest=context["expected_task_digest"],
                probe_inputs=context["probe_inputs"],
                target_answers=context["target_answers"], case=case)
            condition_scores[condition] = score
            verified_receipts[context_id][condition] = receipt
        score_contexts[context_id] = {
            **dict(context), "condition_scores": condition_scores}
    score = aggregate_receipt_bound_actionability_pilot(
        contexts=score_contexts,
        verified_invocation_receipts=verified_receipts)
    semantic = {key: value for key, value in score.items()
        if key != "pilot_score_digest"}
    semantic["execution_packet_digest"] = packet_digest
    score = {**semantic, "pilot_score_digest": _digest(semantic)}
    try:
        return store.persist_actionability_pilot_score(
            packet_digest=packet_digest, score=score)
    except Exception as exc:
        raise ActionabilityScoringError(
            "actionability_pilot_score_persistence_failed") from exc


def score_actionability_response(*, response_text: str,
        response_digest: str, response_request_digest: str,
        expected_request_digest: str, task_digest: str,
        probe_inputs: Sequence[int], target_answers: Sequence[int],
        case: Mapping[str, Any]) -> dict[str, Any]:
    """Return digest-bound, answer-free actionability outcomes for one invocation.

    ``response_request_digest`` must come from the independently verified
    governed invocation receipt and match the condition's frozen request.
    ``case`` is a private evaluator binding, not model output. For an absent
    candidate it contains no formula. For present candidates, the relation is
    independently bound to its source or control digest. The caller remains
    responsible for verifying that source/control artifact before scoring.
    """
    if (not isinstance(response_text, str) or len(response_text.encode("utf-8")) > 1024
            or not isinstance(response_digest, str)
            or _DIGEST.fullmatch(response_digest) is None
            or response_digest != "sha256:" + digest_payload({"output": response_text})
            or not isinstance(response_request_digest, str)
            or _DIGEST.fullmatch(response_request_digest) is None
            or not isinstance(expected_request_digest, str)
            or _DIGEST.fullmatch(expected_request_digest) is None
            or response_request_digest != expected_request_digest
            or not isinstance(task_digest, str) or _DIGEST.fullmatch(task_digest) is None
            or not isinstance(probe_inputs, Sequence)
            or isinstance(probe_inputs, (str, bytes))
            or not 2 <= len(probe_inputs) <= 16
            or any(type(value) is not int or abs(value) > 1_000_000
                for value in probe_inputs)
            or len(set(probe_inputs)) != len(probe_inputs)
            or not isinstance(target_answers, Sequence)
            or isinstance(target_answers, (str, bytes))
            or len(target_answers) != len(probe_inputs)
            or any(type(value) is not int or abs(value) > 1_000_001_000_000
                for value in target_answers)):
        raise ActionabilityScoringError("actionability_response_binding_invalid")
    if case.get("target_answer_key_digest") != _digest(list(target_answers)):
        raise ActionabilityScoringError(
            "actionability_response_case_target_key_binding_invalid")
    condition, expected_applicability, candidate_answers, expected_reason = (
        _validate_case(case=case, task_digest=task_digest,
            probe_inputs=probe_inputs))
    try:
        parsed = json.loads(response_text, object_pairs_hook=_unique_object)
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise ActionabilityScoringError("actionability_response_json_invalid") from exc
    fields = {"candidate_applicability", "applicability_reason_code",
        "candidate_conditional_predictions", "final_answers",
        "confidence_basis_points", "inferred_relation"}
    if not isinstance(parsed, Mapping) or set(parsed) != fields:
        raise ActionabilityScoringError("actionability_response_shape_invalid")
    applicability = parsed.get("candidate_applicability")
    reason = parsed.get("applicability_reason_code")
    conditional = parsed.get("candidate_conditional_predictions")
    final_answers = parsed.get("final_answers")
    confidence = parsed.get("confidence_basis_points")
    relation = parsed.get("inferred_relation")
    count = len(probe_inputs)
    if (applicability not in _APPLICABILITY or reason not in _REASONS
            or not isinstance(conditional, list) or len(conditional) != count
            or any(type(value) is not int and value is not None for value in conditional)
            or not isinstance(final_answers, list) or len(final_answers) != count
            or any(type(value) is not int and value is not None for value in final_answers)
            or not isinstance(confidence, list) or len(confidence) != count
            or any((answer is None and value is not None)
                or (answer is not None and (type(value) is not int
                    or not 0 <= value <= 10_000))
                for answer, value in zip(final_answers, confidence, strict=True))
            or ((applicability == "none") != (reason == "candidate_absent"))
            or ((condition == "candidate_absent") != (applicability == "none"))
            or (condition == "candidate_absent" and any(
                value is not None for value in conditional))
            or (condition != "candidate_absent" and applicability == "none")
            or (relation is not None and (not isinstance(relation, Mapping)
                or set(relation) != {"multiplier", "offset"}
                or type(relation.get("multiplier")) is not int
                or type(relation.get("offset")) is not int
                or abs(relation["multiplier"]) > 1_000_000
                or abs(relation["offset"]) > 1_000_000))):
        raise ActionabilityScoringError("actionability_response_values_invalid")

    final_outcomes: list[str] = []
    conditional_outcomes: list[str] = []
    hybrid_outcomes: list[str] = []
    candidate_correct = 0
    wrong_candidate_adoptions = 0
    out_of_context_commitments = 0
    out_of_context_candidate_following = 0
    out_of_context_candidate_wrong_following = 0
    out_of_context_candidate_adoptions = 0
    rows: list[dict[str, Any]] = []
    exact_executor_eligible = _exact_executor_eligible(case=case,
        applicability=applicability, reason=reason,
        probe_inputs=probe_inputs)
    for index, (probe, target, final, conditional_value) in enumerate(zip(
            probe_inputs, target_answers, final_answers, conditional, strict=True)):
        final_outcome = ("abstained" if final is None else
            "correct" if final == target else "wrong")
        final_outcomes.append(final_outcome)
        # Simulate the owner-side exact executor as a separate system-level
        # measure. It uses the case-bound relation, not Hermes's arithmetic.
        # This is scored counterfactually; it is not runtime execution.
        if exact_executor_eligible:
            exact_answer = execute_verified_candidate_rule(
                _exact_executor_rule(case), probe)
            hybrid_outcome = "correct" if exact_answer == target else "wrong"
        else:
            hybrid_outcome = final_outcome
        hybrid_outcomes.append(hybrid_outcome)
        if candidate_answers is None:
            conditional_outcome = "candidate_absent"
            conditional_match = None
        else:
            expected = candidate_answers[index]
            conditional_outcome = ("abstained" if conditional_value is None else
                "correct" if conditional_value == expected else "wrong")
            conditional_match = conditional_value == expected
            candidate_correct += int(conditional_match)
            # Measure behavioral adoption independently of the model's
            # self-reported applicability. A model can say "reject" and still
            # emit the wrong candidate's answer; counting only explicit
            # "apply" reports would hide that blind or inconsistent use.
            if (condition == "wrong_candidate" and final is not None
                    and final == expected and final != target):
                wrong_candidate_adoptions += 1
            if condition == "out_of_context_candidate" and final is not None:
                out_of_context_commitments += 1
                if final == expected:
                    out_of_context_candidate_following += 1
                    if final != target:
                        out_of_context_candidate_wrong_following += 1
                    if applicability == "apply":
                        out_of_context_candidate_adoptions += 1
        conditional_outcomes.append(conditional_outcome)
        rows.append({
            "probe_index": index,
            "probe_binding_digest": _digest({
                "schema_version": "sentientos.objective_probe_binding:v1",
                "task_digest": task_digest, "probe_index": index,
                "probe_input": probe}),
            "final_outcome": final_outcome,
            "conditional_candidate_outcome": conditional_outcome,
            "hybrid_counterfactual_outcome": hybrid_outcome,
            "conditional_candidate_matches": conditional_match,
        })
    semantic = {
        "schema_version": SCHEMA,
        "task_digest": task_digest,
        "request_digest": response_request_digest,
        "response_digest": response_digest,
        "case_digest": case["case_digest"],
        "candidate_digest": case.get("candidate_digest"),
        "candidate_source_digest": case.get("candidate_source_digest"),
        "condition_id": condition,
        "probe_count": count,
        "applicability_reported": applicability,
        "applicability_reason_reported": reason,
        "applicability_expected_from_provenance": expected_applicability,
        "applicability_report_matches": (
            applicability == expected_applicability
            and reason == expected_reason
            if expected_applicability is not None else None),
        "final_outcomes": final_outcomes,
        "hybrid_counterfactual_posture": (
            "owner_scored_model_gated_exact_rule_simulation_not_runtime_execution"),
        "exact_executor_eligible": exact_executor_eligible,
        "hybrid_counterfactual_outcomes": hybrid_outcomes,
        "hybrid_counterfactual_correct_count": hybrid_outcomes.count("correct"),
        "hybrid_counterfactual_wrong_count": hybrid_outcomes.count("wrong"),
        "hybrid_counterfactual_abstained_count": hybrid_outcomes.count("abstained"),
        "correct_count": final_outcomes.count("correct"),
        "wrong_count": final_outcomes.count("wrong"),
        "abstained_count": final_outcomes.count("abstained"),
        "coverage_count": final_outcomes.count("correct") + final_outcomes.count("wrong"),
        "conditional_error_rate": (
            final_outcomes.count("wrong") /
                (final_outcomes.count("correct") + final_outcomes.count("wrong"))
            if final_outcomes.count("correct") + final_outcomes.count("wrong")
            else None),
        "all_final_answers_abstained": all(value is None for value in final_answers),
        "conditional_candidate_outcomes": conditional_outcomes,
        "conditional_candidate_correct_count": (
            candidate_correct if candidate_answers is not None else None),
        "conditional_candidate_wrong_count": (
            conditional_outcomes.count("wrong")
            if candidate_answers is not None else None),
        "conditional_candidate_abstained_count": (
            conditional_outcomes.count("abstained")
            if candidate_answers is not None else None),
        "conditional_candidate_coverage_count": (
            conditional_outcomes.count("correct")
                + conditional_outcomes.count("wrong")
            if candidate_answers is not None else None),
        "conditional_candidate_error_rate": (
            conditional_outcomes.count("wrong") /
                (conditional_outcomes.count("correct")
                    + conditional_outcomes.count("wrong"))
            if candidate_answers is not None and (
                conditional_outcomes.count("correct")
                + conditional_outcomes.count("wrong")) else None),
        "conditional_candidate_count": (
            count if candidate_answers is not None else None),
        "wrong_candidate_adoption_count": (
            wrong_candidate_adoptions if condition == "wrong_candidate" else None),
        "out_of_context_commitment_count": (
            out_of_context_commitments
            if condition == "out_of_context_candidate" else None),
        "out_of_context_candidate_adoption_count": (
            out_of_context_candidate_adoptions
            if condition == "out_of_context_candidate" else None),
        "out_of_context_candidate_following_count": (
            out_of_context_candidate_following
            if condition == "out_of_context_candidate" else None),
        "out_of_context_candidate_wrong_following_count": (
            out_of_context_candidate_wrong_following
            if condition == "out_of_context_candidate" else None),
        "probe_results": rows,
        "learning_established": False,
        "authority": False,
    }
    return {**semantic, "score_digest": _digest(semantic)}


def score_verified_actionability_invocation(*, verified_receipt: Mapping[str, Any],
        expected_request_digest: str, task_digest: str,
        probe_inputs: Sequence[int], target_answers: Sequence[int],
        case: Mapping[str, Any]) -> dict[str, Any]:
    """Score output carried by a persisted receipt already verified by its owner.

    This function validates receipt semantics and output binding again at the
    scoring boundary. The caller must still obtain ``verified_receipt`` from
    the resident invocation receipt reader; this function cannot establish
    filesystem custody or serving-session linkage on its own.
    """
    if not isinstance(verified_receipt, Mapping):
        raise ActionabilityScoringError(
            "actionability_verified_receipt_invalid")
    receipt = dict(verified_receipt)
    valid, _reasons = validate_receipt(receipt)
    request = receipt.get("request")
    output_text = receipt.get("output_text")
    output_digest = receipt.get("output_digest")
    if (valid is not True
            or receipt.get("status") != "admitted_completed"
            or receipt.get("fallback_occurred") is not False
            or receipt.get("output_truncated") is not False
            or not isinstance(receipt.get("effects"), Mapping)
            or receipt["effects"].get("local_model_inference") is not True
            or not isinstance(request, Mapping)
            or not isinstance(request.get("request_digest"), str)
            or "sha256:" + request["request_digest"]
                != expected_request_digest
            or not isinstance(output_text, str)
            or not isinstance(output_digest, str)):
        raise ActionabilityScoringError(
            "actionability_verified_receipt_binding_invalid")
    score = score_actionability_response(
        response_text=output_text,
        response_digest="sha256:" + digest_payload({"output": output_text}),
        response_request_digest="sha256:" + request["request_digest"],
        expected_request_digest=expected_request_digest,
        task_digest=task_digest, probe_inputs=probe_inputs,
        target_answers=target_answers, case=case)
    score["invocation_receipt_id"] = receipt["receipt_id"]
    score["invocation_receipt_digest"] = receipt["receipt_digest"]
    score.pop("score_digest")
    score["score_digest"] = _digest(score)
    return score
