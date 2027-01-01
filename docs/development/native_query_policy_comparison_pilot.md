# Native query policy comparison pilot

`work.native_query_policy_pilot` prepares a task's candidate and query views
for a matched comparison of the existing maximum-entropy and
first-discriminating-split policies. It builds the support-fit pool from the
acquisition-only release. Query inputs are supplied separately and must be
disjoint from acquisition, qualification, and held-out task inputs. Both arms
receive the same candidate set, query pool, and feedback-label cap.
This head-to-head estimates the effect of the two existing selection
policies; by itself it does not estimate active querying versus a native-search
control. The frozen two-label history pilot also had no matched native-search
arm, so its lower candidate-qualification counts cannot show that selecting
questions beats continued native search.

The cumulative-history pilots in [#4074](https://github.com/Zombinator85/SentientOS/pull/4074)
and [#4075](https://github.com/Zombinator85/SentientOS/pull/4075) reported
small reductions in feedback or candidate work, but the cumulative selector
returned to the static strategy in a later generation. Neither pilot compared
active queries against continued native search or established a persistent
acquisition-cost advantage. These results support the lifecycle-cost gate;
they do not establish that query selection is computationally worthwhile.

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

The custodian action creates and digest-binds a fresh task inventory bundle
without releasing tasks or answers. The existing Oracle bundle lookup and
feedback route handle signed one-bit feedback. The individual Oracle score
route reconstructs a runner acquisition session from the frozen candidate
inventory, verifies and replays each signed feedback packet, qualifies the
candidate, and accesses held-out answers only after qualification. Focused
tests cover successful replay and tampered feedback rejection.

The full root-supervisor lifecycle is still incomplete: no coordinator yet
runs both selector arms over the frozen bundle, issues every independent score,
closes the complete cohort, and reduces all process-cost receipts. The current
policy head-to-head also has no native-search control. These paths must be
bound before making an empirical claim about query benefit or full lifecycle
cost. No fresh cohort or behavioral result has been established.

The 84-target retrospective is a prerequisite to creating a fresh query
cohort. The custodian report must separately count grammar representability,
inclusion in the bounded candidate pool, and survival after each released
feedback step; a candidate-generation cutoff must not be described as a
grammar limitation. If target candidates did not receive feedback, survival
and post-feedback ambiguity are unobserved. Only custodian-side aggregate
counts may leave the frozen cohort.

## Retrospective custody status

An answer-free local custody search on 2027-01-01 inspected metadata and
aggregate filenames only. Across 377 saved `protocol.json` files, three could
not be parsed. None of the 374 parseable records declared a value of 84 in its
explicit task, target, cohort-size, or sample-size count fields. A separate
scan of 15 saved aggregate audit or score files found no explicit 84 count in
those fields either. This does not rule out a cohort stored under different
metadata or an unreadable protocol. The available active-query archives bind
to different source cohorts and use an archive-retention protocol rather than
the frozen inventory schema described above. No matching cohort-bound
inventory and signed feedback-replay chain was identified for the custodian
diagnosis function. The 84-target retrospective therefore remains unscored:
grammar representability, bounded-pool inclusion, per-feedback survival, and
post-feedback ambiguity are all unknown. No target programs or answer values
were disclosed, and no fresh query cohort should be created from this
incomplete retrospective.

A follow-up filename and protocol-metadata check of the 13 locally available
`archive-active-query` private directories found no candidate-inventory-named
artifact and no signed-feedback-replay-named artifact within the inspected
four-level layouts. Six of those protocols declare eight source targets,
confirming that those protocol records do not identify the 84-target cohort.
This is a bounded custody search, not proof that equivalent evidence is absent
under another path, filename, or unreadable protocol. It does not change the
diagnosis: the frozen cohort cannot currently be classified at the grammar,
bounded-pool, or post-feedback-survival gates.

Cost accounting must include the selector's distinct-program by query-probe
evaluations, signed one-bit feedback replay, and any prediction-cache work.
There are two existing execution paths, and their cache behavior differs.
`experimental_active_query_selection.select_discriminating_probe` executes
each distinct-program/probe pair during each call and has no prediction-cache
input. The matched policy inventory uses this path, so its cross-selection
cache reuse is zero. In contrast,
`experimental_binary_feedback_acquisition.apply_verified_binary_feedback_sequence`
builds one ephemeral prediction index for the initial candidate and probe
sets, then reuses it for later query selection and feedback-filter replay.
Its sequence receipt separates per-step logical query evaluations and
feedback-filter evaluations from initial cached procedure executions and
executions avoided by reuse. Report those counters separately; do not count a
logical program/probe product as a fresh execution when the prediction came
from the cache. Also measure the CPU and wall cost of building the index,
ranking each query, verifying signed feedback, replaying each one-bit update,
and maintaining the candidate set. A cache hit or avoided execution does not
make those operations free. A fresh behavioral comparison is justified only
if the retrospective diagnosis shows the intended behavior survived among
multiple distinct hypotheses. Its query inputs must remain disjoint from
qualification and held-out inputs, and its feedback budget must match the
native-search control. The control must make native search real work under
the same frozen grammar and search budget, rather than simply disabling the
query arm; account for candidate generation, execution, selection,
verification, scoring, and coordination across both paths.

An additional answer-free scan across the current custody metadata stores counted
394 protocol records. No record contained an explicit 84-task, target, cohort,
roster, or candidate count, and none described a three-generation schedule
with 28 target tasks per generation. The two feedback-replay-named records
were bound to unrelated source-feedback and six-lesson score-reducer schemas.
This broader scan leaves the retrospective diagnosis unchanged.
