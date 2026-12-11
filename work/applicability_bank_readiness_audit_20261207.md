# Applicability Bank Readiness Audit (2026-12-07)

## Finding

The currently available variable-mapping source packets are not ready for a context-conditioned guideline-selection experiment. Each packet contains ten task groups, but its verified cases expose only one `source_condition_id`; their visible context shape is limited to `probe_input` and that single condition identifier. The audit therefore classifies the groups as provenance groupings, not semantic applicability contexts. It sets `semantic_applicability_context_count_established` and `selector_bank_ready` to false.

This is a source-evidence limitation, not a negative result about Hermes or the selector. No selector inference or held-out scoring was run. No keys or target probes were opened.

## Audited packets

| Packet | Source verification | Result | Audit digest |
| --- | --- | --- | --- |
| `variable-mapping-procedure-source-20261206` | Same-directory `source-verification-audit.json` | 10 task groups; one condition; selector bank not ready | `sha256:5365495dc6696ee93e25de4c2c2c51f0a611411cab40385be6cbcacdcac5b25b` |
| `variable-mapping-procedure-source-20261206-v2` | Same-directory `source-verification-audit.json` | 10 task groups; one condition; selector bank not ready | `sha256:4e1c51f474f6fecc2094f51dd779af5cf01687cff805c09cbba37ec8bf35098a` |

The older `typed-candidate-induction-20261206/packet.json` did not conform to the induction source-packet verifier required by this audit, so it was not treated as an additional verified bank. That input-shape rejection says nothing about selector behavior.

## Development implication

Do not call a comparison of these groups a guideline-applicability study. A useful selector evaluation needs verified cases where the same prescription is supported in one observable context and contradicted or inapplicable in another. The current bank does not contain that contrast. Build or identify such a bank before spending model calls on selection behavior; then measure selector decisions separately from downstream answer accuracy and false application.

## Provenance

- Source-only auditor: `work/audit_experience_induction_context_coverage.py`
- CPU-only; no model inference, answer-key access, target-probe access, candidate authority, or resident integration.
- Private reports remain alongside their respective source packets in the WSL rootless experimental data directory.
