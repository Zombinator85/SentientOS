from __future__ import annotations

import hashlib, json, os, tempfile, ipaddress
import urllib.parse
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Sequence

from .config import ModelCandidate, ModelConfig, load_model_config
from .local_model import ActiveModelIdentity, LocalModel, candidate_artifact_identity, candidate_configuration_digest
from .storage import get_data_root

SUPPORTED_ENGINES = {"llama_cpp", "transformers", "echo", "null", "ollama", "auto"}
DEVELOPMENT_ENGINES = {"ollama"}
PROVIDER_ENGINES = {"openai", "huggingface", "hf_inference", "anthropic", "ollama_remote", "http", "https", "api"}
PRODUCTION_ENGINES = {"llama_cpp", "transformers"}
SIMULATION_ENGINES = {"echo", "null"}
MAX_CANDIDATES = 32
MAX_METADATA_BYTES = 128 * 1024
AUTHORITY_SCHEMA_VERSION = "local_model_authority_map.v1"
ROOTLESS_EXPERIMENTAL_PURPOSE = "rootless_experimental_local_model_probe"
ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE = "rootless_experimental_epistemic_revision_probe"
ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_PURPOSE = "rootless_experimental_developmental_cognition_cycle"
DEVELOPMENT_COMPANION_INVOCATION_PURPOSES = (
    "local_user_chat",
    "resident_developmental_retrieval_cognition",
)
ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES = (
    "resident_developmental_interpretation",
    "resident_developmental_retrieval_cognition",
    "resident_developmental_history_intervention_experiment",
)
ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_COMPANION_INVOCATION_PURPOSES = (
    "local_user_chat",
    *ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES,
)


