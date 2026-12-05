# mypy: disable-error-code="redundant-cast"
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import signal
import stat
import tempfile
import threading
import time
from contextlib import contextmanager, suppress
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterator, Mapping, Sequence, cast

if TYPE_CHECKING:
    from sentientos.orchestrator import GoalPlanningResult

from sentientos.boot_ceremony import (
    BootAnnouncer,
    BootCeremonyError,
    CeremonialScript,
    EventEmitter,
    FirstContact,
)
from sentientos.boot_chronicler import build_boot_ceremony_link
from sentientos.contract_sentinel import ContractSentinel
from sentientos.control_plane_kernel import (
    AuthorityClass,
    ControlActionRequest,
    LifecyclePhase,
    get_control_plane_kernel,
)
from sentientos.forge_daemon import ForgeDaemon
from sentientos.forge_merge_train import ForgeMergeTrain
from sentientos.local_model import LocalModel
from sentientos.local_model_authority import (
    build_local_model_authority_map,
    digest_payload as _transition_context_digest,
)
from sentientos.governed_local_model_invocation import GovernedLocalModelInvoker, validate_receipt
from sentientos.installation_state import InstallationIdentity, InstallationStateError, InstallationStateRegistry
from sentientos.resident_cognitive_model_serving import (CONFIG_ENV as RESIDENT_SERVING_CONFIG_ENV, ResidentCognitiveModelServingController, ResidentCognitiveServingInvoker, ResidentCognitiveServingSlot, load_config as load_resident_serving_config)
from sentientos.resident_cognitive_model_transition_experiment import (QuiescedDevelopmentalCognitionOwner, ResidentCognitionQuiescenceGate, ResidentCognitiveModelTransitionController, TransitionError, TransitionJournal, developmental_history_boundary, digest as _transition_evidence_digest)
from sentientos.resident_cognitive_transition_operator import (JOURNAL_CUSTODY as RESIDENT_TRANSITION_JOURNAL_CUSTODY, OPERATOR_TRUST_CATALOG_CUSTODY as RESIDENT_TRANSITION_OPERATOR_TRUST_CATALOG_CUSTODY, LiveTransitionConfig, LiveTransitionOperatorRuntime, journal_identity as resident_transition_journal_identity, load_verified_protocol)
from sentientos.resident_cognitive_transition_runtime import ResidentCognitiveTransitionStageOperations
from sentientos.local_model_production_activation import verify_current_activation
from sentientos.local_runtime_provisioning import semantic_digest
from sentientos.codex_task_authority_admission import (RESIDENT_DEVELOPMENTAL_WRITEBACK,
    RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION, RESIDENT_EPISTEMIC_STATE_MUTATION,
    RESIDENT_EPISTEMIC_STATE_MUTATION_DEFINITION)
from sentientos.resident_developmental_cognition import (CONFIG_ENV as RESIDENT_DEVELOPMENTAL_CONFIG_ENV,
    ResidentDevelopmentalCognitionOwner, load_config as load_resident_developmental_config,
    load_objective_request, objective_task_for_request)
from sentientos.resident_developmental_writeback import ResidentDevelopmentalWritebackController
from sentientos.persistent_epistemic_state import PersistentEpistemicStateOwner
from sentientos.resident_epistemic_development import (CONFIG_ENV as EPISTEMIC_DEVELOPMENT_CONFIG_ENV,
    ResidentEpistemicDevelopmentRuntime, load_epistemic_development_config)
from sentientos.resident_epistemic_state_mutation import ResidentEpistemicStateMutationController
from sentientos.maintenance_resident_parent_supervision import (
    PARENT_CONFIG_PATH_ENV, ResidentParentLifecycleEvidenceReader,
)
from sentientos.runtime_admission import AdmissionLedger, RuntimeAdmissionAuthority, RuntimeAdmissionVerifier
from sentientos.world_state_board import (WorldStateFact, WorldStateSnapshot,
    WorldStateSourceKind, record_digest)
from sentientos.causal_introspection import (CausalIntrospectionRuntime, CaptureContext,
    IntrospectionConfig, LiveOwnerMetadataProvider, ProviderRegistration,
    load_config as load_causal_introspection_config)
from sentientos.longitudinal_self_model import (LongitudinalSelfModelOwner,
    LongitudinalSelfModelRuntimeConfig, load_runtime_config as load_longitudinal_self_model_config)
from sentientos.genesis_model_advice import GenesisModelAdviceCoordinator
from sentientos.world_state_board import WorldStateBoardBuilder, to_dict
from sentientos.integrity_quarantine import (
    QuarantineCustodyStatus,
    QuarantineStateError,
    load_state_with_status as load_quarantine_state_with_status,
)
from sentientos.integrity_incident import inspect_quarantine_incident_custody
from sentientos.attestation_snapshot import (
    MAX_SNAPSHOT_VERIFY_ITEMS,
    verify_recent_snapshots,
)
from sentientos.platform_fcntl import fcntl, require_flock
from sentientos.private_file_custody import (
    PrivateFileCustodyError,
    open_private_directory,
    read_private_file_at,
    replace_private_bytes_with_status,
)
from sentientos.embodiment_self_observation import EmbodimentEvidenceOwner
from sentientos.avatar_renderer_report_ingress import RendererReportEvidenceStore
from sentientos.embodiment_proposal_review import load_selected_review_world_state_records
from sentientos.embodiment_fulfillment import (load_selected_fulfillment_world_state_records,
    verify_embodied_fulfillment_receipt)
from sentientos.embodied_consequence import (ConsequenceStore,
    validate_world_state_projection_config)
from sentientos.developmental_model_replacement_experiment import ModelReplacementArtifactStore
from sentientos.maintenance_post_adoption_attribution_campaign import (
    MaintenancePostAdoptionAttributionCampaignOwner,
    campaign_improvement_signal_record,
    validate_world_state_projection_config as validate_post_adoption_projection_config,
)
from sentientos.host_resource_runtime import (HostResourceRuntimeCoordinator,
    HostResourceRuntimeEvaluation, summary_for_evaluation, world_state_records,
    resource_consumption_world_state_records, resource_invocation_proposal_lineage_records)
from sentientos.governed_local_model_resource_allocation import GovernedLocalModelResourceLedger
from sentientos.production_chat_resource_observation import (
    ProductionChatResourceObservation,
    ProductionChatResourceObservationError,
    ProductionChatResourceObservationOwner,
)
from sentientos.production_chat_resource_provisioning import (
    ProductionChatResourceProvisioningError,
    validate_resource_provisioning_id,
)
from sentientos.host_privilege_review_runtime import HostPrivilegeReviewRuntimeCoordinator, HostPrivilegeReviewEvaluation, summary_for_evaluation as privilege_review_summary, world_state_records as privilege_review_world_state_records
from sentientos.host_execution_readiness_runtime import HostExecutionReadinessRuntimeCoordinator, HostExecutionReadinessEvaluation, summary_for_evaluation as execution_readiness_summary, world_state_records as execution_readiness_world_state_records
from sentientos.host_controlled_authorization_runtime import HostControlledAuthorizationRuntimeCoordinator, HostControlledAuthorizationEvaluation, summary_for_evaluation as controlled_authorization_summary, world_state_records as controlled_authorization_world_state_records
from sentientos.host_live_grant_readiness_runtime import HostLiveGrantReadinessRuntimeCoordinator, HostLiveGrantReadinessEvaluation, summary_for_evaluation as live_grant_readiness_summary, world_state_records as live_grant_readiness_world_state_records
from sentientos.host_dry_run_audit_closure_runtime import load_latest_evaluation as load_latest_host_dry_run_audit_closure_evaluation, world_state_records as host_dry_run_audit_closure_world_state_records
from codex.amendments import (
    RepositoryMutationHandoffPlan,
    runtime_cycle as runtime_spec_cycle,
    runtime_next_repository_mutation_handoff,
)
from codex.integrity_daemon import runtime_guard as runtime_integrity_guard
from sentientos.codex_healer import runtime_monitor as runtime_healer_monitor
from sentientos.genesis_forge import CovenantVow, TelemetryStream, runtime_expand as runtime_genesis_expand
from sentientos.governed_improvement_signal_plane import SignalPlaneEvaluation, collect_repository_evidence, evaluate_signal_plane, persist_runtime_artifacts
from sentientos.repository_mutation_handoff import (
    build_repository_mutation_handoff,
    resolve_observed_source_revision,
    resolve_runtime_handoff_root,
    write_handoff_json,
)
from sentientos.maintenance_scheduler_daemon import MaintenanceSchedulerOwner, load_adoption
from sentientos.maintenance_wake_daemon_adoption import MaintenanceWakeOwner, load_adoption as load_wake_adoption
from sentientos.maintenance_successor_generation_adoption import MaintenanceSuccessorGenerationOwner, load_config as load_successor_adoption
from sentientos.maintenance_authority_continuity_auto_derivation import MaintenanceAuthorityContinuityAutoDerivationOwner, load_config as load_continuity_auto_derivation
from sentientos.maintenance_resident_runtime_adoption import MaintenanceResidentRuntimeAdoptionController, load_config as load_resident_adoption
from sentientos.maintenance_resident_runtime_adoption import TRANSITION_ENV as RESIDENT_TRANSITION_ENV
from sentientos.maintenance_resident_runtime_adoption import inspect_transition_custody as inspect_resident_transition_custody
from sentientos.maintenance_initial_posix_resident_commissioning import STARTUP_GATE_ENV, await_initial_commissioning_gate
from sentientos.windows_handle_custody import WindowsHandleCustodyError, read_explicit_file, read_regular_files

LOGGER = logging.getLogger(__name__)
RESIDENT_COGNITIVE_TRANSITION_LIVE_CONFIG_ENV = "SENTIENTOS_RESIDENT_COGNITIVE_TRANSITION_LIVE_CONFIG"
RESOURCE_OBSERVATION_INSTALLATION_ENV = "SENTIENTOS_RESOURCE_OBSERVATION_INSTALLATION_IDENTITY"
RESOURCE_OBSERVATION_PROVISIONING_ENV = "SENTIENTOS_RESOURCE_OBSERVATION_PROVISIONING_ID"
INTEGRITY_CONTROLLER_OBSERVATION_ENV = "SENTIENTOS_INTEGRITY_CONTROLLER_OBSERVATION"


def _validated_daemon_tick_time(value: str) -> datetime:
    """Parse a definite, representable daemon tick before it can bound evidence."""
    if not isinstance(value, str) or not value:
        raise ValueError("world_state_tick_timezone_required")
    if value.endswith("-00:00"):
        raise ValueError("world_state_tick_offset_unknown")
    try:
        instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError("world_state_tick_timezone_required") from exc
    try:
        offset = instant.utcoffset()
    except (OverflowError, ValueError) as exc:
        raise ValueError("world_state_tick_timezone_required") from exc
    if instant.tzinfo is None or offset is None:
        raise ValueError("world_state_tick_timezone_required")
    try:
        int(instant.timestamp())
    except (OSError, OverflowError, ValueError) as exc:
        raise ValueError("world_state_tick_unrepresentable") from exc
    return instant


