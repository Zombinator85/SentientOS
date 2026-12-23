# Qualified procedure history selection

## Mechanism

The experimental selector uses independently scored prior acquisition outcomes
to rank a frozen set of qualified procedure sources. Eligibility is bound to a
permission inventory whose evidence verifier binds the exact sorted eligible
source set, task profile, and procedure archive. Outcome history is scoped to
the same task profile and procedure archive by default. An explicit
`history_task_profile_digests` scope can admit earlier task profiles against
the same archive; that scope is included in the history-inventory receipt
bindings and replay, and the explicit scope is rejected if it contains the
current evaluation profile. This lets a frozen study test transfer of
acquisition strategy across profiles while preserving the exact-profile
default. It does not infer profile similarity or grant history records source
eligibility. A source can be selected only if it is in the verified eligible
set. Thin or empty history keeps the declared default. Permission-inventory
verification is included in the source-selection work count; it grants no
execution authority.

The selection receipt records the minimum observations required per strategy
and the number of matching observations for each strategy after profile,
archive, and revision filtering. This distinguishes an empty or out-of-scope
history inventory from relevant evidence that remains below the selection
threshold, without changing the threshold or making thin evidence eligible.
Schema v4 also records `outcome_receipt_rechecks` and
`history_inventory_receipt_rechecks` as separate dimensions. A successful
selection rechecks every supplied outcome receipt once, including records that
are later excluded by profile, archive, or revision scope, and rechecks the
frozen inventory receipt once. These counts are not folded into
`selection_work_units`. A selection replay repeats those checks and returns its
own counts so a runner can include both passes in lifecycle accounting. The
qualified-procedure adapter also reports permission-inventory receipt checks
separately, and its verification receipt totals each receipt type across the
initial selection and replay.

The outcome ledger retains qualification failures and records feedback labels,
search work, elapsed time, and peak memory separately. The selector currently
ranks by qualification rate, pair evaluations, candidate-example evaluations,
and feedback labels; its own history scan and estimation work are counted in
`selection_work_units`, while outcome and inventory receipt checks are
reported separately. Within the selected profile, archive, and strategy
revision scope, one strategy may contribute at most one outcome per source
task digest. Repeated attempts on the same task are rejected instead of
inflating the observation count; they do not provide independent evidence of
strategy performance. The selector verifies the supplied record roster against
its frozen inventory receipt before invoking any individual outcome-receipt
verifier, so an incomplete or unverified inventory cannot trigger reads of
those outcome receipts.

## Evidence boundary

The CPU fixture tests exercise permission-inventory verification, rejection of
a changed eligible set, exact-profile isolation, explicit cross-profile scope,
duplicate strategy/task rejection, default fallback, and replay against the
exact history inventory. They also prove that an unverified history inventory
prevents outcome-receipt verification. They do not show
that retained history improves acquisition, transfers to genuinely novel
profiles, or lowers whole-lifecycle cost. The mechanism does not write resident
memory or grant execution authority.

The cumulative generation path can optionally replay one history selection
before accepting a generation. The history-selected digest must be the sole
source in the generation's separately verified source-selection record and
must appear in the composition search's source inventory. Generation replay
checks the same permission inventory and outcome ledger, and records the
history-selection digest, records scanned, and selection work units alongside
acquisition/search costs. Qualification and transfer evidence remain required
for the selected procedure. This is fixture-tested integration only; it does
not establish that history improves source choice, acquisition efficiency, or
transfer.

A confirmatory acquisition-efficiency comparison needs identical code,
procedure libraries, eligible sources, and fresh evaluation tasks in both arms.
Only access to prior outcome records should differ. Independent scoring and
strategy-selection cost must be included. This document reports implementation
scope, not an empirical learning result.

## Confirmatory comparison protocol (planned, not run)

### Freeze and arms

Freeze the acquisition and selector revisions, procedure archive digest, task
profile digest, eligible source roster, permission inventory, task roster,
budgets, and scoring code before either arm sees evaluation feedback. Each
evaluation task must use a fresh recurrence context. Support, qualification,
and held-out inputs must be disjoint, and held-out answers must remain with an
independent scorer until acquisition and qualification decisions are complete.

Retain the exact implementation bytes in private cohort custody as a
content-addressed source bundle, with a frozen member roster and per-file
digests. Reuse the repository's `work/context_bound_history_v8_source_bundle.py`
builder and verifier rather than storing only paths and hashes: a hash can
detect a changed file but cannot recover a missing historical implementation.
Verify the stored bundle and exact member roster after restart and before
independent scoring. Keep the bundle private and exclude it from Git.

Both arms use the same frozen code, archive, source roster, target task
profiles, feedback rules, search bounds, and qualification criteria. The
history arm's allowed prior-profile scope is frozen and receipt-bound before
evaluation; its records must match those profiles, the archive, and exact
strategy revisions. The no-history arm receives a verified empty history
inventory and follows the same selector's declared default. Both arms still
receive the evaluator feedback required for current acquisition; only
retention and use of earlier outcome records differ.

To claim transfer of acquisition strategy to a new task profile, the frozen
history-bank profile digests and the evaluation-profile digests must be
disjoint. The history arm's `history_task_profile_digests` must equal the
precommitted history-bank set; no evaluation profile may appear in that set.
Do not add evaluation outcomes to the bank during the primary comparison.
Otherwise a later target could benefit from earlier trials on its own profile,
which tests profile-specific reuse rather than cross-profile transfer. Keep
matched history-enabled and history-withheld outcomes paired within each
held-out evaluation profile, and require independent fresh-context source
qualification for every source/context combination in the shared eligible
roster. A positive result under this design would show transfer across task
profiles within the tested task family; it would not establish cross-family
transfer.