def _canon(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def digest_payload(obj: Any) -> str:
    return hashlib.sha256(_canon(obj)).hexdigest()


def stream_sha256(path: Path) -> tuple[str, int]:
    h = hashlib.sha256(); size = 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            size += len(chunk); h.update(chunk)
    return h.hexdigest(), size


def atomic_write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
        Path(tmp).replace(path)
    finally:
        try: Path(tmp).unlink()
        except FileNotFoundError: pass


@dataclass(frozen=True)
class LocalModelAuthorityRecord:
    model_id: str
    engine: str
    name: str
    semantic_artifact_identity: str
    model_content_sha256: str | None
    artifact_size_bytes: int | None
    sidecar_metadata_digest: str | None
    configuration_digest: str
    max_context_tokens: int
    generation_ceilings: Mapping[str, Any]
    local_files_only: bool
    custom_model_code_posture: str
    custom_model_code_opt_in: bool
    allowed_invocation_purposes: tuple[str, ...]
    provider_network_posture: str
    tool_posture: str
    memory_posture: str
    action_posture: str
    runtime_eligibility_status: str
    reason_codes: tuple[str, ...]
    disposition: str
    proof_references: tuple[str, ...]
    observed_metadata: Mapping[str, Any] = field(default_factory=dict)

    def semantic_payload(self) -> dict[str, Any]:
        return {
            "engine": self.engine,
            "name": self.name,
            "semantic_artifact_identity": self.semantic_artifact_identity,
            "model_content_sha256": self.model_content_sha256,
            "artifact_size_bytes": self.artifact_size_bytes,
            "sidecar_metadata_digest": self.sidecar_metadata_digest,
            "configuration_digest": self.configuration_digest,
            "max_context_tokens": self.max_context_tokens,
            "generation_ceilings": dict(self.generation_ceilings),
            "local_files_only": self.local_files_only,
            "custom_model_code_posture": self.custom_model_code_posture,
            "custom_model_code_opt_in": self.custom_model_code_opt_in,
            "allowed_invocation_purposes": list(self.allowed_invocation_purposes),
            "provider_network_posture": self.provider_network_posture,
            "tool_posture": self.tool_posture,
            "memory_posture": self.memory_posture,
            "action_posture": self.action_posture,
            "runtime_eligibility_status": self.runtime_eligibility_status,
            "reason_codes": list(self.reason_codes),
            "disposition": self.disposition,
            "proof_references": list(self.proof_references),
        }

    def to_dict(self) -> dict[str, Any]:
        payload = self.semantic_payload()
        payload["model_id"] = self.model_id
        payload["observed_metadata"] = dict(self.observed_metadata)
        return payload


@dataclass(frozen=True)
class LocalModelAuthorityMap:
    records: tuple[LocalModelAuthorityRecord, ...]
    map_id: str
    map_digest: str
    generated_at: str
    summary: Mapping[str, Any]

    def semantic_payload(self) -> dict[str, Any]:
        return {"schema_version": AUTHORITY_SCHEMA_VERSION, "records": [r.to_dict() for r in self.records]}

    @property
    def policy_digest(self) -> str:
        """Fingerprint authority policy without volatile observation metadata."""
        return digest_payload({"schema_version":
                "sentientos.local_model_authority_policy:v1",
            "records": [{**record.semantic_payload(), "model_id": record.model_id}
                for record in self.records]})

    def to_dict(self) -> dict[str, Any]:
        p = self.semantic_payload(); p.update({"map_id": self.map_id, "map_digest": self.map_digest, "generated_at": self.generated_at, "summary": dict(self.summary)})
        return p

    def eligible_record(self, purpose: str) -> LocalModelAuthorityRecord | None:
        for rec in self.records:
            if rec.runtime_eligibility_status == "eligible" and purpose in rec.allowed_invocation_purposes:
                return rec
        return None

    def record_for_active_identity(self, identity: ActiveModelIdentity, purpose: str) -> LocalModelAuthorityRecord | None:
        """Return only the eligible record which exactly describes the loaded backend."""
        for record in self.records:
            observed_index = record.observed_metadata.get("candidate_index")
            observed_path = record.observed_metadata.get("resolved_artifact_path")
            production_match = (record.disposition == "production_candidate"
                and identity.posture == "production")
            rootless_experimental_match = (record.disposition == "rootless_experimental_candidate"
                and identity.posture == "rootless_experimental"
                and purpose == ROOTLESS_EXPERIMENTAL_PURPOSE)
            rootless_epistemic_match = (
                record.disposition == "rootless_experimental_epistemic_candidate"
                and identity.posture == "rootless_experimental"
                and purpose == ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE)
            rootless_ollama_epistemic_match = (
                record.disposition == "rootless_experimental_epistemic_candidate"
                and record.engine == "ollama"
                and identity.posture == "development_only"
                and purpose == ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE)
            rootless_ollama_developmental_match = (
                record.disposition == "rootless_experimental_developmental_candidate"
                and record.engine == "ollama"
                and identity.posture == "development_only"
                and purpose in ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES)
            rootless_ollama_developmental_companion_match = (
                record.disposition == "rootless_experimental_developmental_companion_candidate"
                and record.engine == "ollama"
                and identity.posture == "development_only"
                and purpose in ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_COMPANION_INVOCATION_PURPOSES)
            development_companion_match = (
                record.disposition == "development_companion_candidate"
                and record.engine == "ollama"
                and identity.posture == "development_only"
                and purpose in DEVELOPMENT_COMPANION_INVOCATION_PURPOSES)
            development_chat_match = (
                record.disposition == "development_only"
                and identity.posture == "development_only"
                and purpose == "local_user_chat")
            if (
                record.runtime_eligibility_status == "eligible"
                and (purpose in record.allowed_invocation_purposes or purpose == "local_model_commissioning_smoke")
                and record.engine == identity.engine
                and record.semantic_artifact_identity == identity.semantic_artifact_identity
                and record.model_content_sha256 == identity.model_content_sha256
                and record.artifact_size_bytes == identity.artifact_size_bytes
                and record.sidecar_metadata_digest == identity.sidecar_metadata_digest
                and record.configuration_digest == identity.configuration_digest
                and observed_index == identity.candidate_index
                and observed_path == identity.resolved_artifact_path
                and (production_match or rootless_experimental_match
                    or rootless_epistemic_match or rootless_ollama_epistemic_match
                    or rootless_ollama_developmental_match
                    or rootless_ollama_developmental_companion_match
                    or development_companion_match or development_chat_match)
                and not identity.fallback
            ):
                return record
        return None


def _safe_under(path: Path, roots: Sequence[Path]) -> tuple[bool, Path | None]:
    try: resolved = path.resolve(strict=False)
    except OSError: return False, None
    for root in roots:
        try:
            rr = root.resolve(strict=True)
        except OSError:
            continue
        try:
            resolved.relative_to(rr)
            return True, resolved
        except ValueError:
            continue
    return False, resolved


def _metadata(candidate: ModelCandidate) -> tuple[dict[str, Any], str | None, list[str]]:
    if candidate.path is None: return {}, None, []
    meta = LocalModel._candidate_meta_path(candidate.path)
    if not meta.exists(): return {}, None, []
    try:
        if meta.stat().st_size > MAX_METADATA_BYTES: return {}, None, ["metadata_oversized"]
        raw = meta.read_bytes(); return json.loads(raw.decode("utf-8")), hashlib.sha256(raw).hexdigest(), []
    except Exception:
        return {}, None, ["metadata_malformed"]


def build_local_model_authority_map(config: ModelConfig | None = None, *, allowed_roots: Sequence[Path] | None = None,
                                    observed_at: str | None = None) -> LocalModelAuthorityMap:
    config = config or load_model_config()
    configured_roots = [get_data_root(), *(c.path.parent for c in config.candidates if c.path is not None and c.path.is_absolute())]
    roots = tuple(dict.fromkeys(Path(r) for r in [*(allowed_roots or ()), *configured_roots]))
    observation_time = observed_at or datetime.now(timezone.utc).isoformat()
    records: list[LocalModelAuthorityRecord] = []
    seen: dict[str, str] = {}
    if len(config.candidates) > MAX_CANDIDATES:
        candidates = config.candidates[:MAX_CANDIDATES]
        excess = True
    else:
        candidates = config.candidates; excess = False
    for idx, candidate in enumerate(candidates):
        reasons: list[str] = []
        engine = candidate.engine or config.default_engine
        if engine == "auto":
            engine = LocalModel._guess_engine(candidate)
        engine_l = engine.lower()
        metadata, sidecar_digest, meta_reasons = _metadata(candidate); reasons.extend(meta_reasons)
        if engine_l in PROVIDER_ENGINES: reasons.append("provider_engine_blocked")
        if engine_l not in SUPPORTED_ENGINES: reasons.append("unsupported_engine")
        if engine_l in DEVELOPMENT_ENGINES:
            opts = candidate.options
            endpoint = str(opts.get("api_base", "http://127.0.0.1:11434"))
            try:
                parsed_endpoint = urllib.parse.urlsplit(endpoint)
                endpoint_ip = ipaddress.ip_address(parsed_endpoint.hostname or "")
                if (parsed_endpoint.scheme != "http" or not endpoint_ip.is_loopback
                        or parsed_endpoint.username or parsed_endpoint.password
                        or parsed_endpoint.path not in {"", "/"} or parsed_endpoint.query
                        or parsed_endpoint.fragment or parsed_endpoint.port not in {None, 11434, 11435}):
                    raise ValueError
            except (ValueError, TypeError):
                reasons.append("development_endpoint_not_loopback")
        content_digest = None; artifact_size = None; semantic_artifact = "pathless_model"; resolved_path = None
        if candidate.path is None:
            if engine_l not in {"null", "echo", "transformers"}: reasons.append("artifact_path_missing")
        else:
            if ".." in candidate.path.parts: reasons.append("path_traversal_blocked")
            ok, resolved = _safe_under(candidate.path, roots)
            if not ok: reasons.append("artifact_root_escape")
            if not candidate.path.exists(): reasons.append("artifact_missing")
            elif ok:
                try:
                    resolved_path, semantic_artifact, content_digest, artifact_size, computed_sidecar = candidate_artifact_identity(
                        candidate, metadata, engine_l)
                    if computed_sidecar is not None:
                        sidecar_digest = computed_sidecar
                    expected = candidate.options.get("sha256") or metadata.get("sha256")
                    if expected and str(expected).lower() != content_digest: reasons.append("content_digest_mismatch")
                except OSError:
                    reasons.append("artifact_unreadable")
                except ValueError:
                    reasons.append("artifact_identity_invalid")
            if resolved_path is None and resolved is not None:
                resolved_path = str(resolved)
        if engine_l in DEVELOPMENT_ENGINES:
            expected_manifest = str(candidate.options.get("manifest_sha256", "")).lower()
            observed_manifest = (semantic_artifact.removeprefix("sha256:")
                if semantic_artifact.startswith("sha256:") else None)
            if (len(expected_manifest) != 64 or observed_manifest is None
                    or expected_manifest != observed_manifest):
                reasons.append("development_manifest_digest_unverified")
        custom = bool(candidate.options.get("allow_model_code_execution") or metadata.get("allow_model_code_execution"))
        cfg_digest = candidate_configuration_digest(candidate, config, engine_l)
        if excess: reasons.append("candidate_count_exceeded")
        disposition = ("simulation" if engine_l in SIMULATION_ENGINES else
                       "development_only" if engine_l in DEVELOPMENT_ENGINES else
                       "production_candidate")
        eligible = (not reasons and (engine_l in PRODUCTION_ENGINES
                    or engine_l in DEVELOPMENT_ENGINES))
        if engine_l in SIMULATION_ENGINES and not reasons:
            reasons.append("simulation_backend_not_production_intelligence")
        purposes = (("local_user_chat",) if engine_l in
                    (SIMULATION_ENGINES | DEVELOPMENT_ENGINES) else (
            "local_user_chat", "genesis_proposal_advice", "discernment_judgment", "maintenance_implementation",
            "resident_developmental_interpretation", "resident_developmental_retrieval_cognition",
            "resident_developmental_history_intervention_experiment",
            "resident_developmental_model_replacement_experiment",
        ))
        record_seed = {"engine": engine_l, "semantic_artifact_identity": semantic_artifact, "configuration_digest": cfg_digest, "sidecar_metadata_digest": sidecar_digest}
        model_id = "lma-" + digest_payload(record_seed)[:24]
        if semantic_artifact in seen and seen[semantic_artifact] != cfg_digest: reasons.append("conflicting_duplicate_semantic_model")
        seen[semantic_artifact] = cfg_digest
        status = "eligible" if eligible else "blocked" if any(r for r in reasons if r not in {"simulation_backend_not_production_intelligence"}) else "degraded"
        rec = LocalModelAuthorityRecord(model_id=model_id, engine=engine_l, name=str(candidate.name or metadata.get("name") or candidate.display_name()), semantic_artifact_identity=semantic_artifact, model_content_sha256=content_digest, artifact_size_bytes=artifact_size, sidecar_metadata_digest=sidecar_digest, configuration_digest=cfg_digest, max_context_tokens=config.max_context_tokens, generation_ceilings=config.generation.as_kwargs(), local_files_only=True, custom_model_code_posture="explicit_opt_in" if custom else "disabled", custom_model_code_opt_in=custom, allowed_invocation_purposes=purposes, provider_network_posture=("loopback_only" if engine_l in DEVELOPMENT_ENGINES else "blocked_local_files_only"), tool_posture="blocked", memory_posture="blocked", action_posture="blocked", runtime_eligibility_status=status, reason_codes=tuple(reasons or ["eligible_local_model"]), disposition=disposition, proof_references=("sentientos/local_model.py", "sentientos/local_model_authority.py"), observed_metadata={"candidate_index": idx, "path_observed": str(candidate.path) if candidate.path else None, "resolved_artifact_path": resolved_path, "observed_at": observation_time})
        records.append(rec)
    semantic = {"schema_version": AUTHORITY_SCHEMA_VERSION, "records": [r.to_dict() for r in records]}
    md = digest_payload(semantic); mid = "lmam-" + md[:24]
    summary = {"eligible_count": sum(r.runtime_eligibility_status == "eligible" for r in records), "blocked_count": sum(r.runtime_eligibility_status == "blocked" for r in records), "degraded_count": sum(r.runtime_eligibility_status == "degraded" for r in records), "provider_network_posture": "blocked"}
    return LocalModelAuthorityMap(records=tuple(records), map_id=mid, map_digest=md, generated_at=observation_time, summary=summary)


def build_developmental_companion_authority_map(
    config: ModelConfig | None = None, *, allowed_roots: Sequence[Path] | None = None,
    observed_at: str | None = None,
) -> LocalModelAuthorityMap:
    """Opt-in local development map for chat plus resident cognition only.

    This does not admit developmental interpretation/writeback, tools, memory,
    actions, providers, or production serving.
    """
    candidates = build_local_model_authority_map(
        config, allowed_roots=allowed_roots, observed_at=observed_at)
    records = tuple(replace(
        record,
        allowed_invocation_purposes=(
            DEVELOPMENT_COMPANION_INVOCATION_PURPOSES
            if record.engine in DEVELOPMENT_ENGINES
                and record.runtime_eligibility_status == "eligible"
            else ()),
        disposition="development_companion_candidate",
        proof_references=(*record.proof_references,
            "sentientos/local_model_authority.py:development-companion"),
    ) for record in candidates.records)
    semantic = {"schema_version": AUTHORITY_SCHEMA_VERSION,
        "records": [record.to_dict() for record in records]}
    map_digest = digest_payload(semantic)
    return LocalModelAuthorityMap(
        records=records, map_id="lmam-" + map_digest[:24],
        map_digest=map_digest, generated_at=candidates.generated_at,
        summary={"eligible_count": sum(r.runtime_eligibility_status == "eligible" for r in records),
            "blocked_count": sum(r.runtime_eligibility_status == "blocked" for r in records),
            "degraded_count": sum(r.runtime_eligibility_status == "degraded" for r in records),
            "provider_network_posture": "loopback_only",
            "execution_posture": "development_companion_local_only"},
    )


def build_rootless_experimental_model_authority_map(
    config: ModelConfig | None = None, *, allowed_roots: Sequence[Path] | None = None,
    observed_at: str | None = None,
) -> LocalModelAuthorityMap:
    """Build a one-purpose map that cannot describe production commissioning."""
    production_candidates = build_local_model_authority_map(
        config, allowed_roots=allowed_roots, observed_at=observed_at)
    records = tuple(replace(
        record,
        allowed_invocation_purposes=(ROOTLESS_EXPERIMENTAL_PURPOSE,)
            if record.engine in PRODUCTION_ENGINES and record.runtime_eligibility_status == "eligible"
            else (),
        disposition="rootless_experimental_candidate",
        proof_references=(*record.proof_references, "sentientos/local_model_authority.py:rootless-experimental"),
    ) for record in production_candidates.records)
    semantic = {"schema_version": AUTHORITY_SCHEMA_VERSION,
        "records": [record.to_dict() for record in records]}
    map_digest = digest_payload(semantic)
    return LocalModelAuthorityMap(
        records=records, map_id="lmam-" + map_digest[:24], map_digest=map_digest,
        generated_at=production_candidates.generated_at,
        summary={"eligible_count": sum(r.runtime_eligibility_status == "eligible" for r in records),
            "blocked_count": sum(r.runtime_eligibility_status == "blocked" for r in records),
            "degraded_count": sum(r.runtime_eligibility_status == "degraded" for r in records),
            "provider_network_posture": "blocked", "execution_posture": "rootless_experimental"},
    )


def build_rootless_experimental_developmental_companion_authority_map(
    config: ModelConfig | None = None, *, allowed_roots: Sequence[Path] | None = None,
    observed_at: str | None = None,
) -> LocalModelAuthorityMap:
    """Admit local chat and the bounded developmental cycle in one opt-in runner.

    The caller must wrap the invoker in the rootless developmental session.
    Normal companion authority remains retrieval-only, and tool, memory,
    action, commissioning, and production purposes remain excluded.
    """
    candidates = build_local_model_authority_map(
        config, allowed_roots=allowed_roots, observed_at=observed_at)
    records = tuple(replace(
        record,
        allowed_invocation_purposes=(
            ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_COMPANION_INVOCATION_PURPOSES
            if record.engine == "ollama"
            and record.runtime_eligibility_status == "eligible"
            else ()),
        disposition="rootless_experimental_developmental_companion_candidate",
        proof_references=(*record.proof_references,
            "sentientos/local_model_authority.py:rootless-experimental-developmental-companion"),
    ) for record in candidates.records)
    semantic = {"schema_version": AUTHORITY_SCHEMA_VERSION,
        "records": [record.to_dict() for record in records]}
    map_digest = digest_payload(semantic)
    return LocalModelAuthorityMap(
        records=records, map_id="lmam-" + map_digest[:24],
        map_digest=map_digest, generated_at=candidates.generated_at,
        summary={"eligible_count": sum(r.runtime_eligibility_status == "eligible" for r in records),
            "blocked_count": sum(r.runtime_eligibility_status == "blocked" for r in records),
            "degraded_count": sum(r.runtime_eligibility_status == "degraded" for r in records),
            "provider_network_posture": "blocked",
            "execution_posture": "rootless_experimental_developmental_companion"},
    )


def build_rootless_experimental_epistemic_authority_map(
    config: ModelConfig | None = None, *, allowed_roots: Sequence[Path] | None = None,
    observed_at: str | None = None,
) -> LocalModelAuthorityMap:
    """Build a one-purpose rootless map for bounded epistemic observations.

    This remains a distinct experimental purpose; it does not grant any
    production serving, commissioning, or ordinary cognition purpose.
    """
    production_candidates = build_local_model_authority_map(
        config, allowed_roots=allowed_roots, observed_at=observed_at)
    records = tuple(replace(
        record,
        allowed_invocation_purposes=(ROOTLESS_EXPERIMENTAL_EPISTEMIC_PURPOSE,)
            if (record.engine in (PRODUCTION_ENGINES | DEVELOPMENT_ENGINES)
                and record.runtime_eligibility_status == "eligible")
            else (),
        disposition="rootless_experimental_epistemic_candidate",
        proof_references=(*record.proof_references,
            "sentientos/local_model_authority.py:rootless-experimental-epistemic"),
    ) for record in production_candidates.records)
    semantic = {"schema_version": AUTHORITY_SCHEMA_VERSION,
        "records": [record.to_dict() for record in records]}
    map_digest = digest_payload(semantic)
    return LocalModelAuthorityMap(
        records=records, map_id="lmam-" + map_digest[:24], map_digest=map_digest,
        generated_at=production_candidates.generated_at,
        summary={"eligible_count": sum(r.runtime_eligibility_status == "eligible" for r in records),
            "blocked_count": sum(r.runtime_eligibility_status == "blocked" for r in records),
            "degraded_count": sum(r.runtime_eligibility_status == "degraded" for r in records),
            "provider_network_posture": "blocked",
            "execution_posture": "rootless_experimental_epistemic"},
    )


def build_rootless_experimental_developmental_authority_map(
    config: ModelConfig | None = None, *, allowed_roots: Sequence[Path] | None = None,
    observed_at: str | None = None,
) -> LocalModelAuthorityMap:
    """Admit only local Ollama for the resident developmental cognition cycle.

    This is explicitly non-production. The exact purposes are interpretation,
    retrieval cognition, and history intervention. Chat, tools, actions, model
    commissioning, and production serving remain excluded.
    """
    candidates = build_local_model_authority_map(
        config, allowed_roots=allowed_roots, observed_at=observed_at)
    records = tuple(replace(
        record,
        allowed_invocation_purposes=(ROOTLESS_EXPERIMENTAL_DEVELOPMENTAL_INVOCATION_PURPOSES
            if record.engine == "ollama" and record.runtime_eligibility_status == "eligible"
            else ()),
        disposition="rootless_experimental_developmental_candidate",
        proof_references=(*record.proof_references,
            "sentientos/local_model_authority.py:rootless-experimental-developmental"),
    ) for record in candidates.records)
    semantic = {"schema_version": AUTHORITY_SCHEMA_VERSION,
        "records": [record.to_dict() for record in records]}
    map_digest = digest_payload(semantic)
    return LocalModelAuthorityMap(
        records=records, map_id="lmam-" + map_digest[:24], map_digest=map_digest,
        generated_at=candidates.generated_at,
        summary={"eligible_count": sum(r.runtime_eligibility_status == "eligible" for r in records),
            "blocked_count": sum(r.runtime_eligibility_status == "blocked" for r in records),
            "degraded_count": sum(r.runtime_eligibility_status == "degraded" for r in records),
            "provider_network_posture": "blocked",
            "execution_posture": "rootless_experimental_developmental"},
    )


def validate_authority_map(payload: Mapping[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if payload.get("schema_version") != AUTHORITY_SCHEMA_VERSION: reasons.append("schema_version_invalid")
    records = payload.get("records")
    if not isinstance(records, list): reasons.append("records_missing")
    semantic = {"schema_version": payload.get("schema_version"), "records": records if isinstance(records, list) else []}
    expected = digest_payload(semantic)
    if payload.get("map_digest") != expected: reasons.append("map_digest_mismatch")
    if payload.get("map_id") != "lmam-" + expected[:24]: reasons.append("map_id_mismatch")
    for rec in records if isinstance(records, list) else []:
        seed = {"engine": rec.get("engine"), "semantic_artifact_identity": rec.get("semantic_artifact_identity"), "configuration_digest": rec.get("configuration_digest"), "sidecar_metadata_digest": rec.get("sidecar_metadata_digest")}
        if rec.get("model_id") != "lma-" + digest_payload(seed)[:24]: reasons.append("model_id_mismatch")
    return not reasons, reasons


def render_authority_map_markdown(authority_map: LocalModelAuthorityMap) -> str:
    lines = ["# Local Model Authority Map", "", f"Map ID: `{authority_map.map_id}`", f"Digest: `{authority_map.map_digest}`", "", "| Model | Engine | Status | Purposes | Posture |", "| --- | --- | --- | --- | --- |"]
    for r in authority_map.records:
        lines.append(f"| `{r.model_id}` | {r.engine} | {r.runtime_eligibility_status} | {', '.join(r.allowed_invocation_purposes)} | {r.provider_network_posture}; tools={r.tool_posture}; memory={r.memory_posture}; action={r.action_posture} |")
    return "\n".join(lines) + "\n"
