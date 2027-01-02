# SentientOS Documentation

## Start with purpose, map, and status

- [Current System Orientation](architecture/current_system_orientation.md) — source-oriented map of runtime owners, boundaries, current resource-governance work, and claim discipline.
- [Current Architecture](architecture/public_technical_overview.md) — runtime anatomy, source scope, composition, and evidence boundaries.
- [Current System Atlas](architecture/system_atlas_index.md) — pointer to the newest immutable SHA-bound census and preserved historical snapshots.
- [Whole-System Maturity Report](architecture/whole_system_maturity_report.md) — lifecycle-by-lifecycle implementation, composition, production evidence, and projected closure at the selected source.
- [Source-bound system atlas](architecture/repository_system_atlas_84c5687c.md) — exact tree census, owner paths, explicit configuration, temporal boundaries, and known gaps.
- [Relationship to Established Terminology](architecture/relationship_to_existing_terminology.md) — qualified comparisons to AOS, cognitive architecture, memory, embodiment, runtime assurance, and software-evolution literature.
- [Project Thesis](architecture/sentientos_project_thesis.md) — developmental ambition, philosophy, and invariants.
- [Roadmap and Research Trajectory](architecture/sentientos_trajectory_and_missing_organs.md) — deferred organs and research horizons.
- [Cross-domain composition acquisition-efficiency result](development/cross_domain_composition_acquisition_efficiency_result.md) — independently audited target-stage search savings from retained procedures, with explicit lifecycle limits.
- [Cumulative cross-family prefix v2 acquisition result](development/cumulative_cross_family_prefix_v2_result.md): saved 400-target composition and restart audit, with target-stage savings and incomplete source lifecycle costs stated explicitly.
- [Actionability diagnostic protocol](development/actionability_diagnostic_protocol.md) — separates supplied-rule execution, context applicability, and answer commitment for a bounded diagnostic.
- [Reviewer Release Readiness](architecture/reviewer_release_readiness_index.md) — subsystem proof and historical landing evidence.
- [Federation Health publication](federation_health_publication.md) — optional repository-scoped App configuration for unattended report PR checks.
- [Construction continuation index v3](development/construction_continuation_v3.md) — constant-size head, immutable predecessor-linked shards, and migration/recovery rules.
- [Typed-composition acquisition-history replication](development/typed_composition_acquisition_history_v5_confirmatory_result.md) — CPU-only matched history-present/history-withheld result, with the synthetic task-family and lifecycle-cost limits stated explicitly.
- [Cross-family feedback applicability proof](development/cross_family_feedback_applicability_proof.md) — CPU-side proof and execution boundary; no transfer result is claimed.
- [Ordered-pair cumulative-history cycle](development/native_pair_cumulative_history_cycle_result.md) - signed three-generation CPU pilot; history changed later selections, while lifecycle savings over static history were not established.
- [Exact-profile native pair support-fallback CPU result](development/native_pair_exact_profile_support_fallback_cpu_v1_result.md) — a two-pair negative-transfer case and support-fit recovery, with full lifecycle timing and scope limits.
- [Fresh related-profile cumulative-history comparison](development/native_pair_cumulative_history_fresh_profile_cpu_v1_result.md) — cumulative and static history tie at 2/4 qualified tasks, while exhaustive history-withheld search qualifies 4/4; source-bank lifecycle costs remain incomplete.
- [Native pair-history coverage on a fresh related profile](development/native_pair_related_profile_selector_coverage_preflight.md) — signed answer-free preflight confirms complete coverage for its frozen four-pair inventory; it is distinct from the later matched evaluation's final inventory.
- [Native pair history-guided cycle v3 audit](research/native-pair-history-guided-cycle-v3-audit.md) — three-generation CPU result finds no selection change from cumulative outcomes, with generation-2 negative transfer and lifecycle costs accounted.
- [Native procedure-history cycle operational failure](research/native-procedure-history-cycle-operational-failure.md) — records a sanitized supervisor failure without turning an incomplete lifecycle into an efficacy result.
- [Three-generation procedure-history CPU pilot](development/cumulative_acquisition_min3_procedure_history_result_20270214.md) — receipt-audited minimum cohort; cumulative history changed no choices relative to static history and increased measured process CPU cost.
- [Eight-task-per-generation procedure-history CPU pilot](development/cumulative_acquisition_scale8_procedure_history_result_20270214.md) — a larger fresh cycle confirms a generation-2 strategy shift versus no-history, but no incremental effect from cumulative over static history and no retained-procedure search saving.
- [Native failure-conflict cached lifecycle CPU pilot](development/native_failure_conflict_cached_lifecycle_result_20270215.md) — a separately frozen matched cohort repeats the coverage-aware yield signal, while the cached treatment still costs more CPU and full lifecycle savings remain unestablished.
- [Native failure-conflict cache ablation V6 CPU pilot](development/native_failure_conflict_cache_ablation_v6_result.md)  --  matched cached and uncached arms had identical outcomes and search work; measured lifecycle costs and receipt-audit limits are reported.