Use matched sibling tasks with distinct contexts and disjoint probe values.
Complete both members of a pair before adding either outcome to later history.
For sequential waves, only independently scored completed outcomes from prior
waves may enter the history arm. Keep failed, abstained, and timed-out attempts
in the outcome inventory and denominator. Do not let one arm consume the
other arm's labels or results.

Before freezing, determine and publish the planned pair count and per-task
label and search limits from answer-free feasibility checks. Do not inspect
held-out answers or change sample size, budgets, source eligibility, or task
assignments after evaluation starts. If fresh-context eligibility or independent
custody cannot be established, preserve the preflight and do not run the
cohort.

An existing answer-free composition preflight is a sizing reference, not a
frozen cohort. It reconstructed 24 qualified procedures, 120 candidate
lineages, and 15 distinct four-operation profiles. Its illustrative schedule
uses two history tasks and two evaluation tasks per profile (60 fresh contexts).
Testing all 24 sources in all contexts would require 1,440 context-bound
transfer rows. The stated design counts are 4,800 transfer-input executions,
34,560 ordered-pair evaluations, and 4,980 feedback labels before held-out
scoring: 4,800 transfer labels plus 180 support/qualification labels. The
source-bank construction cost from the earlier v5 acquisition is another 126
labels and 1,400 search-pair evaluations. Add archive preparation and selector
verification/time/memory costs separately; these estimates are not observed
costs and are not a locked sample-size decision.

That preflight explicitly granted no new-context transfer permission. Every
source must pass the independent fresh-context gate before it enters the
shared eligible set. Do not infer transfer from profile similarity, source
qualification, or the number of candidate lineages. The answer-free preflight
digest is
`sha256:6657bcde47dd2b9e57aa86f68eca5832066a2ab32626796d0c01970e3cedfa77`;
its reconstructed source-history score digest is
`sha256:a2502b4c14420aa17bbb435ea7e1568cff65a8006aeb1a470e77d18ae4aa8195`.

An illustrative disjoint split of that 15-profile sizing reference would use
10 profiles for the history bank and five held-out profiles for evaluation,
with two contexts per profile in each phase. That gives 20 history contexts
and 10 evaluation contexts. If all 24 archive procedures are checked in every
context, linear scaling from the earlier all-profile estimate gives 720
source-to-context rows, approximately 2,400 transfer-input executions, 17,280
ordered-pair evaluations, and 2,490 feedback labels before held-out scoring.
These are arithmetic estimates only, not observed costs or a selected sample
size. They assume the same per-context work as the earlier sizing reference.
Before freezing, verify that every candidate strategy has at least two
independently scored outcomes from the 10 history profiles and independently
qualify every source against the five held-out profiles' fresh contexts. The
existing preflight establishes neither condition and grants no new transfer
permission. If either condition fails, retain the disjoint split and revise
the answer-free design before freezing.

### Measure selection and acquisition cost separately

For every task, report at least:

- Evaluator labels, candidate-example executions, ordered-pair checks, and
  primitive executions used for acquisition and qualification. Composition
  search records bind `pair_evaluations` to the number of ordered pairs of
  unique source semantics checked against the depth/node bounds. It includes
  pairs rejected by those bounds and searches that later exceed their support
  evaluation budget. Equivalent source lineages are grouped before this
  check, so the count is zero only when there are no eligible semantic source
  groups. Pair checks are separate from candidate-example executions. The
  cumulative generation record carries the count alongside feedback,
  candidate-example, primitive, and qualification costs; generation chains
  sum pair checks across stages. Per-generation search counts include the
  caller's initial search and the one search replay performed before
qualification. When history selection is enabled, its scan and work-unit
  counts likewise include initial selection and one replay. The v4 receipt
recheck counts cover the supplied outcome records and frozen history inventory
for each pass. They do not include source-inventory scans or external
verification of source-qualification receipts; those remain separate
lifecycle-ledger costs.
- Qualification status and independently scored held-out exact accuracy.
- Source-history records scanned, outcome receipts rechecked, inventory
  receipts rechecked, selection work units, selection elapsed time, and peak
  memory. Count the initial selection and replay receipt checks separately.
- Archive and outcome-history preparation costs, reported separately and
  included in any whole-lifecycle comparison. In the history arm, include the
  cost of creating the prior-profile outcome bank; do not treat an externally
  supplied history bank as free. State whether that cost is amortized and the
  number of later tasks over which it is amortized.

Do not treat `selection_work_units` as elapsed time. Keep counts, wall time,
and memory as separate measures. Report failures and abstentions at the
predeclared budget rather than excluding them from cost summaries.

### Analysis and claim limits

Report every matched pair's treatment-minus-control cost and held-out score,
the per-arm qualification rates, and totals for each cost dimension. Treat
uncompleted pairs as outcomes, not missing data. Any efficiency claim requires
lower acquisition cost in the history arm while preserving independently
scored qualification and held-out performance. State the observed cohort size
and limitations; one synthetic task family cannot establish population-wide
benefit or general cognition.

This protocol is preparation only. No new cohort has been frozen or run, no
independent score is reported here, and the fixture results above are not
evidence that retained history improves acquisition.

See the [qualified procedure workbench overview](qualified_procedure_workbench.md)
for the surrounding experimental components.
