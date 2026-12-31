# Native query policy comparison pilot

`work.native_query_policy_pilot` prepares a task's candidate and query views
for a matched comparison of the existing maximum-entropy and
first-discriminating-split policies. It builds the support-fit pool from the
acquisition-only release. Query inputs are supplied separately and must be
disjoint from acquisition, qualification, and held-out task inputs. Both arms
receive the same candidate set, query pool, and feedback-label cap.
This head-to-head estimates the effect of the two existing selection
policies; by itself it does not estimate active querying versus a no-query
control.

The private task inventory records whether the target program is expressible
in the declared text-to-Boolean grammar and whether it appears in the actual
bounded support-fit pool. It preserves whether the pool ended at its size cap,
exhausted the grammar, or exhausted the search budget. These private
per-task fields are for the custodian's coverage analysis; reports should use
`aggregate_custodian_coverage_diagnosis` and disclose counts only. After
feedback, survival can be counted only for tasks whose target candidate was in
the pool and which received feedback. A target absent from the pool has no
post-feedback survival observation.

The inventory verifier checks the digest and exact candidate/query bindings.
It regenerates the bounded pool from the acquisition-only release before
accepting the inventory. The custodian diagnosis separates a target outside
the declared grammar, a search-budget stop, a pool-size cutoff, and absence
after complete enumeration. It reports post-feedback survival only for a
target actually present in the pool and given feedback. It also counts
remaining distinct hypotheses separately from target survival.
The inventory and its verification receipt are custodian-private: the
inventory includes per-task target-coverage booleans, and its digest commits
those fields. Only the aggregate diagnosis is suitable for reporting.
Survivor digests supplied to the aggregate function must come from the
custodian's verified signed-feedback replay; the function does not verify
signatures itself.

The verifier creates matched policy inputs only when at least two distinct
procedures survive support fitting and the distinct-program by query-probe
product stays within the existing selector's 65,536 program/probe evaluation
bound. Ineligible inventories carry a reason and do not produce runner
inputs. An incomplete pool may still be studied as a bounded inventory, but
must be reported as incomplete and must not be called exhaustive. Pool
regeneration and inventory verification are custodian preparation costs; any
future result must report them separately from per-arm acquisition and
lifecycle costs.

This module does not create or sign a cohort freeze, invoke the OS-isolated
runner, qualify candidates, or score held-out performance. Its Oracle-side
feedback adapter delegates selection replay, prior-bit verification, and
signing to the existing baseline scorer; a focused fixture exercises one
signed feedback step through the existing runner session verifier. The
existing Oracle bundle lookup and feedback route also recognize this sealed
cohort schema; the fixture calls the handler directly. Rootless supervisor
execution, independent held-out scoring, and close/cost aggregation still
need end-to-end binding before an empirical query comparison. No fresh cohort
or behavioral result is established by this preparation layer.

The 84-target retrospective is a prerequisite to creating a fresh query
cohort. The custodian report must separately count grammar representability,
inclusion in the bounded candidate pool, and survival after each released
feedback step; a candidate-generation cutoff must not be described as a
grammar limitation. If target candidates did not receive feedback, survival
and post-feedback ambiguity are unobserved. Only custodian-side aggregate
counts may leave the frozen cohort.

Cost accounting must include the selector's distinct-program by query-probe
evaluations, signed one-bit feedback replay, and any prediction-cache work.
The existing selector recomputes candidate predictions for each selection;
the current matched inventory does not enable a cross-selection cache. Report
cache hits and misses as observed, with zero reuse when the existing path does
not use a cache. A fresh behavioral comparison is justified only if the
retrospective diagnosis shows the intended behavior survived among multiple
distinct hypotheses. Its query inputs must remain disjoint from qualification
and held-out inputs, and its feedback budget must match the native-search
control.