def _plain_transition_projection(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _plain_transition_projection(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain_transition_projection(item) for item in value]
    return value


def _load_resource_observation_configuration(
        installation_selector: str | None,
        provisioning_selector: str | None,
) -> tuple[ProductionChatResourceObservationOwner | None, dict[str, Any]]:
    """Resolve the explicitly selected read-only chat-resource observer.

    The selectors choose existing installation-scoped custody; they neither
    create that custody nor imply that the selected bundle has been verified.
    The first owner read remains part of a daemon tick so its result is bound
    to the World-State projection that consumes it.
    """
    status: dict[str, Any] = {
        "status": "disabled", "read_only": True, "effect_authority": False,
    }
    if installation_selector is None and provisioning_selector is None:
        return None, status
    if not installation_selector or not provisioning_selector:
        return None, {
            "status": "invalid",
            "reason_code": "resource_observation_configuration_incomplete",
            "read_only": True, "effect_authority": False,
        }
    try:
        # Reject malformed provisioning selectors before opening any
        # installation-scoped custody, even through a read-only handle.
        provisioning_id = validate_resource_provisioning_id(provisioning_selector)
        identity = InstallationIdentity.parse(installation_selector)
        handle = InstallationStateRegistry.system().open_read_only(identity)
        owner = ProductionChatResourceObservationOwner(handle, provisioning_id)
        return owner, {
            "status": "degraded", "reason_code": "source_not_yet_observed",
            "installation_identity": handle.identity.value,
            "provisioning_id": provisioning_id,
            "read_only": True, "effect_authority": False,
        }
    except ProductionChatResourceProvisioningError as exc:
        return None, {
            "status": "invalid", "reason_code": str(exc),
            "read_only": True, "effect_authority": False,
        }
    except InstallationStateError as exc:
        return None, {
            "status": "missing" if exc.code == "installation_state_root_missing" else "invalid",
            "reason_code": exc.code,
            "read_only": True, "effect_authority": False,
        }
    except Exception as exc:
        return None, {
            "status": "invalid", "reason_code": type(exc).__name__,
            "read_only": True, "effect_authority": False,
        }


def _quarantine_custody_world_state_record(repo_root: Path, *, observed_at: str) -> dict[str, Any]:
    """Project the actual protective-state owner read, without parsing incident narratives."""
    try:
        loaded = load_quarantine_state_with_status(repo_root)
    except QuarantineStateError as exc:
        code = exc.code if (isinstance(exc.code, str) and 0 < len(exc.code) <= 128
                            and all(ch.islower() or ch.isdigit() or ch == "_" for ch in exc.code)) else "unclassified_custody_failure"
        payload: dict[str, Any] = {
            "observation_schema": "sentientos.integrity_quarantine_custody_observation:v1",
            "source_owner": "sentientos.integrity_quarantine.load_state_with_status",
            "custody_result": "invalid",
            "custody_error_code": code,
            "stored_state_present": None,
            "activated_at": None,
            "last_incident_id": None,
            "quarantine_active": None,
            "allow_publish": None,
            "allow_automerge": None,
            "freeze_forge": None,
            "allow_federation_sync": None,
            "event_meaning": "The configured protective quarantine record could not be verified at this observation.",
            "cause_unknown": True,
            "hostile_activity_established": False,
            "attack_established": False,
            "independent_signature": False,
            "event_time_posture": "daemon_tick_point_observation_of_owner_read",
            "effect_proven": False,
            "effect_authority": False,
            "authority": False,
            "current_truth": False,
            "read_only": True,
        }
        disposition = "custody_invalid"
        evidence_strength = "owner_validated_custody_failure"
    except Exception as exc:
        payload = {
            "observation_schema": "sentientos.integrity_quarantine_custody_observation:v1",
            "source_owner": "sentientos.integrity_quarantine.load_state_with_status",
            "custody_result": "observer_unavailable",
            "custody_error_code": "observer_failure:" + type(exc).__name__[:64],
            "stored_state_present": None,
            "activated_at": None,
            "last_incident_id": None,
            "quarantine_active": None,
            "event_meaning": "The protective-state observation owner did not return a custody result.",
            "cause_unknown": True,
            "hostile_activity_established": False,
            "attack_established": False,
            "independent_signature": False,
            "event_time_posture": "daemon_tick_point_observation_of_owner_read",
            "effect_proven": False,
            "effect_authority": False,
            "authority": False,
            "current_truth": False,
            "read_only": True,
        }
        disposition = "observer_unavailable"
        evidence_strength = "owner_observation_unavailable"
    else:
        state = loaded.state
        first_use = loaded.custody_status is QuarantineCustodyStatus.FIRST_USE_ABSENT
        payload = {
            "observation_schema": "sentientos.integrity_quarantine_custody_observation:v1",
            "source_owner": "sentientos.integrity_quarantine.load_state_with_status",
            "custody_result": "first_use_absent" if first_use else "valid_v1",
            "custody_error_code": None,
            "stored_state_present": not first_use,
            "activated_at": None if first_use else state.activated_at,
            "last_incident_id": None if first_use else state.last_incident_id,
            # Absence means no stored policy was observed; do not promote the
            # loader's default object to an explicit inactive record.
            "quarantine_active": None if first_use else state.active,
            "freeze_forge": None if first_use else state.freeze_forge,
            "allow_publish": None if first_use else state.allow_publish,
            "allow_automerge": None if first_use else state.allow_automerge,
            "allow_federation_sync": None if first_use else state.allow_federation_sync,
            "event_meaning": (
                "No stored protective quarantine record was present at this first-use observation."
                if first_use else
                "The protective quarantine record passed owner validation and its stored posture is represented below."
            ),
            "cause_unknown": first_use,
            "hostile_activity_established": False,
            "attack_established": False,
            "independent_signature": False,
            "event_time_posture": "daemon_tick_point_observation_of_owner_read",
            "effect_proven": False,
            "effect_authority": False,
            "authority": False,
            "current_truth": False,
            "read_only": True,
        }
        disposition = "recorded"
        evidence_strength = "owner_validated_custody_observation"
    return {
        "source_kind": WorldStateSourceKind.QUARANTINE.value,
        "source_id": "integrity-quarantine-custody:resident-daemon",
        "schema_version": "sentientos.integrity_quarantine_custody_observation:v1",
        "subject_id": "configured-protective-quarantine-state",
        "subject_kind": "quarantine_custody_observation",
        "stage": "observation",
        "disposition": disposition,
        "evidence_strength": evidence_strength,
        "observed_at": observed_at,
        "staleness": "unknown" if payload["custody_result"] in {"invalid", "observer_unavailable"} else None,
        "effect_claimed": False,
        "effect_proven": False,
        "payload": payload,
    }


def _quarantine_incident_custody_world_state_record(
    repo_root: Path, *, observed_at: str, expected_incident_id: str | None,
    expected_activated_at: str | None,
) -> dict[str, Any] | None:
    """Expose only bounded local restart reconciliation for an active quarantine reference."""
    try:
        loaded = load_quarantine_state_with_status(repo_root)
    except Exception:
        inspection = {}
        status = "observer_unavailable"
    else:
        state = loaded.state
        identity_changed = (not state.active or state.last_incident_id != expected_incident_id
            or state.activated_at != expected_activated_at)
        if identity_changed:
            inspection = {}
            status = "conflict"
        else:
            try:
                inspection = inspect_quarantine_incident_custody(
                    repo_root, incident_id=expected_incident_id,
                    activated_at=expected_activated_at,
                )
                status = inspection.get("status")
                if status not in {"complete_local_custody", "incomplete", "conflict", "incomplete_identity"}:
                    status = "observer_unavailable"
            except Exception:
                inspection = {}
                status = "observer_unavailable"
    incident_id = expected_incident_id
    if not isinstance(incident_id, str) or len(incident_id) > 128:
        incident_id = None
    activated_at = expected_activated_at
    if not isinstance(activated_at, str) or len(activated_at) > 64:
        activated_at = None
    artifact_digest = inspection.get("artifact_sha256")
    feed_digest = inspection.get("feed_row_sha256")
    valid_digest = lambda value: (isinstance(value, str) and len(value) == 64
        and all(character in "0123456789abcdef" for character in value))
    if not valid_digest(artifact_digest):
        artifact_digest = None
    if not valid_digest(feed_digest):
        feed_digest = None
    payload = {
        "observation_schema": "sentientos.integrity_quarantine_incident_custody_observation:v1",
        "source_owner": "sentientos.integrity_incident.inspect_quarantine_incident_custody",
        "reconciliation_status": status,
        "incident_id": incident_id,
        # This is the historical activation time, not the current reconciliation time.
        "incident_activated_at": activated_at,
        "artifact_status": inspection.get("artifact_status") if inspection.get("artifact_status") in {
            "valid", "missing", "invalid", "conflict", "not_checked"} else "not_checked",
        "artifact_sha256": artifact_digest,
        "feed_status": inspection.get("feed_status") if inspection.get("feed_status") in {
            "present_unverified", "missing", "invalid", "conflict", "not_checked"} else "not_checked",
        "feed_row_sha256": feed_digest,
        "catalog_status": inspection.get("catalog_status") if inspection.get("catalog_status") in {
            "present_unverified", "missing", "incomplete", "invalid", "conflict", "unsupported"} else "unavailable",
        "catalog_entry_sha256": inspection.get("catalog_entry_sha256")
            if valid_digest(inspection.get("catalog_entry_sha256")) else None,
        "catalog_duplicate_count": inspection.get("catalog_duplicate_count")
            if type(inspection.get("catalog_duplicate_count")) is int
                and 0 <= inspection["catalog_duplicate_count"] <= 8_192 else 0,
        "catalog_row_is_authenticated": False,
        "feed_is_authenticated": False,
        "event_meaning": (
            "A read-only restart check compared the active quarantine's historical incident reference with its local artifact and feed custody."
            if status != "observer_unavailable" else
            "The local incident-reference reconciliation did not return a usable custody result."
        ),
        "event_time_posture": "historical_activation_reference_reconciled_at_observation",
        "cause_unknown": True,
        "attack_established": False,
        "hostile_activity_established": False,
        "defensive_consequence_established": False,
        "authority": False,
        "current_truth": False,
        "effect_proven": False,
        "effect_authority": False,
        "read_only": True,
    }
    return {
        "source_kind": WorldStateSourceKind.QUARANTINE.value,
        "source_id": "integrity-quarantine-incident-custody:resident-daemon",
        "schema_version": "sentientos.integrity_quarantine_incident_custody_observation:v1",
        "subject_id": incident_id or "active-quarantine-incident-reference",
        "subject_kind": "quarantine_incident_custody_observation",
        "stage": "observation",
        "disposition": "recorded" if status == "complete_local_custody" else "degraded",
        "evidence_strength": "owner_observed_local_incident_custody_reconciliation",
        "observed_at": observed_at,
        "staleness": None,
        "effect_claimed": False,
        "effect_proven": False,
        "payload": payload,
    }


def _attestation_snapshot_verification_world_state_record(
    repo_root: Path, *, observed_at: str,
) -> dict[str, Any] | None:
    """Project only the configured bounded signature-verifier result as context."""
    if os.getenv("SENTIENTOS_ATTESTATION_SNAPSHOT_VERIFY", "0") != "1":
        return None
    try:
        result = verify_recent_snapshots(repo_root, last=MAX_SNAPSHOT_VERIFY_ITEMS)
        status = result.status if result.status in {"ok", "warn", "fail", "skipped"} else "invalid"
        okay = result.ok if type(result.ok) is bool else None
        checked = result.checked_n if type(result.checked_n) is int and 0 <= result.checked_n <= MAX_SNAPSHOT_VERIFY_ITEMS else None
        reason = result.reason if isinstance(result.reason, str) and len(result.reason) <= 128 else None
        last_hash = result.last_ok_hash
        failed_record_sha256 = result.failed_record_sha256
        if (checked is None or status == "invalid"
                or (last_hash is not None and (not isinstance(last_hash, str)
                    or len(last_hash) != 64 or any(ch not in "0123456789abcdef" for ch in last_hash)))
                or (failed_record_sha256 is not None and (
                    not isinstance(failed_record_sha256, str)
                    or len(failed_record_sha256) != 64
                    or any(ch not in "0123456789abcdef" for ch in failed_record_sha256)))):
            raise ValueError("verifier_result_contract_invalid")
        if status == "ok" and okay is not True:
            raise ValueError("verifier_result_contract_invalid")
        if status in {"warn", "fail"} and okay is not False:
            raise ValueError("verifier_result_contract_invalid")
        event_meaning = (
            f"The configured bounded attestation snapshot verifier returned {status}"
            + (f" ({reason})" if reason else "")
            + "; this is a verifier result, not an attribution of cause or hostile activity."
        )
        evidence_strength = (
            "owner_observed_signature_chain_validation" if status == "ok"
            else "owner_observed_signature_chain_verification_failure"
            if status in {"warn", "fail"} else "owner_verification_coverage_unavailable")
        disposition = "recorded" if status == "ok" else (
            "degraded" if status in {"warn", "fail"} else "unavailable")
        reason_code = reason
    except Exception as exc:
        status, okay, checked, last_hash = "unavailable", None, None, None
        failed_record_sha256 = None
        reason_code = "verifier_observation_unavailable:" + type(exc).__name__[:64]
        event_meaning = "The configured attestation snapshot verifier did not return a usable result; cause is unknown."
        evidence_strength = "owner_verification_observation_unavailable"
        disposition = "unavailable"
    payload = {
        "observation_schema": "sentientos.attestation_snapshot_verification_observation:v2",
        "source_owner": "sentientos.attestation_snapshot.verify_recent_snapshots",
        "event_time_posture": "daemon_tick_point_observation_of_bounded_verifier",
        "verification_result": status,
        "verification_ok": okay,
        "verification_reason": reason_code,
        "checked_signature_count": checked,
        "last_verified_signature_hash": last_hash,
        "failed_signature_record_sha256": failed_record_sha256,
        "event_meaning": event_meaning,
        "cause_unknown": True,
        "attack_established": False,
        "hostile_activity_established": False,
        "compromise_established": False,
        "independent_signature": False,
        "effect_proven": False,
        "effect_authority": False,
        "authority": False,
        "current_truth": False,
        "read_only": True,
    }
    return {
        "source_kind": WorldStateSourceKind.AUDIT_TRUST.value,
        "source_id": "attestation-snapshot-verification:resident-daemon",
        "schema_version": "sentientos.attestation_snapshot_verification_observation:v2",
        "subject_id": "configured-attestation-snapshot-signature-chain",
        "subject_kind": "attestation_snapshot_verification_observation",
        "stage": "observation",
        "disposition": disposition,
        "evidence_strength": evidence_strength,
        "observed_at": observed_at,
        "effect_claimed": False,
        "effect_proven": False,
        "payload": payload,
    }


def _integrity_controller_world_state_record(
    repo_root: Path, *, observed_at: str,
) -> dict[str, Any] | None:
    """Expose a bounded read-only controller result only under explicit opt-in."""
    if os.getenv(INTEGRITY_CONTROLLER_OBSERVATION_ENV, "0") != "1":
        return None
    status = None
    try:
        from sentientos.integrity_controller import evaluate_integrity
        from sentientos.policy_fingerprint import build_policy_dict, compute_policy_hash

        status = evaluate_integrity(
            repo_root, policy_hash=compute_policy_hash(build_policy_dict()))
        posture = status.status
        if (type(status.schema_version) is not int or status.schema_version != 3
                or posture not in {"ok", "warn", "fail"}
                or not isinstance(status.ts, str) or len(status.ts) > 64
                or not isinstance(status.policy_hash, str)
                or len(status.policy_hash) != 64
                or any(char not in "0123456789abcdef" for char in status.policy_hash)):
            raise ValueError("integrity_status_contract_invalid")
        checked = datetime.fromisoformat(status.ts.replace("Z", "+00:00"))
        if checked.tzinfo is None:
            raise ValueError("integrity_status_time_invalid")
        if not isinstance(status.gate_results, list) or len(status.gate_results) > 32:
            raise ValueError("integrity_status_gate_bound_invalid")
        gates: list[dict[str, Any]] = []
        for gate in status.gate_results:
            if (not isinstance(gate.name, str) or not 0 < len(gate.name) <= 64
                    or gate.status not in {"ok", "warn", "fail", "skipped"}
                    or not isinstance(gate.reason, str) or len(gate.reason) > 160
                    or not isinstance(gate.checked_at, str) or len(gate.checked_at) > 64
                    or not isinstance(gate.evidence_paths, list)
                    or len(gate.evidence_paths) > 8
                    or (gate.failed_record_sha256 is not None
                        and (not isinstance(gate.failed_record_sha256, str)
                            or len(gate.failed_record_sha256) != 64
                            or any(char not in "0123456789abcdef"
                                for char in gate.failed_record_sha256)))
                    or any(not isinstance(path, str) or len(path) > 256
                           for path in gate.evidence_paths)):
                raise ValueError("integrity_status_gate_contract_invalid")
            gates.append({
                "name": gate.name, "status": gate.status, "reason": gate.reason,
                "checked_at": gate.checked_at,
                "evidence_paths": list(gate.evidence_paths),
                "failed_record_sha256": gate.failed_record_sha256,
            })
        if len({gate["name"] for gate in gates}) != len(gates):
            raise ValueError("integrity_status_gate_identity_conflict")
        digest_value = status.canonical_hash()
        if (not isinstance(digest_value, str) or len(digest_value) != 64
                or any(char not in "0123456789abcdef" for char in digest_value)):
            raise ValueError("integrity_status_digest_invalid")
        failed = sum(gate["status"] == "fail" for gate in gates)
        warned = sum(gate["status"] == "warn" for gate in gates)
        event_meaning = (
            "The existing integrity controller returned bounded verifier gate results. "
            "These results do not identify an attacker, cause, compromise, or successful defense."
        )
        disposition = "degraded" if posture in {"warn", "fail"} else "recorded"
        evidence_strength = "source_integrity_status"
        source_observed_at = status.ts
        result_posture = posture
        policy_hash = status.policy_hash
        integrity_digest = digest_value
        unavailable_reason = None
    except Exception as exc:
        gates = []
        failed = 0
        warned = 0
        event_meaning = (
            "The configured integrity controller did not return a usable bounded result; "
            "the verification outcome and cause are unknown."
        )
        disposition = "unavailable"
        evidence_strength = "integrity_controller_observation_unavailable"
        source_observed_at = observed_at
        result_posture = "unknown"
        policy_hash = None
        integrity_digest = None
        unavailable_reason = "controller_observation_unavailable:" + type(exc).__name__[:64]
    payload = {
        "observation_schema": "sentientos.integrity_controller_observation:v2",
        "source_owner": "sentientos.integrity_controller.evaluate_integrity",
        "event_time_posture": "daemon_tick_point_observation_of_integrity_controller",
        "controller_posture": result_posture,
        "integrity_status_digest": integrity_digest,
        "policy_hash": policy_hash,
        "gate_results": gates,
        "gate_count": len(gates),
        "failed_gate_count": failed,
        "warning_gate_count": warned,
        "observation_error_code": unavailable_reason,
        "event_meaning": event_meaning,
        "cause_unknown": True,
        "attack_established": False,
        "hostile_activity_established": False,
        "compromise_established": False,
        "effect_proven": False,
        "effect_authority": False,
        "authority": False,
        "current_truth": False,
        "independent_signature": False,
        "read_only": True,
    }
    return {
        "source_kind": WorldStateSourceKind.AUDIT_TRUST.value,
        "source_id": "integrity-controller:resident-daemon",
        "schema_version": "sentientos.integrity_controller_observation:v2",
        "subject_id": "configured-integrity-controller-verification",
        "subject_kind": "integrity_controller_observation",
        "stage": "observation",
        "disposition": disposition,
        "evidence_strength": evidence_strength,
        "observed_at": source_observed_at,
        "effect_claimed": False,
        "effect_proven": False,
        "payload": payload,
    }
LONGITUDINAL_SELF_MODEL_CONFIG_ENV = "SENTIENTOS_LONGITUDINAL_SELF_MODEL_CONFIG"
EPISTEMIC_STATE_CONFIG_ENV = "SENTIENTOS_EPISTEMIC_STATE_CONFIG"
EMBODIED_CONSEQUENCE_PROJECTION_CONFIG_ENV = "SENTIENTOS_EMBODIED_CONSEQUENCE_PROJECTION_CONFIG"
POST_ADOPTION_ATTRIBUTION_PROJECTION_CONFIG_ENV = "SENTIENTOS_POST_ADOPTION_ATTRIBUTION_PROJECTION_CONFIG"


def _load_embodied_consequence_projection(path: str | None) -> tuple[Any | None, tuple[str, ...], tuple[str, ...], Any | None, tuple[tuple[str, str], ...], tuple[Mapping[str, Any], ...], Path | None, tuple[str, ...], tuple[Mapping[str, Any], ...], Path | None, tuple[str, ...], tuple[tuple[str, str], ...], dict[str, Any]]:
    """Load an explicit, bounded read-only view of selected durable experiments."""
    if path is None:
        return None, (), (), None, (), (), None, (), (), None, (), (), {"status": "disabled", "read_only": True, "effect_authority": False}
    if os.name not in {"posix", "nt"} or (os.name == "posix" and not hasattr(os, "O_NOFOLLOW")):
        return None, (), (), None, (), (), None, (), (), None, (), (), {"status": "unsupported", "reason_code": "secure_descriptor_reads_unavailable",
                          "read_only": True, "effect_authority": False}
    descriptor: int | None = None
    try:
        config_path = Path(path)
        if os.name == "nt":
            entries = read_regular_files(config_path.parent,
                max_entries=1, max_file_bytes=65_536, max_total_bytes=65_536,
                selected_names=(config_path.name,))
            if len(entries) != 1 or entries[0][0] != config_path.name:
                raise ValueError("projection_config_missing_or_ambiguous")
            raw = entries[0][1]
        else:
            descriptor = os.open(config_path, os.O_RDONLY | os.O_NOFOLLOW)
            metadata = os.fstat(descriptor)
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > 65_536:
                raise ValueError("projection_config_not_bounded_regular_file")
            chunks: list[bytes] = []
            remaining = 65_537
            while remaining:
                chunk = os.read(descriptor, min(16_384, remaining))
                if not chunk:
                    break
                chunks.append(chunk)
                remaining -= len(chunk)
            raw = b"".join(chunks)
            if len(raw) > 65_536 or len(raw) != metadata.st_size:
                raise ValueError("projection_config_size_mismatch")
        config = validate_world_state_projection_config(json.loads(raw.decode("utf-8")))
        if not config["enabled"]:
            return None, (), (), None, (), (), None, (), (), None, (), (), {"status": "disabled", "read_only": True, "effect_authority": False}
        identities = tuple(config["experiment_result_ids"])
        chain_ids = tuple(config["consequence_chain_ids"])
        review_ids = tuple(config.get("proposal_review_receipt_ids", ()))
        review_path = Path(config["proposal_review_log_path"]) if review_ids else None
        review_records = tuple(load_selected_review_world_state_records(
            path=review_path, review_receipt_ids=review_ids)) if review_ids else ()
        fulfillment_ids = tuple(config.get("fulfillment_receipt_ids", ()))
        fulfillment_path = Path(config["fulfillment_receipt_log_path"]) if fulfillment_ids else None
        fulfillment_records = tuple(load_selected_fulfillment_world_state_records(
            path=fulfillment_path, fulfillment_receipt_ids=fulfillment_ids)) if fulfillment_ids else ()
        store = (ConsequenceStore(Path(config["store_root"]), create_root=False)
            if identities or chain_ids else None)
        # Verify selected artifacts at startup; the tick path re-verifies before
        # projection so replacement or corruption is reported at observation.
        if store is not None:
            store.world_state_records(experiment_result_ids=identities,
                consequence_chain_ids=chain_ids)
        model_runs = tuple((item["run_id"], item["run_digest"])
            for item in config["model_replacement_runs"])
        developmental_runs = tuple((item["run_id"], item["run_digest"])
            for item in config.get("developmental_history_intervention_runs", ()))
        model_store = (ModelReplacementArtifactStore(Path(config["model_replacement_state_root"]),
            read_only=True) if model_runs else None)
        if model_store is not None:
            model_store.world_state_records(run_refs=model_runs)
        return store, identities, chain_ids, model_store, model_runs, review_records, review_path, review_ids, fulfillment_records, fulfillment_path, fulfillment_ids, developmental_runs, {"status": "verified",
            "selected_strategy_result_count": len(identities),
            "selected_consequence_chain_count": len(chain_ids),
            "selected_model_replacement_run_count": len(model_runs),
            "selected_developmental_history_intervention_run_count": len(developmental_runs),
            "selected_proposal_review_receipt_count": len(review_records),
            "selected_fulfillment_receipt_count": len(fulfillment_records),
            "config_digest": config["config_digest"], "read_only": True, "effect_authority": False}
    except FileNotFoundError:
        return None, (), (), None, (), (), None, (), (), None, (), (), {"status": "missing", "reason_code": "projection_config_or_store_missing",
                          "read_only": True, "effect_authority": False}
    except Exception as exc:
        reason = str(exc)
        status = ("unsupported" if reason.startswith("consequence_store_unsupported_platform") else
                  "missing" if any(token in reason for token in ("missing", "unavailable")) else "invalid")
        return None, (), (), None, (), (), None, (), (), None, (), (), {"status": status, "reason_code": reason[:128] or type(exc).__name__,
                          "read_only": True, "effect_authority": False}
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _valid_embodied_fulfillment_world_state_record(item: Mapping[str, Any]) -> bool:
    payload = item.get("payload")
    if not isinstance(payload, Mapping):
        return False
    receipt = {key: value for key, value in payload.items()
        if key not in {"event_time_posture", "observer_issuer_posture", "actual_effect_observed",
            "authority", "effect_proven"}}
    receipt_id = receipt.get("fulfillment_receipt_id")
    return (verify_embodied_fulfillment_receipt(receipt)
        and item.get("digest") == record_digest(item)
        and item.get("source_kind") == "embodiment"
        and item.get("schema_version") == "embodiment.fulfillment_receipt.v2"
        and item.get("source_id") == f"fulfillment-receipt:{receipt_id}"
        and item.get("subject_kind") == "embodied_proposal_fulfillment_receipt"
        and item.get("effect_claimed") is False and item.get("effect_proven") is False)


def _load_post_adoption_attribution_projection(path: str | None) -> tuple[Any | None, tuple[str, ...], dict[str, Any]]:
    """Load one explicit read-only campaign selection; ambient discovery is forbidden."""
    if path is None:
        return None, (), {"status": "disabled", "read_only": True, "effect_authority": False}
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW"):
        return None, (), {"status": "unsupported", "reason_code": "secure_descriptor_reads_unavailable",
            "read_only": True, "effect_authority": False}
    descriptor: int | None = None
    try:
        descriptor = os.open(Path(path), os.O_RDONLY | os.O_NOFOLLOW)
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > 65_536:
            raise ValueError("campaign_projection_config_not_bounded_regular_file")
        chunks: list[bytes] = []
        remaining = metadata.st_size
        while remaining:
            chunk = os.read(descriptor, min(16_384, remaining))
            if not chunk:
                raise ValueError("campaign_projection_config_truncated")
            chunks.append(chunk)
            remaining -= len(chunk)
        raw = b"".join(chunks)
        if len(raw) != metadata.st_size:
            raise ValueError("campaign_projection_config_size_mismatch")
        config = validate_post_adoption_projection_config(json.loads(raw.decode("utf-8")))
        if not config["enabled"]:
            return None, (), {"status": "disabled", "read_only": True, "effect_authority": False}
        owner = MaintenancePostAdoptionAttributionCampaignOwner(Path(config["store_root"]), read_only=True)
        identities = tuple(config["campaign_ids"])
        records = owner.world_state_records(campaign_ids=identities)
        if len(records) != len(identities):
            raise ValueError("campaign_projection_record_count_mismatch")
        return owner, identities, {"status": "verified", "selected_campaign_count": len(identities),
            "config_digest": config["config_digest"], "read_only": True, "effect_authority": False}
    except FileNotFoundError:
        return None, (), {"status": "missing", "reason_code": "campaign_projection_config_or_store_missing",
            "read_only": True, "effect_authority": False}
    except Exception as exc:
        reason = str(exc)
        status = "unsupported" if "unsupported_platform" in reason else "missing" if "missing" in reason.lower() else "invalid"
        return None, (), {"status": status, "reason_code": reason[:128] or type(exc).__name__,
            "read_only": True, "effect_authority": False}
    finally:
        if descriptor is not None:
            os.close(descriptor)


def _load_epistemic_state_owner(config_path: str | None) -> tuple[PersistentEpistemicStateOwner | None, dict[str, Any]]:
    """Compose custody only from explicit configuration; never scan ambient logs."""
    if not config_path:
        return None, {"status": "disabled", "cognitive_consumption_enabled": False}
    payload = json.loads(read_explicit_file(Path(config_path), max_bytes=65_536).decode("utf-8"))
    expected = {"schema", "custody_root", "allowed_proposition_namespaces", "max_cognitive_projection_count", "cognitive_consumption_enabled"}
    if set(payload) != expected or payload["schema"] != "sentientos.epistemic_runtime_config:v1":
        raise ValueError("epistemic_runtime_configuration_invalid")
    namespaces = payload["allowed_proposition_namespaces"]; maximum = payload["max_cognitive_projection_count"]
    if (not isinstance(namespaces, list) or not namespaces or any(not isinstance(x, str) or not x for x in namespaces)
            or not isinstance(maximum, int) or not 1 <= maximum <= 128
            or not isinstance(payload["cognitive_consumption_enabled"], bool)):
        raise ValueError("epistemic_runtime_configuration_invalid")
    owner = PersistentEpistemicStateOwner(payload["custody_root"], allowed_namespaces=namespaces)
    return owner, {"status": "configured", "max_cognitive_projection_count": maximum,
                   "cognitive_consumption_enabled": payload["cognitive_consumption_enabled"]}


def _prepare_resident_runtime_startup(controller: MaintenanceResidentRuntimeAdoptionController) -> dict[str, Any]:
    """Prove this image before any maintenance owner is allowed to start."""
    marker = os.environ.get(RESIDENT_TRANSITION_ENV)
    if marker:
        return cast(dict[str, Any], controller.complete_post_exec(marker=marker))
    return cast(dict[str, Any], controller.capture_baseline())


def _drive_resident_runtime_transition(
    controller: MaintenanceResidentRuntimeAdoptionController,
    successor_owner: MaintenanceSuccessorGenerationOwner,
    auto_derivation_owner: MaintenanceAuthorityContinuityAutoDerivationOwner | None,
) -> dict[str, Any] | None:
    """Drive only the canonical resident barrier; never owns successor wake."""
    if successor_owner.health().get("status") != "waiting_for_resident_runtime_readiness":
        return None

    def quiesce(timeout: float) -> bool:
        started = time.monotonic()
        if auto_derivation_owner is not None and not auto_derivation_owner.stop():
            return False
        if not successor_owner.stop():
            return False
        return time.monotonic() - started <= timeout

    return cast(dict[str, Any] | None, controller.request_replacement(quiesce=quiesce))


def _start_maintenance_daemon_owners(
    scheduler_adoption_path: str | None, wake_adoption_path: str | None,
    successor_adoption_path: str | None = None,
    resident_controller: MaintenanceResidentRuntimeAdoptionController | None = None,
) -> tuple[MaintenanceSchedulerOwner | None, MaintenanceWakeOwner | None, MaintenanceSuccessorGenerationOwner | None, bool]:
    """Start at most one explicitly selected maintenance cadence owner."""
    scheduler_adoption = load_adoption(scheduler_adoption_path) if scheduler_adoption_path else None
    wake_adoption = load_wake_adoption(wake_adoption_path) if wake_adoption_path else None
    successor_adoption = load_successor_adoption(successor_adoption_path) if successor_adoption_path else None
    enabled = sum(bool(item and item["enabled"]) for item in (scheduler_adoption, wake_adoption, successor_adoption))
    overlapping = enabled > 1
    scheduler_owner = None; wake_owner = None; successor_owner = None
    if not overlapping and scheduler_adoption:
        scheduler_owner = MaintenanceSchedulerOwner(scheduler_adoption); scheduler_owner.start()
    if not overlapping and wake_adoption:
        wake_owner = MaintenanceWakeOwner(wake_adoption); wake_owner.start()
    if not overlapping and successor_adoption:
        successor_owner = (MaintenanceSuccessorGenerationOwner(successor_adoption,
            successor_start_readiness_guard=resident_controller.readiness_guard)
            if resident_controller else MaintenanceSuccessorGenerationOwner(successor_adoption))
        setattr(successor_owner, "_sentientos_started", bool(successor_owner.start()))
    return scheduler_owner, wake_owner, successor_owner, overlapping


def _start_maintenance_daemon_owners_after_resident_decision(
    scheduler_adoption_path: str | None, wake_adoption_path: str | None,
    successor_adoption_path: str | None,
    resident_controller: MaintenanceResidentRuntimeAdoptionController | None,
    *, resident_blocked: bool,
) -> tuple[MaintenanceSchedulerOwner | None, MaintenanceWakeOwner | None, MaintenanceSuccessorGenerationOwner | None, bool]:
    """Make blocked resident posture a pre-construction, zero-owner decision."""
    if resident_blocked:
        return None, None, None, False
    return _start_maintenance_daemon_owners(
        scheduler_adoption_path, wake_adoption_path, successor_adoption_path, resident_controller)


def _start_maintenance_continuity_auto_derivation(
    config_path: str | None, selected_successor_path: str | None,
    successor_owner: MaintenanceSuccessorGenerationOwner | None, overlapping: bool,
) -> tuple[MaintenanceAuthorityContinuityAutoDerivationOwner | None, dict[str, Any]]:
    """Start the complementary derivation owner only beside its exact handoff owner."""
    if not config_path:
        return None, {"status": "disabled", "read_only": True}
    try:
        config = load_continuity_auto_derivation(config_path)
        if (overlapping or successor_owner is None or not getattr(successor_owner, "_sentientos_started", False) or not selected_successor_path or
                Path(config["successor_adoption_config_path"]).resolve() != Path(selected_successor_path).resolve()):
            return None, {"status": "blocked", "reason": "exact_successor_adoption_owner_not_running", "read_only": True}
        owner = MaintenanceAuthorityContinuityAutoDerivationOwner(config)
        if not owner.start():
            return None, owner.health()
        return owner, owner.health()
    except Exception as exc:
        return None, {"status": "blocked", "reason": str(exc), "read_only": True}


def resolve_improvement_evidence_sources(
    repo_root: Path,
    *,
    manifest_path: Path | None = None,
    max_sources: int = 16,
) -> list[dict[str, Any]]:
    """Resolve bounded read-only repository evidence sources for maintenance ticks."""

    root = repo_root.resolve()
    candidates: list[dict[str, Any]] = []
    configured = manifest_path or (
        Path(os.environ["SENTIENTOS_IMPROVEMENT_EVIDENCE_MANIFEST"])
        if os.environ.get("SENTIENTOS_IMPROVEMENT_EVIDENCE_MANIFEST")
        else None
    )
    if configured is not None and configured.exists():
        payload = json.loads(configured.read_text(encoding="utf-8"))
        rows = payload.get("sources", payload) if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            raise ValueError("malformed_improvement_evidence_manifest")
        for row in rows:
            if not isinstance(row, dict):
                raise ValueError("malformed_improvement_evidence_source")
            candidates.append(dict(row))
    else:
        defaults = [
            ("run_tests", root / "glow" / "test_runs" / "test_run_provenance.json"),
            ("coverage", root / "coverage.json"),
            ("mypy", root / "glow" / "mypy" / "mypy_output.txt"),
            ("covenant", root / "glow" / "integrity" / "findings.json"),
            ("capability_gap", root / "glow" / "capabilities" / "observations.json"),
        ]
        candidates.extend(
            {"source_kind": kind, "path": path.as_posix()}
            for kind, path in defaults
            if path.exists()
        )
    out: list[dict[str, Any]] = []
    for row in candidates:
        path = Path(str(row.get("path", "")))
        resolved = path if path.is_absolute() else root / path
        resolved = resolved.resolve()
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise ValueError(f"improvement_evidence_source_outside_repo:{resolved}") from exc
        if not resolved.exists():
            continue
        out.append({**row, "path": resolved.as_posix()})
        if len(out) > max_sources:
            raise ValueError("too_many_improvement_evidence_sources")
    return sorted(out, key=lambda item: (str(item.get("source_kind")), str(item.get("path"))))


RESIDENT_TRANSITION_WORLD_STATE_ENTRY_LIMIT = 48


def _bounded_resource_allocation_identity_projection(
        allocations: Sequence[Mapping[str, Any]], *, limit: int = 64) -> dict[str, Any]:
    """Expose a bounded allocation-identity tail and exact omitted boundary."""
    if type(limit) is not int or limit < 1:
        raise ValueError("resource_allocation_projection_limit_invalid")
    identities = tuple(str(item.get("allocation_digest", ""))
        for item in allocations if isinstance(item, Mapping))
    omitted_count = max(0, len(identities) - limit)
    retained = identities[omitted_count:]
    return {
        "allocation_digests": retained,
        "allocation_count": len(identities),
        "omitted_allocation_count": omitted_count,
        "last_omitted_allocation_digest": identities[omitted_count - 1] if omitted_count else None,
        "first_retained_allocation_digest": retained[0] if omitted_count and retained else None,
        "allocation_retention_posture": "bounded_tail_incomplete" if omitted_count else "complete",
    }


def _bounded_resident_transition_entries(
        entries: Sequence[Mapping[str, Any]]) -> tuple[tuple[Mapping[str, Any], ...], dict[str, Any] | None]:
    """Retain a bounded journal tail while reporting the exact omitted prefix."""
    omitted_count = max(0, len(entries) - RESIDENT_TRANSITION_WORLD_STATE_ENTRY_LIMIT)
    retained = tuple(entries[omitted_count:])
    if not omitted_count:
        return retained, None
    last_omitted = entries[omitted_count - 1]
    head = entries[-1]
    return retained, {
        "journal_head_digest": head.get("entry_digest"),
        "omitted_entry_count": omitted_count,
        "last_omitted_entry_digest": last_omitted.get("entry_digest"),
        "first_retained_prior_digest": retained[0].get("prior_digest") if retained else None,
        "retained_entry_count": len(retained),
        "retained_tail_limit": RESIDENT_TRANSITION_WORLD_STATE_ENTRY_LIMIT,
    }


_CODEX_HEALER_EVENT_SHAPES = {
    "auto-repair verified": "verified",
    "auto-repair rejected": "rejected",
    "auto-repair denied_by_governor": "denied",
    "auto-repair quarantined": "quarantined",
    "auto-repair regenesis_escalated": "escalated",
    "auto-repair deferred_backoff": "deferred",
    "auto-repair deferred_root_cause": "deferred",
}


def _codex_healer_world_state_records(events: Sequence[Mapping[str, Any]],
        *, tick_id: str) -> list[dict[str, Any]]:
    """Project bounded recovery-ledger summaries without diagnostic prose or authority."""
    records: list[dict[str, Any]] = []
    for event in events[-16:]:
        status = event.get("status")
        disposition = (_CODEX_HEALER_EVENT_SHAPES.get(status)
            if isinstance(status, str) else None)
        anomaly = event.get("anomaly")
        if disposition is None or not isinstance(anomaly, Mapping):
            continue
        anomaly_kind = anomaly.get("kind")
        if (not isinstance(anomaly_kind, str) or not anomaly_kind
                or len(anomaly_kind) > 80
                or not all(character in "abcdefghijklmnopqrstuvwxyz0123456789_"
                    for character in anomaly_kind)):
            continue
        try:
            event_digest = record_digest(event)
        except (TypeError, ValueError):
            continue
        correlation_id = event.get("correlation_id")
        if (not isinstance(correlation_id, str) or len(correlation_id) != 64
                or any(character not in "0123456789abcdef" for character in correlation_id)):
            correlation_id = None
        anomaly_subject = anomaly.get("subject")
        subject_digest = (hashlib.sha256(anomaly_subject.encode("utf-8")).hexdigest()
            if isinstance(anomaly_subject, str) else None)
        admission = event.get("canonical_admission")
        admission_projection: dict[str, str] = {}
        if isinstance(admission, Mapping):
            for key in ("typed_action_id", "admission_decision_ref", "canonical_handler",
                    "canonical_router", "path_status"):
                value = admission.get(key)
                if (isinstance(value, str) and value and len(value) <= 160
                        and all(character in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.:-"
                            for character in value)):
                    admission_projection[key] = value
        action = event.get("action")
        action_kind = action.get("kind") if isinstance(action, Mapping) else None
        if (not isinstance(action_kind, str) or not action_kind
                or len(action_kind) > 80
                or not all(character in "abcdefghijklmnopqrstuvwxyz0123456789_"
                    for character in action_kind)):
            action_kind = None
        details = event.get("details")
        if not isinstance(details, Mapping):
            details = {}
        attempts = details.get("attempts")
        attempt_ceiling = details.get("attempt_ceiling")
        verification = details.get("repair_verification")
        verification_status = (verification.get("status")
            if isinstance(verification, Mapping) else None)
        if (not isinstance(verification_status, str) or len(verification_status) > 40
                or not all(character in "abcdefghijklmnopqrstuvwxyz0123456789_"
                    for character in verification_status)):
            verification_status = None
        quarantined = event.get("quarantined")
        timestamp = event.get("timestamp")
        observed_at = None
        staleness = "unknown"
        if isinstance(timestamp, str) and timestamp:
            try:
                event_instant = _validated_daemon_tick_time(timestamp)
                board_instant = _validated_daemon_tick_time(tick_id)
                age_seconds = (board_instant - event_instant).total_seconds()
                observed_at = timestamp
                staleness = "fresh" if -30 <= age_seconds <= 120 else "stale"
            except ValueError:
                pass
        payload = {
            "observation_schema": "sentientos.codex_healer_world_state:v1",
            "source_owner": "sentientos.codex_healer.RecoveryLedger",
            "event_digest": event_digest,
            "event_correlation_id": correlation_id,
            "event_status": status,
            "anomaly_kind": anomaly_kind,
            "anomaly_subject_digest": subject_digest,
            "canonical_admission": admission_projection,
            "action_kind": action_kind,
            "recovery_disposition": disposition,
            "attempt_count": attempts if isinstance(attempts, int) and not isinstance(attempts, bool) else None,
            "attempt_ceiling": attempt_ceiling if isinstance(attempt_ceiling, int) and not isinstance(attempt_ceiling, bool) else None,
            "repair_verification_status": verification_status,
            "quarantined": quarantined if isinstance(quarantined, bool) else None,
            "read_only": True,
            "current_truth": False,
            "authority": False,
            "effect_claimed": False,
            "effect_proven": False,
        }
        records.append({
            "source_kind": WorldStateSourceKind.RUNTIME_SUPERVISOR.value,
            "source_id": f"codex-healer-event:{event_digest}",
            "schema_version": "sentientos.codex_healer_world_state:v1",
            "subject_id": f"codex-healer-anomaly:{correlation_id or event_digest[:32]}",
            "subject_kind": "codex_healer_recovery_event",
            "stage": "observation",
            "disposition": "recorded",
            "evidence_strength": "recovery_ledger_digest_bound_summary",
            "payload": payload,
            "observed_at": observed_at,
            "retrieved_at": tick_id,
            "staleness": staleness,
            "effect_claimed": False,
            "effect_proven": False,
        })
    return records


def _causal_introspection_world_state_records(runtime: CausalIntrospectionRuntime | None,
        *, tick_id: str) -> list[dict[str, Any]]:
    """Keep optional introspection recovery failure visible without aborting the board."""
    if runtime is None:
        return []
    try:
        next_generation = len(runtime.reconstruct()) + 1
        return list(runtime.world_state_records(before_generation=next_generation))
    except Exception as exc:
        error_class = type(exc).__name__[:80]
        return [{
            "source_kind": "owner_introspection",
            "source_id": f"causal-introspection:recovery-unavailable:{error_class}",
            "subject_id": "causal-introspection-runtime",
            "subject_kind": "causal_introspection_recovery",
            "stage": "observation",
            "disposition": "incomplete",
            "evidence_strength": "recovery_error_class_only",
            "payload": {
                "recovery_posture": "committed_snapshot_history_unavailable",
                "error_class": error_class,
                "event_time_posture": "reconstruction_failure_is_not_a_source_event",
                "read_only": True, "current_truth": False, "authority": False,
            },
            "observed_at": None,
            "retrieved_at": tick_id,
            "staleness": "unknown",
            "effect_claimed": False, "effect_proven": False,
        }]


class RuntimeMaintenanceSurfaces:
    """Runtime facade that closes sentientosd loop calls onto real subsystem methods."""

    def __init__(self, repo_root: Path, *, repository_mutation_handoff_root: Path | None = None, improvement_evidence_sources: list[dict[str, Any]] | None = None, runtime_state_root: Path | None = None, governed_local_invoker: GovernedLocalModelInvoker | None = None, governed_resource_ledger: GovernedLocalModelResourceLedger | None = None, governed_invocation_receipts: tuple[Mapping[str, Any], ...] = (), resource_observation_owner: ProductionChatResourceObservationOwner | None = None, resource_observation_configuration_status: Mapping[str, Any] | None = None, genesis_advice_source: GenesisModelAdviceCoordinator | None = None, longitudinal_self_model_owner: LongitudinalSelfModelOwner | None = None, epistemic_state_owner: PersistentEpistemicStateOwner | None = None, epistemic_state_config: dict[str, Any] | None = None, epistemic_state_configuration_error: str | None = None, epistemic_development_runtime: ResidentEpistemicDevelopmentRuntime | None = None, resident_developmental_owner: ResidentDevelopmentalCognitionOwner | None = None, resident_cognitive_invoker: Any | None = None, resident_cognition_gate: ResidentCognitionQuiescenceGate | None = None, resident_transition_runtime: Any | None = None, embodiment_evidence_owner: EmbodimentEvidenceOwner | None = None, embodied_consequence_store: Any | None = None, embodied_consequence_result_ids: tuple[str, ...] = (), embodied_consequence_chain_ids: tuple[str, ...] = (), model_replacement_artifact_store: Any | None = None, model_replacement_run_refs: tuple[tuple[str, str], ...] = (), developmental_history_intervention_run_refs: tuple[tuple[str, str], ...] = (), embodied_proposal_review_records: tuple[Mapping[str, Any], ...] = (), embodied_proposal_review_log_path: Path | None = None, embodied_proposal_review_receipt_ids: tuple[str, ...] = (), embodied_fulfillment_records: tuple[Mapping[str, Any], ...] = (), embodied_fulfillment_log_path: Path | None = None, embodied_fulfillment_receipt_ids: tuple[str, ...] = (), embodied_consequence_projection_status: Mapping[str, Any] | None = None, post_adoption_attribution_owner: MaintenancePostAdoptionAttributionCampaignOwner | None = None, post_adoption_attribution_campaign_ids: tuple[str, ...] = (), post_adoption_attribution_projection_status: Mapping[str, Any] | None = None, causal_introspection_runtime: Any | None = None, parent_supervision_observer: ResidentParentLifecycleEvidenceReader | None = None, parent_supervision_observation_status: Mapping[str, Any] | None = None, host_resource_runtime: HostResourceRuntimeCoordinator | None = None) -> None:
        if governed_resource_ledger is not None and resource_observation_owner is not None:
            raise ValueError("resource_ledger_and_observation_owner_mutually_exclusive")
        if (host_resource_runtime is not None
                and type(host_resource_runtime) is not HostResourceRuntimeCoordinator):
            raise TypeError("trusted_host_resource_runtime_required")
        self._repo_root = Path(repo_root)
        self._repository_mutation_handoff_root = repository_mutation_handoff_root
        self._improvement_evidence_sources = list(improvement_evidence_sources or [])
        self._runtime_state_root = runtime_state_root or Path(os.environ.get("SENTIENTOS_RUNTIME_STATE_ROOT", "/tmp/sentientos-runtime-state"))
        self._identify_admitted = False
        self._governed_local_invoker = governed_local_invoker
        self._governed_resource_ledger = governed_resource_ledger
        self._resource_observation_owner = resource_observation_owner
        self._resource_observation_tick_id: str | None = None
        self._resource_observation_snapshot: ProductionChatResourceObservation | None = None
        self._resource_observation_error: Exception | None = None
        self._causal_introspection_tick_id: str | None = None
        self._codex_healer_observation_events: tuple[Mapping[str, Any], ...] = ()
        self._resource_observation_health: dict[str, Any] = dict(resource_observation_configuration_status or {
            "status": "verified" if resource_observation_owner is not None else "disabled",
            "read_only": True, "effect_authority": False,
        })
        self._governed_invocation_receipts_path = self._runtime_state_root / "governed_local_model_invocation" / "registered_receipts.json"
        self._governed_invocation_receipt_lock = threading.RLock()
        self._governed_invocation_receipts = self._recover_governed_invocation_receipts(governed_invocation_receipts)
        self._genesis_advice_source = genesis_advice_source
        self._world_state_snapshot_built_for_tick: str | None = None
        self._world_state_snapshot: WorldStateSnapshot | None = None
        self._parent_supervision_observer = parent_supervision_observer
        self._parent_supervision_observation_status: dict[str, Any] = dict(
            parent_supervision_observation_status or {
                "status": "verified" if parent_supervision_observer is not None else "disabled",
                "read_only": True, "effect_authority": False,
            })
        self._embodiment_evidence_owner = embodiment_evidence_owner
        if (not isinstance(embodied_consequence_result_ids, tuple)
                or len(embodied_consequence_result_ids) > 32
                or any(not isinstance(identity, str) for identity in embodied_consequence_result_ids)
                or len(embodied_consequence_result_ids) != len(set(embodied_consequence_result_ids))
                or not isinstance(embodied_consequence_chain_ids, tuple)
                or len(embodied_consequence_chain_ids) > 32
                or any(not isinstance(identity, str) for identity in embodied_consequence_chain_ids)
                or len(embodied_consequence_chain_ids) != len(set(embodied_consequence_chain_ids))
                or ((embodied_consequence_result_ids or embodied_consequence_chain_ids)
                    and embodied_consequence_store is None)
                or not isinstance(model_replacement_run_refs, tuple)
                or len(model_replacement_run_refs) > 32
                or any(not isinstance(item, tuple) or len(item) != 2
                       or any(not isinstance(value, str) for value in item)
                       for item in model_replacement_run_refs)
                or len({item[0] for item in model_replacement_run_refs}) != len(model_replacement_run_refs)
                or (model_replacement_run_refs and model_replacement_artifact_store is None)
                or not isinstance(developmental_history_intervention_run_refs, tuple)
                or len(developmental_history_intervention_run_refs) > 32
                or any(not isinstance(item, tuple) or len(item) != 2
                       or any(not isinstance(value, str) or not value for value in item)
                       for item in developmental_history_intervention_run_refs)
                or len({item[0] for item in developmental_history_intervention_run_refs})
                    != len(developmental_history_intervention_run_refs)
                or not isinstance(embodied_proposal_review_records, tuple)
                or len(embodied_proposal_review_records) > 32
                or any(not isinstance(item, Mapping) or item.get("digest") != record_digest(item)
                       or item.get("source_kind") != "embodiment"
                       or item.get("schema_version") != "embodiment.proposal.review_receipt.v2"
                       or item.get("subject_kind") != "embodied_strategy_proposal_review"
                       or item.get("stage") != "review"
                       or not isinstance(item.get("payload"), Mapping)
                       or item.get("source_id") != "proposal-review:" + str(item.get("payload", {}).get("review_receipt_id", ""))
                       or item.get("subject_id") != str(item.get("payload", {}).get("proposal_id", ""))
                       or item.get("payload", {}).get("review_binding_posture") not in {
                           "material_digest_bound", "legacy_id_reconstructed"}
                       for item in embodied_proposal_review_records)
                or len({str(item.get("source_id")) for item in embodied_proposal_review_records})
                    != len(embodied_proposal_review_records)
                or not isinstance(embodied_proposal_review_receipt_ids, tuple)
                or len(embodied_proposal_review_receipt_ids) > 32
                or any(not isinstance(item, str) or len(item) != 29 or not item.startswith("eprr_")
                       or any(character not in "0123456789abcdef" for character in item[5:])
                       for item in embodied_proposal_review_receipt_ids)
                or len(set(embodied_proposal_review_receipt_ids)) != len(embodied_proposal_review_receipt_ids)
                or ((embodied_proposal_review_log_path is None) != (not embodied_proposal_review_receipt_ids))
                or (embodied_proposal_review_log_path is not None
                    and (not isinstance(embodied_proposal_review_log_path, Path)
                         or not embodied_proposal_review_log_path.is_absolute()))
                or not isinstance(embodied_fulfillment_records, tuple)
                or len(embodied_fulfillment_records) > 32
                or any(not isinstance(item, Mapping)
                       or not _valid_embodied_fulfillment_world_state_record(item)
                       for item in embodied_fulfillment_records)
                or len({str(item.get("source_id")) for item in embodied_fulfillment_records})
                    != len(embodied_fulfillment_records)
                or not isinstance(embodied_fulfillment_receipt_ids, tuple)
                or len(embodied_fulfillment_receipt_ids) > 32
                or any(not isinstance(item, str) or len(item) != 28 or not item.startswith("efr_")
                       or any(character not in "0123456789abcdef" for character in item[4:])
                       for item in embodied_fulfillment_receipt_ids)
                or len(set(embodied_fulfillment_receipt_ids)) != len(embodied_fulfillment_receipt_ids)
                or ((embodied_fulfillment_log_path is None) != (not embodied_fulfillment_receipt_ids))
                or (embodied_fulfillment_log_path is not None
                    and (not isinstance(embodied_fulfillment_log_path, Path)
                         or not embodied_fulfillment_log_path.is_absolute()))
                or not isinstance(post_adoption_attribution_campaign_ids, tuple)
                or len(post_adoption_attribution_campaign_ids) > 32
                or any(not isinstance(identity, str) for identity in post_adoption_attribution_campaign_ids)
                or len(post_adoption_attribution_campaign_ids) != len(set(post_adoption_attribution_campaign_ids))
                or (post_adoption_attribution_campaign_ids and post_adoption_attribution_owner is None)
                or (post_adoption_attribution_campaign_ids
                    and getattr(post_adoption_attribution_owner, "read_only", False) is not True)):
            raise ValueError("embodied_consequence_projection_injection_invalid")
        self._embodied_consequence_store = embodied_consequence_store
        self._embodied_consequence_result_ids = embodied_consequence_result_ids
        self._embodied_consequence_chain_ids = embodied_consequence_chain_ids
        self._model_replacement_artifact_store = model_replacement_artifact_store
        self._model_replacement_run_refs = model_replacement_run_refs
        self._developmental_history_intervention_run_refs = developmental_history_intervention_run_refs
        self._embodied_proposal_review_records = embodied_proposal_review_records
        self._embodied_proposal_review_log_path = embodied_proposal_review_log_path
        self._embodied_proposal_review_receipt_ids = embodied_proposal_review_receipt_ids
        self._embodied_proposal_review_projection_status = {
            "status": "verified" if embodied_proposal_review_records else "disabled",
            "selected_receipt_count": len(embodied_proposal_review_receipt_ids),
            "read_only": True, "effect_authority": False,
        }
        self._embodied_fulfillment_records = embodied_fulfillment_records
        self._embodied_fulfillment_log_path = embodied_fulfillment_log_path
        self._embodied_fulfillment_receipt_ids = embodied_fulfillment_receipt_ids
        self._embodied_fulfillment_projection_status = {
            "status": "verified" if embodied_fulfillment_records else "disabled",
            "selected_receipt_count": len(embodied_fulfillment_receipt_ids),
            "read_only": True, "effect_authority": False,
        }
        self._embodied_consequence_projection_status = dict(embodied_consequence_projection_status or {
            "status": "verified" if embodied_consequence_store is not None else "disabled",
            "read_only": True, "effect_authority": False})
        self._developmental_history_intervention_projection_status = {
            "status": "configured" if developmental_history_intervention_run_refs else "disabled",
            "selected_run_count": len(developmental_history_intervention_run_refs),
            "read_only": True, "effect_authority": False,
        }
        self._post_adoption_attribution_owner = post_adoption_attribution_owner
        self._post_adoption_attribution_campaign_ids = post_adoption_attribution_campaign_ids
        self._post_adoption_attribution_projection_status = dict(post_adoption_attribution_projection_status or {
            "status": "verified" if post_adoption_attribution_owner is not None else "disabled",
            "read_only": True, "effect_authority": False})
        self._causal_introspection_runtime = causal_introspection_runtime
        self._longitudinal_self_model_owner = longitudinal_self_model_owner
        self._longitudinal_self_model_config: LongitudinalSelfModelRuntimeConfig | None = None
        self._longitudinal_self_model_configuration_error: str | None = None
        if self._longitudinal_self_model_owner is None and os.environ.get(LONGITUDINAL_SELF_MODEL_CONFIG_ENV):
            try:
                self._longitudinal_self_model_config = load_longitudinal_self_model_config(
                    os.environ[LONGITUDINAL_SELF_MODEL_CONFIG_ENV])
                if self._longitudinal_self_model_config.enabled:
                    self._longitudinal_self_model_owner = LongitudinalSelfModelOwner(
                        self._longitudinal_self_model_config.custody_root)
                    self._longitudinal_self_model_owner.history()  # verify the complete durable chain now
            except Exception as exc:
                self._longitudinal_self_model_configuration_error = f"{type(exc).__name__}:{exc}"
        self._epistemic_state_owner = epistemic_state_owner
        self._epistemic_state_config = epistemic_state_config or {"status": "disabled", "cognitive_consumption_enabled": False}
        self._epistemic_state_configuration_error = epistemic_state_configuration_error
        self._epistemic_development_runtime = epistemic_development_runtime
        if epistemic_state_owner is None and epistemic_state_config is None and epistemic_state_configuration_error is None:
            try:
                self._epistemic_state_owner, self._epistemic_state_config = _load_epistemic_state_owner(
                    os.environ.get(EPISTEMIC_STATE_CONFIG_ENV))
            except Exception as exc:
                self._epistemic_state_configuration_error = f"{type(exc).__name__}:{exc}"
                self._epistemic_state_config = {"status": "degraded", "cognitive_consumption_enabled": False}
        if self._epistemic_development_runtime is None and os.environ.get(EPISTEMIC_DEVELOPMENT_CONFIG_ENV):
            try:
                if self._epistemic_state_owner is None:
                    raise ValueError("epistemic_state_owner_required")
                development_config = load_epistemic_development_config(
                    os.environ[EPISTEMIC_DEVELOPMENT_CONFIG_ENV])
                ledger = AdmissionLedger(self._runtime_state_root / "epistemic_development" / "runtime_admissions.json")
                definitions = {RESIDENT_EPISTEMIC_STATE_MUTATION: RESIDENT_EPISTEMIC_STATE_MUTATION_DEFINITION}
                def current_epistemic_admission_sequence() -> int:
                    return ledger.current_sequence()
                controller = ResidentEpistemicStateMutationController(
                    owner=self._epistemic_state_owner,
                    admission_verifier=RuntimeAdmissionVerifier(definitions=definitions, ledger=ledger),
                    current_sequence=current_epistemic_admission_sequence,
                    receipt_root=self._runtime_state_root / "epistemic_development")
                self._epistemic_development_runtime = ResidentEpistemicDevelopmentRuntime(
                    config=development_config, owner=self._epistemic_state_owner,
                    mutation_controller=controller,
                    admission_authority=RuntimeAdmissionAuthority(definitions=definitions, ledger=ledger),
                    admission_ledger=ledger)
            except Exception as exc:
                self._epistemic_state_configuration_error = f"{type(exc).__name__}:{exc}"
        self._resident_developmental_owner: Any | None = resident_developmental_owner
        self._resident_cognition_gate = resident_cognition_gate
        self._resident_transition_runtime = resident_transition_runtime
        self._resident_transition_custody: tuple[Any, TransitionJournal] | None = None
        self._resident_transition_custody_error: str | None = None
        self._resident_software_transition_controller: MaintenanceResidentRuntimeAdoptionController | None = None
        self._resident_software_transition_config: Mapping[str, Any] | None = None
        self._resident_transition_configuration_error: str | None = None
        self._resident_developmental_configuration_error: str | None = None
        self._resident_developmental_configuration_status = (
            "explicitly_injected" if self._resident_developmental_owner is not None else "not_configured")
        resident_invoker: Any = resident_cognitive_invoker if resident_cognitive_invoker is not None else governed_local_invoker
        self._resident_cognitive_invoker = resident_invoker
        if self._resident_developmental_owner is None and os.environ.get(RESIDENT_DEVELOPMENTAL_CONFIG_ENV):
            try:
                config = load_resident_developmental_config(os.environ[RESIDENT_DEVELOPMENTAL_CONFIG_ENV])
                if config.enabled:
                    self._resident_developmental_configuration_status = "enabled"
                    ledger = AdmissionLedger(config.state_root / "runtime_admissions.json")
                    definitions = {RESIDENT_DEVELOPMENTAL_WRITEBACK: RESIDENT_DEVELOPMENTAL_WRITEBACK_DEFINITION}
                    def current_admission_sequence() -> int:
                        return ledger.current_sequence()
                    writeback = ResidentDevelopmentalWritebackController(
                        history_root=config.history_root,
                        admission_verifier=RuntimeAdmissionVerifier(definitions=definitions, ledger=ledger),
                        current_sequence=current_admission_sequence,
                    )
                    self._resident_developmental_owner = ResidentDevelopmentalCognitionOwner(
                        config=config, writeback=writeback,
                        admission_authority=RuntimeAdmissionAuthority(definitions=definitions, ledger=ledger),
                        invoker=resident_invoker, current_sequence=current_admission_sequence,
                    ) if resident_invoker is not None else None
                    if resident_invoker is None:
                        self._resident_developmental_configuration_error = "governed_local_invoker_unavailable"
                        self._resident_developmental_configuration_status = "blocked_invoker_unavailable"
                else:
                    self._resident_developmental_configuration_status = "disabled"
            except Exception as exc:
                self._resident_developmental_configuration_error = f"{type(exc).__name__}:{exc}"
                self._resident_developmental_configuration_status = "invalid"
        if self._resident_developmental_owner is not None and self._resident_cognition_gate is not None:
            self._resident_developmental_owner = QuiescedDevelopmentalCognitionOwner(
                self._resident_developmental_owner, self._resident_cognition_gate)
        self._host_resource_runtime = (host_resource_runtime if host_resource_runtime is not None
            else HostResourceRuntimeCoordinator(runtime_state_root=self._runtime_state_root))
        self._host_privilege_review_runtime = HostPrivilegeReviewRuntimeCoordinator(runtime_state_root=self._runtime_state_root)
        self._host_execution_readiness_runtime = HostExecutionReadinessRuntimeCoordinator(runtime_state_root=self._runtime_state_root)
        self._host_controlled_authorization_runtime = HostControlledAuthorizationRuntimeCoordinator(runtime_state_root=self._runtime_state_root)
        self._host_live_grant_readiness_runtime = HostLiveGrantReadinessRuntimeCoordinator(runtime_state_root=self._runtime_state_root)
        self._host_resource_evaluation: HostResourceRuntimeEvaluation | None = None
        self._host_privilege_review_evaluation: HostPrivilegeReviewEvaluation | None = None
        self._host_execution_readiness_evaluation: HostExecutionReadinessEvaluation | None = None
        self._host_controlled_authorization_evaluation: HostControlledAuthorizationEvaluation | None = None
        self._host_live_grant_readiness_evaluation: HostLiveGrantReadinessEvaluation | None = None
        self._feedback: dict[str, Any] = {
            "schema": "runtime_maintenance_feedback:v1",
            "degraded": False,
            "surfaces": {},
        }
        self._feedback["surfaces"]["embodied_consequence_projection"] = dict(
            self._embodied_consequence_projection_status)
        self._feedback["surfaces"]["developmental_history_intervention_projection"] = dict(
            self._developmental_history_intervention_projection_status)
        self._feedback["surfaces"]["post_adoption_attribution_projection"] = dict(
            self._post_adoption_attribution_projection_status)
        if self._governed_local_invoker is not None:
            self._governed_local_invoker.register_evidence_sink(self.register_governed_invocation_receipt)

    @contextmanager
    def _registered_invocation_receipt_process_lock(self) -> Iterator[None]:
        """Serialize receipt-registry read/merge/replace across daemon processes."""
        if os.name != "posix":
            raise ValueError("registered_invocation_receipt_lock_unsupported_platform")
        directory_fd: int | None = None
        descriptor: int | None = None
        try:
            require_flock()
            directory_fd = open_private_directory(
                self._governed_invocation_receipts_path.parent, create=True)
            descriptor = os.open(
                ".registered-invocation-receipts.lock",
                os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
                0o600, dir_fd=directory_fd)
            opened = os.fstat(descriptor)
            if (not stat.S_ISREG(opened.st_mode) or opened.st_uid != os.geteuid()
                    or opened.st_nlink != 1 or opened.st_mode & 0o077):
                raise ValueError("registered_invocation_receipt_lock_invalid")
            fcntl.flock(descriptor, fcntl.LOCK_EX)
        except ValueError:
            if descriptor is not None:
                os.close(descriptor)
            if directory_fd is not None:
                os.close(directory_fd)
            raise
        except (OSError, PrivateFileCustodyError) as exc:
            if descriptor is not None:
                os.close(descriptor)
            if directory_fd is not None:
                os.close(directory_fd)
            raise ValueError("registered_invocation_receipt_lock_unavailable") from exc
        assert directory_fd is not None and descriptor is not None
        try:
            yield
        finally:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
            finally:
                os.close(descriptor)
                os.close(directory_fd)

    def register_governed_invocation_receipt(self, receipt: Mapping[str, Any]) -> None:
        """Admit an already-produced invocation receipt as bounded evidence.

        Registration is observational only: it validates the receipt identity,
        deduplicates by receipt ID, and never invokes a model or grants effect
        authority. The next World-State build carries the exact receipt fields.
        """
        if os.name != "posix":
            raise ValueError("registered_invocation_receipt_publication_unsupported_platform")
        valid, findings = validate_receipt(receipt)
        if not valid:
            raise ValueError("invalid_governed_local_model_invocation_receipt:" + ",".join(findings))
        receipt_id = str(receipt.get("receipt_id") or "")
        if not receipt_id:
            raise ValueError("missing_governed_invocation_receipt_id")
        with self._governed_invocation_receipt_lock:
            with self._registered_invocation_receipt_process_lock():
                durable = self._recover_governed_invocation_receipts(())
                recovered: list[dict[str, Any]] = []
                identities: dict[str, dict[str, Any]] = {}
                for item in (*durable, *self._governed_invocation_receipts):
                    prior = identities.get(str(item.get("receipt_id") or ""))
                    if prior is not None:
                        if prior != item:
                            raise ValueError("conflicting_governed_invocation_receipt")
                        continue
                    identities[str(item.get("receipt_id") or "")] = item
                    recovered.append(item)
                prior = identities.get(receipt_id)
                if prior is not None:
                    if prior != dict(receipt):
                        raise ValueError("conflicting_governed_invocation_receipt")
                    self._governed_invocation_receipts = tuple(recovered[-256:])
                    return
                if len(recovered) >= 256:
                    recovered = recovered[-255:]
                candidate = (*recovered, dict(receipt))
                durability_confirmed = self._persist_governed_invocation_receipts(candidate)
                # Atomic replacement is already visible when the helper returns
                # False. Retain that exact candidate in memory before surfacing
                # uncertain directory durability; do not roll back visible evidence.
                self._governed_invocation_receipts = candidate
                if not durability_confirmed:
                    raise ValueError("registered_invocation_receipt_durability_uncertain")

    def _recover_governed_invocation_receipts(self, supplied: tuple[Mapping[str, Any], ...]) -> tuple[dict[str, Any], ...]:
        """Recover evidence only; no model call, ledger mutation, or replay."""
        recovered: list[dict[str, Any]] = []
        path = self._governed_invocation_receipts_path
        raw_bytes: bytes | None = None
        if os.name == "posix":
            directory_fd: int | None = None
            try:
                directory_fd = open_private_directory(path.parent, create=False)
                raw_bytes = read_private_file_at(
                    directory_fd, path.name, max_bytes=16_777_216)
            except PrivateFileCustodyError as exc:
                if exc.code not in {"directory_root_missing", "file_missing"}:
                    raise ValueError("registered_invocation_receipts_artifact_invalid") from exc
            finally:
                if directory_fd is not None:
                    os.close(directory_fd)
        else:
            try:
                raw_bytes = read_explicit_file(path, max_bytes=16_777_216)
            except WindowsHandleCustodyError as exc:
                if str(exc) != "explicit_file_missing":
                    raise ValueError("registered_invocation_receipts_artifact_invalid") from exc
        identities: dict[str, dict[str, Any]] = {}

        def retain(candidate_value: Mapping[str, Any]) -> None:
            candidate = dict(candidate_value)
            receipt_id_value = candidate.get("receipt_id")
            if not isinstance(receipt_id_value, str) or not receipt_id_value:
                recovered.append(candidate)
                return
            prior = identities.get(receipt_id_value)
            if prior is not None:
                if prior != candidate:
                    raise ValueError("conflicting_recovered_invocation_receipt")
                return
            identities[receipt_id_value] = candidate
            recovered.append(candidate)

        if raw_bytes is not None:
            try:
                raw = json.loads(raw_bytes.decode("utf-8"))
            except (UnicodeError, json.JSONDecodeError) as exc:
                raise ValueError("registered_invocation_receipts_artifact_invalid") from exc
            if (not isinstance(raw, list) or len(raw) > 256
                    or any(not isinstance(item, Mapping) for item in raw)
                    or json.dumps(raw, sort_keys=True, separators=(",", ":")).encode("utf-8") != raw_bytes):
                raise ValueError("registered_invocation_receipts_artifact_invalid")
            for item in raw:
                retain(item)
        if len(supplied) > 256:
            raise ValueError("registered_invocation_receipts_retention_limit_exceeded")
        for item in supplied:
            retain(item)
        for item in recovered:
            valid, findings = validate_receipt(item)
            if not valid:
                raise ValueError("invalid_recovered_invocation_receipt:" + ",".join(findings))
        return tuple(recovered[-256:])

    def _persist_governed_invocation_receipts(
            self, receipts: tuple[dict[str, Any], ...] | None = None) -> bool:
        if os.name != "posix":
            raise ValueError("registered_invocation_receipt_publication_unsupported_platform")
        path = self._governed_invocation_receipts_path
        selected = self._governed_invocation_receipts if receipts is None else receipts
        payload = json.dumps(list(selected), sort_keys=True,
            separators=(",", ":")).encode("utf-8")
        if len(payload) > 16_777_216:
            raise ValueError("registered_invocation_receipts_size_limit_exceeded")
        try:
            return replace_private_bytes_with_status(path, payload, max_bytes=16_777_216)
        except PrivateFileCustodyError as exc:
            raise ValueError("registered_invocation_receipts_publication_failed") from exc

    def identify_improvement_signals(self) -> SignalPlaneEvaluation:
        campaign_records: list[Mapping[str, Any]] = []
        if self._post_adoption_attribution_owner is not None:
            for campaign_id in self._post_adoption_attribution_campaign_ids:
                result = self._post_adoption_attribution_owner.result(campaign_id)
                protocol = self._post_adoption_attribution_owner.protocol(campaign_id)
                signal = campaign_improvement_signal_record(result, protocol=protocol,
                    selection_config_digest=self._post_adoption_attribution_projection_status.get("config_digest"))
                if signal is not None:
                    campaign_records.append(signal)
        records = collect_repository_evidence(repo_root=self._repo_root,
            artifacts=self._improvement_evidence_sources, direct_records=campaign_records)
        evaluation = evaluate_signal_plane(records, repo_root=self._repo_root)
        artifacts = persist_runtime_artifacts(self._runtime_state_root, evaluation, tick_id=datetime.now(timezone.utc).isoformat())
        self._identify_admitted = True
        self._feedback["surfaces"]["governed_improvement_signal_plane"] = {
            "status": "degraded" if evaluation.summary.get("degraded") else "ok",
            "batch_id": evaluation.batch.batch_id,
            "batch_digest": evaluation.batch.batch_digest,
            "input_counts_by_source": dict(evaluation.summary.get("input_counts_by_source", {})),
            "routed_counts_by_disposition": dict(evaluation.summary.get("routed_counts_by_disposition", {})),
            "proposal_count": evaluation.summary.get("proposal_count", 0),
            "blocked_invalid_count": evaluation.summary.get("blocked_invalid_count", 0),
            "adoption_performed": False,
            "repository_mutation_performed": False,
            "provider_network_git_operation_performed": False,
            "runtime_artifacts": artifacts,
        }
        self._current_signal_evaluation = evaluation
        self._refresh_feedback()
        return evaluation


    def run_host_resource_observation_runtime(self, *, tick_id: str) -> dict[str, Any]:
        """Run at most one admitted host-resource observation epoch per tick."""
        correlation_id = f"{tick_id}:host_resource_observation_runtime"
        evaluation = self._host_resource_runtime.run_cycle(correlation_id=correlation_id)
        if evaluation is None:
            feedback = {"status": "not_allowed", "collector_calls": self._host_resource_runtime.collector_call_count, "no_effect_authority": True}
            self._feedback.setdefault("surfaces", {})["host_resource_observation_runtime"] = feedback
            return feedback
        receipt = self._host_resource_runtime.persist_bundle(evaluation, tick_id=tick_id)
        feedback = {**summary_for_evaluation(evaluation), "bundle_digest": receipt.bundle_digest, "artifact_root": receipt.artifact_root}
        self._host_resource_evaluation = evaluation
        self._feedback.setdefault("surfaces", {})["host_resource_observation_runtime"] = feedback
        return feedback

    def run_host_privilege_review_rehearsal_runtime(self, *, tick_id: str) -> dict[str, Any]:
        """Link same-tick host proposal receipts through broker/rehearsal evidence."""
        evaluation = self._host_privilege_review_runtime.run_cycle(tick_id=tick_id, source_evaluation=self._host_resource_evaluation)
        if evaluation is None:
            feedback = {"status": "not_available", "builder_calls": self._host_privilege_review_runtime.builder_call_count, "read_only": True, "rehearsal_only": True, "host_mutation_performed": False}
            self._feedback.setdefault("surfaces", {})["host_privilege_review_rehearsal_runtime"] = feedback
            return feedback
        self._host_privilege_review_evaluation = evaluation
        feedback = {**privilege_review_summary(evaluation), "builder_calls": self._host_privilege_review_runtime.builder_call_count}
        self._feedback.setdefault("surfaces", {})["host_privilege_review_rehearsal_runtime"] = feedback
        return feedback


    def run_host_execution_readiness_authorization_review_runtime(self, *, tick_id: str) -> dict[str, Any]:
        """Close same-tick rehearsal evidence into read-only proof/review records."""
        evaluation = self._host_execution_readiness_runtime.run_cycle(tick_id=tick_id, source_evaluation=self._host_privilege_review_evaluation)
        if evaluation is None:
            feedback = {"status": "not_available", "builder_calls": self._host_execution_readiness_runtime.builder_call_count, "read_only": True, "review_only": True, "authorization_granted": False, "execution_triggered": False, "host_mutation_performed": False}
            self._feedback.setdefault("surfaces", {})["host_execution_readiness_authorization_review_runtime"] = feedback
            return feedback
        self._host_execution_readiness_evaluation = evaluation
        feedback = {**execution_readiness_summary(evaluation), "builder_calls": self._host_execution_readiness_runtime.builder_call_count}
        self._feedback.setdefault("surfaces", {})["host_execution_readiness_authorization_review_runtime"] = feedback
        return feedback


    def run_host_controlled_authorization_safety_runtime(self, *, tick_id: str) -> dict[str, Any]:
        """Close same-tick execution-readiness review into metadata-only authorization/safety records."""
        evaluation = self._host_controlled_authorization_runtime.run_cycle(tick_id=tick_id, source_evaluation=self._host_execution_readiness_evaluation)
        if evaluation is None:
            feedback = {"status": "not_available", "builder_calls": self._host_controlled_authorization_runtime.builder_call_count, "read_only": True, "review_only": True, "live_authorization_granted": False, "fulfillment_granted": False, "execution_triggered": False, "host_mutation_performed": False}
            self._feedback.setdefault("surfaces", {})["host_controlled_authorization_safety_runtime"] = feedback
            return feedback
        self._host_controlled_authorization_evaluation = evaluation
        feedback = {**controlled_authorization_summary(evaluation), "builder_calls": self._host_controlled_authorization_runtime.builder_call_count}
        self._feedback.setdefault("surfaces", {})["host_controlled_authorization_safety_runtime"] = feedback
        return feedback


    def run_host_live_grant_readiness_runtime(self, *, tick_id: str) -> dict[str, Any]:
        """Close same-tick controlled authorization/safety evidence into readiness review records."""
        evaluation = self._host_live_grant_readiness_runtime.run_cycle(tick_id=tick_id, source_evaluation=self._host_controlled_authorization_evaluation)
        if evaluation is None:
            feedback = {"status": "not_available", "builder_calls": self._host_live_grant_readiness_runtime.builder_call_count, "read_only": True, "review_only": True, "approval_packet_only": True, "operator_approval_granted": False, "policy_approval_granted": False, "local_grant_issued": False, "fulfillment_granted": False, "execution_triggered": False, "host_mutation_performed": False}
            self._feedback.setdefault("surfaces", {})["host_live_grant_readiness_runtime"] = feedback
            return feedback
        self._host_live_grant_readiness_evaluation = evaluation
        feedback = {**live_grant_readiness_summary(evaluation), "builder_calls": self._host_live_grant_readiness_runtime.builder_call_count}
        self._feedback.setdefault("surfaces", {})["host_live_grant_readiness_runtime"] = feedback
        return feedback

    def build_world_state_board(self, *, tick_id: str | None = None) -> dict[str, Any]:
        """Persist one terminal read-only world-state snapshot per maintenance tick."""
        tick_key = tick_id if tick_id is not None else datetime.now(timezone.utc).isoformat()
        try:
            tick_instant = _validated_daemon_tick_time(tick_key)
        except ValueError as exc:
            self._world_state_snapshot = None
            self._world_state_snapshot_built_for_tick = tick_key
            feedback = {
                "status": "degraded", "reason": f"ValueError:{exc}",
                "snapshot_id": None, "snapshot_digest": None,
                "entity_count": 0, "conflict_count": 0, "stale": True,
                "contradicted": False,
                "artifact": (self._runtime_state_root / "world_state_board" / "latest.json").as_posix(),
                "publication_status": "not_attempted",
                "decision_authority": False, "admission_authority": False,
                "execution_authority": False, "adoption_authority": False,
                "repository_mutation_authority": False,
            }
            self._feedback.setdefault("surfaces", {})["world_state_evidence_board"] = feedback
            return feedback
        if self._world_state_snapshot_built_for_tick == tick_key:
            return dict(self._feedback.get("surfaces", {}).get("world_state_evidence_board", {}))
        records: list[dict[str, Any]] = _codex_healer_world_state_records(
            self._codex_healer_observation_events, tick_id=tick_key)
        quarantine_record = _quarantine_custody_world_state_record(
            self._repo_root, observed_at=tick_key)
        records.append(quarantine_record)
        incident_custody_record = None
        if quarantine_record["payload"].get("quarantine_active") is True:
            incident_custody_record = _quarantine_incident_custody_world_state_record(
                self._repo_root, observed_at=tick_key,
                expected_incident_id=quarantine_record["payload"].get("last_incident_id"),
                expected_activated_at=quarantine_record["payload"].get("activated_at"),
            )
        if incident_custody_record is not None:
            records.append(incident_custody_record)
        integrity_record = _integrity_controller_world_state_record(
            self._repo_root, observed_at=tick_key)
        if integrity_record is not None:
            records.append(integrity_record)
            self._feedback.setdefault("surfaces", {})["integrity_controller_observation"] = {
                "status": integrity_record["payload"]["controller_posture"],
                "gate_count": integrity_record["payload"]["gate_count"],
                "source_id": integrity_record["source_id"],
                "read_only": True,
                "attack_established": False,
                "effect_authority": False,
            }
        else:
            self._feedback.setdefault("surfaces", {})["integrity_controller_observation"] = {
                "status": "disabled", "read_only": True, "effect_authority": False,
            }
        # The full controller evaluates configured snapshot signatures once
        # when enabled; reuse that gate instead of running the same verifier a
        # second time. Otherwise preserve the narrow existing verifier owner.
        attestation_record = (
            None if integrity_record is not None else
            _attestation_snapshot_verification_world_state_record(
                self._repo_root, observed_at=tick_key)
        )
        if integrity_record is not None:
            attestation_gate = next((gate for gate in integrity_record["payload"]["gate_results"]
                if gate["name"] == "attestation_snapshot_signatures"), None)
            if attestation_gate is not None:
                self._feedback.setdefault("surfaces", {})["attestation_snapshot_verification"] = {
                    "status": attestation_gate["status"],
                    "reason_code": attestation_gate["reason"],
                    "source_id": integrity_record["source_id"],
                    "read_only": True, "attack_established": False,
                    "effect_authority": False,
                }
            else:
                self._feedback.setdefault("surfaces", {})["attestation_snapshot_verification"] = {
                    "status": "not_in_controller_result", "read_only": True,
                    "effect_authority": False,
                }
        if attestation_record is not None:
            records.append(attestation_record)
            self._feedback.setdefault("surfaces", {})["attestation_snapshot_verification"] = {
                "status": attestation_record["payload"]["verification_result"],
                "reason_code": attestation_record["payload"].get("verification_reason"),
                "source_id": attestation_record["source_id"],
                "read_only": True,
                "attack_established": False,
                "effect_authority": False,
            }
        elif integrity_record is None:
            self._feedback.setdefault("surfaces", {})["attestation_snapshot_verification"] = {
                "status": "disabled", "read_only": True, "effect_authority": False,
            }
        self._feedback.setdefault("surfaces", {})["integrity_quarantine_custody"] = {
            "status": quarantine_record["payload"]["custody_result"],
            "reason_code": quarantine_record["payload"].get("custody_error_code"),
            "source_id": quarantine_record["source_id"],
            "read_only": True,
            "attack_established": False,
            "effect_authority": False,
        }
        selected_resource_lineage_source_ids: set[str] = set()
        selected_embodied_source_ids: set[str] = set()
        selected_embodiment_observation_source_ids: set[str] = set()
        selected_embodiment_observation_identities: set[tuple[str, str]] = set()
        embodiment_observation_input_error: str | None = None
        selected_parent_observation_source_ids: set[str] = set()
        parent_observation_input_error: str | None = None
        selected_proposal_review_source_ids: set[str] = set()
        selected_fulfillment_source_ids: set[str] = set()
        selected_post_adoption_source_ids: set[str] = set()
        if self._parent_supervision_observer is not None:
            try:
                parent_records = self._parent_supervision_observer.world_state_records(
                    observed_at=tick_key)
                if (not isinstance(parent_records, list) or len(parent_records) > 1
                        or any(not isinstance(item, dict)
                            or item.get("source_kind") != WorldStateSourceKind.RUNTIME_SUPERVISOR.value
                            or item.get("subject_kind") != "resident_parent_lifecycle_history"
                            or item.get("disposition") != "recorded"
                            for item in parent_records)):
                    raise ValueError("parent_observation_record_contract_invalid")
                records.extend(parent_records)
                selected_parent_observation_source_ids.update(
                    str(item["source_id"]) for item in parent_records)
            except Exception as exc:
                parent_observation_input_error = type(exc).__name__
                records.append({
                    "source_kind": WorldStateSourceKind.RUNTIME_SUPERVISOR.value,
                    "source_id": "resident-parent-supervision:unavailable",
                    "subject_id": "resident_parent_supervision",
                    "subject_kind": "resident_parent_lifecycle_observation_unavailable",
                    "stage": "observation", "disposition": "degraded",
                    "observed_at": tick_key,
                    "payload": {"status": "unavailable", "reason_code": "parent_source_rejected",
                        "failure_class": parent_observation_input_error,
                        "read_only": True, "effect_authority": False,
                        "current_truth": False},
                })
        records.extend(self._resident_succession_world_state_records(tick_key))
        records.extend(_causal_introspection_world_state_records(
            self._causal_introspection_runtime, tick_id=tick_key))
        if self._embodiment_evidence_owner is not None:
            # Explicit injection only: no ambient discovery and no avatar daemon startup.
            # This source remains a caller-assertion context, never a verified
            # fulfillment or independent physical observation.
            try:
                embodiment_records = self._embodiment_evidence_owner.world_state_records()
                records.extend(embodiment_records)
                selected_embodiment_observation_source_ids.update(
                    str(item["source_id"]) for item in embodiment_records)
                selected_embodiment_observation_identities.update(
                    (str(item["source_id"]), record_digest(item)) for item in embodiment_records)
            except Exception as exc:
                embodiment_observation_input_error = type(exc).__name__
        renderer_report_root = os.environ.get("SENTIENTOS_RENDERER_REPORT_EVIDENCE_ROOT", "").strip()
        if renderer_report_root:
            try:
                renderer_records = RendererReportEvidenceStore(
                    renderer_report_root, create=False).world_state_records()
                records.extend(renderer_records)
                self._feedback.setdefault("surfaces", {})["renderer_report_evidence"] = {
                    "status": "available" if renderer_records else "empty_or_unavailable",
                    "record_count": len(renderer_records),
                    "renderer_state_independently_observed": False,
                    "evidence_root_configured": True,
                }
            except Exception as exc:
                self._feedback.setdefault("surfaces", {})["renderer_report_evidence"] = {
                    "status": "degraded", "reason_code": type(exc).__name__,
                    "renderer_state_independently_observed": False,
                }
        if self._embodied_proposal_review_log_path is not None:
            try:
                review_records = load_selected_review_world_state_records(
                    path=self._embodied_proposal_review_log_path,
                    review_receipt_ids=self._embodied_proposal_review_receipt_ids)
                records.extend(review_records)
                selected_proposal_review_source_ids.update(str(item["source_id"]) for item in review_records)
                self._embodied_proposal_review_projection_status = {
                    "status": "verified",
                    "selected_receipt_count": len(self._embodied_proposal_review_receipt_ids),
                    "read_only": True, "effect_authority": False,
                }
            except Exception as exc:
                self._embodied_proposal_review_projection_status = {
                    "status": "degraded", "reason_code": type(exc).__name__,
                    "selected_receipt_count": len(self._embodied_proposal_review_receipt_ids),
                    "read_only": True, "effect_authority": False,
                }
            records.append({
                "source_kind": "embodiment", "source_id": "proposal-review-projection:health",
                "subject_id": "configured_proposal_review_selection",
                "subject_kind": "proposal_review_projection_status", "stage": "observation",
                "disposition": self._embodied_proposal_review_projection_status["status"],
                "evidence_strength": "source_integrity_status", "effect_claimed": False,
                "effect_proven": False, "observed_at": tick_key,
                "payload": dict(self._embodied_proposal_review_projection_status),
            })
            self._feedback.setdefault("surfaces", {})["embodied_proposal_review_projection"] = dict(
                self._embodied_proposal_review_projection_status)
        elif self._embodied_proposal_review_records:
            records.extend(dict(item) for item in self._embodied_proposal_review_records)
        if self._embodied_fulfillment_log_path is not None:
            try:
                fulfillment_records = load_selected_fulfillment_world_state_records(
                    path=self._embodied_fulfillment_log_path,
                    fulfillment_receipt_ids=self._embodied_fulfillment_receipt_ids)
                records.extend(fulfillment_records)
                selected_fulfillment_source_ids.update(str(item["source_id"]) for item in fulfillment_records)
                self._embodied_fulfillment_projection_status = {
                    "status": "verified",
                    "selected_receipt_count": len(self._embodied_fulfillment_receipt_ids),
                    "read_only": True, "effect_authority": False,
                }
            except Exception as exc:
                self._embodied_fulfillment_projection_status = {
                    "status": "degraded", "reason_code": type(exc).__name__,
                    "selected_receipt_count": len(self._embodied_fulfillment_receipt_ids),
                    "read_only": True, "effect_authority": False,
                }
            records.append({
                "source_kind": "embodiment", "source_id": "fulfillment-receipt-projection:health",
                "subject_id": "configured_fulfillment_receipt_selection",
                "subject_kind": "fulfillment_receipt_projection_status", "stage": "observation",
                "disposition": self._embodied_fulfillment_projection_status["status"],
                "evidence_strength": "source_integrity_status", "effect_claimed": False,
                "effect_proven": False, "observed_at": tick_key,
                "payload": dict(self._embodied_fulfillment_projection_status),
            })
            self._feedback.setdefault("surfaces", {})["embodied_fulfillment_projection"] = dict(
                self._embodied_fulfillment_projection_status)
        elif self._embodied_fulfillment_records:
            records.extend(dict(item) for item in self._embodied_fulfillment_records)
        if self._embodied_consequence_store is not None and (self._embodied_consequence_result_ids
                or self._embodied_consequence_chain_ids):
            try:
                projected = self._embodied_consequence_store.world_state_records(
                    experiment_result_ids=self._embodied_consequence_result_ids,
                    consequence_chain_ids=self._embodied_consequence_chain_ids)
                records.extend(projected)
                selected_embodied_source_ids.update(str(item["source_id"]) for item in projected)
                self._embodied_consequence_projection_status = {
                    **self._embodied_consequence_projection_status, "status": "verified",
                    "read_only": True, "effect_authority": False}
            except Exception as exc:
                self._embodied_consequence_projection_status = {
                    **self._embodied_consequence_projection_status, "status": "degraded",
                    "reason_code": type(exc).__name__, "read_only": True, "effect_authority": False}
            self._feedback.setdefault("surfaces", {})["embodied_consequence_projection"] = dict(
                self._embodied_consequence_projection_status)
        if self._model_replacement_artifact_store is not None and self._model_replacement_run_refs:
            try:
                projected = self._model_replacement_artifact_store.world_state_records(
                    run_refs=self._model_replacement_run_refs)
                records.extend(projected)
                selected_embodied_source_ids.update(str(item["source_id"]) for item in projected)
            except Exception as exc:
                self._embodied_consequence_projection_status = {
                    **self._embodied_consequence_projection_status, "status": "degraded",
                    "reason_code": type(exc).__name__, "read_only": True, "effect_authority": False}
                self._feedback.setdefault("surfaces", {})["embodied_consequence_projection"] = dict(
                    self._embodied_consequence_projection_status)
        owner = self._resident_developmental_owner
        if isinstance(owner, QuiescedDevelopmentalCognitionOwner):
            owner = owner._owner
        experiment_store = getattr(owner, "experiments", None) if owner is not None else None
        projector = getattr(experiment_store, "world_state_records", None)
        inspect_completed_runs = getattr(owner,
            "inspect_completed_objective_experiment_run_refs", None) if owner is not None else None
        run_refs = list(self._developmental_history_intervention_run_refs)
        automatic_run_count = 0
        projection_error: str | None = None
        if callable(inspect_completed_runs):
            try:
                automatic_refs = inspect_completed_runs(limit=32)
                automatic_run_count = len(automatic_refs)
                by_run = {run_id: run_digest for run_id, run_digest in run_refs}
                for run_id, run_digest in automatic_refs:
                    prior_digest = by_run.get(run_id)
                    if prior_digest is not None and prior_digest != run_digest:
                        raise ValueError("developmental_history_run_reference_conflict")
                    if prior_digest is None:
                        by_run[run_id] = run_digest
                        run_refs.append((run_id, run_digest))
                if len(run_refs) > 32:
                    raise ValueError("developmental_history_projection_selection_over_bound")
            except Exception as exc:
                projection_error = type(exc).__name__
        if run_refs:
            if not callable(projector):
                projection_error = projection_error or "developmental_experiment_owner_unavailable"
            else:
                try:
                    projected = projector(run_refs=tuple(run_refs))
                    if len(projected) != len(run_refs):
                        raise ValueError("developmental_history_projection_count_mismatch")
                    records.extend(projected)
                    selected_embodied_source_ids.update(str(item["source_id"]) for item in projected)
                except Exception as exc:
                    projection_error = projection_error or type(exc).__name__
        self._developmental_history_intervention_projection_status = {
            "status": ("degraded" if projection_error else
                "verified" if run_refs else
                "verified_empty" if callable(inspect_completed_runs) else
                "disabled" if not self._developmental_history_intervention_run_refs else "degraded"),
            **({"reason_code": projection_error} if projection_error else {}),
            "selected_run_count": len(run_refs),
            "automatic_completed_run_count": automatic_run_count,
            "read_only": True, "effect_authority": False,
        }
        self._feedback.setdefault("surfaces", {})[
            "developmental_history_intervention_projection"] = dict(
                self._developmental_history_intervention_projection_status)
        if self._post_adoption_attribution_owner is not None and self._post_adoption_attribution_campaign_ids:
            try:
                projected = self._post_adoption_attribution_owner.world_state_records(
                    campaign_ids=self._post_adoption_attribution_campaign_ids)
                records.extend(projected)
                selected_post_adoption_source_ids.update(str(item["source_id"]) for item in projected)
                self._post_adoption_attribution_projection_status = {
                    **self._post_adoption_attribution_projection_status, "status": "verified",
                    "read_only": True, "effect_authority": False}
            except Exception as exc:
                self._post_adoption_attribution_projection_status = {
                    **self._post_adoption_attribution_projection_status, "status": "degraded",
                    "reason_code": type(exc).__name__, "read_only": True, "effect_authority": False}
            self._feedback.setdefault("surfaces", {})["post_adoption_attribution_projection"] = dict(
                self._post_adoption_attribution_projection_status)
        signal = self._feedback.get("surfaces", {}).get("governed_improvement_signal_plane", {})
        if isinstance(signal, dict) and signal:
            records.append({"source_kind":"governed_improvement_signal_plane","source_id":"runtime:signal-plane","subject_id":"governed_improvement_signal_plane","subject_kind":"runtime_surface","stage":"proposal","disposition":"degraded" if signal.get("status") == "degraded" else "recorded","payload": {k:v for k,v in signal.items() if k != "runtime_artifacts"}, "observed_at": tick_key})
        host_eval = self._host_resource_evaluation
        if host_eval is not None:
            records.extend(world_state_records(host_eval))
        if self._governed_resource_ledger is not None:
            records.extend(resource_consumption_world_state_records(
                ledger=self._governed_resource_ledger,
                invocation_receipts=self._governed_invocation_receipts,
                observed_at=tick_key))
        if self._resource_observation_owner is not None:
            try:
                observation = self._observe_resource_owner_for_tick(tick_key)
                assert observation is not None
                resource_records = resource_consumption_world_state_records(
                    ledger=observation.ledger,
                    invocation_receipts=observation.invocation_receipts,
                    verified_predecessor_invocation_receipts=(
                        observation.predecessor_invocation_receipts),
                    observed_at=tick_key,
                    source_identity={
                        "installation_identity": observation.installation_identity,
                        "provisioning_id": observation.provisioning_id,
                        "manifest_digest": observation.manifest_digest,
                    },
                    verified_chat_process_generation_attributions=(
                        observation.chat_process_generation_attributions),
                    verified_chat_process_recovery_transitions=(
                        observation.chat_process_recovery_transitions),
                    verified_chat_process_runtime_observation=(
                        observation.chat_process_runtime_observation),
                    verified_serving_operation_attempts=(
                        observation.serving_operation_attempts),
                    verified_serving_operation_history=(
                        observation.serving_operation_history),
                    verified_inference_admission_decisions=(
                        observation.verified_inference_admission_decisions),
                    verified_resource_release_receipts=(
                        observation.verified_resource_release_receipts),
                    verified_preemption_invocation_receipts=(
                        observation.verified_preemption_invocation_receipts),
                    verified_game_resource_recovery_holds=(
                        observation.game_resource_recovery_holds),
                    game_resource_recovery_posture=(
                        observation.game_resource_recovery_posture))
                records.extend(resource_records)
                resource_record = next((item for item in resource_records
                    if item.get("subject_kind") == "causal_resource_consumption"), None)
                resource_payload = (resource_record.get("payload", {})
                    if isinstance(resource_record, Mapping)
                    and isinstance(resource_record.get("payload"), Mapping) else {})
                degraded = (observation.invocation_receipt_posture != "verified"
                            or any(item.get("disposition") != "recorded" for item in resource_records)
                            or observation.predecessor_invocation_receipt_posture
                                == "degraded_missing_direct_parent_receipt"
                            or observation.chat_process_recovery_posture.startswith("unknown_windows")
                            or observation.chat_process_runtime_observation_posture in {
                                "unknown_missing", "historically_not_verified"}
                            or observation.serving_operation_attempt_posture not in {
                                "verified_attempts_present", "verified_no_attempts"}
                            or any(item.get("status") != "serving_receipt_verified"
                                for item in observation.serving_operation_history)
                            or any(item.get("terminal_receipt_digest") is None
                                for item in observation.chat_process_recovery_transitions))
                self._resource_observation_health = {
                    "status": "degraded" if degraded else "verified",
                    "installation_identity": observation.installation_identity,
                    "provisioning_id": observation.provisioning_id,
                    "ledger_digest": observation.ledger.observation_snapshot()["ledger_digest"],
                    "invocation_receipt_posture": observation.invocation_receipt_posture,
                    "predecessor_invocation_receipt_posture":
                        observation.predecessor_invocation_receipt_posture,
                    "predecessor_invocation_receipt_count": len(
                        observation.predecessor_invocation_receipts),
                    "chat_process_generation_posture": observation.chat_process_generation_posture,
                    "verified_chat_process_generation_attribution_count": len(
                        observation.chat_process_generation_attributions),
                    "chat_process_recovery_posture": observation.chat_process_recovery_posture,
                    "chat_process_recovery_transition_count": len(
                        observation.chat_process_recovery_transitions),
                    "chat_process_runtime_observation_posture":
                        observation.chat_process_runtime_observation_posture,
                    "serving_operation_attempt_posture": observation.serving_operation_attempt_posture,
                    "serving_operation_attempt_count": len(observation.serving_operation_attempts),
                    "serving_operation_history_count": len(observation.serving_operation_history),
                    "game_resource_recovery_posture": (
                        observation.game_resource_recovery_posture),
                    "game_resource_recovery_hold_count": len(
                        observation.game_resource_recovery_holds),
                    "pending_game_resource_recovery_hold_count": sum(
                        item.get("clearance") is None
                        for item in observation.game_resource_recovery_holds),
                    "game_resource_recovery_release_linkage_posture": str(
                        resource_payload.get(
                            "game_resource_recovery_release_linkage_posture", "unknown")),
                    "serving_operation_history_posture": (
                        "complete_receipts_present" if observation.serving_operation_history
                        and all(item.get("status") == "serving_receipt_verified"
                            for item in observation.serving_operation_history)
                        else "unknown_or_legacy" if observation.serving_operation_history
                        else "verified_empty"),
                    "read_only": True, "effect_authority": False,
                }
                records.append({
                    "source_kind": WorldStateSourceKind.RESOURCE_GOVERNOR.value,
                    "source_id": "production_chat_resource_observation:health",
                    "subject_kind": "read_only_resource_custody_source",
                    "subject_id": observation.provisioning_id,
                    "stage": "observation",
                    "disposition": self._resource_observation_health["status"],
                    "evidence_strength": "source_integrity_status",
                    "effect_claimed": False, "effect_proven": False,
                    "observed_at": tick_key,
                    "payload": dict(self._resource_observation_health),
                })
            except ProductionChatResourceObservationError as exc:
                status = exc.status
                self._resource_observation_health = {
                    "status": status, "reason_code": exc.code,
                    "read_only": True, "effect_authority": False,
                }
                records.append({
                    "source_kind": WorldStateSourceKind.RESOURCE_GOVERNOR.value,
                    "source_id": "production_chat_resource_observation:health",
                    "subject_kind": "read_only_resource_custody_source",
                    "subject_id": "configured_resource_provisioning",
                    "stage": "observation", "disposition": status,
                    "evidence_strength": "source_integrity_status",
                    "effect_claimed": False, "effect_proven": False,
                    "observed_at": tick_key,
                    "payload": dict(self._resource_observation_health),
                })
            except Exception as exc:
                self._resource_observation_health = {
                    "status": "invalid", "reason_code": type(exc).__name__,
                    "read_only": True, "effect_authority": False,
                }
                records.append({
                    "source_kind": WorldStateSourceKind.RESOURCE_GOVERNOR.value,
                    "source_id": "production_chat_resource_observation:health",
                    "subject_kind": "read_only_resource_custody_source",
                    "subject_id": "configured_resource_provisioning",
                    "stage": "observation", "disposition": "invalid",
                    "evidence_strength": "source_integrity_status",
                    "effect_claimed": False, "effect_proven": False,
                    "observed_at": tick_key,
                    "payload": dict(self._resource_observation_health),
                })
        elif self._resource_observation_health.get("status") != "disabled":
            records.append({
                "source_kind": WorldStateSourceKind.RESOURCE_GOVERNOR.value,
                "source_id": "production_chat_resource_observation:health",
                "subject_kind": "read_only_resource_custody_source",
                "subject_id": str(self._resource_observation_health.get("provisioning_id")
                                   or "configured_resource_provisioning"),
                "stage": "observation",
                "disposition": str(self._resource_observation_health.get("status", "invalid")),
                "evidence_strength": "source_integrity_status",
                "effect_claimed": False, "effect_proven": False,
                "observed_at": tick_key,
                "payload": dict(self._resource_observation_health),
            })
        # Reconcile while the proposal and resource sources are adjacent in
        # the bounded input. The World-State source-count cap keeps earlier
        # records; deferring this join until the end allowed unrelated later
        # surfaces to silently evict resource lineage before epistemic select.
        resource_lineage_records = resource_invocation_proposal_lineage_records(records)
        records.extend(resource_lineage_records)
        selected_resource_lineage_source_ids.update(str(item.get("source_id", ""))
            for item in resource_lineage_records)
        privilege_eval = self._host_privilege_review_evaluation
        if privilege_eval is not None:
            records.extend(privilege_review_world_state_records(privilege_eval))
        execution_eval = self._host_execution_readiness_evaluation
        if execution_eval is not None:
            records.extend(execution_readiness_world_state_records(execution_eval))
        controlled_eval = self._host_controlled_authorization_evaluation
        if controlled_eval is not None:
            records.extend(controlled_authorization_world_state_records(controlled_eval))
        live_grant_eval = self._host_live_grant_readiness_evaluation
        if live_grant_eval is not None:
            records.extend(live_grant_readiness_world_state_records(live_grant_eval))
        closure_root = Path(os.environ.get("SENTIENTOS_HOST_DRY_RUN_AUDIT_CLOSURE_ROOT", str(self._runtime_state_root / "host_dry_run_audit_closure_runtime")))
        with suppress(Exception):
            closure_eval = load_latest_host_dry_run_audit_closure_evaluation(closure_root)
            if closure_eval is not None:
                records.extend(host_dry_run_audit_closure_world_state_records(closure_eval))
        genesis = self._feedback.get("surfaces", {}).get("genesis_forge", {})
        if isinstance(genesis, dict) and genesis:
            records.append({"source_kind":"genesis_advice","source_id":"runtime:genesis","subject_id":"genesis_forge","subject_kind":"self_amendment","stage":"proposal","disposition":"degraded" if genesis.get("status") == "degraded" else "recorded","payload": genesis, "observed_at": tick_key})
        # The board cap is intentionally bounded. Order the most direct
        # resource evidence and its attributed joins first so unrelated
        # surfaces cannot silently evict the causal inputs to cognition.
        def board_source_priority(item: Mapping[str, Any]) -> int:
            source_kind = item.get("source_kind")
            subject_kind = item.get("subject_kind")
            if source_kind == WorldStateSourceKind.RESOURCE_GOVERNOR.value:
                if subject_kind == "causal_resource_consumption": return 0
                if subject_kind in {"strategy_invocation_resource_lineage",
                        "model_replacement_invocation_resource_lineage",
                        "developmental_history_invocation_resource_lineage",
                        "resource_invocation_lineage_retention"}: return 1
            if (source_kind == WorldStateSourceKind.RUNTIME_SUPERVISOR.value
                    and subject_kind in {"resident_parent_lifecycle_history",
                        "codex_healer_recovery_event"}):
                return 2
            if (source_kind == WorldStateSourceKind.EMBODIMENT.value
                    and subject_kind in {"embodied_strategy_proposal",
                        "developmental_model_replacement_experiment",
                        "developmental_history_intervention_experiment"}):
                return 2
            return 3

        records.sort(key=board_source_priority)
        snapshot = WorldStateBoardBuilder(allowed_roots=(self._runtime_state_root,),
            max_source_count=128, clock=lambda: tick_instant).build(records)
        retained_source_ids = {source.source_id for source in snapshot.sources}
        retained_source_identities = {(source.source_id, source.digest) for source in snapshot.sources}
        omitted_embodiment_observation_identities = (
            selected_embodiment_observation_identities - retained_source_identities)
        conflicting_embodiment_observation_sources = {
            conflict.subject_id for conflict in snapshot.conflicts
            if conflict.conflict_type in {"source_digest_mismatch", "source_observation_time_mismatch"}
        } & selected_embodiment_observation_source_ids
        if embodiment_observation_input_error:
            embodiment_observation_status = {
                "status": "degraded", "reason_code": "source_owner_rejected_input",
                "failure_class": embodiment_observation_input_error,
            }
        elif omitted_embodiment_observation_identities:
            embodiment_observation_status = {
                "status": "degraded", "reason_code": "world_state_source_limit_omitted_selected_input",
            }
        elif conflicting_embodiment_observation_sources:
            embodiment_observation_status = {
                "status": "degraded", "reason_code": "world_state_source_identity_conflict",
            }
        else:
            embodiment_observation_status = {
                "status": "projected_context" if selected_embodiment_observation_source_ids else
                    "empty" if self._embodiment_evidence_owner is not None else "not_configured",
            }
        embodiment_observation_status.update({
            "input_posture": "unverified_caller_assertions",
            "selected_record_count": len(selected_embodiment_observation_identities),
            "omitted_record_count": len(omitted_embodiment_observation_identities),
            "conflicting_source_count": len(conflicting_embodiment_observation_sources),
            "read_only": True, "effect_authority": False,
        })
        self._feedback.setdefault("surfaces", {})["embodiment_observation_projection"] = (
            embodiment_observation_status)
        omitted_parent_sources = selected_parent_observation_source_ids - retained_source_ids
        conflicting_parent_sources = {
            conflict.subject_id for conflict in snapshot.conflicts
            if conflict.conflict_type == "source_digest_mismatch"
        } & selected_parent_observation_source_ids
        if parent_observation_input_error:
            parent_observation_status = {
                "status": "degraded", "reason_code": "source_owner_rejected_input",
                "failure_class": parent_observation_input_error,
            }
        elif omitted_parent_sources or conflicting_parent_sources:
            parent_observation_status = {
                "status": "degraded",
                "reason_code": "world_state_parent_source_omitted_or_conflicted",
            }
        elif selected_parent_observation_source_ids:
            parent_observation_status = {
                "status": "historical_context", "source_count": len(selected_parent_observation_source_ids),
            }
        else:
            parent_observation_status = dict(self._parent_supervision_observation_status)
        parent_observation_status.update({
            "read_only": True, "effect_authority": False,
            "omitted_source_count": len(omitted_parent_sources),
            "conflicting_source_count": len(conflicting_parent_sources),
        })
        self._feedback.setdefault("surfaces", {})["resident_parent_supervision_observation"] = (
            parent_observation_status)
        omitted_resource_lineage_sources = (selected_resource_lineage_source_ids
            - retained_source_ids)
        conflicting_resource_lineage_sources = {
            conflict.subject_id for conflict in snapshot.conflicts
            if conflict.conflict_type == "source_digest_mismatch"
        } & selected_resource_lineage_source_ids
        degraded_resource_lineage_sources = any(item.get("disposition") != "verified"
            for item in resource_lineage_records) or bool(conflicting_resource_lineage_sources)
        self._feedback.setdefault("surfaces", {})["resource_invocation_lineage_projection"] = {
            "status": "degraded" if omitted_resource_lineage_sources
                or degraded_resource_lineage_sources else
                "verified" if selected_resource_lineage_source_ids else "not_selected",
            "selected_record_count": len(selected_resource_lineage_source_ids),
            "omitted_source_count": len(omitted_resource_lineage_sources),
            "read_only": True, "effect_authority": False,
        }
        omitted_fulfillment_sources = selected_fulfillment_source_ids - retained_source_ids
        if omitted_fulfillment_sources:
            self._embodied_fulfillment_projection_status = {
                **self._embodied_fulfillment_projection_status,
                "status": "degraded", "reason_code": "world_state_source_limit_omitted_selected_fulfillment",
                "omitted_source_count": len(omitted_fulfillment_sources),
                "read_only": True, "effect_authority": False,
            }
            self._feedback.setdefault("surfaces", {})["embodied_fulfillment_projection"] = dict(
                self._embodied_fulfillment_projection_status)
        omitted_review_sources = selected_proposal_review_source_ids - retained_source_ids
        if omitted_review_sources:
            self._embodied_proposal_review_projection_status = {
                **self._embodied_proposal_review_projection_status,
                "status": "degraded", "reason_code": "world_state_source_limit_omitted_selected_review",
                "omitted_source_count": len(omitted_review_sources),
                "read_only": True, "effect_authority": False,
            }
            self._feedback.setdefault("surfaces", {})["embodied_proposal_review_projection"] = dict(
                self._embodied_proposal_review_projection_status)
        omitted_embodied_sources = selected_embodied_source_ids - retained_source_ids
        if omitted_embodied_sources:
            self._embodied_consequence_projection_status = {
                **self._embodied_consequence_projection_status,
                "status": "degraded",
                "reason_code": "world_state_source_limit_omitted_selected_projection",
                "omitted_source_count": len(omitted_embodied_sources),
                "read_only": True, "effect_authority": False,
            }
            self._feedback["surfaces"]["embodied_consequence_projection"] = dict(
                self._embodied_consequence_projection_status)
        omitted_post_adoption_sources = selected_post_adoption_source_ids - retained_source_ids
        if omitted_post_adoption_sources:
            self._post_adoption_attribution_projection_status = {
                **self._post_adoption_attribution_projection_status,
                "status": "degraded",
                "reason_code": "world_state_source_limit_omitted_selected_projection",
                "omitted_source_count": len(omitted_post_adoption_sources),
                "read_only": True, "effect_authority": False,
            }
            self._feedback["surfaces"]["post_adoption_attribution_projection"] = dict(
                self._post_adoption_attribution_projection_status)
        target = self._runtime_state_root / "world_state_board" / "latest.json"
        encoded = json.dumps(to_dict(snapshot), sort_keys=True,
            indent=2).encode("utf-8") + bytes((10,))
        if len(encoded) > 64 * 1024 * 1024:
            raise ValueError("world_state_snapshot_size_limit_exceeded")
        # Snapshot contents are source-bounded by the board builder and
        # publication is capped independently at 64 MiB. The shared owner
        # traverses a private no-follow directory descriptor and atomically
        # replaces this mutable terminal view.
        if os.name == "posix":
            durability_confirmed = replace_private_bytes_with_status(
                target, encoded, max_bytes=64 * 1024 * 1024)
            publication_status = ("durable" if durability_confirmed
                else "durability_uncertain")
        else:
            # Windows' existing daemon publisher uses bounded atomic replacement
            # but has no corresponding safe descriptor-relative write contract.
            # Preserve that supported lifecycle while declining to claim directory
            # durability that the platform path does not verify.
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary: str | None = None
            try:
                descriptor, temporary = tempfile.mkstemp(
                    prefix=".world-state-", suffix=".tmp", dir=target.parent)
                with os.fdopen(descriptor, "wb") as stream:
                    stream.write(encoded)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, target)
                temporary = None
            finally:
                if temporary is not None:
                    with suppress(OSError):
                        os.unlink(temporary)
            durability_confirmed = False
            publication_status = "directory_durability_unverified"
        # Atomic replacement has made the artifact visible. Keep the same
        # snapshot available in memory, while reporting whether directory
        # durability was confirmed for this platform.
        self._world_state_snapshot = snapshot
        feedback_status = "degraded" if snapshot.degraded or snapshot.contradicted else "ok"
        if not durability_confirmed:
            feedback_status = "degraded"
        feedback = {"status":feedback_status, "snapshot_id": snapshot.snapshot_id, "snapshot_digest": snapshot.digest, "entity_count": len(snapshot.entities), "conflict_count": len(snapshot.conflicts), "stale": snapshot.stale, "contradicted": snapshot.contradicted, "artifact": target.as_posix(), "publication_status": publication_status, "decision_authority": False, "admission_authority": False, "execution_authority": False, "adoption_authority": False, "repository_mutation_authority": False}
        self._feedback["surfaces"]["world_state_evidence_board"] = feedback
        self._feedback["surfaces"]["production_chat_resource_observation"] = dict(self._resource_observation_health)
        self._world_state_snapshot_built_for_tick = tick_key
        return feedback

    def _observe_resource_owner_for_tick(
            self, tick_id: str) -> ProductionChatResourceObservation | None:
        """Return one verified resource-owner snapshot for every projection in a tick."""
        if self._resource_observation_owner is None:
            return None
        if self._resource_observation_tick_id != tick_id:
            self._resource_observation_tick_id = tick_id
            self._resource_observation_snapshot = None
            self._resource_observation_error = None
            try:
                self._resource_observation_snapshot = self._resource_observation_owner.observe()
            except Exception as exc:
                # Preserve the same fail-closed read result for downstream same-tick
                # projections instead of retrying a source that already failed.
                self._resource_observation_error = exc
        if self._resource_observation_error is not None:
            raise self._resource_observation_error
        if self._resource_observation_snapshot is None:
            raise ValueError("resource_observation_snapshot_missing")
        return self._resource_observation_snapshot

    def _resident_model_provenance_bindings(self, protocol_value: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
        references = protocol_value.get("model_replacement_protocol_references")
        if not isinstance(references, Mapping) or not references:
            legacy: dict[str, dict[str, Any]] = {}
            for role in ("predecessor_a", "successor_b"):
                identity = protocol_value.get(role)
                reference = identity.get("model_development_provenance") if isinstance(identity, Mapping) else None
                reference_digest = identity.get("model_development_provenance_digest") if isinstance(identity, Mapping) else None
                if reference is not None or reference_digest is not None:
                    legacy[role] = {"posture": "referenced_unverified_legacy_binding",
                        "reference": {"manifest_digest": (reference_digest or
                            (reference.get("manifest_digest") if isinstance(reference, Mapping) else None)),
                            "reference_present": True}}
                else:
                    legacy[role] = {"posture": "unavailable_not_protocol_bound"}
            return legacy
        if (set(references) == {"predecessor_a", "successor_b"}
                and not _same_transition_replacement_protocol(references)):
            return {role: {"posture": "contradictory_provenance_evidence",
                "finding": "transition_model_source_lineage_protocol_reference_mismatch",
                "protocol_id": (references.get(role, {}).get("protocol_id")
                    if isinstance(references.get(role), Mapping) else None),
                "protocol_digest": (references.get(role, {}).get("protocol_digest")
                    if isinstance(references.get(role), Mapping) else None)}
                for role in ("predecessor_a", "successor_b")}
        owner = self._resident_developmental_owner
        if isinstance(owner, QuiescedDevelopmentalCognitionOwner):
            owner = owner._owner
        if owner is None:
            posture = {
                "disabled": "unavailable_developmental_configuration_disabled",
                "invalid": "unavailable_invalid_developmental_configuration",
                "blocked_invoker_unavailable": "unavailable_developmental_invoker",
            }.get(self._resident_developmental_configuration_status,
                "unavailable_developmental_owner_not_composed")
            return {role: {"posture": posture} for role in references}
        config = getattr(owner, "config", None)
        artifact_root = getattr(config, "model_replacement_artifact_root", None)
        if artifact_root is None:
            return {role: {"posture": "unavailable_artifact_store_not_configured",
                "protocol_id": reference.get("protocol_id") if isinstance(reference, Mapping) else None,
                "protocol_digest": reference.get("protocol_digest") if isinstance(reference, Mapping) else None}
                for role, reference in references.items()}
        from sentientos.developmental_model_replacement_experiment import (
            DevelopmentalModelReplacementError, ModelReplacementArtifactStore)
        try:
            store = ModelReplacementArtifactStore(Path(artifact_root))
        except (TypeError, ValueError, OSError):
            return {role: {"posture": "contradictory_artifact_store_configuration"}
                    for role in references}
        bindings: dict[str, dict[str, Any]] = {}
        verified_contexts: dict[str, Mapping[str, Any]] = {}
        model_roles = {"predecessor_a": "predecessor_a", "successor_b": "successor_b"}
        for transition_role, reference in references.items():
            expected_identity = protocol_value.get(model_roles[transition_role])
            if not isinstance(reference, Mapping):
                bindings[transition_role] = {"posture": "contradictory_protocol_reference"}
                continue
            try:
                replacement, identity, manifest = store.load_verified_protocol_provenance(
                    str(reference.get("protocol_id", "")),
                    str(reference.get("protocol_digest", "")),
                    model_role=str(reference.get("model_role", "")))
                if dict(identity.active_model_identity) != dict(expected_identity or {}):
                    raise DevelopmentalModelReplacementError("provenance_subject_active_identity_mismatch")
                frozen_context = store.load_verified_context(
                    replacement.causal_context_id, replacement.causal_context_digest)
                history_binding = _verify_transition_context_history_binding(
                    frozen_context, protocol_value.get("initial_history_boundary"))
            except Exception as exc:
                code = str(exc)
                posture = ("unavailable_protocol" if code == "preregistered_protocol_unavailable"
                           else "unavailable_manifest" if code == "provenance_manifest_unavailable"
                           else "contradictory_provenance_evidence")
                bindings[transition_role] = {"posture": posture, "finding": code,
                    "protocol_id": reference.get("protocol_id"),
                    "protocol_digest": reference.get("protocol_digest")}
                continue
            verified_contexts[transition_role] = frozen_context
            bindings[transition_role] = {
                "posture": ("verified_source_bound_claim_manifest" if manifest.claims
                    else "verified_manifest_with_unknown_claims"),
                "identity_binding_verified": True,
                "protocol_id": replacement.protocol_id,
                "protocol_digest": replacement.protocol_digest,
                "model_role": reference["model_role"],
                "model_identity_digest": identity.identity_digest,
                "active_model_identity_digest": identity.active_model_identity_digest,
                "provenance_manifest_digest": manifest.manifest_digest,
                "provenance_subject_identity_digest": manifest.subject_identity_digest,
                "provenance_availability": manifest.availability,
                "provenance_claim_count": len(manifest.claims),
                "declared_repository_generation_identity": frozen_context.get(
                    "repository_generation_identity"),
                "declared_repository_generation_posture": (
                    "frozen_context_declaration_not_running_observation"
                    if frozen_context.get("repository_generation_identity") is not None
                    else "unknown"),
                "software_generation_identity": frozen_context.get(
                    "repository_generation_identity"),
                "software_generation_posture": (
                    "frozen_context_declaration_not_running_observation"
                    if frozen_context.get("repository_generation_identity") is not None
                    else "unknown"),
                **history_binding,
            }
        context_a = verified_contexts.get("predecessor_a")
        context_b = verified_contexts.get("successor_b")
        if (context_a is not None and context_b is not None
                and (context_a.get("context_id") != context_b.get("context_id")
                    or context_a.get("context_digest") != context_b.get("context_digest"))):
            for role in ("predecessor_a", "successor_b"):
                if role in bindings:
                    bindings[role] = {"posture": "contradictory_provenance_evidence",
                        "finding": "transition_model_source_lineage_context_mismatch",
                        "protocol_id": bindings[role].get("protocol_id"),
                        "protocol_digest": bindings[role].get("protocol_digest")}
        return bindings

    def _resident_succession_world_state_records(self, observed_at: str) -> list[dict[str, Any]]:
        """Expose durable transition events without promoting proposals to observations."""
        records: list[dict[str, Any]] = []
        runtime = self._resident_transition_runtime
        controller = getattr(runtime, "controller", None) if runtime is not None else None
        protocol = getattr(controller, "protocol", None) if controller is not None else None
        journal = getattr(controller, "journal", None) if controller is not None else None
        if protocol is None or journal is None:
            custody = self._resident_transition_custody
            if custody is not None:
                protocol, journal = custody
        if protocol is not None and journal is not None:
                protocol_value = dict(getattr(protocol, "value", {}))
                transition_id = str(protocol_value.get("transition_id") or "unknown")
                predecessor, successor = protocol_value.get("predecessor_a"), protocol_value.get("successor_b")
                provenance_bindings = self._resident_model_provenance_bindings(protocol_value)
                health: dict[str, Any] = {}
                status: dict[str, Any] = {}
                transition_retention: dict[str, Any] | None = None
                try:
                    entries = journal.entries()
                    if controller is not None:
                        health = dict(controller.health())
                    else:
                        unresolved = next((entry for entry in reversed(entries)
                            if entry.get("status") in {"attempted", "effected", "failed", "interrupted"}), None)
                        evidence = unresolved.get("evidence", {}) if isinstance(unresolved, Mapping) else {}
                        health = {"status": "runtime_composition_blocked",
                            "phase": "unknown", "outstanding_stage": (evidence.get("attempted_stage")
                                or evidence.get("failed_stage") or evidence.get("interrupted_stage")),
                            "replay_forbidden": unresolved is not None,
                            "journal_head": entries[-1].get("entry_digest") if entries else "GENESIS"}
                    if runtime is not None:
                        status = runtime.status()
                    else:
                        serving = getattr(self._resident_cognitive_invoker, "current_controller", None)
                        session = serving.observed_current_session() if serving is not None else None
                        identity = session.binding.get("observed_loaded_model_identity") if session is not None else None
                        status = {"resident_model_identity": dict(identity) if isinstance(identity, Mapping) else identity,
                            "resident_serving_session_id": session.session_id if session is not None else None,
                            "activation_history_digest": session.binding.get("activation_history_digest") if session is not None else None,
                            "activation_state_digest": session.binding.get("activation_state_semantic_digest") if session is not None else None,
                            "activation_receipt_id": session.binding.get("activation_receipt_id") if session is not None else None,
                            "activation_receipt_digest": session.binding.get("activation_receipt_semantic_digest") if session is not None else None,
                            "activation_predecessor_state_digest": session.binding.get("activation_predecessor_state_digest") if session is not None else None,
                            "activation_predecessor_posture": session.binding.get("activation_predecessor_posture") if session is not None else None}
                except Exception as exc:
                    records.append({"source_kind": "runtime_supervisor", "source_id": f"resident_transition:{transition_id}:recovery",
                        "subject_id": transition_id, "subject_kind": "model_transition", "stage": "observation",
                        "disposition": "incomplete", "evidence_strength": "unavailable",
                        "payload": {"recovery_posture": "journal_reconstruction_failed", "error_class": type(exc).__name__},
                        "observed_at": None, "effect_claimed": False, "effect_proven": False})
                else:
                    retained_transition_entries, transition_retention = _bounded_resident_transition_entries(entries)
                    for entry in retained_transition_entries:
                        evidence = entry.get("evidence") if isinstance(entry.get("evidence"), Mapping) else {}
                        phase = str(entry.get("phase") or "")
                        disposition = {"completed": "completed", "attempted": "attempted", "effected": "effected",
                                       "failed": "failed", "interrupted": "interrupted"}.get(str(entry.get("status")), "unknown")
                        payload: dict[str, Any] = {"transition_id": transition_id, "transition_phase": phase,
                            "journal_sequence": entry.get("sequence"), "journal_entry_digest": entry.get("entry_digest"),
                            "journal_prior_digest": entry.get("prior_digest"), "journal_status": entry.get("status"),
                            "event_time": entry.get("event_time"),
                            "predecessor_model_identity": predecessor, "proposed_successor_model_identity": successor,
                            "transition_protocol_digest": protocol_value.get("protocol_digest"),
                            "developmental_history_boundary": (protocol_value.get("initial_history_boundary", {}).get("boundary_digest")
                                if isinstance(protocol_value.get("initial_history_boundary"), Mapping) else None),
                            "replay_forbidden": True,
                            "stage_semantic_recovery_posture": health.get("status", "unknown")}
                        qualified_digests = health.get("semantically_verified_stage_entry_digests", ())
                        stage_semantically_verified = (entry.get("entry_digest") in qualified_digests
                            if isinstance(qualified_digests, (list, tuple, set, frozenset)) else False)
                        payload["stage_semantically_verified"] = stage_semantically_verified
                        if phase in {"b_epoch_observed", "post_restoration_observed"}:
                            payload["transition_observation_posture"] = (
                                "owner_verified_durable_cognition_history_handoff"
                                if stage_semantically_verified and disposition == "completed"
                                else "unqualified_or_incomplete")
                            if stage_semantically_verified and disposition == "completed":
                                if phase == "b_epoch_observed":
                                    payload.update({
                                        "b_epoch_tick_id": evidence.get("b_tick_id"),
                                        "b_epoch_observation_id": evidence.get("b_observation_id"),
                                        "b_epoch_observation_digest": evidence.get("b_observation_digest"),
                                        "b_epoch_developmental_record_id": evidence.get("b_record_id"),
                                        "b_epoch_developmental_record_digest": evidence.get("b_record_digest"),
                                        "b_epoch_writeback_receipt_id": evidence.get("b_writeback_receipt_id"),
                                        "b_epoch_writeback_receipt_digest": evidence.get("b_writeback_receipt_digest")})
                                else:
                                    payload.update({
                                        "restored_a_tick_id": evidence.get("restored_a_tick_id"),
                                        "restored_a_observation_id": evidence.get("restored_a_observation_id"),
                                        "restored_a_observation_digest": evidence.get("restored_a_observation_digest"),
                                        "restored_a_inference_receipt_id": evidence.get("restored_a_inference_receipt_id"),
                                        "restored_a_inference_receipt_digest": evidence.get("restored_a_inference_receipt_digest"),
                                        "retrieved_record_ids": list(evidence.get("retrieved_record_ids", ())),
                                        "retrieved_record_digests": list(evidence.get("retrieved_record_digests", ()))})

                        successor_provenance = provenance_bindings.get("successor_b",
                            {"posture": "unavailable_not_protocol_bound"})
                        payload["proposed_successor_model_development_provenance"] = successor_provenance
                        payload["model_development_provenance_posture"] = successor_provenance["posture"]
                        predecessor_provenance = provenance_bindings.get("predecessor_a")
                        if predecessor_provenance is not None:
                            payload["predecessor_model_development_provenance"] = predecessor_provenance
                        activation = evidence.get("activation") if isinstance(evidence.get("activation"), Mapping) else None
                        if (activation is not None and entry.get("status") == "completed"
                                and phase in {"b_activation_committed", "a_restoration_activation_committed"}):
                            identity_key = "proposed_successor_model_identity" if phase == "b_activation_committed" else "predecessor_model_identity"
                            payload["selected_active_model_identity"] = successor if identity_key == "proposed_successor_model_identity" else protocol_value.get("restored_a")
                            payload["model_load_posture"] = "not_loaded_by_activation"
                            payload["activation_history_digest"] = activation.get("activation_history_digest")
                            payload["activation_receipt_id"] = activation.get("receipt_id")
                            payload["activation_receipt_digest"] = activation.get("receipt_semantic_digest")
                            payload["activation_state_digest"] = activation.get("state_semantic_digest")
                            payload["activation_predecessor_state_digest"] = activation.get(
                                "activation_predecessor_state_digest")
                            payload["activation_predecessor_posture"] = activation.get(
                                "activation_predecessor_posture")
                        binding = evidence.get("stage_binding") if isinstance(evidence.get("stage_binding"), Mapping) else None
                        if (binding is not None and entry.get("status") == "completed"
                                and phase in {"b_serving_bound", "restored_a_serving_bound"}):
                            payload["serving_binding_digest"] = binding.get("binding_digest")
                            payload["serving_receipt_id"] = evidence.get("serving_receipt_id")
                            payload["serving_receipt_semantic_digest"] = evidence.get("serving_receipt_semantic_digest")
                            payload["serving_activation_receipt_id"] = binding.get("activation_receipt_id")
                            payload["serving_activation_receipt_digest"] = binding.get("activation_receipt_digest")
                            payload["serving_activation_history_digest"] = binding.get("activation_history_digest")
                            payload["serving_expected_model_identity"] = binding.get("expected_model_identity")
                        provenance_identity = (successor_provenance.get("provenance_manifest_digest")
                            or successor_provenance.get("posture", "unknown"))
                        records.append({"source_kind": "runtime_supervisor",
                            "source_id": f"resident_transition:{transition_id}:{entry.get('entry_digest')}:{provenance_identity}",
                            "subject_id": transition_id, "subject_kind": "resident_model_transition",
                            "stage": "observation", "disposition": disposition,
                            "evidence_strength": ("owner_verified_transition_cognition_history_handoff"
                                if phase in {"b_epoch_observed", "post_restoration_observed"}
                                and stage_semantically_verified and disposition == "completed"
                                else "digest_valid_transition_journal_entry"), "payload": payload,
                            "observed_at": entry.get("event_time"), "effect_claimed": False, "effect_proven": False})
                if transition_retention is not None:
                    records.append({"source_kind": "runtime_supervisor",
                        "source_id": (f"resident_transition_retention:{transition_id}:"
                            f"{transition_retention.get('journal_head_digest')}:"
                            f"{transition_retention['omitted_entry_count']}"),
                        "subject_id": transition_id,
                        "subject_kind": "resident_model_transition_history_retention",
                        "stage": "observation", "disposition": "bounded_tail",
                        "evidence_strength": "verified_journal_tail_with_omitted_prefix",
                        "payload": {**transition_retention,
                            "event_time_posture": "journal_retention_is_not_a_transition_event",
                            "authority": False, "effect_proven": False},
                        "observed_at": None, "effect_claimed": False, "effect_proven": False})
                session_identity = status.get("resident_model_identity")
                if session_identity is not None:
                    running_provenance = next((value for role, value in provenance_bindings.items()
                        if value.get("identity_binding_verified") is True
                        and isinstance(protocol_value.get(role), Mapping)
                        and dict(protocol_value[role]) == dict(session_identity)), None)
                    running_provenance_identity = ((running_provenance or {}).get("provenance_manifest_digest")
                        or (running_provenance or {}).get("posture", "unknown"))
                    records.append({"source_kind": "runtime_supervisor",
                        "source_id": f"resident_serving_session:{status.get('resident_serving_session_id')}:{status.get('activation_history_digest') or 'activation_lineage_unavailable'}:{running_provenance_identity}:{observed_at}",
                        "subject_id": str(status.get("resident_serving_session_id") or "resident-serving-session"),
                        "subject_kind": "observed_running_model", "stage": "observation",
                        "disposition": "observed", "evidence_strength": "serving_session_observation",
                        "payload": {"running_model_identity_observed": session_identity,
                            "serving_session_id": status.get("resident_serving_session_id"),
                            "activation_state_digest": status.get("activation_state_digest"),
                            "activation_receipt_id": status.get("activation_receipt_id"),
                            "activation_receipt_semantic_digest": status.get("activation_receipt_digest"),
                            "activation_predecessor_state_digest": status.get("activation_predecessor_state_digest"),
                            "activation_predecessor_posture": status.get("activation_predecessor_posture"),
                            "activation_history_digest": status.get("activation_history_digest"),
                            "activation_history_posture": ("verified_selection_history_digest"
                                if isinstance(status.get("activation_history_digest"), str) else "unavailable"),
                            "transition_id": transition_id,
                            "event_time_posture": "serving_session_observation_time_not_model_load_time",
                            "model_development_provenance": (running_provenance or
                                {"posture": "unavailable_no_exact_running_identity_binding"}),
                            "authority": False, "effect_proven": False},
                        "observed_at": observed_at, "effect_claimed": False, "effect_proven": False})
                head = health.get("journal_head")
                if head:
                    records.append({"source_kind": "runtime_supervisor",
                        "source_id": f"resident_transition_recovery:{transition_id}:{head}:{health.get('status', 'unknown')}",
                        "subject_id": transition_id, "subject_kind": "resident_model_transition_recovery",
                        "stage": "observation", "disposition": str(health.get("status", "unknown")),
                        "evidence_strength": "reconstructed_transition_journal_posture",
                        "payload": {"transition_id": transition_id, "journal_head": head,
                            "recovery_posture": health.get("status"), "outstanding_stage": health.get("outstanding_stage"),
                            "event_time_posture": "reconstruction_time_is_not_a_transition_event",
                            "replay_forbidden": health.get("replay_forbidden", True)},
                        "observed_at": None, "effect_claimed": False, "effect_proven": False})
        elif self._resident_transition_custody_error is not None:
            records.append({"source_kind": "runtime_supervisor", "source_id": "resident_transition:recovery-unavailable",
                "subject_id": "resident-model-transition", "subject_kind": "resident_model_transition_recovery",
                "stage": "observation", "disposition": "incomplete", "evidence_strength": "unavailable",
                "payload": {"recovery_posture": "transition_custody_unavailable",
                    "error_class": self._resident_transition_custody_error, "replay_forbidden": True},
                "observed_at": None, "effect_claimed": False, "effect_proven": False})

        # A running-model observation is useful even when the optional transition
        # experiment is not composed. It remains a read-only session observation;
        # absence of an authenticated development-provenance owner stays explicit.
        if protocol is None or journal is None:
            serving = getattr(self._resident_cognitive_invoker, "current_controller", None)
            session = serving.observed_current_session() if serving is not None else None
            if session is not None:
                binding = session.binding
                loaded_identity = binding.get("observed_loaded_model_identity")
                activation_history_digest = binding.get("activation_history_digest")
                activation_digest = binding.get("activation_state_semantic_digest")
                session_source = (f"resident_serving_session:{session.session_id}:"
                    f"{activation_history_digest or 'activation_lineage_unavailable'}:{tick_id}")
                records.append({"source_kind": "runtime_supervisor", "source_id": session_source,
                    "subject_id": session.session_id, "subject_kind": "observed_running_model",
                    "stage": "observation", "disposition": "observed",
                    "evidence_strength": "current_serving_owner_session",
                    "payload": {"running_model_identity_observed": loaded_identity,
                        "serving_session_id": session.session_id,
                        "activation_state_digest": activation_digest,
                        "activation_generation": binding.get("activation_generation"),
                        "activation_receipt_id": binding.get("activation_receipt_id"),
                        "activation_receipt_semantic_digest": binding.get("activation_receipt_semantic_digest"),
                        "activation_predecessor_state_digest": binding.get("activation_predecessor_state_digest"),
                        "activation_predecessor_posture": binding.get("activation_predecessor_posture"),
                        "activation_history_digest": activation_history_digest,
                        "activation_history_posture": ("verified_selection_history_digest"
                            if isinstance(activation_history_digest, str)
                            else "unavailable"),
                        "model_development_provenance": {"posture": "unavailable_no_transition_protocol"},
                        "event_time_posture": "serving_session_observation_time_not_model_load_time",
                        "authority": False, "effect_proven": False},
                    "observed_at": tick_id, "effect_claimed": False, "effect_proven": False})

        software_controller = self._resident_software_transition_controller
        software_config = (software_controller.config if software_controller is not None
                           else self._resident_software_transition_config)
        if software_config is not None:
            try:
                from sentientos.maintenance_resident_runtime_adoption import (
                    inspect_transition_custody, read_transition_event_projection)
                rows, transition_retention = read_transition_event_projection(
                    software_config, limit=48)
                custody = inspect_transition_custody(software_config)
                software_health = (software_controller.health() if software_controller is not None else
                    self._feedback.get("surfaces", {}).get("maintenance_resident_runtime_adoption", {}))
                baseline = getattr(software_controller, "_baseline", None) if software_controller is not None else None
            except Exception as exc:
                records.append({"source_kind": "runtime_supervisor", "source_id": "resident_software_transition:recovery",
                    "subject_id": "resident_software_transition", "subject_kind": "software_transition",
                    "stage": "observation", "disposition": "incomplete", "evidence_strength": "unavailable",
                    "payload": {"recovery_posture": "journal_reconstruction_failed", "error_class": type(exc).__name__},
                    "observed_at": None, "effect_claimed": False, "effect_proven": False})
            else:
                for row in rows:
                    phase = str(row.get("phase", ""))
                    disposition = "completed" if phase == "resident_adoption_completed" else "attempted"
                    payload = {"transition_id": row.get("transition_id"), "transition_phase": phase,
                        "journal_entry_digest": row.get("event_digest"), "journal_prior_digest": row.get("prior_event_digest"),
                        "event_time": row.get("event_time"),
                        "lineage_id": row.get("lineage_id"), "predecessor_generation_digest": row.get("predecessor_generation_digest"),
                        "successor_generation_digest": row.get("successor_generation_digest"),
                        "predecessor_ordinal": row.get("predecessor_ordinal"), "successor_ordinal": row.get("successor_ordinal"),
                        "continuity_receipt_digest": row.get("continuity_receipt_digest"),
                        "pending_handoff_event_digest": row.get("pending_handoff_event_digest"),
                        "successor_repository_commit": row.get("successor_repository_commit"),
                        "successor_repository_tree": row.get("successor_repository_tree"),
                        "successor_launch_provenance_digest": row.get("successor_launch_provenance_digest"),
                        "replay_forbidden": True}
                    if row.get("readiness_receipt_digest"):
                        payload["readiness_receipt_digest"] = row["readiness_receipt_digest"]
                    records.append({"source_kind": "runtime_supervisor",
                        "source_id": f"resident_software_transition:{row.get('event_digest')}",
                        "subject_id": str(row.get("transition_id") or "resident-software-transition"),
                        "subject_kind": "software_generation_transition", "stage": "observation",
                        "disposition": disposition, "evidence_strength": "validated_software_transition_journal_entry",
                        "payload": payload, "observed_at": row.get("event_time"), "effect_claimed": False, "effect_proven": False})
                if transition_retention is not None:
                    transition_id_for_retention = str(rows[-1].get("transition_id") or
                        "resident-software-transition")
                    records.append({"source_kind": "runtime_supervisor",
                        "source_id": (f"resident_software_transition_retention:"
                            f"{transition_retention['journal_head_digest']}:"
                            f"{transition_retention['omitted_event_count']}:"
                            f"{transition_retention['last_omitted_event_digest']}"),
                        "subject_id": transition_id_for_retention,
                        "subject_kind": "software_generation_transition_history_retention",
                        "stage": "observation", "disposition": "bounded_tail",
                        "evidence_strength": "verified_journal_tail_with_omitted_prefix",
                        "payload": {**dict(transition_retention),
                            "event_time_posture": "journal_retention_is_not_a_transition_event",
                            "authority": False, "effect_proven": False},
                        "observed_at": None, "effect_claimed": False, "effect_proven": False})
                if rows:
                    last = rows[-1]
                    transaction_rows = [item for item in rows if item.get("transition_id") == last.get("transition_id")]
                    complete = bool(transaction_rows and transaction_rows[-1].get("phase") == "resident_adoption_completed")
                    records.append({"source_kind": "runtime_supervisor",
                        "source_id": f"resident_software_recovery:{last.get('event_digest')}:{custody.get('status', 'unknown')}",
                        "subject_id": str(last.get("transition_id") or "resident-software-transition"),
                        "subject_kind": "software_generation_transition_recovery", "stage": "observation",
                        "disposition": "complete" if complete else "incomplete",
                        "evidence_strength": "reconstructed_software_transition_journal_posture",
                        "payload": {"journal_head": last.get("event_digest"), "recovery_posture": custody.get("status"),
                            "process_recovery_status": software_health.get("status"),
                            "transition_phase": last.get("phase"), "completed": complete,
                            "event_time_posture": "reconstruction_time_is_not_a_transition_event",
                            "replay_forbidden": True},
                        "observed_at": None, "effect_claimed": False, "effect_proven": False})
                if isinstance(baseline, Mapping) and baseline.get("provenance_digest"):
                    records.append({"source_kind": "runtime_supervisor",
                        "source_id": f"resident_running_software:{baseline['provenance_digest']}",
                        "subject_id": str(baseline.get("process_instance_id") or "resident-process"),
                        "subject_kind": "observed_running_software_generation", "stage": "observation",
                        "disposition": "observed", "evidence_strength": "resident_launch_provenance",
                        "payload": {"running_software_generation_observed": baseline.get("represented_generation_digest"),
                            "software_generation": baseline.get("represented_generation_digest"),
                            "process_role": "maintenance_daemon",
                            "process_identity_scope":
                                "launch_provenance_bound_maintenance_process_instance",
                            "software_generation_scope":
                                "configured_manifest_and_repository_source_at_launch",
                            "loaded_code_identity_posture": "not_independently_attested",
                            "repository_commit": baseline.get("observed_commit_sha"),
                            "repository_tree": baseline.get("observed_tree_sha"),
                            "process_instance_id": baseline.get("process_instance_id"),
                            "provenance_digest": baseline.get("provenance_digest"),
                            "startup_timestamp": baseline.get("startup_timestamp")},
                        "observed_at": baseline.get("startup_timestamp"), "effect_claimed": False, "effect_proven": False})
                if software_controller is not None:
                    current_provenance = None
                    try:
                        current_provenance = software_controller.current_execution_provenance()
                    except Exception:
                        # A failed point check cannot be replaced with the
                        # controller's startup baseline or repository metadata.
                        current_provenance = None
                    if isinstance(current_provenance, Mapping):
                        required_current_fields = (
                            "process_instance_id", "provenance_digest",
                            "represented_generation_digest", "observed_commit_sha",
                            "observed_tree_sha", "startup_timestamp")
                        if all(isinstance(current_provenance.get(key), str)
                                and current_provenance.get(key)
                                for key in required_current_fields):
                            verification_time = datetime.now(timezone.utc).isoformat().replace(
                                "+00:00", "Z")
                            current_payload = {
                                "running_software_generation_observed":
                                    current_provenance["represented_generation_digest"],
                                "software_generation":
                                    current_provenance["represented_generation_digest"],
                                "process_instance_id": current_provenance["process_instance_id"],
                                "provenance_digest": current_provenance["provenance_digest"],
                                "repository_commit": current_provenance["observed_commit_sha"],
                                "repository_tree": current_provenance["observed_tree_sha"],
                                "startup_timestamp": current_provenance["startup_timestamp"],
                                "process_role": "maintenance_daemon",
                                "process_identity_scope":
                                    current_provenance["process_identity_scope"],
                                "software_generation_scope":
                                    current_provenance["software_generation_scope"],
                                "loaded_code_identity_posture":
                                    current_provenance["loaded_code_identity_posture"],
                                "currentness_posture":
                                    "owner_verified_process_and_source_at_observation",
                                "event_time_posture": "owner_point_observation_time",
                                "authority": False, "effect_proven": False,
                            }
                            records.append({
                                "source_kind": "runtime_supervisor",
                                "source_id": ("resident_current_running_software:"
                                    + current_provenance["provenance_digest"] + ":" + verification_time),
                                "subject_id": current_provenance["process_instance_id"],
                                "subject_kind": "verified_current_running_software_generation",
                                "stage": "observation", "disposition": "observed",
                                "evidence_strength":
                                    "owner_verified_current_process_and_clean_source",
                                "payload": current_payload, "observed_at": verification_time,
                                "effect_claimed": False, "effect_proven": False,
                            })
        return records

    def capture_causal_introspection(self, *, tick_id: str) -> dict[str, Any]:
        """Capture after all same-tick owner closures; never invoke a model or owner mutation."""
        if self._causal_introspection_runtime is None:
            return {"status": "disabled", "authority": False, "current_truth": False}
        self._causal_introspection_tick_id = tick_id
        repository_revision = None
        repository_tree = None
        software_controller = self._resident_software_transition_controller
        if software_controller is not None:
            try:
                current_provenance = software_controller.current_execution_provenance()
            except Exception:
                # The capture remains useful with unknown source identity; a failed
                # point check must not fall back to launch-time or repository metadata.
                current_provenance = None
            if isinstance(current_provenance, Mapping):
                observed_commit = current_provenance.get("observed_commit_sha")
                observed_tree = current_provenance.get("observed_tree_sha")
                if (isinstance(observed_commit, str) and observed_commit
                        and isinstance(observed_tree, str) and observed_tree):
                    repository_revision = observed_commit
                    repository_tree = observed_tree
        snapshot = self._causal_introspection_runtime.capture(CaptureContext(
            tick_id=tick_id, repository_revision=repository_revision,
            repository_tree=repository_tree, capture_posture="unknown"))
        feedback = {"status": "degraded" if snapshot.completion_posture == "partial" else "ok",
            "snapshot_id": snapshot.snapshot_id, "snapshot_digest": snapshot.snapshot_digest,
            "generation": snapshot.generation, "projection_count": len(snapshot.projections),
            "conflict_count": len(snapshot.conflicts), "authority": False, "current_truth": False}
        self._feedback.setdefault("surfaces", {})["causal_introspection"] = feedback
        return feedback

    @property
    def current_world_state_snapshot(self) -> WorldStateSnapshot | None:
        """Return the exact validated in-memory snapshot; never reconstruct authority from JSON."""
        return self._world_state_snapshot

    def run_epistemic_development(self, *, tick_id: str) -> dict[str, Any]:
        """Run only after the cognition slot; its state is eligible next tick."""
        if self._epistemic_development_runtime is None:
            feedback = {"status": "disabled", "authority": False, "next_tick_only": True}
        elif self._world_state_snapshot is None or self._world_state_snapshot_built_for_tick != tick_id:
            feedback = {"status": "degraded", "reason": "same_tick_world_state_unavailable",
                        "authority": False, "next_tick_only": True}
        else:
            try:
                if tick_id.endswith("-00:00"):
                    raise ValueError("resident_epistemic_development_tick_offset_unknown")
                instant = datetime.fromisoformat(tick_id.replace("Z", "+00:00"))
                if instant.tzinfo is None or instant.utcoffset() is None:
                    raise ValueError("resident_epistemic_development_tick_timezone_required")
                try:
                    tick = int(instant.timestamp())
                except (OSError, OverflowError, ValueError) as exc:
                    raise ValueError(
                        "resident_epistemic_development_tick_unrepresentable") from exc
            except (AttributeError, TypeError, ValueError) as exc:
                safe_reasons = {
                    "resident_epistemic_development_tick_offset_unknown",
                    "resident_epistemic_development_tick_timezone_required",
                    "resident_epistemic_development_tick_unrepresentable",
                }
                reason_text = str(exc)
                reason = (f"ValueError:{reason_text}" if isinstance(exc, ValueError)
                    and reason_text in safe_reasons
                    else "resident_epistemic_development_tick_invalid")
                feedback = {"status": "degraded", "reason": reason,
                            "error_class": type(exc).__name__,
                            "authority": False, "next_tick_only": True}
            else:
                runtime = self._epistemic_development_runtime
                snapshot = self._world_state_snapshot
                task_family_selector = {
                    "source_kind": "embodiment",
                    "subject_kind": "developmental_history_intervention_experiment",
                }
                runtime_config = getattr(runtime, "config", None)
                rules = (tuple(getattr(runtime_config, "rules", ()))
                    if getattr(runtime_config, "enabled", False) is True else ())
                task_family_rules = tuple(rule for rule in rules
                    if getattr(rule, "selector", None) == task_family_selector)
                task_family_facts = tuple(fact for fact in snapshot.facts
                    if fact.source.kind == "embodiment"
                    and fact.subject.subject_kind
                        == "developmental_history_intervention_experiment")
                configured_task_families: set[str] = set()
                configured_proposition_ids = {rule.proposition_id for rule in rules}
                if self._epistemic_state_owner is not None:
                    for rule in task_family_rules:
                        family = self._epistemic_state_owner.proposition(
                            rule.proposition_id).context_scope.get("task_family_id")
                        if isinstance(family, str) and family:
                            configured_task_families.add(family)
                # This subject kind is interpreted only by the exact verified
                # task-family adapter below. The generic selector is broader
                # than a proposition's family scope and must not contextualize
                # an unrelated family's run against that proposition.
                excluded_fact_ids = (frozenset(fact.fact_id for fact in task_family_facts)
                    if task_family_rules else frozenset())
                runtime_owner = getattr(runtime, "owner", self._epistemic_state_owner)
                current_state = getattr(runtime_owner, "current_state", None)
                states_before = ({proposition_id: current_state(proposition_id)
                    for proposition_id in configured_proposition_ids}
                    if callable(current_state) else {})
                if excluded_fact_ids:
                    result = runtime.process_snapshot(snapshot, tick=tick,
                        recorded_at=instant.isoformat(),
                        excluded_fact_ids=excluded_fact_ids)
                else:
                    result = runtime.process_snapshot(snapshot, tick=tick,
                        recorded_at=instant.isoformat())
                feedback = asdict(result)
                updated_propositions_this_tick = set()
                if callable(current_state):
                    for proposition_id, prior_state in states_before.items():
                        current = current_state(proposition_id)
                        if (current is not None and (prior_state is None
                                or current.state_digest != prior_state.state_digest)):
                            updated_propositions_this_tick.add(proposition_id)
                selected = {run_id: run_digest for run_id, run_digest
                    in self._developmental_history_intervention_run_refs}
                selected_fact_digests: dict[str, str] = {}
                conflicting_run_ids: set[str] = set()
                for fact in task_family_facts:
                    run_id = fact.subject.subject_id
                    run_digest = fact.payload.get("run_digest")
                    if (fact.payload.get("objective_task_family")
                            not in configured_task_families
                            or not isinstance(run_id, str) or not run_id
                            or not isinstance(run_digest, str) or not run_digest):
                        continue
                    prior_digest = selected.get(run_id)
                    projected_digest = selected_fact_digests.get(run_id)
                    if ((prior_digest is not None and prior_digest != run_digest)
                            or (projected_digest is not None
                                and projected_digest != run_digest)):
                        conflicting_run_ids.add(run_id)
                        continue
                    selected_fact_digests[run_id] = run_digest
                    selected.setdefault(run_id, run_digest)
                if task_family_rules and selected:
                    owner = self._resident_developmental_owner
                    experiment_store = getattr(owner, "experiments", None)
                    outcome_rows: list[dict[str, Any]] = []
                    task_family_state_updates: dict[tuple[str, str], list[int]] = {}
                    task_family_binding_deferred_propositions: set[str] = set()
                    task_family_new_bindings = int(getattr(
                        result, "new_binding_count", 0))
                    if experiment_store is None:
                        feedback["verified_task_family_outcomes_status"] = (
                            "degraded_owner_unavailable")
                    else:
                        by_run: dict[str, list[WorldStateFact]] = {}
                        for fact in task_family_facts:
                            by_run.setdefault(fact.subject.subject_id, []).append(fact)
                        cohort_groups: dict[tuple[Any, ...], list[tuple[str, str]]] = {}
                        cohort_protocols: dict[str, Mapping[str, Any]] = {}
                        for candidate_id, candidate_digest in selected.items():
                            candidate_facts = by_run.get(candidate_id, [])
                            if (len(candidate_facts) != 1
                                    or candidate_id in conflicting_run_ids):
                                continue
                            source_fact = candidate_facts[0]
                            source_payload = source_fact.payload
                            if (source_fact.source.source_id !=
                                    "developmental-history-run:" + candidate_id
                                    or source_payload.get("run_id") != candidate_id
                                    or source_payload.get("run_digest") != candidate_digest
                                    or source_payload.get("current_truth") is not False
                                    or source_payload.get("authority") is not False
                                    or source_payload.get("learning_established") is not False):
                                continue
                            try:
                                candidate_run = experiment_store.load_run(candidate_id)
                                candidate_protocol = candidate_run.get("protocol")
                                candidate_conditions = candidate_run.get("conditions")
                                descriptor = (candidate_protocol.get(
                                    "objective_task_descriptor")
                                    if isinstance(candidate_protocol, Mapping) else None)
                                trial_index = (candidate_protocol.get(
                                    "condition_order_trial_index")
                                    if isinstance(candidate_protocol, Mapping) else None)
                                if (candidate_run.get("run_digest") != candidate_digest
                                        or not isinstance(candidate_protocol, Mapping)
                                        or candidate_protocol.get("schema_version") !=
                                            "sentientos.developmental_history_intervention_protocol:v11"
                                        or type(trial_index) is not int or trial_index < 0
                                        or not isinstance(descriptor, Mapping)
                                        or descriptor.get("family_posture") !=
                                            "operator_declared_protocol_bound"
                                        or source_payload.get("objective_task_family")
                                            != descriptor.get("task_family_id")
                                        or not isinstance(candidate_conditions, list)
                                        or len(candidate_conditions) != 3):
                                    continue
                                event_times = [datetime.fromisoformat(
                                    item["observed_at"].replace("Z", "+00:00"))
                                    for item in candidate_conditions]
                                if (any(value.tzinfo is None or value.utcoffset() is None
                                        or item["observed_at"].endswith("-00:00")
                                        for value, item in zip(event_times, candidate_conditions))
                                        or max(event_times) > instant):
                                    continue
                                family = descriptor.get("task_family_id")
                                matching_rules = tuple(rule for rule in task_family_rules
                                    if (self._epistemic_state_owner is not None
                                        and self._epistemic_state_owner.proposition(
                                            rule.proposition_id).context_scope.get(
                                                "task_family_id") == family))
                                if len(matching_rules) != 1:
                                    continue
                                matched_rule = matching_rules[0]
                                if (matched_rule.proposition_id in updated_propositions_this_tick
                                        or len(updated_propositions_this_tick) >= getattr(
                                            runtime_config, "max_updated_propositions_per_tick", 16)):
                                    continue
                                descriptor_key = (candidate_protocol.get("model_id"),
                                    candidate_protocol.get("model_artifact_digest"),
                                    candidate_protocol.get("active_model_identity_digest"),
                                    candidate_protocol.get("authority_map_digest"),
                                    candidate_protocol.get("instruction_template_digest"),
                                    candidate_protocol.get("history_selection_digest"),
                                    candidate_protocol.get("history_available_records_digest"),
                                    candidate_protocol.get("objective_task_digest"), family,
                                    descriptor.get("task_digest"),
                                    candidate_protocol.get("current_projection_digest"),
                                    _transition_context_digest(dict(
                                        candidate_protocol.get("generation_posture", {}))),
                                    _transition_context_digest(dict(
                                        candidate_protocol.get("inference_budget", {}))),
                                    candidate_protocol.get("self_model_projection_digest"),
                                    candidate_protocol.get("epistemic_projection_digest"),
                                    trial_index // 6)
                                if (any(value is None for value in descriptor_key[:11])
                                        or not isinstance(candidate_protocol.get(
                                            "generation_posture"), Mapping)
                                        or not isinstance(candidate_protocol.get(
                                            "inference_budget"), Mapping)):
                                    continue
                                cohort_groups.setdefault(descriptor_key, []).append(
                                    (candidate_id, candidate_digest))
                                cohort_protocols[candidate_id] = candidate_protocol
                            except (AttributeError, KeyError, TypeError, ValueError):
                                continue
                        cohort_handled_ids: set[str] = set()
                        for group_key in sorted(cohort_groups, key=repr):
                            group = cohort_groups[group_key]
                            if len(group) != 6:
                                continue
                            group.sort(key=lambda item: cohort_protocols[item[0]][
                                "condition_order_trial_index"] % 6)
                            try:
                                cohort_id = experiment_store.persist_objective_cohort_summary(
                                    [item[0] for item in group])
                                cohort = experiment_store.load_objective_cohort_summary(
                                    cohort_id)
                            except (AttributeError, TypeError, ValueError):
                                continue
                            first_run = experiment_store.load_run(group[0][0])
                            first_descriptor = first_run["protocol"][
                                "objective_task_descriptor"]
                            family = first_descriptor["task_family_id"]
                            matching_rules = tuple(rule for rule in task_family_rules
                                if self._epistemic_state_owner.proposition(
                                    rule.proposition_id).context_scope.get(
                                        "task_family_id") == family)
                            if len(matching_rules) != 1:
                                continue
                            matched_rule = matching_rules[0]
                            existing_binding_ids = {binding.binding_id for binding in
                                self._epistemic_state_owner.bindings(
                                    matched_rule.proposition_id)}
                            try:
                                needed_bindings = sum(
                                    experiment_store.objective_task_family_evidence_binding(
                                        run_id=member_id, expected_run_digest=member_digest,
                                        proposition_id=matched_rule.proposition_id,
                                        expected_cohort_id=cohort_id,
                                        expected_cohort_digest=cohort["cohort_digest"]).binding_id
                                        not in existing_binding_ids
                                    for member_id, member_digest in group)
                            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                                cohort_handled_ids.update(item[0] for item in group)
                                task_family_binding_deferred_propositions.add(
                                    matched_rule.proposition_id)
                                task_family_new_bindings = max(task_family_new_bindings,
                                    getattr(runtime_config,
                                        "max_new_bindings_per_tick", 64))
                                outcome_rows.append({"cohort_id": cohort_id,
                                    "cohort_digest": cohort["cohort_digest"],
                                    "run_ids": [item[0] for item in group],
                                    "run_digests": [item[1] for item in group],
                                    "cohort_schedule_block": cohort["schedule_block"],
                                    "status": "unresolved",
                                    "reason": "cohort_member_evidence_binding_invalid",
                                    "error_class": type(exc).__name__,
                                    "authority": False, "current_truth": False})
                                continue
                            max_bindings = getattr(runtime_config,
                                "max_new_bindings_per_tick", 64)
                            remaining_bindings = max(0, max_bindings
                                - task_family_new_bindings)
                            if needed_bindings > remaining_bindings:
                                cohort_handled_ids.update(item[0] for item in group)
                                task_family_binding_deferred_propositions.add(
                                    matched_rule.proposition_id)
                                outcome_rows.append({
                                    "cohort_id": cohort_id,
                                    "cohort_digest": cohort["cohort_digest"],
                                    "run_ids": [item[0] for item in group],
                                    "run_digests": [item[1] for item in group],
                                    "cohort_schedule_block": cohort["schedule_block"],
                                    "status": "unresolved",
                                    "reason": "task_family_binding_limit_reached",
                                    "retry_posture": "next_maintenance_tick",
                                    "required_new_binding_count": needed_bindings,
                                    "remaining_new_binding_count": remaining_bindings,
                                    "authority": False, "current_truth": False,
                                })
                                continue
                            try:
                                outcome = runtime.process_verified_task_family_cohort(
                                    experiment_store=experiment_store, cohort_id=cohort_id,
                                    expected_cohort_digest=cohort["cohort_digest"],
                                    rule_id=matched_rule.rule_id, tick=tick,
                                    recorded_at=instant.isoformat(), advance_state=False,
                                    allow_new_binding=True,
                                    binding_budget_remaining=remaining_bindings)
                            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                                cohort_handled_ids.update(item[0] for item in group)
                                task_family_binding_deferred_propositions.add(
                                    matched_rule.proposition_id)
                                task_family_new_bindings = max(task_family_new_bindings,
                                    getattr(runtime_config,
                                        "max_new_bindings_per_tick", 64))
                                outcome_rows.append({"cohort_id": cohort_id,
                                    "cohort_digest": cohort["cohort_digest"],
                                    "run_ids": [item[0] for item in group],
                                    "run_digests": [item[1] for item in group],
                                    "cohort_schedule_block": cohort["schedule_block"],
                                    "status": "unresolved",
                                    "reason": "cohort_member_admission_failed",
                                    "error_class": type(exc).__name__,
                                    "retry_posture": "next_maintenance_tick",
                                    "authority": False, "current_truth": False})
                                continue
                            task_family_new_bindings += outcome.new_binding_count
                            cohort_handled_ids.update(item[0] for item in group)
                            cohort_row = {**asdict(outcome),
                                "cohort_id": cohort_id,
                                "cohort_digest": cohort["cohort_digest"],
                                "run_ids": [item[0] for item in group],
                                "run_digests": [item[1] for item in group],
                                "cohort_schedule_block": cohort["schedule_block"]}
                            if outcome.status == "binding_limit_reached":
                                task_family_binding_deferred_propositions.add(
                                    matched_rule.proposition_id)
                                cohort_row.update({"status": "unresolved",
                                    "reason": "task_family_binding_limit_reached",
                                    "retry_posture": "next_maintenance_tick",
                                    "authority": False, "current_truth": False})
                            else:
                                task_family_state_updates.setdefault((
                                    matched_rule.proposition_id,
                                    matched_rule.rule_id), []).append(
                                        len(outcome_rows))
                            outcome_rows.append(cohort_row)
                        for run_id, run_digest in selected.items():
                            if run_id in cohort_handled_ids:
                                continue
                            matching_facts = by_run.get(run_id, [])
                            fact = matching_facts[0] if len(matching_facts) == 1 else None
                            payload = fact.payload if fact is not None else {}
                            unresolved_reason = None
                            if run_id in conflicting_run_ids:
                                unresolved_reason = "selected_run_identity_conflict"
                            elif len(matching_facts) > 1:
                                unresolved_reason = "selected_run_fact_ambiguous"
                            elif fact is None:
                                unresolved_reason = "selected_run_not_in_same_tick_world_state"
                            elif (fact.source.source_id
                                    != "developmental-history-run:" + run_id
                                    or payload.get("run_id") != run_id
                                    or payload.get("run_digest") != run_digest
                                    or payload.get("current_truth") is not False
                                    or payload.get("authority") is not False
                                    or payload.get("learning_established") is not False):
                                unresolved_reason = "selected_run_identity_or_posture_mismatch"
                            if unresolved_reason is not None:
                                outcome_rows.append({"run_id": run_id,
                                    "run_digest": run_digest, "status": "unresolved",
                                    "reason": unresolved_reason, "authority": False,
                                    "current_truth": False})
                                continue
                            run = experiment_store.load_run(run_id)
                            protocol = run.get("protocol")
                            if (isinstance(protocol, Mapping)
                                    and protocol.get("schema_version") ==
                                        "sentientos.developmental_history_intervention_protocol:v11"):
                                outcome_rows.append({"run_id": run_id,
                                    "run_digest": run_digest, "status": "unresolved",
                                    "reason": "scheduled_run_requires_complete_balanced_cohort",
                                    "cohort_schedule_block": (
                                        protocol.get("condition_order_trial_index", 0) // 6
                                        if type(protocol.get("condition_order_trial_index")) is int
                                        else None),
                                    "authority": False, "current_truth": False})
                                continue
                            conditions = run.get("conditions")
                            if not isinstance(conditions, list) or not conditions:
                                outcome_rows.append({"run_id": run_id,
                                    "run_digest": run_digest, "status": "unresolved",
                                    "reason": "selected_run_has_no_complete_event_times",
                                    "authority": False, "current_truth": False})
                                continue
                            try:
                                event_times = [datetime.fromisoformat(
                                    item["observed_at"].replace("Z", "+00:00"))
                                    for item in conditions]
                                if any(value.tzinfo is None or value.utcoffset() is None
                                        or item["observed_at"].endswith("-00:00")
                                        for value, item in zip(event_times, conditions)):
                                    outcome_rows.append({"run_id": run_id,
                                        "run_digest": run_digest, "status": "unresolved",
                                        "reason": "selected_run_event_time_unqualified",
                                        "authority": False, "current_truth": False})
                                    continue
                                if max(event_times) > instant:
                                    outcome_rows.append({"run_id": run_id,
                                        "run_digest": run_digest, "status": "unresolved",
                                        "reason": "selected_run_event_time_is_future",
                                        "authority": False, "current_truth": False})
                                    continue
                            except (AttributeError, KeyError, TypeError, ValueError):
                                outcome_rows.append({"run_id": run_id,
                                    "run_digest": run_digest, "status": "unresolved",
                                    "reason": "selected_run_event_time_invalid",
                                    "authority": False, "current_truth": False})
                                continue
                            descriptor = run.get("protocol", {}).get(
                                "objective_task_descriptor")
                            family = (descriptor.get("task_family_id")
                                if isinstance(descriptor, Mapping) else None)
                            matching_rules = tuple(rule for rule in task_family_rules
                                if (self._epistemic_state_owner is not None
                                    and self._epistemic_state_owner.proposition(
                                        rule.proposition_id).context_scope.get(
                                            "task_family_id") == family))
                            if len(matching_rules) != 1:
                                outcome_rows.append({"run_id": run_id,
                                    "run_digest": run_digest, "status": "unresolved",
                                    "reason": "selected_run_family_rule_not_unique",
                                    "authority": False, "current_truth": False})
                                continue
                            matching_rule = matching_rules[0]
                            max_updates = getattr(runtime_config,
                                "max_updated_propositions_per_tick", 16)
                            if (matching_rule.proposition_id
                                    in updated_propositions_this_tick
                                    or len(updated_propositions_this_tick) >= max_updates):
                                outcome_rows.append({"run_id": run_id,
                                    "run_digest": run_digest, "status": "unresolved",
                                    "reason": ("proposition_update_already_performed_this_tick"
                                        if matching_rule.proposition_id
                                            in updated_propositions_this_tick else
                                        "proposition_update_limit_reached_this_tick"),
                                    "retry_posture": "next_maintenance_tick",
                                    "authority": False, "current_truth": False})
                                continue
                            outcome = runtime.process_verified_task_family_run(
                                experiment_store=experiment_store, run_id=run_id,
                                expected_run_digest=run_digest,
                                rule_id=matching_rule.rule_id, tick=tick,
                                recorded_at=instant.isoformat(),
                                advance_state=False,
                                allow_new_binding=(task_family_new_bindings
                                    < getattr(runtime_config,
                                        "max_new_bindings_per_tick", 64)))
                            if outcome.status == "binding_limit_reached":
                                task_family_binding_deferred_propositions.add(
                                    matching_rule.proposition_id)
                                outcome_rows.append({"run_id": run_id,
                                    "run_digest": run_digest,
                                    "status": "unresolved",
                                    "reason": "task_family_binding_limit_reached",
                                    "retry_posture": "next_maintenance_tick",
                                    "authority": False, "current_truth": False})
                                continue
                            task_family_new_bindings += outcome.new_binding_count
                            outcome_rows.append({
                                "run_id": run_id, "run_digest": run_digest,
                                **asdict(outcome),
                            })
                            task_family_state_updates.setdefault((
                                matching_rule.proposition_id,
                                matching_rule.rule_id), []).append(
                                    len(outcome_rows) - 1)
                    state_update_rows: list[dict[str, Any]] = []
                    advance_task_family = getattr(
                        runtime, "advance_task_family_proposition", None)
                    for (proposition_id, rule_id), row_indexes in sorted(
                            task_family_state_updates.items()):
                        if (proposition_id in updated_propositions_this_tick
                                or not callable(advance_task_family)):
                            continue
                        if proposition_id in task_family_binding_deferred_propositions:
                            state_update_rows.append({
                                "status": "deferred_binding_limit",
                                "proposition_id": proposition_id,
                                "retry_posture": "next_maintenance_tick",
                                "authority": False, "current_truth": False})
                            outcome_rows[row_indexes[-1]][
                                "state_update_retry_posture"] = (
                                    "next_maintenance_tick")
                            continue
                        max_updates = getattr(runtime_config,
                            "max_updated_propositions_per_tick", 16)
                        if len(updated_propositions_this_tick) >= max_updates:
                            state_update_rows.append({
                                "status": "deferred_update_limit",
                                "proposition_id": proposition_id,
                                "retry_posture": "next_maintenance_tick",
                                "authority": False, "current_truth": False})
                            outcome_rows[row_indexes[-1]][
                                "state_update_retry_posture"] = (
                                    "next_maintenance_tick")
                            continue
                        state_update = advance_task_family(
                            proposition_id=proposition_id, rule_id=rule_id,
                            tick=tick, recorded_at=instant.isoformat())
                        state_update_rows.append(asdict(state_update))
                        if state_update.status == "state_advanced":
                            updated_propositions_this_tick.add(proposition_id)
                            state_row_index = next((index for index in
                                reversed(row_indexes)
                                if outcome_rows[index].get(
                                    "new_binding_count", 0) > 0),
                                row_indexes[-1])
                            outcome_rows[state_row_index].update({
                                "status": "state_advanced",
                                "state_receipt_ids": list(
                                    state_update.state_receipt_ids),
                                "updated_proposition_count": len(
                                    state_update.state_receipt_ids),
                                "successor_state_ids": list(
                                    state_update.successor_state_ids),
                                "generations": list(state_update.generations),
                                "aggregated_evidence_binding_count":
                                    state_update.matched_fact_count,
                            })
                    if state_update_rows:
                        feedback["verified_task_family_state_updates"] = (
                            state_update_rows)
                    feedback["verified_task_family_outcomes"] = outcome_rows
                    resolved_count = sum(row.get("status") != "unresolved"
                        for row in outcome_rows)
                    unresolved_count = len(outcome_rows) - resolved_count
                    feedback["verified_task_family_outcomes_status"] = (
                        "partially_resolved" if resolved_count and unresolved_count
                        else "verified" if resolved_count
                        else "unresolved" if unresolved_count
                        else feedback.get("verified_task_family_outcomes_status",
                            "verified_empty"))
                    if any(row["status"] == "state_advanced"
                            for row in outcome_rows):
                        feedback["status"] = "state_advanced"
                    feedback["new_binding_count"] = int(
                        feedback.get("new_binding_count", 0)) + sum(
                            int(row.get("new_binding_count", 0)) for row in outcome_rows)
                    feedback["updated_proposition_count"] = int(
                        feedback.get("updated_proposition_count", 0)) + sum(
                            int(row.get("updated_proposition_count", 0)) for row in outcome_rows)
                    for field in ("evidence_receipt_ids", "state_receipt_ids",
                            "successor_state_ids", "generations"):
                        feedback[field] = list(feedback.get(field, ())) + [item
                            for row in outcome_rows for item in row.get(field, ())]
                    feedback["verified_task_family_outcome_count"] = resolved_count
        self._feedback.setdefault("surfaces", {})["resident_epistemic_development"] = feedback
        self._refresh_feedback()
        return feedback

    def reconcile_longitudinal_self_model(self, *, tick_id: str) -> dict[str, Any]:
        """Project the same-tick board when an operator explicitly supplies an owner."""
        if self._longitudinal_self_model_configuration_error is not None:
            feedback = {"status": "degraded", "reason": self._longitudinal_self_model_configuration_error,
                        "authority": False}
        elif self._longitudinal_self_model_owner is None:
            feedback = {"status": "disabled", "reason": "owner_not_explicitly_composed", "authority": False}
        elif self._world_state_snapshot is None or self._world_state_snapshot_built_for_tick != tick_id:
            feedback = {"status": "degraded", "reason": "same_tick_world_state_unavailable", "authority": False}
        else:
            try:
                result = self._longitudinal_self_model_owner.reconcile(self._world_state_snapshot, tick_id=tick_id)
                feedback = {"status": "ok", "reconciliation_id": result.reconciliation_id,
                            "reconciliation_digest": result.reconciliation_digest,
                            "generation": result.generation, "snapshot_id": result.snapshot_id,
                            "claim_count": len(result.claims), "authority": False}
            except Exception as exc:
                feedback = {"status": "degraded", "reason": f"{type(exc).__name__}:{exc}", "authority": False}
        self._feedback.setdefault("surfaces", {})["longitudinal_self_model"] = feedback
        self._refresh_feedback()
        return feedback

    def plan_canonical_goals(self, *, tick_id: str) -> GoalPlanningResult:
        """Build a canonical plan from this daemon's verified read-only owners.

        This is an explicit planning operation, not part of the maintenance tick.
        It never invokes the goal executor; callers must retain the separate
        execution boundary and its current authority checks.
        """
        if self._epistemic_state_configuration_error is not None:
            raise ValueError(self._epistemic_state_configuration_error)
        projection_owner = None
        maximum: int | None = None
        if self._epistemic_state_config.get("cognitive_consumption_enabled") is True:
            if self._epistemic_state_owner is None:
                raise ValueError("epistemic_state_owner_required")
            maximum_value = self._epistemic_state_config.get(
                "max_cognitive_projection_count")
            if (not isinstance(maximum_value, int)
                    or isinstance(maximum_value, bool)):
                raise ValueError("epistemic_projection_bound_required")
            projection_owner = self._epistemic_state_owner
            maximum = maximum_value
        from sentientos.orchestrator import plan_goals
        return plan_goals(
            self._repo_root,
            prior_epistemic_projection_owner=projection_owner,
            prior_epistemic_projection_max_states=maximum,
            target_model_identity_observer=self._resident_cognitive_invoker,
            planning_time=tick_id,
        )

    def run_canonical_goal_planning(self, *, tick_id: str) -> dict[str, Any]:
        """Record this tick's plan-only result for the next governed decision.

        The epistemic owner admits only history strictly before ``tick_id``;
        planning therefore cannot consume cognition written later in this same
        maintenance pass. No task executor or model session is opened here.
        """
        try:
            result = self.plan_canonical_goals(tick_id=tick_id)
            plan = result.work_plan
            selected_goals = result.allocation.selected
            deferred_goals = result.allocation.deferred
            goal_decision_limit = 32
            epistemic_position_listing_limit = 8
            relation_digest_listing_limit = 8
            deferred_goal_feedback: list[dict[str, Any]] = []
            for item in deferred_goals[:goal_decision_limit]:
                decision = {"goal_id": item.goal_id, "reason": item.reason}
                if item.epistemic_positions:
                    positions: list[dict[str, Any]] = []
                    for position in item.epistemic_positions[
                            :epistemic_position_listing_limit]:
                        summary: dict[str, Any] = {
                            "proposition_id": position.get("proposition_id"),
                            "posture": position.get("posture", "review_required"),
                            "omitted_from_prior_projection": (
                                position.get("omitted_state_identity") is not None),
                        }
                        identity = position.get("identity")
                        if isinstance(identity, Mapping):
                            state_digest = identity.get("state_digest")
                            if isinstance(state_digest, str):
                                summary["state_digest"] = state_digest
                        relation_digests = position.get("relation_review_digests", ())
                        if isinstance(relation_digests, (list, tuple)):
                            selected_digests = [digest for digest in relation_digests[
                                :relation_digest_listing_limit]
                                if isinstance(digest, str)]
                            if selected_digests:
                                summary["relation_review_digests"] = selected_digests
                            summary["omitted_relation_review_digest_count"] = max(
                                0, len(relation_digests) - len(selected_digests))
                        positions.append(summary)
                    decision["epistemic_positions"] = positions
                    decision["omitted_epistemic_position_count"] = max(
                        0, len(item.epistemic_positions) - len(positions))
                deferred_goal_feedback.append(decision)
            feedback: dict[str, Any] = {
                "status": "planned" if plan is not None else "empty",
                "tick_id": tick_id,
                "allocation_artifact_path": result.allocation_artifact_path,
                "allocation_artifact_digest": result.allocation_artifact_digest,
                "prior_epistemic_projection_digest": (
                    result.allocation.prior_epistemic_projection_digest),
                "prior_epistemic_projection_omitted_state_count": (
                    result.allocation.prior_epistemic_projection_omitted_state_count),
                "prior_epistemic_priority_overflowed": (
                    result.allocation.prior_epistemic_priority_overflowed),
                "prior_epistemic_priority_limit": (
                    result.allocation.prior_epistemic_priority_limit),
                "selected_goals": list(selected_goals[:goal_decision_limit]),
                "selected_goal_count": len(selected_goals),
                "omitted_selected_goal_count": max(
                    0, len(selected_goals) - goal_decision_limit),
                "deferred_goals": deferred_goal_feedback,
                "deferred_goal_count": len(deferred_goals),
                "omitted_deferred_goal_count": max(
                    0, len(deferred_goals) - goal_decision_limit),
                "goal_decision_listing_limit": goal_decision_limit,
                "epistemic_position_listing_limit": (
                    epistemic_position_listing_limit),
                "relation_digest_listing_limit": relation_digest_listing_limit,
                "work_plan_id": plan.plan_id if plan is not None else None,
                "work_plan_path": result.work_plan_path,
                "work_plan_evidence_path": result.work_plan_evidence_path,
                "work_plan_evidence_digest": result.work_plan_evidence_digest,
                "target_active_model_identity_digest": (
                    result.target_active_model_identity_digest),
                "target_identity_observed_at": result.target_identity_observed_at,
                "execution_performed": False,
                "model_invoked": False,
                "authority": False,
            }
        except Exception as exc:
            feedback = {
                "status": "degraded",
                "reason": f"{type(exc).__name__}:{exc}"[:256],
                "tick_id": tick_id,
                "execution_performed": False,
                "model_invoked": False,
                "authority": False,
            }
        self._feedback.setdefault("surfaces", {})[
            "canonical_goal_planning"] = feedback
        self._refresh_feedback()
        return feedback

    def block_resident_cognition_for_transition_recovery(self, reason: str) -> None:
        """Keep developmental inference disabled while a transition needs operator recovery."""
        self._resident_transition_configuration_error = reason
        if self._resident_developmental_configuration_error is None:
            self._resident_developmental_configuration_error = (
                f"resident_transition_recovery_required:{reason}")

    def run_resident_developmental_cognition(self, *, tick_id: str) -> dict[str, Any]:
        """Run one configured cycle after the same-tick World-State snapshot exists."""
        if self._resident_developmental_configuration_error is not None:
            feedback = {"status": "degraded", "reason": self._resident_developmental_configuration_error,
                        "write_performed": False, "model_invoked": False, "admission_issued": False}
        elif self._resident_developmental_owner is None:
            feedback = {"status": "disabled", "reason": "configuration_absent_or_disabled",
                        "write_performed": False, "model_invoked": False, "admission_issued": False}
        elif self._world_state_snapshot is None or self._world_state_snapshot_built_for_tick != tick_id:
            feedback = {"status": "degraded", "reason": "same_tick_world_state_unavailable",
                        "write_performed": False, "model_invoked": False, "admission_issued": False}
        else:
            try:
                prior_self_model = None
                prior_epistemic_state = None
                epistemic_projection_tick: int | None = None
                developmental_owner = self._resident_developmental_owner
                unwrapped_owner = (developmental_owner._owner
                    if isinstance(developmental_owner, QuiescedDevelopmentalCognitionOwner)
                    else developmental_owner)
                owner_config = getattr(unwrapped_owner, "config", None)
                staged_request = (load_objective_request(owner_config.state_root)
                    if owner_config is not None else None)
                relevance_query = None
                if (staged_request is None
                        and getattr(owner_config, "comparison_enabled", False) is not True
                        and getattr(unwrapped_owner, "objective_task", None) is None):
                    relevance_builder = getattr(
                        unwrapped_owner, "selected_current_relevance_context", None)
                    if callable(relevance_builder):
                        relevance_query = relevance_builder(
                            self._world_state_snapshot, maximum_chars=2800) or None
                config = self._longitudinal_self_model_config
                if self._epistemic_state_configuration_error is not None:
                    raise ValueError(self._epistemic_state_configuration_error)
                uses_prior_projection = (
                    (config is not None and config.cognitive_consumption_enabled
                     and self._longitudinal_self_model_owner is not None)
                    or (self._epistemic_state_owner is not None
                        and self._epistemic_state_config.get(
                            "cognitive_consumption_enabled") is True))
                if uses_prior_projection:
                    if tick_id.endswith("-00:00"):
                        raise ValueError("resident_cognition_tick_offset_unknown")
                    try:
                        cognition_instant = datetime.fromisoformat(
                            tick_id.replace("Z", "+00:00"))
                    except (AttributeError, TypeError, ValueError) as exc:
                        raise ValueError(
                            "resident_cognition_tick_timezone_required") from exc
                    if cognition_instant.tzinfo is None or cognition_instant.utcoffset() is None:
                        raise ValueError("resident_cognition_tick_timezone_required")
                    try:
                        epistemic_projection_tick = int(cognition_instant.timestamp())
                    except (OSError, OverflowError, ValueError) as exc:
                        raise ValueError(
                            "resident_cognition_tick_unrepresentable") from exc
                if (config is not None and config.cognitive_consumption_enabled
                        and self._longitudinal_self_model_owner is not None):
                    prior_self_model = self._longitudinal_self_model_owner.cognitive_projection(
                        before_tick=tick_id, max_claims=config.max_projection_claims,
                        allowed_predicates=config.allowed_predicates,
                        **({"relevance_query": relevance_query}
                            if relevance_query is not None else {}))
                if (self._epistemic_state_owner is not None
                        and self._epistemic_state_config.get("cognitive_consumption_enabled") is True):
                    assert epistemic_projection_tick is not None
                    developmental_config = getattr(getattr(getattr(
                        self._resident_developmental_owner, "_owner",
                        self._resident_developmental_owner), "config", None),
                        "semantic_history_model_id", None)
                    developmental_revision = getattr(getattr(getattr(
                        self._resident_developmental_owner, "_owner",
                        self._resident_developmental_owner), "config", None),
                        "semantic_history_model_revision", None)
                    semantic_config = ({"semantic_model_id": developmental_config,
                        "semantic_model_revision": developmental_revision}
                        if developmental_config is not None
                            and developmental_revision is not None else {})
                    prior_epistemic_state = self._epistemic_state_owner.cognitive_projection(
                        max_states=int(self._epistemic_state_config["max_cognitive_projection_count"]),
                        current_tick=epistemic_projection_tick,
                        **semantic_config,
                        **({"relevance_query": relevance_query}
                            if relevance_query is not None else {}))
                objective_request_status = None
                objective_measurement_summary = None
                existing_objective_request = False
                if staged_request is not None:
                    request_id = str(staged_request["request_id"])
                    request_digest = str(staged_request["request_digest"])
                    objective_request_status = unwrapped_owner.objective_request_disposition(
                        request_id=request_id, request_digest=request_digest)
                    existing_objective_request = objective_request_status != "new"
                    if objective_request_status == "new":
                        result = developmental_owner.run_objective_intervention_once(
                            snapshot=self._world_state_snapshot, tick_id=tick_id,
                            objective_task=objective_task_for_request(staged_request),
                            request_id=request_id, request_digest=request_digest,
                            prior_epistemic_state=prior_epistemic_state)
                        objective_request_status = result.status
                        if (result.status == "objective_intervention_completed"
                                and result.changed_cognition_measurement_id is not None):
                            try:
                                objective_measurement_summary = dict(
                                    unwrapped_owner.verified_objective_measurement_summary(
                                        measurement_id=result.changed_cognition_measurement_id,
                                        request=staged_request))
                            except Exception as exc:
                                # The experiment remains completed; optional
                                # presentation cannot change its service outcome.
                                objective_measurement_summary = {
                                    "status": "outcome_verification_unavailable",
                                    "reason_code": "objective_measurement_verification_unavailable",
                                    "error_class": type(exc).__name__,
                                    "authority": False,
                                }
                    else:
                        # Never replay a terminal or interrupted task request.
                        # The regular, independently gated cognition cycle may
                        # still proceed on a fresh maintenance tick.
                        result = developmental_owner.run_tick(
                            snapshot=self._world_state_snapshot, tick_id=tick_id,
                            prior_self_model=prior_self_model,
                            prior_epistemic_state=prior_epistemic_state)
                else:
                    result = developmental_owner.run_tick(
                        snapshot=self._world_state_snapshot, tick_id=tick_id,
                        prior_self_model=prior_self_model,
                        prior_epistemic_state=prior_epistemic_state)
                if (staged_request is not None and existing_objective_request
                        and objective_measurement_summary is None):
                    try:
                        objective_measurement_summary = dict(
                            unwrapped_owner.verified_objective_measurement_for_request(
                                request_id=str(staged_request["request_id"]),
                                request_digest=str(staged_request["request_digest"])))
                    except Exception as exc:
                        # Recovery reporting is observational and cannot change
                        # the tick or trigger a retry of the staged experiment.
                        objective_measurement_summary = {
                            "status": "outcome_verification_unavailable",
                            "reason_code": "objective_measurement_verification_unavailable",
                            "error_class": type(exc).__name__,
                            "authority": False,
                        }
                feedback = {**asdict(result), "snapshot_object_preserved": True,
                            "objective_request_status": objective_request_status,
                            **({"objective_measurement_summary": objective_measurement_summary}
                                if objective_measurement_summary is not None else {}),
                            "memory_posture": "historical_interpretation_not_current_truth",
                            "epistemic_composition": {
                                "status": ("composed" if prior_epistemic_state is not None else
                                    "configured-and-no-eligible-prior-state" if self._epistemic_state_owner is not None and self._epistemic_state_config.get("cognitive_consumption_enabled") else
                                    "configured-but-consumption-disabled" if self._epistemic_state_owner is not None else "disabled"),
                                "projection_present": prior_epistemic_state is not None,
                                "projection_id": prior_epistemic_state.projection_id if prior_epistemic_state else None,
                                "projection_digest": prior_epistemic_state.projection_digest if prior_epistemic_state else None,
                                "proposition_count": len(prior_epistemic_state.proposition_ids) if prior_epistemic_state else 0,
                                "cutoff_posture": "verified-custody-capture-before-inference",
                                "authority": False,
                            }}
            except Exception as exc:
                if getattr(exc, "code", "") == "resident_cognition_quiesced":
                    feedback = {"status": "quiesced", "reason": "intentional_transition_quiescence",
                                "write_performed": False, "model_invoked": False,
                                "admission_issued": False}
                    self._feedback.setdefault("surfaces", {})["resident_developmental_cognition"] = feedback
                    self._refresh_feedback()
                    return feedback
                safe_reasons = {
                    "resident_cognition_tick_offset_unknown",
                    "resident_cognition_tick_timezone_required",
                    "resident_cognition_tick_unrepresentable",
                }
                reason = (f"ValueError:{exc}" if isinstance(exc, ValueError)
                    and str(exc) in safe_reasons
                    else "resident_developmental_cognition_failed")
                feedback = {"status": "degraded", "reason": reason,
                            "error_class": type(exc).__name__,
                            "write_performed": False}
        self._feedback.setdefault("surfaces", {})["resident_developmental_cognition"] = feedback
        self._refresh_feedback()
        return feedback

    def process_resident_cognitive_transition_request(self, *, tick_id: str) -> dict[str, Any]:
        """Process at most one operator packet, after ordinary cognition."""
        if self._resident_transition_configuration_error is not None:
            result = {"status": "blocked", "reason": self._resident_transition_configuration_error,
                      "effect_performed": False, "interrupted": True}
        elif self._resident_transition_runtime is None:
            result = {"status": "disabled", "effect_performed": False}
        elif os.name != "posix":
            result = {"status": "blocked", "reason": "live_transition_processing_unsupported_platform",
                      "effect_performed": False, "interrupted": True}
        else:
            result = self._resident_transition_runtime.process_one()
            result["live_status"] = self._resident_transition_runtime.status()
        if os.environ.get("SENTIENTOS_PRODUCTION_SELF_REFLECTION_CAMPAIGN_ROOT"):
            result["self_reflection_transition_binding"] = (
                self.inspect_production_self_reflection_transition_binding())
            result["self_reflection_campaign_report"] = (
                self.inspect_production_self_reflection_campaign_report())
        self._feedback.setdefault("surfaces", {})["resident_cognitive_transition_operator"] = result
        return result

    def inspect_production_self_reflection_transition_binding(self) -> dict[str, Any]:
        """Project exact campaign binding without recovering or executing a trial."""
        from sentientos.production_self_reflection_campaign import (
            ProductionSelfReflectionCampaign, ProductionSelfReflectionError,
            ProductionSelfReflectionTransitionBindingObserver,
        )

        configured_root = os.environ.get("SENTIENTOS_PRODUCTION_SELF_REFLECTION_CAMPAIGN_ROOT")
        if not configured_root:
            return {"status": "not_configured", "effect_performed": False,
                    "campaign_advanced": False, "grants_authority": False}
        campaign_root = Path(configured_root)
        if not campaign_root.is_absolute():
            return {"status": "transition_binding_unverified",
                    "reason": "campaign_root_must_be_absolute",
                    "effect_performed": False, "campaign_advanced": False,
                    "grants_authority": False}
        transition_owner = self._resident_transition_runtime
        if transition_owner is None:
            return {"status": "transition_binding_unverified",
                    "reason": "resident_transition_owner_unavailable",
                    "effect_performed": False, "campaign_advanced": False,
                    "grants_authority": False}
        try:
            campaign = ProductionSelfReflectionCampaign.open_for_read_only_inspection(campaign_root)
            return dict(ProductionSelfReflectionTransitionBindingObserver(
                campaign, transition_owner).inspect())
        except ProductionSelfReflectionError as exc:
            return {"status": "transition_binding_unverified", "reason": exc.code,
                    "effect_performed": False, "campaign_advanced": False,
                    "grants_authority": False}
        except Exception as exc:
            return {"status": "transition_binding_unverified",
                    "reason": "inspection_failed", "error_class": type(exc).__name__,
                    "effect_performed": False, "campaign_advanced": False,
                    "grants_authority": False}

    def inspect_production_self_reflection_campaign_report(self) -> dict[str, Any]:
        """Verify an existing campaign report without recovering campaign state."""
        from sentientos.production_self_reflection_campaign import ProductionSelfReflectionError
        from sentientos.read_only_campaign_report_verification import (
            verify_persisted_campaign_report,
        )

        unavailable = {
            "effect_performed": False, "campaign_advanced": False,
            "grants_authority": False, "execution_allowed": False,
            "report_created": False, "campaign_recovered": False,
        }
        configured_root = os.environ.get("SENTIENTOS_PRODUCTION_SELF_REFLECTION_CAMPAIGN_ROOT")
        if not configured_root:
            return {"status": "not_configured", **unavailable}
        campaign_root = Path(configured_root)
        if not campaign_root.is_absolute():
            return {"status": "campaign_report_unverified",
                    "reason": "campaign_root_must_be_absolute", **unavailable}
        try:
            result = verify_persisted_campaign_report(campaign_root)
            if not isinstance(result, Mapping):
                return {"status": "campaign_report_unverified",
                        "reason": "verification_result_invalid", **unavailable}
            return {**dict(result), **unavailable}
        except ProductionSelfReflectionError as exc:
            return {"status": "campaign_report_unverified", "reason": exc.code,
                    **unavailable}
        except Exception as exc:
            return {"status": "campaign_report_unverified",
                    "reason": "verification_failed", "error_class": type(exc).__name__,
                    **unavailable}

    def plan_production_self_reflection_transition_next_stage(
            self, request_id: str) -> dict[str, Any]:
        """Plan the next campaign stage from a verified receipt without processing a request."""
        from sentientos.production_self_reflection_campaign import (
            ProductionSelfReflectionCampaign, ProductionSelfReflectionError,
            ProductionSelfReflectionTransitionBindingObserver,
        )

        unavailable = {
            "effect_performed": False, "campaign_advanced": False,
            "grants_authority": False, "execution_allowed": False,
        }
        configured_root = os.environ.get("SENTIENTOS_PRODUCTION_SELF_REFLECTION_CAMPAIGN_ROOT")
        if not configured_root:
            return {"status": "not_configured", **unavailable}
        campaign_root = Path(configured_root)
        if not campaign_root.is_absolute():
            return {"status": "transition_plan_unverified",
                    "reason": "campaign_root_must_be_absolute", **unavailable}
        transition_owner = self._resident_transition_runtime
        if transition_owner is None:
            return {"status": "transition_plan_unverified",
                    "reason": "resident_transition_owner_unavailable", **unavailable}
        try:
            campaign = ProductionSelfReflectionCampaign.open_for_read_only_inspection(campaign_root)
            return _plain_transition_projection(ProductionSelfReflectionTransitionBindingObserver(
                campaign, transition_owner).plan_next_stage(request_id))
        except ProductionSelfReflectionError as exc:
            return {"status": "transition_plan_unverified", "reason": exc.code, **unavailable}
        except Exception as exc:
            return {"status": "transition_plan_unverified",
                    "reason": "planning_failed", "error_class": type(exc).__name__,
                    **unavailable}

    def plan_resident_cognitive_transition_stage_admission(
            self, stage_approval: Mapping[str, Any]) -> dict[str, Any]:
        """Inspect one supplied approval without selecting or processing a request."""
        unavailable = {
            "schema_version": "sentientos.resident_cognitive_transition_stage_admission_plan:v1",
            "status": "stage_admission_plan_unavailable",
            "reason": "resident_transition_owner_unavailable",
            "effect_performed": False, "execution_allowed": False,
            "grants_authority": False, "approval_selected": False,
            "approval_minted": False, "operator_origin_authenticated": False,
            "exact_operator_approval_evidence_read": False,
            "live_owner_revalidation_required": True, "read_only": True,
        }
        transition_owner = self._resident_transition_runtime
        if transition_owner is None:
            return unavailable
        planner = getattr(transition_owner, "plan_stage_admission", None)
        if not callable(planner):
            return {**unavailable, "reason": "resident_transition_planner_unavailable"}
        try:
            plan = planner(stage_approval)
        except Exception as exc:
            return {**unavailable, "reason": "stage_admission_inspection_failed",
                    "error_class": type(exc).__name__}
        if not isinstance(plan, Mapping):
            return {**unavailable, "reason": "stage_admission_plan_invalid"}
        return dict(plan)

    def plan_production_self_reflection_transition_active_trial_binding(
            self, request_id: str) -> dict[str, Any]:
        """Plan a receipt-bound active-trial snapshot without executing its stage."""
        from sentientos.production_self_reflection_campaign import (
            ProductionSelfReflectionCampaign, ProductionSelfReflectionError,
            ProductionSelfReflectionTransitionBindingObserver,
        )

        unavailable = {
            "effect_performed": False, "campaign_advanced": False,
            "grants_authority": False, "execution_allowed": False,
        }
        configured_root = os.environ.get("SENTIENTOS_PRODUCTION_SELF_REFLECTION_CAMPAIGN_ROOT")
        if not configured_root:
            return {"status": "not_configured", **unavailable}
        campaign_root = Path(configured_root)
        if not campaign_root.is_absolute():
            return {"status": "transition_binding_unverified",
                    "reason": "campaign_root_must_be_absolute", **unavailable}
        transition_owner = self._resident_transition_runtime
        if transition_owner is None:
            return {"status": "transition_binding_unverified",
                    "reason": "resident_transition_owner_unavailable", **unavailable}
        try:
            campaign = ProductionSelfReflectionCampaign.open_for_read_only_inspection(campaign_root)
            observer = ProductionSelfReflectionTransitionBindingObserver(campaign, transition_owner)
            plan = dict(observer.plan_next_stage(request_id))
            if plan.get("status") != "next_stage_planned":
                return {"status": "transition_binding_unverified",
                        "reason": "transition_stage_plan_not_ready",
                        "plan_status": plan.get("status"), **unavailable}
            trial_id = plan.get("transition_request_trial_id")
            if not isinstance(trial_id, str) or not trial_id:
                return {"status": "transition_binding_unverified",
                        "reason": "request_declared_campaign_trial_unavailable", **unavailable}
            binding = campaign.bind_verified_transition_plan_to_active_trial(
                plan, request_id=request_id, trial_id=trial_id,
                transition_owner=transition_owner)
            return _plain_transition_projection(binding)
        except ProductionSelfReflectionError as exc:
            return {"status": "transition_binding_unverified", "reason": exc.code, **unavailable}
        except Exception as exc:
            return {"status": "transition_binding_unverified",
                    "reason": "binding_planning_failed", "error_class": type(exc).__name__,
                    **unavailable}

    def plan_production_self_reflection_transition_stage_admission(
            self, request_id: str,
            stage_approval: Mapping[str, Any]) -> dict[str, Any]:
        """Correlate a verified transition plan with one supplied approval, read-only."""
        from sentientos.production_self_reflection_campaign import (
            ProductionSelfReflectionCampaign, ProductionSelfReflectionError,
            ProductionSelfReflectionTransitionBindingObserver,
        )

        unavailable = {
            "schema_version":
                "sentientos.production_self_reflection_transition_stage_admission_plan:v1",
            "status": "transition_stage_admission_unavailable",
            "effect_performed": False, "execution_allowed": False,
            "campaign_advanced": False,
            "grants_authority": False, "approval_selected": False,
            "approval_minted": False,
            "transition_request_origin_authenticated": False,
            "stage_approval_origin_authenticated": False,
            "live_owner_revalidation_required": True, "read_only": True,
        }
        if (not isinstance(request_id, str) or not request_id
                or not isinstance(stage_approval, Mapping)):
            return {**unavailable, "reason": "request_or_stage_approval_invalid"}
        configured_root = os.environ.get("SENTIENTOS_PRODUCTION_SELF_REFLECTION_CAMPAIGN_ROOT")
        if not configured_root:
            return {**unavailable, "status": "not_configured"}
        campaign_root = Path(configured_root)
        if not campaign_root.is_absolute():
            return {**unavailable, "reason": "campaign_root_must_be_absolute"}
        transition_owner = self._resident_transition_runtime
        if transition_owner is None:
            return {**unavailable, "reason": "resident_transition_owner_unavailable"}
        admission_planner = getattr(transition_owner, "plan_stage_admission", None)
        if not callable(admission_planner):
            return {**unavailable, "reason": "stage_admission_planner_unavailable"}
        try:
            campaign = ProductionSelfReflectionCampaign.open_for_read_only_inspection(
                campaign_root)
            observer = ProductionSelfReflectionTransitionBindingObserver(
                campaign, transition_owner)
            transition_plan = dict(observer.plan_next_stage(request_id))
            if (transition_plan.get("status") != "next_stage_planned"
                    or transition_plan.get("receipt_request_id") != request_id):
                return {**unavailable, "reason": "transition_stage_plan_not_ready",
                        "plan_status": transition_plan.get("status")}
            trial_id = transition_plan.get("transition_request_trial_id")
            if (not isinstance(trial_id, str) or not trial_id
                    or transition_plan.get("campaign_next_trial_id") != trial_id
                    or transition_plan.get("campaign_trial_in_progress") is not True):
                return {**unavailable, "reason": "transition_stage_plan_trial_unbound"}
            plan_digest = transition_plan.get("plan_digest")
            operator_authentication = transition_plan.get("operator_authentication")
            if (not isinstance(plan_digest, str) or not plan_digest
                    or not isinstance(operator_authentication, Mapping)):
                return {**unavailable, "reason": "transition_stage_plan_identity_unverified"}
            binding = dict(campaign.bind_verified_transition_plan_to_active_trial(
                transition_plan, request_id=request_id, trial_id=trial_id,
                transition_owner=transition_owner))
            if (binding.get("status") != "active_trial_stage_bound"
                    or not isinstance(binding.get("binding_digest"), str)
                    or not binding.get("binding_digest")
                    or binding.get("transition_plan_digest") != plan_digest
                    or binding.get("operator_authentication") != operator_authentication):
                return {**unavailable, "reason": "active_trial_binding_unverified"}
            approval_plan = admission_planner(stage_approval)
            if (not isinstance(approval_plan, Mapping)
                    or approval_plan.get("status")
                        != "stage_approval_candidate_state_bound"):
                return {**unavailable, "reason": "stage_approval_candidate_unverified",
                        "approval_plan_status": (
                            approval_plan.get("status")
                            if isinstance(approval_plan, Mapping) else None)}
            planned_stage = transition_plan.get("next_stage")
            approval_digest = approval_plan.get("approval_digest")
            if (not isinstance(planned_stage, str) or not planned_stage
                    or approval_plan.get("requested_stage") != planned_stage
                    or approval_plan.get("current_phase")
                        != transition_plan.get("prior_stage")):
                return {**unavailable, "reason": "stage_approval_not_bound_to_plan",
                        "planned_stage": planned_stage,
                        "approval_stage": approval_plan.get("requested_stage"),
                        "approval_current_phase": approval_plan.get("current_phase")}
            if not isinstance(approval_digest, str) or not approval_digest:
                return {**unavailable, "reason": "stage_approval_digest_unavailable"}
            current_plan = dict(observer.plan_next_stage(request_id))
            if current_plan != transition_plan:
                return {**unavailable, "reason": "transition_stage_plan_changed_during_inspection"}
            result = {
                **unavailable,
                "status": "stage_admission_candidate_aligned",
                "request_id": request_id,
                "campaign_trial_id": trial_id,
                "transition_plan_digest": plan_digest,
                "active_trial_binding_digest": binding.get("binding_digest"),
                "planned_stage": planned_stage,
                "stage_approval_digest": approval_digest,
                "approval_posture": approval_plan.get("approval_posture"),
                "operator_authentication": transition_plan.get("operator_authentication"),
                "transition_request_origin_authenticated": True,
                "stage_approval_origin_authenticated": False,
            }
            return _plain_transition_projection(result)
        except ProductionSelfReflectionError as exc:
            return {**unavailable, "reason": exc.code}
        except Exception as exc:
            return {**unavailable, "reason": "stage_admission_inspection_failed",
                    "error_class": type(exc).__name__}

    def expand(self) -> list[Any]:
        evaluation = getattr(self, "_current_signal_evaluation", evaluate_signal_plane((), repo_root=self._repo_root))
        genesis_inputs = evaluation.genesis_inputs
        telemetry_streams = [
            TelemetryStream(
                name=str(item.get("name")),
                capability=str(item.get("capability")),
                description=str(item.get("description")),
                sample_payload=dict(item.get("sample_payload") or {}),
            )
            for item in genesis_inputs.get("telemetry_streams", [])
            if isinstance(item, dict)
        ]
        vows = [
            CovenantVow(capability=str(item.get("capability")), description=str(item.get("description")))
            for item in genesis_inputs.get("vows", [])
            if isinstance(item, dict)
        ]
        if not self._identify_admitted:
            outcomes = []
        else:
            try:
                outcomes = runtime_genesis_expand(
                    self._repo_root,
                    telemetry_streams=telemetry_streams,
                    vows=vows,
                    proposal_only=True,
                    advice_source=self._genesis_advice_source,
                )
            except TypeError as exc:
                if "advice_source" not in str(exc):
                    raise
                outcomes = runtime_genesis_expand(
                    self._repo_root,
                    telemetry_streams=telemetry_streams,
                    vows=vows,
                    proposal_only=True,
                )
        failed = sum(1 for item in outcomes if str(getattr(item, "status", "")).lower() in {"failed", "deferred_degraded_audit_trust"})
        advice_feedback = dict(getattr(self._genesis_advice_source, "feedback", {}) or {})
        self._feedback["surfaces"]["genesis_forge"] = {
            "status": "degraded" if failed else "ok",
            "failed_or_deferred": failed,
            "outcome_count": len(outcomes),
            "governed_genesis_model_advice": {
                "authority_map_id": getattr(getattr(self._governed_local_invoker, "authority_map", None), "map_id", None),
                "authority_map_digest": getattr(getattr(self._governed_local_invoker, "authority_map", None), "map_digest", None),
                "eligible_model_count": int(getattr(getattr(self._governed_local_invoker, "authority_map", None), "summary", {}).get("eligible_count", 0)) if self._governed_local_invoker else 0,
                "advice_enabled": self._genesis_advice_source is not None,
                **advice_feedback,
                "forbidden_downstream_effects": {"approved": False, "adopted": False, "lineage_integrated": False, "repository_mutation_performed": False},
            },
        }
        self._refresh_feedback()
        return cast(list[Any], outcomes)

    def cycle(self) -> dict[str, Any]:
        evaluation = getattr(self, "_current_signal_evaluation", evaluate_signal_plane((), repo_root=self._repo_root))
        if not self._identify_admitted:
            state = {"panel": "Spec Amendments", "pending": [], "approved": [], "runtime_signal_count": 0, "blocked_by_identify_stage": True}
        else:
            state = cast(dict[str, Any], runtime_spec_cycle(self._repo_root / "integration", signals=evaluation.amendment_inputs))
        pending_items = state.get("pending", [])
        approved_items = state.get("approved", [])
        pending = len(pending_items) if isinstance(pending_items, list) else 0
        self._feedback["surfaces"]["spec_amender"] = {
            "status": "ok",
            "pending": pending,
            "approved": len(approved_items) if isinstance(approved_items, list) else 0,
        }
        self._refresh_feedback()
        return state

    def guard(self) -> dict[str, Any]:
        health = runtime_integrity_guard(self._repo_root / "integration")
        status = str(health.get("status", "unknown")).lower()
        quarantined = int(health.get("quarantined", 0) or 0)
        degraded = status in {"alert", "quarantined"} or quarantined > 0
        self._feedback["surfaces"]["integrity_daemon"] = {
            "status": "degraded" if degraded else "ok",
            "health_status": status,
            "quarantined": quarantined,
            "passed": int(health.get("passed", 0) or 0),
        }
        self._refresh_feedback()
        typed_health: dict[str, Any] = health
        return typed_health

    def monitor(self) -> list[dict[str, Any]]:
        events = runtime_healer_monitor(self._repo_root / "integration")
        self._codex_healer_observation_events = tuple(
            event for event in events if isinstance(event, Mapping))
        quarantined = sum(1 for event in events if bool(event.get("quarantined")))
        statuses = sorted({str(event.get("status", "unknown")) for event in events})
        self._feedback["surfaces"]["codex_healer"] = {
            "status": "degraded" if quarantined else "ok",
            "events": len(events),
            "quarantined_events": quarantined,
            "statuses": statuses,
        }
        self._refresh_feedback()
        return cast(list[dict[str, Any]], events)

    def next_repository_mutation_handoff(self) -> RepositoryMutationHandoffPlan | None:
        return runtime_next_repository_mutation_handoff(self._repo_root / "integration", approved_only=True)

    def emit_repository_mutation_handoff(self, plan: RepositoryMutationHandoffPlan) -> dict[str, Any]:
        observed_revision, _warnings = resolve_observed_source_revision(self._repo_root)
        handoff = build_repository_mutation_handoff(
            plan.proposal,
            repo_root=self._repo_root,
            source_revision=observed_revision,
        )
        output_dir = resolve_runtime_handoff_root(self._repo_root, self._repository_mutation_handoff_root)
        write_handoff_json(handoff, output_dir / f"{handoff['handoff_id'].replace(':', '_')}.json")
        self._feedback["surfaces"]["repository_mutation_handoff"] = {
            "status": "ok",
            "handoff_status": handoff.get("handoff_status"),
            "proposal_id": handoff.get("proposal_id"),
            "metadata_only": True,
        }
        self._refresh_feedback()
        return cast(dict[str, Any], handoff)

    def governance_feedback(self) -> dict[str, Any]:
        return dict(self._feedback)

    def _refresh_feedback(self) -> None:
        surfaces = self._feedback.get("surfaces", {})
        degraded = any(
            isinstance(surface, dict) and str(surface.get("status", "ok")) == "degraded"
            for surface in surfaces.values()
        )
        self._feedback["degraded"] = degraded


def _maintenance_degradation_signal(
    *,
    tick_id: str,
    surface: str,
    correlation_id: str,
    phase_before: Any,
    phase_at_failure: Any,
    exc: BaseException,
) -> dict[str, Any]:
    return {
        "event_type": "runtime_maintenance_degradation",
        "schema": "runtime_maintenance_degradation:v1",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "tick_id": tick_id,
        "correlation_id": correlation_id,
        "phase": LifecyclePhase.MAINTENANCE.value,
        "phase_before": getattr(phase_before, "value", str(phase_before)),
        "phase_at_failure": getattr(phase_at_failure, "value", str(phase_at_failure)),
        "surface": surface,
        "actor": "sentientosd",
        "severity": "blocking",
        "disposition": "fail_stop_degraded",
        "stopped_active_cycle": True,
        "retry_attempted": False,
        "follow_up_enqueued": False,
        "reinterpreted_as_goal": False,
        "failure_type": type(exc).__name__,
        "failure_message": str(exc),
    }


def _record_maintenance_degradation(*, kernel: Any, signal: dict[str, Any]) -> None:
    logging.getLogger("sentientos.degradation").error(json.dumps(signal, sort_keys=True))
    append = getattr(kernel, "_append", None)
    if callable(append):
        try:
            append(signal)
        except Exception:
            LOGGER.warning(
                "Failed to append runtime maintenance degradation signal",
                extra={"correlation_id": signal.get("correlation_id"), "surface": signal.get("surface")},
                exc_info=True,
            )


def _resident_developmental_owner(surfaces: RuntimeMaintenanceSurfaces) -> ResidentDevelopmentalCognitionOwner:
    owner = surfaces._resident_developmental_owner
    if isinstance(owner, QuiescedDevelopmentalCognitionOwner):
        owner = owner._owner
    if not isinstance(owner, ResidentDevelopmentalCognitionOwner):
        raise TransitionError("resident_developmental_history_owner_required")
    return owner


def _load_resident_transition_custody(config_path: str, installation_handle: Any | None = None) -> tuple[Any, TransitionJournal]:
    """Resolve exact configured transition protocol and journal without composing an effector."""
    config = LiveTransitionConfig.load(Path(config_path))
    handle = installation_handle
    if handle is None:
        identity = InstallationIdentity.parse(config.installation_identity)
        registry = InstallationStateRegistry.system()
        handle = (registry.open_read_only(identity) if os.name == "nt"
                  else registry.open(identity))
    if handle.identity.value != config.installation_identity:
        raise TransitionError("transition_recovery_installation_binding_mismatch")
    protocol = load_verified_protocol(handle.root, protocol_id=config.protocol_id,
        protocol_digest=config.protocol_digest)
    if (protocol.value.get("installation_identity") != handle.identity.value
            or config.journal_identity != resident_transition_journal_identity(protocol)):
        raise TransitionError("transition_recovery_configuration_binding_mismatch")
    return protocol, TransitionJournal(handle.root / RESIDENT_TRANSITION_JOURNAL_CUSTODY)


def _resident_transition_recovery_quarantine_reason(journal: TransitionJournal, *,
        transition_runtime_available: bool) -> str | None:
    """Block unreadable, interrupted, or unverifiable transition custody without effects."""
    try:
        entries = journal.entries()
    except Exception as exc:
        return f"resident_transition_journal_unverified:{type(exc).__name__}:{exc}"
    unresolved = next((entry for entry in reversed(entries)
        if entry.get("status") in {"attempted", "effected", "failed", "interrupted"}), None)
    if unresolved is not None:
        return ("resident_transition_journal_unresolved:"
            f"{unresolved.get('status')}:{unresolved.get('phase')}:{unresolved.get('entry_digest')}")
    quiesced_phase = None
    for entry in entries:
        if entry.get("status") != "completed":
            continue
        phase = entry.get("phase")
        if phase in {"a_quiesced", "b_quiesced"}:
            quiesced_phase = phase
        elif phase in {"b_epoch_resumed", "restored_a_epoch_resumed"}:
            quiesced_phase = None
    if quiesced_phase is not None:
        return f"resident_transition_recovery_required:process_local_quiescence_lost:{quiesced_phase}"
    if entries and not transition_runtime_available:
        # Journal hashes prove byte-chain integrity, not phase order or subordinate
        # receipt lineage. Without the configured controller's semantic verifier,
        # even a terminal phase cannot release cognition from quarantine.
        return ("resident_transition_recovery_required:runtime_unavailable:"
            f"{entries[-1].get('phase')}")
    return None


def _verify_live_resident_transition_source_lineage(protocol: Any,
        artifact_root: Path | None) -> dict[str, dict[str, Any]]:
    """Verify exact A/B model protocols and their frozen source declarations."""
    protocol.verify()
    references = protocol.value.get("model_replacement_protocol_references")
    if not isinstance(references, Mapping) or set(references) != {"predecessor_a", "successor_b"}:
        raise TransitionError("transition_model_source_lineage_references_required")
    if not _same_transition_replacement_protocol(references):
        raise TransitionError("transition_model_source_lineage_protocol_reference_mismatch")
    if artifact_root is None:
        raise TransitionError("transition_model_source_lineage_store_required")
    from sentientos.developmental_model_replacement_experiment import (
        DevelopmentalModelReplacementError, ModelReplacementArtifactStore)
    try:
        store = ModelReplacementArtifactStore(Path(artifact_root))
    except (TypeError, ValueError, OSError) as exc:
        raise TransitionError("transition_model_source_lineage_store_invalid") from exc
    expected_roles = {"predecessor_a": "model_a", "successor_b": "model_b"}
    verified: dict[str, dict[str, Any]] = {}
    verified_contexts: dict[str, Mapping[str, Any]] = {}
    history_boundary = protocol.value.get("initial_history_boundary")
    for transition_role, model_role in expected_roles.items():
        reference = references[transition_role]
        if not isinstance(reference, Mapping) or reference.get("model_role") != model_role:
            raise TransitionError("transition_model_source_lineage_role_mismatch")
        try:
            replacement, identity, _manifest = store.load_verified_protocol_provenance(
                str(reference.get("protocol_id", "")),
                str(reference.get("protocol_digest", "")), model_role=model_role)
            if dict(identity.active_model_identity) != dict(protocol.value[transition_role]):
                raise DevelopmentalModelReplacementError(
                    "transition_model_source_lineage_identity_mismatch")
            context = store.load_verified_context(
                replacement.causal_context_id, replacement.causal_context_digest)
        except (DevelopmentalModelReplacementError, OSError, TypeError, ValueError, KeyError) as exc:
            raise TransitionError("transition_model_source_lineage_artifact_unavailable") from exc
        generation = context.get("repository_generation_identity")
        if not isinstance(generation, str) or not generation or len(generation) > 512:
            raise TransitionError("transition_software_generation_declaration_required")
        verified_contexts[transition_role] = context
        verified[transition_role] = {
            "model_replacement_protocol_id": replacement.protocol_id,
            "model_replacement_protocol_digest": replacement.protocol_digest,
            "model_role": model_role,
            "causal_context_id": replacement.causal_context_id,
            "causal_context_digest": replacement.causal_context_digest,
            "software_generation_identity": generation,
            "software_generation_posture": "frozen_context_declaration_not_running_observation",
        }
    context_a = verified_contexts["predecessor_a"]
    context_b = verified_contexts["successor_b"]
    if (context_a.get("context_id") != context_b.get("context_id")
            or context_a.get("context_digest") != context_b.get("context_digest")):
        raise TransitionError("transition_model_source_lineage_context_mismatch")
    history_binding = _verify_transition_context_history_binding(context_a, history_boundary)
    for lineage in verified.values():
        lineage.update(history_binding)
    return verified


def _verify_transition_context_history_binding(context: Mapping[str, Any],
        boundary: Any) -> dict[str, Any]:
    """Bind bounded experiment history to exact records in the complete frozen boundary."""
    if not isinstance(boundary, Mapping):
        raise TransitionError("transition_model_source_lineage_history_boundary_invalid")
    records = boundary.get("records")
    boundary_value = dict(boundary)
    claimed_boundary_digest = boundary_value.pop("boundary_digest", None)
    record_ids = context.get("history_record_ids")
    record_digests = context.get("history_record_digests")
    if (not isinstance(records, (list, tuple))
            or not isinstance(record_ids, (list, tuple))
            or not isinstance(record_digests, (list, tuple))
            or len(record_ids) != len(record_digests)):
        raise TransitionError("transition_model_source_lineage_history_boundary_invalid")
    receipt_ids = boundary.get("writeback_receipt_ids")
    receipt_digests = boundary.get("writeback_receipt_digests")
    receipt_record_ids = boundary.get("writeback_receipt_record_ids")
    receipt_record_digests = boundary.get("writeback_receipt_record_digests")
    if (boundary.get("schema_version") != "sentientos.developmental_history_boundary:v3"
            or not isinstance(receipt_ids, (list, tuple))
            or not isinstance(receipt_digests, (list, tuple))
            or not isinstance(receipt_record_ids, (list, tuple))
            or not isinstance(receipt_record_digests, (list, tuple))
            or len(receipt_ids) != len(receipt_digests)
            or len(receipt_ids) != len(receipt_record_ids)
            or len(receipt_ids) != len(receipt_record_digests)
            or any(not isinstance(item, str) or not item for item in receipt_ids)
            or len(set(receipt_ids)) != len(receipt_ids)
            or any(not isinstance(item, str) or not item.startswith("sha256:")
                for item in receipt_digests)
            or receipt_record_ids != boundary.get("record_ids")
            or receipt_record_digests != boundary.get("record_digests")):
        raise TransitionError("transition_model_source_lineage_history_boundary_invalid")
    resident_records: dict[str, str] = {}
    actual_record_ids: list[str] = []
    actual_record_digests: list[str] = []
    for record in records:
        if not isinstance(record, Mapping):
            raise TransitionError("transition_model_source_lineage_history_boundary_invalid")
        record_id, record_digest = record.get("record_id"), record.get("record_digest")
        if (not isinstance(record_id, str) or not record_id
                or not isinstance(record_digest, str) or not record_digest.startswith("sha256:")
                or record_id in resident_records):
            raise TransitionError("transition_model_source_lineage_history_boundary_invalid")
        resident_records[record_id] = record_digest
        actual_record_ids.append(record_id)
        actual_record_digests.append(record_digest)
    if (boundary.get("record_ids") != actual_record_ids
            or boundary.get("record_digests") != actual_record_digests
            or boundary.get("record_set_digest") != _transition_evidence_digest({
                "record_ids": actual_record_ids, "record_digests": actual_record_digests})
            or not isinstance(claimed_boundary_digest, str)
            or claimed_boundary_digest != _transition_evidence_digest(boundary_value)):
        raise TransitionError("transition_model_source_lineage_history_boundary_invalid")
    selected_ids = list(record_ids)
    selected_digests = list(record_digests)
    if (any(not isinstance(record_id, str) or not record_id for record_id in selected_ids)
            or len(set(selected_ids)) != len(selected_ids)
            or any(not isinstance(record_digest, str)
                or not record_digest.startswith("sha256:") for record_digest in selected_digests)
            or context.get("history_record_set_digest") != "sha256:" +
                _transition_context_digest({
                    "record_ids": selected_ids, "record_digests": selected_digests})):
        raise TransitionError("transition_model_source_lineage_history_boundary_invalid")
    for record_id, record_digest in zip(selected_ids, selected_digests):
        if not isinstance(record_id, str) or not record_id or record_id not in resident_records:
            raise TransitionError("transition_model_source_lineage_history_record_absent")
        if resident_records[record_id] != record_digest:
            raise TransitionError("transition_model_source_lineage_history_record_digest_mismatch")
    selected_id_set = set(selected_ids)
    omitted_ids = [record_id for record_id in actual_record_ids if record_id not in selected_id_set]
    omitted_digests = [record_digest for record_id, record_digest in zip(
        actual_record_ids, actual_record_digests) if record_id not in selected_id_set]
    return {
        "selected_history_record_ids": selected_ids,
        "selected_history_record_digests": selected_digests,
        "selected_history_record_set_digest": context.get("history_record_set_digest"),
        "selected_history_record_count": len(selected_ids),
        "omitted_history_record_count": len(omitted_ids),
        "omitted_history_record_set_digest": "sha256:" + _transition_context_digest({
            "record_ids": omitted_ids, "record_digests": omitted_digests}),
        "omission_binding_posture": "verified_exact_complement_within_complete_resident_boundary",
        "resident_initial_history_record_count": len(records),
        "resident_initial_history_boundary_digest": claimed_boundary_digest,
        "history_binding_posture": "verified_bounded_selection_within_complete_resident_boundary",
    }


def _same_transition_replacement_protocol(references: Mapping[str, Any]) -> bool:
    """Require A and B roles to bind one preregistered model-pair protocol."""
    predecessor = references.get("predecessor_a")
    successor = references.get("successor_b")
    if not isinstance(predecessor, Mapping) or not isinstance(successor, Mapping):
        return False
    protocol_id = predecessor.get("protocol_id")
    protocol_digest = predecessor.get("protocol_digest")
    return (isinstance(protocol_id, str) and bool(protocol_id)
        and isinstance(protocol_digest, str) and bool(protocol_digest)
        and successor.get("protocol_id") == protocol_id
        and successor.get("protocol_digest") == protocol_digest)


def _compose_live_resident_transition(*, config_path: str, installation_handle: Any,
        kernel: Any, slot: ResidentCognitiveServingSlot, gate: ResidentCognitionQuiescenceGate,
        developmental_owner: ResidentDevelopmentalCognitionOwner | None = None,
        runtime_surfaces: RuntimeMaintenanceSurfaces | None = None,
        allow_synthetic_evidence_for_tests: bool = False,
        serving_controller_factory: Any = ResidentCognitiveModelServingController,
        clock: Any = lambda: datetime.now(timezone.utc)) -> LiveTransitionOperatorRuntime | None:
    """Compose the live ingress from the exact already-established resident objects."""
    config = LiveTransitionConfig.load(Path(config_path))
    if not config.enabled:
        return None
    if developmental_owner is None:
        if runtime_surfaces is None:
            raise TransitionError("resident_developmental_history_owner_required")
        developmental_owner = _resident_developmental_owner(runtime_surfaces)
    if config.installation_identity != installation_handle.identity.value:
        raise TransitionError("live_transition_installation_identity_mismatch")
    protocol = load_verified_protocol(installation_handle.root,
        protocol_id=config.protocol_id, protocol_digest=config.protocol_digest)
    if protocol.value.get("installation_identity") != installation_handle.identity.value:
        raise TransitionError("transition_protocol_installation_identity_mismatch")
    source_lineage: dict[str, dict[str, Any]] = {}
    if not allow_synthetic_evidence_for_tests:
        artifact_root = getattr(getattr(developmental_owner, "config", None),
            "model_replacement_artifact_root", None)
        source_lineage = _verify_live_resident_transition_source_lineage(protocol, artifact_root)
    if config.journal_identity != resident_transition_journal_identity(protocol):
        raise TransitionError("transition_journal_custody_identity_mismatch")
    current = verify_current_activation(installation_handle,
        allow_synthetic_evidence_for_tests=allow_synthetic_evidence_for_tests)
    session = slot.current_controller.current_session()
    if session is None:
        raise TransitionError("hardened_resident_serving_required")
    observed_identity = session.binding.get("observed_loaded_model_identity")
    if observed_identity != protocol.value.get("predecessor_a"):
        raise TransitionError("transition_protocol_predecessor_identity_mismatch")
    initial = protocol.value.get("initial_activation", {})
    active = current["active_state"]
    if (initial.get("state_semantic_digest") != active.get("state_semantic_digest")
            or initial.get("generation") != active.get("generation")):
        raise TransitionError("transition_protocol_initial_activation_mismatch")

    def boundary() -> Mapping[str, Any]:
        verified = verify_current_activation(installation_handle,
            allow_synthetic_evidence_for_tests=allow_synthetic_evidence_for_tests)
        current_session = slot.current_controller.current_session()
        activation_history = verified.get("activation_history")
        if not isinstance(activation_history, (tuple, list)) or not activation_history:
            raise TransitionError("transition_activation_history_unavailable")
        activation = {**dict(verified["active_state"]),
            "receipt_id": verified["activation_receipt"]["receipt_id"],
            "receipt_semantic_digest": verified["activation_receipt"]["receipt_semantic_digest"],
            "activation_history_digest": semantic_digest({"activation_history": list(activation_history)}),
            "commissioning_active_model_identity": dict(verified["commissioning_active_model_identity"])}
        return cast(Mapping[str, Any], developmental_history_boundary(writeback=developmental_owner.writeback,
            composition_state_path=developmental_owner.state_path,
            activation=activation, session=current_session.to_dict() if current_session is not None else None))

    journal = TransitionJournal(installation_handle.root / RESIDENT_TRANSITION_JOURNAL_CUSTODY)
    if not journal.entries() and dict(boundary()) != dict(protocol.value.get("initial_history_boundary", {})):
        raise TransitionError("transition_protocol_initial_history_boundary_mismatch")
    operations = ResidentCognitiveTransitionStageOperations(
        installation_handle=installation_handle, control_plane_kernel=kernel,
        protocol=protocol, journal=journal, gate=gate, slot=slot,
        serving_controller_factory=serving_controller_factory, clock=clock,
        allow_synthetic_evidence_for_tests=allow_synthetic_evidence_for_tests,
        developmental_owner=developmental_owner)
    controller = ResidentCognitiveModelTransitionController(protocol=protocol, journal=journal,
        gate=gate, slot=slot, history_snapshot=boundary, operations=operations,
        allow_synthetic_approval_for_tests=allow_synthetic_evidence_for_tests, clock=clock)
    # Construction reconstructs journal and proves that any durable quiescence token is
    # still the exact process-local token. A restarted quiesced experiment is blocked.
    if controller.health()["status"] == "interrupted":
        raise TransitionError("transition_journal_interrupted_or_unreconstructable")
    operator_provenance_verifier = None
    if config.operator_trust_catalog_version is not None:
        from sentientos.causal_resource_principal_ed25519 import CryptographyEd25519SignatureVerifier
        from sentientos.resident_cognitive_transition_operator_authentication import TransitionOperatorProvenanceVerifier
        from sentientos.resident_cognitive_transition_operator_trust_catalog import (
            ReadOnlyTransitionOperatorTrustCatalog,
        )

        try:
            trust_catalog = ReadOnlyTransitionOperatorTrustCatalog.load(
                installation_handle.root / RESIDENT_TRANSITION_OPERATOR_TRUST_CATALOG_CUSTODY,
                expected_catalog_version=config.operator_trust_catalog_version,
                expected_catalog_digest=str(config.operator_trust_catalog_digest),
            )
            operator_provenance_verifier = TransitionOperatorProvenanceVerifier(
                trust_store=trust_catalog,
                signature_verifier=CryptographyEd25519SignatureVerifier(),
            )
        except Exception as exc:
            raise TransitionError("transition_operator_trust_catalog_unavailable") from exc
    return LiveTransitionOperatorRuntime(config=config,
        installation_root=installation_handle.root, controller=controller, slot=slot, gate=gate,
        operator_provenance_verifier=operator_provenance_verifier,
        clock=clock, source_lineage_bindings=source_lineage)


def _run_maintenance_tick(
    *,
    kernel: Any,
    runtime_surfaces: RuntimeMaintenanceSurfaces,
    contract_sentinel: ContractSentinel,
    forge_daemon: ForgeDaemon,
    merge_train: ForgeMergeTrain,
) -> None:
    LOGGER.debug("SentientOS daemon tick")
    phase_before = getattr(kernel, "phase", LifecyclePhase.RUNTIME)
    tick_id = datetime.now(timezone.utc).isoformat()
    current_surface = "maintenance_start"
    current_correlation_id = f"{tick_id}:{current_surface}"

    try:
        kernel.set_phase(LifecyclePhase.MAINTENANCE, actor="sentientosd")
        feedback = runtime_surfaces.governance_feedback()
        current_surface = "identify_improvement_signals"
        current_correlation_id = f"{tick_id}:identify_improvement_signals"
        identify = getattr(runtime_surfaces, "identify_improvement_signals", None)
        identify_allowed = True
        if callable(identify):
            decision, _identify_result = kernel.admit_and_execute(
                ControlActionRequest(
                    action_kind="identify_improvement_signals",
                    authority_class=AuthorityClass.PROPOSAL_EVALUATION,
                    actor="sentientosd",
                    target_subsystem="governed_improvement_signal_plane",
                    requested_phase=LifecyclePhase.MAINTENANCE,
                    metadata={"correlation_id": current_correlation_id},
                ),
                execute=identify,
            )
            identify_allowed = bool(getattr(decision, "allowed", False))
        if not identify_allowed:
            runtime_surfaces._identify_admitted = False
            runtime_surfaces._feedback["surfaces"]["governed_improvement_signal_plane"] = {"status": "degraded", "blocked_by_admission": True}
            _record_maintenance_degradation(
                kernel=kernel,
                signal={
                    "event": "runtime_maintenance_degradation",
                    "tick_id": tick_id,
                    "surface": current_surface,
                    "correlation_id": current_correlation_id,
                    "reason": "identify_improvement_signals_not_admitted",
                    "phase_before": str(getattr(phase_before, "value", phase_before)),
                },
            )
            safe_phase = phase_before if isinstance(phase_before, LifecyclePhase) else LifecyclePhase.RUNTIME
            if safe_phase == LifecyclePhase.MAINTENANCE:
                safe_phase = LifecyclePhase.RUNTIME
            kernel.set_phase(safe_phase, actor="sentientosd")
            return
        if identify_allowed:
            feedback = runtime_surfaces.governance_feedback()
            current_surface = "expand"
            current_correlation_id = f"{tick_id}:expand"
            kernel.admit_and_execute(
                ControlActionRequest(
                    action_kind="expand",
                    authority_class=AuthorityClass.PROPOSAL_EVALUATION,
                    actor="sentientosd",
                    target_subsystem="genesis_forge",
                    requested_phase=LifecyclePhase.MAINTENANCE,
                    startup_symbol="GenesisForge",
                    metadata={"runtime_feedback": feedback, "correlation_id": current_correlation_id},
                ),
                execute=runtime_surfaces.expand,
            )
            feedback = runtime_surfaces.governance_feedback()
            current_surface = "cycle"
            current_correlation_id = f"{tick_id}:cycle"
            kernel.admit_and_execute(
                ControlActionRequest(
                    action_kind="cycle",
                    authority_class=AuthorityClass.SPEC_AMENDMENT,
                    actor="sentientosd",
                    target_subsystem="spec_amender",
                    requested_phase=LifecyclePhase.MAINTENANCE,
                    startup_symbol="SpecAmender",
                    metadata={"runtime_feedback": feedback, "correlation_id": current_correlation_id},
                ),
                execute=runtime_surfaces.cycle,
            )
            feedback = runtime_surfaces.governance_feedback()
            current_surface = "guard"
            current_correlation_id = f"{tick_id}:guard"
            kernel.admit_and_execute(
                ControlActionRequest(
                    action_kind="guard",
                    authority_class=AuthorityClass.PROPOSAL_EVALUATION,
                    actor="sentientosd",
                    target_subsystem="integrity_daemon",
                    requested_phase=LifecyclePhase.MAINTENANCE,
                    startup_symbol="IntegrityDaemon",
                    metadata={"runtime_feedback": feedback, "correlation_id": current_correlation_id},
                ),
                execute=runtime_surfaces.guard,
            )
        feedback = runtime_surfaces.governance_feedback()
        current_surface = "monitor"
        current_correlation_id = f"{tick_id}:monitor"
        kernel.admit_and_execute(
            ControlActionRequest(
                action_kind="monitor",
                authority_class=AuthorityClass.REPAIR,
                actor="sentientosd",
                target_subsystem="codex_healer",
                requested_phase=LifecyclePhase.MAINTENANCE,
                startup_symbol="CodexHealer",
                metadata={"runtime_feedback": feedback, "correlation_id": current_correlation_id},
            ),
            execute=runtime_surfaces.monitor,
        )
        # Sentinel runs after integrity guard so contract artifacts are trustworthy, before forge daemon so queued repairs execute same tick.
        if os.getenv("SENTIENTOS_SENTINEL_ENABLED", "0") == "1":
            current_surface = "sentinel_tick"
            current_correlation_id = f"{tick_id}:sentinel_tick"
            contract_sentinel.tick()
        feedback = runtime_surfaces.governance_feedback()
        current_surface = "forge_tick"
        current_correlation_id = f"{tick_id}:forge_tick"
        kernel.admit_and_execute(
            ControlActionRequest(
                action_kind="forge_tick",
                authority_class=AuthorityClass.REPAIR,
                actor="sentientosd",
                target_subsystem="forge_daemon",
                requested_phase=LifecyclePhase.MAINTENANCE,
                metadata={"runtime_feedback": feedback, "correlation_id": current_correlation_id},
            ),
            execute=forge_daemon.run_tick,
        )
        feedback = runtime_surfaces.governance_feedback()
        current_surface = "merge_tick"
        current_correlation_id = f"{tick_id}:merge_tick"
        kernel.admit_and_execute(
            ControlActionRequest(
                action_kind="merge_tick",
                authority_class=AuthorityClass.REPAIR,
                actor="sentientosd",
                target_subsystem="forge_merge_train",
                requested_phase=LifecyclePhase.MAINTENANCE,
                metadata={"runtime_feedback": feedback, "correlation_id": current_correlation_id},
            ),
            execute=merge_train.tick,
        )
        current_surface = "host_resource_observation_runtime"
        current_correlation_id = f"{tick_id}:host_resource_observation_runtime"
        run_host_resource = getattr(runtime_surfaces, "run_host_resource_observation_runtime", None)
        if callable(run_host_resource):
            run_host_resource(tick_id=tick_id)
        current_surface = "host_privilege_review_rehearsal_runtime"
        current_correlation_id = f"{tick_id}:host_privilege_review_rehearsal_runtime"
        run_privilege_review = getattr(runtime_surfaces, "run_host_privilege_review_rehearsal_runtime", None)
        if callable(run_privilege_review):
            run_privilege_review(tick_id=tick_id)
        current_surface = "host_execution_readiness_authorization_review_runtime"
        current_correlation_id = f"{tick_id}:host_execution_readiness_authorization_review_runtime"
        run_execution_readiness = getattr(runtime_surfaces, "run_host_execution_readiness_authorization_review_runtime", None)
        if callable(run_execution_readiness):
            run_execution_readiness(tick_id=tick_id)
        current_surface = "host_controlled_authorization_safety_runtime"
        current_correlation_id = f"{tick_id}:host_controlled_authorization_safety_runtime"
        run_controlled_authorization = getattr(runtime_surfaces, "run_host_controlled_authorization_safety_runtime", None)
        if callable(run_controlled_authorization):
            run_controlled_authorization(tick_id=tick_id)
        current_surface = "host_live_grant_readiness_runtime"
        current_correlation_id = f"{tick_id}:host_live_grant_readiness_runtime"
        run_live_grant_readiness = getattr(runtime_surfaces, "run_host_live_grant_readiness_runtime", None)
        if callable(run_live_grant_readiness):
            run_live_grant_readiness(tick_id=tick_id)
        current_surface = "world_state_evidence_board"
        current_correlation_id = f"{tick_id}:world_state_evidence_board"
        build_board = getattr(runtime_surfaces, "build_world_state_board", None)
        if callable(build_board):
            build_board(tick_id=tick_id)
        current_surface = "resident_developmental_cognition_then_transition_operator"
        current_correlation_id = f"{tick_id}:resident_developmental_cognition_then_transition_operator"
        _run_resident_cognition_and_transition(runtime_surfaces, tick_id=tick_id)
        # Temporal firewall: cognition can inspect only custody that existed before
        # this tick.  Current World-State reconciliation is deliberately later.
        current_surface = "resident_epistemic_development"
        current_correlation_id = f"{tick_id}:resident_epistemic_development"
        develop_epistemics = getattr(runtime_surfaces, "run_epistemic_development", None)
        if callable(develop_epistemics):
            develop_epistemics(tick_id=tick_id)
        current_surface = "canonical_goal_planning"
        current_correlation_id = f"{tick_id}:canonical_goal_planning"
        if os.environ.get("SENTIENTOS_CANONICAL_GOAL_PLANNING_ENABLE", "0") == "1":
            plan_goals = getattr(runtime_surfaces, "run_canonical_goal_planning", None)
            if callable(plan_goals):
                plan_goals(tick_id=tick_id)
        current_surface = "longitudinal_self_model"
        current_correlation_id = f"{tick_id}:longitudinal_self_model"
        reconcile_self_model = getattr(runtime_surfaces, "reconcile_longitudinal_self_model", None)
        if callable(reconcile_self_model):
            reconcile_self_model(tick_id=tick_id)
        kernel.set_phase(LifecyclePhase.RUNTIME, actor="sentientosd")

        current_surface = "repository_mutation_handoff"
        current_correlation_id = f"{tick_id}:repository_mutation_handoff"
        plan = runtime_surfaces.next_repository_mutation_handoff() if identify_allowed else None
        if plan:
            LOGGER.info("Codex amendment ready for repository mutation handoff review: %s", plan.message)
            runtime_surfaces.emit_repository_mutation_handoff(plan)
        current_surface = "causal_introspection"
        current_correlation_id = f"{tick_id}:causal_introspection"
        capture_introspection = getattr(runtime_surfaces, "capture_causal_introspection", None)
        if callable(capture_introspection):
            capture_introspection(tick_id=tick_id)
    except Exception as exc:
        signal = _maintenance_degradation_signal(
            tick_id=tick_id,
            surface=current_surface,
            correlation_id=current_correlation_id,
            phase_before=phase_before,
            phase_at_failure=getattr(kernel, "phase", "unknown"),
            exc=exc,
        )
        _record_maintenance_degradation(kernel=kernel, signal=signal)
        safe_phase = phase_before if isinstance(phase_before, LifecyclePhase) else LifecyclePhase.RUNTIME
        if safe_phase == LifecyclePhase.MAINTENANCE:
            safe_phase = LifecyclePhase.RUNTIME
        try:
            kernel.set_phase(safe_phase, actor="sentientosd")
        except Exception:
            LOGGER.warning(
                "Failed to restore runtime phase after maintenance degradation",
                extra={"correlation_id": current_correlation_id, "surface": current_surface},
                exc_info=True,
            )
        return


def _run_resident_cognition_and_transition(runtime_surfaces: RuntimeMaintenanceSurfaces,
        *, tick_id: str) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Preserve the daemon tail order: cognition, then at most one operator request."""
    run_cognition = getattr(runtime_surfaces, "run_resident_developmental_cognition", None)
    cognition = run_cognition(tick_id=tick_id) if callable(run_cognition) else None
    process_transition = getattr(runtime_surfaces, "process_resident_cognitive_transition_request", None)
    transition = process_transition(tick_id=tick_id) if callable(process_transition) else None
    return cognition, transition


def _software_generation_current_observation(
        provenance: Mapping[str, Any] | None) -> dict[str, Any]:
    """Project only a revalidated maintenance-process generation observation.

    A launch baseline or successor artifact is not a current process observation.
    The owner rechecks process identity and clean repository source; it does not
    attest the code bytes already loaded in memory.
    """
    unavailable = {
        "running_software_generation_observed": None,
        "running_software_observation_posture": "current_process_revalidation_unavailable",
        "running_software_process_instance_id": None,
        "running_software_provenance_digest": None,
        "running_software_process_identity_scope": None,
        "running_software_generation_scope": None,
        "running_software_loaded_code_identity_posture": "unknown",
        "running_software_process_role": "maintenance_daemon",
    }
    required = (
        "represented_generation_digest", "process_instance_id", "provenance_digest",
        "process_identity_scope", "software_generation_scope",
        "loaded_code_identity_posture",
    )
    if (not isinstance(provenance, Mapping)
            or any(not isinstance(provenance.get(key), str) or not provenance.get(key)
                for key in required)
            or provenance.get("loaded_code_identity_posture") != "not_independently_attested"):
        return unavailable
    return {
        "running_software_generation_observed": provenance["represented_generation_digest"],
        "running_software_observation_posture":
            "process_identity_and_repository_revalidated_loaded_code_unattested",
        "running_software_process_instance_id": provenance["process_instance_id"],
        "running_software_provenance_digest": provenance["provenance_digest"],
        "running_software_process_identity_scope": provenance["process_identity_scope"],
        "running_software_generation_scope": provenance["software_generation_scope"],
        "running_software_loaded_code_identity_posture":
            provenance["loaded_code_identity_posture"],
        "running_software_process_role": "maintenance_daemon",
    }


def _compose_causal_introspection(
        runtime_surfaces: RuntimeMaintenanceSurfaces,
        *, resident_serving_controller: ResidentCognitiveModelServingController | None,
        config: IntrospectionConfig) -> CausalIntrospectionRuntime:
    """Bind only explicitly held live owners to read-only projection adapters."""
    registrations: list[ProviderRegistration] = []
    enabled = set(config.enabled_domains)
    if "runtime_supervision" in enabled:
        def inspect_runtime() -> dict[str, Any]:
            surfaces = runtime_surfaces.governance_feedback().get("surfaces", {})
            values = list(surfaces.values()) if isinstance(surfaces, dict) else []
            return {"surface_count": len(values),
                "degraded_surface_count": sum(1 for value in values
                    if isinstance(value, dict) and value.get("status") in {"blocked", "degraded"})}
        registrations.append(ProviderRegistration("sentientosd-runtime", "runtime_supervision",
            LiveOwnerMetadataProvider(provider_id="sentientosd-runtime-supervision-v1",
                owner_id="sentientosd-runtime", owner_kind="runtime_maintenance_surfaces",
                domain="runtime_supervision", inspect=inspect_runtime,
                observation_classes={"surface_count": "count", "degraded_surface_count": "count"})))
    epistemic_owner = runtime_surfaces._epistemic_state_owner
    if "persistent_epistemics" in enabled and epistemic_owner is not None:
        def inspect_epistemics() -> dict[str, Any]:
            counts = epistemic_owner.verify()
            development_runtime = runtime_surfaces._epistemic_development_runtime
            recovery = (development_runtime.controller.recovery_status
                if development_runtime is not None else {})
            return {"proposition_count": int(counts.get("propositions", 0)),
                "state_count": int(counts.get("states", 0)),
                "evidence_binding_count": int(counts.get("bindings", 0)),
                "incomplete_admission_bound_transaction_count": int(
                    counts.get("incomplete_admission_bound_transactions", 0)),
                "mutation_recovery_status": str(recovery.get("status", "not_composed")),
                "pending_evidence_intent_count": int(recovery.get("pending_evidence_intent_count", 0)),
                "pending_state_intent_count": int(recovery.get("pending_state_intent_count", 0)),
                "pending_mutation_transaction_count": int(recovery.get("pending_transaction_count", 0))}
        registrations.append(ProviderRegistration("persistent-epistemic-state", "persistent_epistemics",
            LiveOwnerMetadataProvider(provider_id="persistent-epistemic-state-v1",
                owner_id="persistent-epistemic-state", owner_kind="persistent_epistemic_state_owner",
                domain="persistent_epistemics", inspect=inspect_epistemics,
                observation_classes={"proposition_count": "count", "state_count": "count",
                    "evidence_binding_count": "count",
                    "incomplete_admission_bound_transaction_count": "count",
                    "mutation_recovery_status": "health",
                    "pending_evidence_intent_count": "count",
                    "pending_state_intent_count": "count",
                    "pending_mutation_transaction_count": "count"})))
    resource_observer = runtime_surfaces._resource_observation_owner
    if "causal_resources" in enabled and resource_observer is not None:
        def inspect_causal_resources() -> dict[str, Any]:
            tick_id = (runtime_surfaces._causal_introspection_tick_id
                or runtime_surfaces._world_state_snapshot_built_for_tick)
            if not isinstance(tick_id, str) or not tick_id:
                raise ValueError("resource_observation_tick_binding_missing")
            observation = runtime_surfaces._observe_resource_owner_for_tick(tick_id)
            if observation is None:
                raise ValueError("resource_observation_owner_unavailable")
            ledger_snapshot = observation.ledger.observation_snapshot()
            records = resource_consumption_world_state_records(
                ledger=observation.ledger,
                invocation_receipts=observation.invocation_receipts,
                verified_predecessor_invocation_receipts=(
                    observation.predecessor_invocation_receipts),
                source_identity={"installation_identity": observation.installation_identity,
                    "provisioning_id": observation.provisioning_id,
                    "manifest_digest": observation.manifest_digest},
                verified_chat_process_generation_attributions=(
                    observation.chat_process_generation_attributions),
                verified_chat_process_recovery_transitions=(
                    observation.chat_process_recovery_transitions),
                verified_chat_process_runtime_observation=(
                    observation.chat_process_runtime_observation),
                verified_serving_operation_attempts=(
                    observation.serving_operation_attempts),
                verified_serving_operation_history=(
                    observation.serving_operation_history),
                verified_inference_admission_decisions=(
                    observation.verified_inference_admission_decisions),
                verified_resource_release_receipts=(
                    observation.verified_resource_release_receipts),
                verified_preemption_invocation_receipts=(
                    observation.verified_preemption_invocation_receipts),
                verified_game_resource_recovery_holds=(
                    observation.game_resource_recovery_holds),
                game_resource_recovery_posture=(
                    observation.game_resource_recovery_posture))
            resource_record = next((item for item in records
                if item.get("subject_kind") == "causal_resource_consumption"), None)
            if not isinstance(resource_record, Mapping) or not isinstance(resource_record.get("payload"), Mapping):
                raise ValueError("causal_resource_projection_shape_invalid")
            payload = resource_record["payload"]
            receipt_values = payload.get("consumption_receipts", ())
            latest_consumption_event_at = next((item.get("observed_at")
                for item in reversed(tuple(receipt_values))
                if isinstance(item, Mapping) and isinstance(item.get("observed_at"), str)), None)
            allocation_projection = _bounded_resource_allocation_identity_projection(
                ledger_snapshot["allocations"], limit=64)
            return {"installation_identity": observation.installation_identity,
                "provisioning_id": observation.provisioning_id,
                "manifest_digest": observation.manifest_digest,
                "ledger_digest": str(payload.get("ledger_digest", "")),
                **allocation_projection,
                "attempt_ids": tuple(str(item.get("attempt_id", ""))
                    for item in ledger_snapshot["attempts"][-64:] if isinstance(item, Mapping)),
                "retained_historical_consumption_receipt_digests": tuple(str(item.get("receipt_digest", ""))
                    for item in receipt_values[-64:] if isinstance(item, Mapping)),
                "retained_invocation_receipt_digests": tuple(str(item.get("receipt_digest", ""))
                    for item in observation.invocation_receipts[-64:]),
                "attempt_count": len(ledger_snapshot["attempts"]),
                "retained_historical_consumption_receipt_count": len(receipt_values),
                "latest_consumption_event_at": latest_consumption_event_at,
                "retained_invocation_receipt_count": len(observation.invocation_receipts),
                "incomplete_attempt_count": int(payload.get("incomplete_attempt_count",
                    len(payload.get("incomplete_attempt_ids", ())))),
                "lineage_finding_count": int(payload.get("lineage_finding_count",
                    len(payload.get("lineage_findings", ())))),
                "lineage_posture": str(payload.get("lineage_posture", "unknown")),
                "recovery_posture": str(payload.get("recovery_posture", "unknown")),
                "game_resource_recovery_posture": str(payload.get(
                    "game_resource_recovery_posture", "unknown")),
                "game_resource_recovery_release_linkage_posture": str(payload.get(
                    "game_resource_recovery_release_linkage_posture", "unknown")),
                "game_resource_recovery_hold_count": int(payload.get(
                    "game_resource_recovery_hold_count", 0)),
                "pending_game_resource_recovery_hold_count": sum(
                    item.get("clearance") is None for item in
                    observation.game_resource_recovery_holds),
                "invocation_receipt_posture": observation.invocation_receipt_posture,
                "chat_process_generation_posture": observation.chat_process_generation_posture,
                "verified_chat_process_generation_attribution_count": len(
                    observation.chat_process_generation_attributions),
                "identity_retention_posture": ("complete"
                    if allocation_projection["allocation_retention_posture"] == "complete"
                    and len(ledger_snapshot["attempts"]) <= 64
                    and len(receipt_values) <= 64 and len(observation.invocation_receipts) <= 64
                    else "bounded_tail_incomplete"),
                "read_only": True, "effect_authority": False}
        registrations.append(ProviderRegistration("governed-resource-observer", "causal_resources",
            LiveOwnerMetadataProvider(provider_id="governed-resource-observer-v1",
                owner_id="governed-resource-observer", owner_kind="production_chat_resource_observation_owner",
                domain="causal_resources", inspect=inspect_causal_resources,
                observation_classes={"installation_identity": "identity", "provisioning_id": "identity",
                    "manifest_digest": "lineage", "ledger_digest": "lineage",
                    "allocation_digests": "resource_attribution", "allocation_count": "count",
                    "omitted_allocation_count": "count",
                    "last_omitted_allocation_digest": "lineage",
                    "first_retained_allocation_digest": "lineage",
                    "allocation_retention_posture": "lifecycle",
                    "attempt_ids": "resource_attribution",
                    "retained_historical_consumption_receipt_digests": "resource_attribution",
                    "retained_invocation_receipt_digests": "resource_attribution",
                    "attempt_count": "count", "retained_historical_consumption_receipt_count": "count",
                    "latest_consumption_event_at": "lifecycle",
                    "retained_invocation_receipt_count": "count", "incomplete_attempt_count": "count",
                    "lineage_finding_count": "count", "lineage_posture": "lineage",
                    "recovery_posture": "lifecycle", "invocation_receipt_posture": "health",
                    "game_resource_recovery_posture": "lifecycle",
                    "game_resource_recovery_release_linkage_posture": "lineage",
                    "game_resource_recovery_hold_count": "count",
                    "pending_game_resource_recovery_hold_count": "count",
                    "chat_process_generation_posture": "lifecycle",
                    "verified_chat_process_generation_attribution_count": "count",
                    "identity_retention_posture": "lifecycle",
                    "read_only": "currentness", "effect_authority": "authority_evidence"})))
    longitudinal_owner = runtime_surfaces._longitudinal_self_model_owner
    if "longitudinal_self_model" in enabled and longitudinal_owner is not None:
        def inspect_longitudinal() -> dict[str, Any]:
            history = longitudinal_owner.history()
            latest = history[-1] if history else None
            return {"reconciliation_count": len(history),
                "latest_generation": latest.generation if latest is not None else 0,
                "latest_reconciliation_id": latest.reconciliation_id if latest is not None else None}
        registrations.append(ProviderRegistration("longitudinal-self-model", "longitudinal_self_model",
            LiveOwnerMetadataProvider(provider_id="longitudinal-self-model-v1",
                owner_id="longitudinal-self-model", owner_kind="longitudinal_self_model_owner",
                domain="longitudinal_self_model", inspect=inspect_longitudinal,
                observation_classes={"reconciliation_count": "count", "latest_generation": "lifecycle",
                    "latest_reconciliation_id": "identity"})))
    developmental_owner = runtime_surfaces._resident_developmental_owner
    if isinstance(developmental_owner, QuiescedDevelopmentalCognitionOwner):
        developmental_owner = developmental_owner._owner
    if "developmental_history" in enabled and developmental_owner is not None:
        def inspect_developmental_history() -> dict[str, Any]:
            completed_pairs = developmental_owner.writeback.inspect_completed_records()
            if not completed_pairs:
                return {"record_count": 0, "latest_record_id": None,
                    "latest_record_digest": None, "latest_candidate_id": None,
                    "latest_model_id": None, "latest_model_artifact_digest": None,
                    "latest_snapshot_digest": None, "selected_fact_count": 0,
                    "verified_provenance_manifest_digests": [],
                    "latest_writeback_receipt_id": None,
                    "latest_writeback_receipt_digest": None,
                    "writeback_pair_verification_posture": "verified_empty"}
            def record_order(record: Any) -> tuple[float, str]:
                try:
                    created = datetime.fromisoformat(record.created_at.replace("Z", "+00:00"))
                    if created.tzinfo is None:
                        raise ValueError("naive")
                except (AttributeError, TypeError, ValueError) as exc:
                    raise ValueError("developmental_history_timestamp_invalid") from exc
                return created.astimezone(timezone.utc).timestamp(), record.record_id
            latest, latest_receipt = max(completed_pairs,
                key=lambda pair: record_order(pair[0]))
            candidate = latest.candidate
            selected_facts = candidate.get("selected_facts", ())
            provenance_digests: set[str] = set()
            for fact in selected_facts if isinstance(selected_facts, (list, tuple)) else ():
                if not isinstance(fact, Mapping) or not isinstance(fact.get("payload"), Mapping):
                    continue
                payload = fact["payload"]
                for key in ("proposed_successor_model_development_provenance",
                            "predecessor_model_development_provenance", "model_development_provenance"):
                    binding = payload.get(key)
                    if (isinstance(binding, Mapping)
                            and binding.get("posture") == "verified_source_bound_claim_manifest"
                            and isinstance(binding.get("provenance_manifest_digest"), str)):
                        provenance_digests.add(str(binding["provenance_manifest_digest"]))
            return {"record_count": len(completed_pairs), "latest_record_id": latest.record_id,
                "latest_record_digest": latest.record_digest,
                "latest_candidate_id": candidate.get("candidate_id"),
                "latest_model_id": candidate.get("model_id"),
                "latest_model_artifact_digest": candidate.get("model_artifact_digest"),
                "latest_snapshot_digest": candidate.get("snapshot_digest"),
                "selected_fact_count": len(candidate.get("selected_fact_ids", ())),
                "verified_provenance_manifest_digests": sorted(provenance_digests)[:16],
                "latest_writeback_receipt_id": latest_receipt.receipt_id,
                "latest_writeback_receipt_digest": latest_receipt.receipt_digest,
                "writeback_pair_verification_posture": "verified_nonempty"}
        registrations.append(ProviderRegistration("resident-developmental-history", "developmental_history",
            LiveOwnerMetadataProvider(provider_id="resident-developmental-history-v1",
                owner_id="resident-developmental-history", owner_kind="resident_developmental_history_store",
                domain="developmental_history", inspect=inspect_developmental_history,
                observation_classes={"record_count": "count", "latest_record_id": "identity",
                    "latest_record_digest": "lineage", "latest_candidate_id": "identity",
                    "latest_model_id": "identity", "latest_model_artifact_digest": "lineage",
                    "latest_snapshot_digest": "identity", "selected_fact_count": "count",
                    "verified_provenance_manifest_digests": "lineage",
                    "latest_writeback_receipt_id": "identity",
                    "latest_writeback_receipt_digest": "lineage",
                    "writeback_pair_verification_posture": "health"})))
    if "model_serving" in enabled and resident_serving_controller is not None:
        def inspect_serving() -> dict[str, Any]:
            health = resident_serving_controller.health()
            # Introspection is observational: current_session() may invalidate,
            # unload, and publish a receipt when the session has gone stale.
            session = resident_serving_controller.observed_current_session()
            return {"serving_status": str(health.get("status", "unknown")),
                "session_present": session is not None,
                "session_id": session.session_id if session is not None else None}
        registrations.append(ProviderRegistration("resident-cognitive-model-serving", "model_serving",
            LiveOwnerMetadataProvider(provider_id="resident-cognitive-model-serving-v1",
                owner_id="resident-cognitive-model-serving", owner_kind="resident_cognitive_model_serving_controller",
                domain="model_serving", inspect=inspect_serving,
                observation_classes={"serving_status": "health", "session_present": "currentness",
                    "session_id": "identity"})))
    transition_runtime = runtime_surfaces._resident_transition_runtime
    transition_controller = getattr(transition_runtime, "controller", None) if transition_runtime is not None else None
    transition_custody = runtime_surfaces._resident_transition_custody
    transition_protocol = (getattr(transition_controller, "protocol", None) if transition_controller is not None
                           else transition_custody[0] if transition_custody is not None else None)
    transition_journal = (getattr(transition_controller, "journal", None) if transition_controller is not None
                          else transition_custody[1] if transition_custody is not None else None)
    if "model_succession" in enabled and transition_protocol is not None and transition_journal is not None:
        def inspect_model_succession() -> dict[str, Any]:
            protocol = transition_protocol
            entries = transition_journal.entries()
            protocol_value = protocol.value
            if transition_controller is not None and transition_runtime is not None:
                health = transition_controller.health()
                status = transition_runtime.status()
            else:
                unresolved = next((entry for entry in reversed(entries)
                    if entry.get("status") in {"attempted", "effected", "failed", "interrupted"}), None)
                evidence = unresolved.get("evidence", {}) if isinstance(unresolved, Mapping) else {}
                health = {"status": "runtime_composition_blocked", "phase": "unknown",
                    "outstanding_stage": (evidence.get("attempted_stage") or evidence.get("failed_stage")
                        or evidence.get("interrupted_stage")), "replay_forbidden": unresolved is not None}
                serving = getattr(runtime_surfaces._resident_cognitive_invoker, "current_controller", None)
                session = serving.observed_current_session() if serving is not None else None
                identity = session.binding.get("observed_loaded_model_identity") if session is not None else None
                status = {"resident_model_identity": dict(identity) if isinstance(identity, Mapping) else identity,
                    "resident_serving_session_id": session.session_id if session is not None else None}
            provenance = runtime_surfaces._resident_model_provenance_bindings(protocol_value)
            predecessor_provenance = provenance.get("predecessor_a", {})
            successor_provenance = provenance.get("successor_b", {})
            running_identity = status.get("resident_model_identity")
            running_provenance = next((value for role, value in provenance.items()
                if value.get("identity_binding_verified") is True
                and isinstance(protocol_value.get(role), Mapping)
                and isinstance(running_identity, Mapping)
                and dict(protocol_value[role]) == dict(running_identity)), {})
            return {"transition_id": protocol_value.get("transition_id"),
                "protocol_digest": protocol_value.get("protocol_digest"),
                "journal_head_digest": entries[-1].get("entry_digest") if entries else "GENESIS",
                "recovery_status": health.get("status"), "current_phase": health.get("phase"),
                "replay_forbidden": health.get("replay_forbidden", True),
                "predecessor_model_identity": protocol_value.get("predecessor_a"),
                "proposed_successor_model_identity": protocol_value.get("successor_b"),
                "predecessor_model_provenance_posture": predecessor_provenance.get("posture", "unknown"),
                "predecessor_model_provenance_manifest_digest": predecessor_provenance.get("provenance_manifest_digest"),
                "successor_model_provenance_posture": successor_provenance.get("posture", "unknown"),
                "successor_model_provenance_manifest_digest": successor_provenance.get("provenance_manifest_digest"),
                "running_model_provenance_posture": running_provenance.get("posture",
                    "unavailable_no_exact_running_identity_binding"),
                "running_model_provenance_manifest_digest": running_provenance.get("provenance_manifest_digest"),
                "running_model_identity_observed": status.get("resident_model_identity")}
        registrations.append(ProviderRegistration("resident-model-succession", "model_succession",
            LiveOwnerMetadataProvider(provider_id="resident-model-succession-v1",
                owner_id="resident-model-succession", owner_kind="resident_model_transition_controller",
                domain="model_succession", inspect=inspect_model_succession,
                observation_classes={"transition_id": "identity", "protocol_digest": "identity",
                    "journal_head_digest": "identity", "recovery_status": "health", "current_phase": "lifecycle",
                    "replay_forbidden": "currentness", "predecessor_model_identity": "identity",
                    "proposed_successor_model_identity": "identity",
                    "predecessor_model_provenance_posture": "lineage",
                    "predecessor_model_provenance_manifest_digest": "lineage",
                    "successor_model_provenance_posture": "lineage",
                    "successor_model_provenance_manifest_digest": "lineage",
                    "running_model_provenance_posture": "lineage",
                    "running_model_provenance_manifest_digest": "lineage",
                    "running_model_identity_observed": "identity"})))
    software_controller = runtime_surfaces._resident_software_transition_controller
    software_config = (software_controller.config if software_controller is not None
                       else runtime_surfaces._resident_software_transition_config)
    if "software_succession" in enabled and software_config is not None:
        def inspect_software_succession() -> dict[str, Any]:
            from sentientos.maintenance_resident_runtime_adoption import read_transition_events
            rows = read_transition_events(software_config, limit=1)
            health = (software_controller.health() if software_controller is not None else
                runtime_surfaces.governance_feedback().get("surfaces", {}).get("maintenance_resident_runtime_adoption", {}))
            current_provenance = None
            if software_controller is not None:
                try:
                    current_provenance = software_controller.current_execution_provenance()
                except Exception:
                    # The startup baseline is historical if this point check fails.
                    current_provenance = None
            running = _software_generation_current_observation(current_provenance)
            last = rows[-1] if rows else {}
            return {"transition_id": last.get("transition_id"),
                "journal_head_digest": last.get("event_digest", "GENESIS"),
                "transition_phase": last.get("phase", "none"),
                "recovery_status": health.get("status"),
                "predecessor_generation_digest": last.get("predecessor_generation_digest"),
                "successor_generation_digest": last.get("successor_generation_digest"),
                **running}
        registrations.append(ProviderRegistration("resident-software-succession", "software_succession",
            LiveOwnerMetadataProvider(provider_id="resident-software-succession-v1",
                owner_id="resident-software-succession", owner_kind="resident_software_generation_adoption_controller",
                domain="software_succession", inspect=inspect_software_succession,
                observation_classes={"transition_id": "identity", "journal_head_digest": "identity",
                    "transition_phase": "lifecycle", "recovery_status": "health",
                    "predecessor_generation_digest": "lineage",
                    "successor_generation_digest": "lineage",
                    "running_software_generation_observed": "lineage",
                    "running_software_observation_posture": "currentness",
                    "running_software_process_instance_id": "identity",
                    "running_software_provenance_digest": "identity",
                    "running_software_process_identity_scope": "lineage",
                    "running_software_generation_scope": "lineage",
                    "running_software_loaded_code_identity_posture": "boundary",
                    "running_software_process_role": "boundary"})))
    runtime = CausalIntrospectionRuntime(config, registrations)
    runtime.reconstruct()  # fail closed on malformed or tampered predecessor custody
    return runtime


async def run_loop(shutdown_event: asyncio.Event, interval_seconds: int = 60) -> None:
    """Run the autonomous Codex maintenance loop."""

    # Resolve and gate an exact initial resident before boot ceremony output,
    # owner construction, or any maintenance-capable runtime initialization.
    adoption_path = os.environ.get("SENTIENTOS_MAINTENANCE_SCHEDULER_ADOPTION_CONFIG")
    wake_adoption_path = os.environ.get("SENTIENTOS_MAINTENANCE_WAKE_ADOPTION_CONFIG")
    successor_adoption_path = os.environ.get("SENTIENTOS_MAINTENANCE_SUCCESSOR_GENERATION_ADOPTION_CONFIG")
    auto_derivation_path = os.environ.get("SENTIENTOS_MAINTENANCE_AUTHORITY_CONTINUITY_AUTO_DERIVATION_CONFIG")
    resident_path = os.environ.get("SENTIENTOS_MAINTENANCE_RESIDENT_RUNTIME_ADOPTION_CONFIG")
    resident_config: dict[str, Any] | None = None
    resident_controller = None
    resident_health: dict[str, Any] = {"status": "disabled", "read_only": True}
    if resident_path:
        try:
            resident_config = load_resident_adoption(resident_path)
            if not resident_config["enabled"]:
                if os.environ.get(RESIDENT_TRANSITION_ENV):
                    raise ValueError("disabled_resident_posture_transition_marker_present")
                custody = inspect_resident_transition_custody(resident_config)
                if custody["status"] == "incomplete_resident_transaction":
                    raise ValueError("disabled_resident_posture_incomplete_transition")
                if custody["status"] == "corrupt_or_ambiguous":
                    raise ValueError("disabled_resident_posture_custody_corrupt_or_ambiguous")
                resident_health = {"status": "disabled", "custody_status": custody["status"], "read_only": True}
            else:
                if (not successor_adoption_path or
                        Path(resident_config["successor_adoption_config_path"]).resolve() != Path(successor_adoption_path).resolve() or
                        (resident_config["automatic_continuity_config_path"] and
                         (not auto_derivation_path or Path(resident_config["automatic_continuity_config_path"]).resolve() != Path(auto_derivation_path).resolve()))):
                    raise ValueError("resident_runtime_configuration_binding_mismatch")
                resident_controller = MaintenanceResidentRuntimeAdoptionController(resident_config)
                initial_provenance = _prepare_resident_runtime_startup(resident_controller)
                await_initial_commissioning_gate(initial_provenance)
                resident_health = resident_controller.health()
        except Exception as exc:
            resident_health = {"status": "blocked", "reason": str(exc), "read_only": True}
    resident_blocked = bool(resident_path and resident_health["status"] == "blocked")
    if resident_blocked and os.environ.get(STARTUP_GATE_ENV):
        return

    emitter = EventEmitter(LOGGER)
    announcer = BootAnnouncer(emitter)
    ceremony = CeremonialScript(announcer)
    try:
        ceremony.perform()
    except BootCeremonyError:
        LOGGER.critical("Boot ceremony failed. Aborting startup.")
        raise
    first_contact = FirstContact(emitter)
    first_contact.affirm_integrity()
    first_contact.invite_conversation()
    build_boot_ceremony_link(emitter).narrate()
    model = LocalModel.autoload()
    forge_daemon = ForgeDaemon()
    merge_train = ForgeMergeTrain(repo_root=forge_daemon.repo_root)
    contract_sentinel = ContractSentinel()
    kernel = get_control_plane_kernel()
    repo_root = Path.cwd()
    authority_map = build_local_model_authority_map()
    governed_invoker = GovernedLocalModelInvoker(model=model, authority_map=authority_map, runtime_root=repo_root / "sentientos_data" / "runtime")
    genesis_advice = GenesisModelAdviceCoordinator(invoker=governed_invoker, runtime_root=repo_root / "sentientos_data" / "runtime")
    resource_observation_owner, resource_observation_configuration_status = (
        _load_resource_observation_configuration(
            os.environ.get(RESOURCE_OBSERVATION_INSTALLATION_ENV),
            os.environ.get(RESOURCE_OBSERVATION_PROVISIONING_ENV)))
    resident_serving_controller = None
    resident_serving_slot = None
    resident_serving_config = None
    resident_transition_installation_handle = None
    resident_serving_error = None
    resident_serving_path = os.environ.get(RESIDENT_SERVING_CONFIG_ENV)
    resident_transition_live_path = os.environ.get(RESIDENT_COGNITIVE_TRANSITION_LIVE_CONFIG_ENV)
    consequence_store, consequence_result_ids, consequence_chain_ids, model_replacement_store, model_replacement_run_refs, proposal_review_records, proposal_review_log_path, proposal_review_receipt_ids, fulfillment_records, fulfillment_log_path, fulfillment_receipt_ids, developmental_history_run_refs, consequence_projection_status = (
        _load_embodied_consequence_projection(os.environ.get(EMBODIED_CONSEQUENCE_PROJECTION_CONFIG_ENV)))
    consequence_projection_kwargs = {
        "embodied_consequence_store": consequence_store,
        "embodied_consequence_result_ids": consequence_result_ids,
        "embodied_consequence_chain_ids": consequence_chain_ids,
        "model_replacement_artifact_store": model_replacement_store,
        "model_replacement_run_refs": model_replacement_run_refs,
        "developmental_history_intervention_run_refs": developmental_history_run_refs,
        "embodied_proposal_review_records": proposal_review_records,
        "embodied_proposal_review_log_path": proposal_review_log_path,
        "embodied_proposal_review_receipt_ids": proposal_review_receipt_ids,
        "embodied_fulfillment_records": fulfillment_records,
        "embodied_fulfillment_log_path": fulfillment_log_path,
        "embodied_fulfillment_receipt_ids": fulfillment_receipt_ids,
        "embodied_consequence_projection_status": consequence_projection_status,
    }
    post_adoption_owner, post_adoption_campaign_ids, post_adoption_projection_status = (
        _load_post_adoption_attribution_projection(
            os.environ.get(POST_ADOPTION_ATTRIBUTION_PROJECTION_CONFIG_ENV)))
    post_adoption_projection_kwargs = {
        "post_adoption_attribution_owner": post_adoption_owner,
        "post_adoption_attribution_campaign_ids": post_adoption_campaign_ids,
        "post_adoption_attribution_projection_status": post_adoption_projection_status,
    }
    if resident_serving_path:
        try:
            resident_serving_config = load_resident_serving_config(resident_serving_path)
        except Exception as exc:
            resident_serving_error = f"{type(exc).__name__}:{exc}"
    parent_supervision_observer: ResidentParentLifecycleEvidenceReader | None = None
    parent_supervision_observation_status: dict[str, Any] = {
        "status": "disabled", "read_only": True, "effect_authority": False}
    parent_config_path = os.environ.get(PARENT_CONFIG_PATH_ENV)
    if parent_config_path:
        try:
            parent_supervision_observer = ResidentParentLifecycleEvidenceReader(
                Path(parent_config_path))
            parent_supervision_observation_status = {
                "status": "configured_pending_verification",
                "read_only": True, "effect_authority": False,
            }
        except Exception as exc:
            parent_supervision_observation_status = {
                "status": "invalid_configuration",
                "reason_code": "parent_observer_configuration_invalid",
                "failure_class": type(exc).__name__,
                "read_only": True, "effect_authority": False,
            }
    parent_observation_kwargs = {
        "parent_supervision_observer": parent_supervision_observer,
        "parent_supervision_observation_status": parent_supervision_observation_status,
    }
    runtime_surfaces = RuntimeMaintenanceSurfaces(
        repo_root,
        improvement_evidence_sources=resolve_improvement_evidence_sources(repo_root),
        governed_local_invoker=governed_invoker,
        genesis_advice_source=genesis_advice,
        resource_observation_owner=resource_observation_owner,
        resource_observation_configuration_status=resource_observation_configuration_status,
        **consequence_projection_kwargs,
        **post_adoption_projection_kwargs,
        **parent_observation_kwargs,
    )
    scheduler_owner, wake_owner, successor_owner, overlapping = _start_maintenance_daemon_owners_after_resident_decision(
        adoption_path, wake_adoption_path, successor_adoption_path,
        resident_controller if resident_path and not resident_blocked else None, resident_blocked=resident_blocked)
    auto_derivation_owner, auto_derivation_health = _start_maintenance_continuity_auto_derivation(
        None if resident_blocked else auto_derivation_path, successor_adoption_path, successor_owner, overlapping
    )
    runtime_surfaces._feedback["surfaces"]["maintenance_scheduler_daemon_adoption"] = (
        scheduler_owner.health() if scheduler_owner is not None else {"status": "disabled", "read_only": True}
    )
    runtime_surfaces._feedback["surfaces"]["maintenance_wake_daemon_adoption"] = (
        {"status": "blocked", "reason": "overlapping_maintenance_daemon_adoptions", "read_only": True}
        if overlapping else wake_owner.health() if wake_owner is not None else {"status": "disabled", "read_only": True}
    )
    runtime_surfaces._feedback["surfaces"]["maintenance_successor_generation_adoption"] = (
        {"status": "blocked", "reason": "overlapping_maintenance_daemon_adoptions", "read_only": True}
        if overlapping else ({"status": "blocked", "reason": "resident_runtime_startup_blocked", "read_only": True}
            if resident_blocked else successor_owner.health() if successor_owner is not None else {"status": "disabled", "read_only": True})
    )
    runtime_surfaces._feedback["surfaces"]["maintenance_authority_continuity_auto_derivation"] = auto_derivation_health
    runtime_surfaces._feedback["surfaces"]["maintenance_resident_runtime_adoption"] = resident_health
    kernel.set_phase(LifecyclePhase.RUNTIME, actor="sentientosd")
    if not resident_blocked and resident_serving_config is not None and resident_serving_config.enabled:
        try:
            assert resident_serving_config.installation_identity is not None
            handle = InstallationStateRegistry.system().open(
                InstallationIdentity.parse(resident_serving_config.installation_identity))
            resident_transition_installation_handle = handle
            resident_serving_controller = ResidentCognitiveModelServingController(handle, kernel, config_digest=resident_serving_config.config_digest)
            resident_serving_controller.establish(
                operation_id=str(resident_serving_config.serving_operation_id),
                expected_activation_state_digest=resident_serving_config.expected_activation_state_digest)
            resident_serving_slot = ResidentCognitiveServingSlot(resident_serving_controller)
            resident_cognition_gate = ResidentCognitionQuiescenceGate()
            candidate_surfaces: RuntimeMaintenanceSurfaces | None = None
            candidate_surfaces = RuntimeMaintenanceSurfaces(
                repo_root, improvement_evidence_sources=resolve_improvement_evidence_sources(repo_root),
                governed_local_invoker=governed_invoker, genesis_advice_source=genesis_advice,
                resource_observation_owner=resource_observation_owner,
                resource_observation_configuration_status=resource_observation_configuration_status,
                **consequence_projection_kwargs,
                **post_adoption_projection_kwargs,
                **parent_observation_kwargs,
                epistemic_state_owner=runtime_surfaces._epistemic_state_owner,
                epistemic_state_config=runtime_surfaces._epistemic_state_config,
                epistemic_state_configuration_error=runtime_surfaces._epistemic_state_configuration_error,
                epistemic_development_runtime=runtime_surfaces._epistemic_development_runtime,
                resident_cognitive_invoker=resident_serving_slot,
                resident_cognition_gate=resident_cognition_gate)
            resident_transition_runtime = None
            resident_transition_error = None
            if resident_transition_live_path:
                try:
                    resident_transition_runtime = _compose_live_resident_transition(
                        config_path=resident_transition_live_path, installation_handle=handle,
                        kernel=kernel, slot=resident_serving_slot, gate=resident_cognition_gate,
                        runtime_surfaces=candidate_surfaces)
                except Exception as exc:
                    resident_transition_error = f"{type(exc).__name__}:{exc}"
                    try:
                        candidate_surfaces._resident_transition_custody = _load_resident_transition_custody(
                            resident_transition_live_path, handle)
                    except Exception as recovery_exc:
                        candidate_surfaces._resident_transition_custody_error = type(recovery_exc).__name__
                if (resident_transition_runtime is None
                        and candidate_surfaces._resident_transition_custody is None
                        and candidate_surfaces._resident_transition_custody_error is None):
                    try:
                        candidate_surfaces._resident_transition_custody = _load_resident_transition_custody(
                            resident_transition_live_path, handle)
                    except Exception as recovery_exc:
                        candidate_surfaces._resident_transition_custody_error = type(recovery_exc).__name__
            if resident_transition_runtime is not None:
                runtime_surfaces = RuntimeMaintenanceSurfaces(
                    repo_root, improvement_evidence_sources=resolve_improvement_evidence_sources(repo_root),
                    governed_local_invoker=governed_invoker, genesis_advice_source=genesis_advice,
                    resource_observation_owner=resource_observation_owner,
                    resource_observation_configuration_status=resource_observation_configuration_status,
                    **consequence_projection_kwargs,
                    **post_adoption_projection_kwargs,
                    **parent_observation_kwargs,
                    epistemic_state_owner=candidate_surfaces._epistemic_state_owner,
                    epistemic_state_config=candidate_surfaces._epistemic_state_config,
                    epistemic_state_configuration_error=candidate_surfaces._epistemic_state_configuration_error,
                    epistemic_development_runtime=candidate_surfaces._epistemic_development_runtime,
                    resident_developmental_owner=_resident_developmental_owner(candidate_surfaces),
                    resident_cognitive_invoker=resident_serving_slot,
                    resident_cognition_gate=resident_cognition_gate,
                    resident_transition_runtime=resident_transition_runtime)
            else:
                runtime_surfaces = candidate_surfaces
            if resident_transition_runtime is not None:
                transition_controller = resident_transition_runtime.controller
                runtime_surfaces._resident_transition_custody = (
                    transition_controller.protocol, transition_controller.journal)
            runtime_surfaces._resident_transition_configuration_error = resident_transition_error
        except Exception as exc:
            resident_serving_error = f"{type(exc).__name__}:{exc}"
            if resident_serving_controller is not None:
                resident_serving_controller.close()
                resident_serving_controller = None
            # Enabled mode is deliberately unavailable; never reconstruct with legacy invoker.
            runtime_surfaces = RuntimeMaintenanceSurfaces(
                repo_root, improvement_evidence_sources=resolve_improvement_evidence_sources(repo_root),
                governed_local_invoker=None, genesis_advice_source=genesis_advice,
                resource_observation_owner=resource_observation_owner,
                resource_observation_configuration_status=resource_observation_configuration_status,
                **consequence_projection_kwargs,
                **post_adoption_projection_kwargs,
                **parent_observation_kwargs,
                epistemic_state_owner=runtime_surfaces._epistemic_state_owner,
                epistemic_state_config=runtime_surfaces._epistemic_state_config,
                epistemic_state_configuration_error=runtime_surfaces._epistemic_state_configuration_error,
                epistemic_development_runtime=runtime_surfaces._epistemic_development_runtime)
            if candidate_surfaces is not None:
                runtime_surfaces._resident_transition_custody = candidate_surfaces._resident_transition_custody
                runtime_surfaces._resident_transition_custody_error = candidate_surfaces._resident_transition_custody_error
    if (resident_transition_live_path
            and getattr(runtime_surfaces, "_resident_transition_custody", None) is None
            and getattr(runtime_surfaces, "_resident_transition_custody_error", None) is None):
        try:
            runtime_surfaces._resident_transition_custody = _load_resident_transition_custody(
                resident_transition_live_path)
        except Exception as recovery_exc:
            runtime_surfaces._resident_transition_custody_error = type(recovery_exc).__name__
    if resident_serving_error is not None:
        runtime_surfaces._resident_developmental_configuration_error = resident_serving_error
    if resident_transition_live_path and resident_serving_controller is None:
        runtime_surfaces._resident_transition_configuration_error = (
            runtime_surfaces._resident_transition_configuration_error
            or "hardened_resident_serving_required")
    if getattr(runtime_surfaces, "_resident_transition_configuration_error", None) is not None:
        runtime_surfaces.block_resident_cognition_for_transition_recovery(
            runtime_surfaces._resident_transition_configuration_error)
    else:
        recovery_journal = None
        custody = getattr(runtime_surfaces, "_resident_transition_custody", None)
        if custody is not None:
            recovery_journal = custody[1]
        elif resident_transition_installation_handle is not None:
            recovery_journal = TransitionJournal(
                resident_transition_installation_handle.root / RESIDENT_TRANSITION_JOURNAL_CUSTODY)
        if recovery_journal is not None:
            recovery_reason = _resident_transition_recovery_quarantine_reason(
                recovery_journal,
                transition_runtime_available=getattr(runtime_surfaces, "_resident_transition_runtime", None) is not None)
            if recovery_reason is not None:
                runtime_surfaces.block_resident_cognition_for_transition_recovery(recovery_reason)
    # Explicit owner injection: World-State reads the already configured
    # software-transition journal and the startup provenance captured by this
    # controller. It does not discover generation custody from the filesystem.
    runtime_surfaces._resident_software_transition_controller = resident_controller
    runtime_surfaces._resident_software_transition_config = resident_config
    try:
        introspection_config = load_causal_introspection_config()
        if introspection_config is not None and introspection_config.enabled:
            runtime_surfaces._causal_introspection_runtime = _compose_causal_introspection(
                runtime_surfaces, resident_serving_controller=resident_serving_controller,
                config=introspection_config)
        elif introspection_config is not None:
            runtime_surfaces._feedback["surfaces"]["causal_introspection"] = {
                "status": "disabled", "authority": False, "current_truth": False}
    except Exception as exc:
        runtime_surfaces._causal_introspection_runtime = None
        runtime_surfaces._feedback["surfaces"]["causal_introspection"] = {
            "status": "blocked", "reason": f"{type(exc).__name__}:{exc}",
            "authority": False, "current_truth": False}
    LOGGER.info("SentientOS daemon initialised with %s", model.describe())

    try:
        while not shutdown_event.is_set():
            if resident_blocked:
                # Preserve a verified read-only recovery snapshot before this
                # image stops. No cognition, transition retry, or effector runs.
                with suppress(Exception):
                    runtime_surfaces.build_world_state_board(
                        tick_id=datetime.now(timezone.utc).isoformat())
                shutdown_event.set()
                continue
            if scheduler_owner is not None:
                runtime_surfaces._feedback["surfaces"]["maintenance_scheduler_daemon_adoption"] = scheduler_owner.health()
            if wake_owner is not None:
                runtime_surfaces._feedback["surfaces"]["maintenance_wake_daemon_adoption"] = wake_owner.health()
            if successor_owner is not None:
                runtime_surfaces._feedback["surfaces"]["maintenance_successor_generation_adoption"] = successor_owner.health()
            if auto_derivation_owner is not None:
                runtime_surfaces._feedback["surfaces"]["maintenance_authority_continuity_auto_derivation"] = auto_derivation_owner.health()
            if resident_controller is not None and successor_owner is not None:
                try:
                    transition = _drive_resident_runtime_transition(
                        resident_controller, successor_owner, auto_derivation_owner
                    )
                    if transition is not None:
                        # A real execve cannot return.  Returning is permitted only
                        # for the narrow injected boundary used by behavioral proof.
                        resident_health = resident_controller.health()
                        runtime_surfaces._feedback["surfaces"]["maintenance_resident_runtime_adoption"] = resident_health
                        continue
                except Exception as exc:
                    resident_health = {"status": "blocked", "reason": str(exc), "terminal": True, "read_only": True}
                    runtime_surfaces._feedback["surfaces"]["maintenance_resident_runtime_adoption"] = resident_health
                    shutdown_event.set()
                    continue
            _run_maintenance_tick(
                kernel=kernel,
                runtime_surfaces=runtime_surfaces,
                contract_sentinel=contract_sentinel,
                forge_daemon=forge_daemon,
                merge_train=merge_train,
            )

            try:
                await asyncio.wait_for(shutdown_event.wait(), timeout=interval_seconds)
            except asyncio.TimeoutError:
                continue
    finally:
        if resident_serving_slot is not None:
            resident_serving_slot.close_current()
        elif resident_serving_controller is not None:
            resident_serving_controller.close()
        if auto_derivation_owner is not None:
            auto_derivation_owner.stop()
        if scheduler_owner is not None:
            scheduler_owner.stop()
        if wake_owner is not None:
            wake_owner.stop()
        if successor_owner is not None:
            successor_owner.stop()

    kernel.set_phase(LifecyclePhase.SHUTDOWN, actor="sentientosd")
    LOGGER.info("SentientOS daemon shutting down")


def _install_signal_handlers(loop: asyncio.AbstractEventLoop, shutdown_event: asyncio.Event) -> None:
    for sig in (signal.SIGINT, signal.SIGTERM):
        with suppress(NotImplementedError):
            loop.add_signal_handler(sig, shutdown_event.set)


def main(interval_seconds: int = 60) -> None:
    logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s - %(message)s")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    shutdown_event = asyncio.Event()
    _install_signal_handlers(loop, shutdown_event)
    try:
        loop.run_until_complete(run_loop(shutdown_event, interval_seconds=interval_seconds))
    finally:
        with suppress(RuntimeError):
            loop.run_until_complete(loop.shutdown_asyncgens())
        loop.close()


if __name__ == "__main__":
    main()
