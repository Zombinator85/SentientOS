# State Machine Properties

This file enumerates the first-wave formal properties and their model IDs.

## runtime_governor

Model: `formal/models/runtime_governor.json`

Checked properties:

- `rg_precedence_order`
- `rg_recovery_arbitration_precedence`

The runtime governor model covers only `_evaluate_arbitration`, not the complete posture stack. It shares the pure decision function used by the live governor and exhaustively checks that function against an independently assembled ordered guard list over bounded pressure, scope, contention, storm-count, and action-class inputs. `rg_recovery_arbitration_precedence` checks that recovery-family actions remain admitted by this arbitration layer. Other posture dimensions can still deny an action and are outside this model.

## audit_reanchor

Model: `formal/models/audit_reanchor.json`

Checked properties:

- `audit_no_silent_rewrite`
- `audit_continuation_requires_anchor`
- `audit_break_visibility_persists`
- `audit_reanchor_coexists_with_preserved_break`

## federated_governance

Model: `formal/models/federated_governance.json`

This model shares the live peer-vote eligibility predicate and abstracts the high-impact quorum gate under enforced policy. It does not cover protocol compatibility, replay windows, equivocation handling, or shadow/advisory policy modes.

Checked properties:

- `fed_high_impact_requires_quorum`
- `fed_digest_mismatch_excludes_source_vote`
- `fed_source_peer_requires_eligibility`
- `fed_incompatible_peers_cannot_satisfy_quorum`

## pulse_trust_epoch

Model: `formal/models/pulse_trust_epoch.json`

Checked properties:

- `pulse_revoked_never_current_trusted`
- `pulse_compromise_mode_tightens`
- `pulse_historical_distinct_from_revoked_unknown`

## Determinism controls

- Bounded Cartesian exploration only.
- Stable JSON serialization + SHA256 run digest.
- Stable file manifest hashing for checked spec/model inputs.