SentientOS aims to become a continuing, world-coupled developmental operating
environment in which experience can affect later cognition, strategy, procedure,
and conduct across replaceable cognitive and software machinery. Hosted operation
is the present implementation trajectory; native trusted-substrate ownership is
the intended lower-layer trajectory. This ambition does not imply a runtime belief,
motivational directive, or present capability.

For this documentation update, published `main` was observed at
`197e2a4ceeb13ab59a88fd531283355e15e1fd7d`; the frozen construction source is
`84c5687c841e83187d8017c4b84fd6b038937432` with tree
`20c7a14e8909c63d108c94f07cc088357a16943e`; and the atlas index selects that
immutable source snapshot. Construction source commit `1770ab54e2c87a4a2c83ddd4d4c34afd6f6027db`
adds the opt-in resource-consumption observer after that census; it is not folded
into the immutable atlas and has only compilation checks. The earlier `b7df2a07`
census remains preserved in the historical chain.
Production evidence is separate and requires qualifying real execution or
observation. An implementation or composed path does not establish a production
event, consequence, learning, or improvement. The atlas captures source structure;
it does not assert independently observed execution or production outcomes.

Subsystem contracts define bounded capability details; historical phase and proof
documents preserve status at their landing and do not override later source or
evidence.

## Start here

- [USAGE.md](USAGE.md) — current CLI command surfaces.
- [ARCHITECTURE.md](ARCHITECTURE.md) — stable runtime and operations surfaces.
- [PUBLIC_LANGUAGE_BRIDGE.md](PUBLIC_LANGUAGE_BRIDGE.md) — normalized public terminology policy.
- [GLOSSARY.md](GLOSSARY.md) — canonical terminology definitions.
- [REVIEWER_QUICKSTART.md](REVIEWER_QUICKSTART.md) — fast verification workflow.
- [architecture/mypy_baseline_ratchet.md](architecture/mypy_baseline_ratchet.md) — repo-wide mypy debt baseline and targeted typed-surface gate.
- [architecture/real_executor_runtime_enablement_packet.md](architecture/real_executor_runtime_enablement_packet.md) — metadata-only real executor runtime-enable transition requirements packet.
- [architecture/real_executor_runtime_gate.md](architecture/real_executor_runtime_gate.md) — metadata-only real executor runtime gate for later guarded executor path review.
- [architecture/guarded_executor_path_packet.md](architecture/guarded_executor_path_packet.md) — metadata-only guarded executor path packet for later guarded invocation packet review.

```{toctree}
:hidden:
:glob:

*
**/*
```

## Documentation build dependency contract

The MkDocs build is intentionally kept out of the runtime dependency set. For a
clean reviewer environment, install or verify the explicit docs toolchain before
running the build:

```bash
python scripts/build_docs.py --check-deps
python scripts/build_docs.py --bootstrap-docs
python scripts/build_docs.py --check-deps
python scripts/build_docs.py
```

MkDocs is the canonical public documentation build and emits `site/`. Sphinx remains a secondary API/reference renderer only; it is not the Pages publication source. A Pages workflow proves configured CI intent, not that a hosted site is currently reachable.

The equivalent project-extra install is `pip install -e .[docs]`. Missing docs
dependencies are bootstrap failures, not skipped documentation validation. The
current docs dependency surface is the `docs` optional dependency group in
`pyproject.toml`, mirrored by `scripts/build_docs.py` for the minimal bootstrap
path.

Governance preserves the difference between epistemic claims, motivational
assumptions, and authority over consequences. Evidence can change what is
justified without authorizing action. Hard operational boundaries should coexist
with an open developmental interior: **constraint is not motivation**, and
**NO_GRADIENT is not NO_LEARNING**. Preserve justified conclusions across
contributor handoffs with their scope, evidence, rejected objections, and
conditions for reopening; a new session alone does not invalidate them.

The [causal introspection topology](architecture/causal_introspection_topology.md)
documents bounded owner-local self-observation, immutable snapshot custody, and
the next-tick World-State firewall.

## Cold-start current-state path

Read, in order: the repository [README](https://github.com/Zombinator85/SentientOS/blob/main/README.md), [current system orientation](architecture/current_system_orientation.md), [one-page thesis](https://github.com/Zombinator85/SentientOS/blob/main/one_pager.md),
[public technical overview](architecture/public_technical_overview.md), [project
thesis](architecture/sentientos_project_thesis.md), [whole-system maturity
report](architecture/whole_system_maturity_report.md), [trajectory and open
bridges](architecture/sentientos_trajectory_and_missing_organs.md), and [current atlas
index](architecture/system_atlas_index.md). Then inspect the capability registry,
runtime source, tests, and fresh evidence for disputed claims. Forward-facing pages
summarize the integrated present; SHA-bound atlases are snapshots; historical task,
phase, and proof pages retain landing-time state and do not override a newer current
summary. Task-number chronology is optional evidence archaeology, not an architectural
prerequisite.
