# Bounded resident epistemic development

`ResidentEpistemicDevelopmentRuntime` composes, but does not replace, persistent
epistemic custody. Its versioned operator configuration names an existing
proposition and digest, allowed namespace, bounded equality selectors over typed
World-State fields, an explicit evidence relation, dependency and reliability
postures, and a frozen qualitative rule revision.
Configuration and recovered receipt JSON reject duplicate keys, nonfinite
constants, and exponent overflow before rules or evidence links are interpreted.
Configuration also validates object, list, and rule shapes strictly; per-tick
limits must be integer values in range, so booleans and fractional numbers
cannot silently become scheduling bounds.

For each maintenance tick, cognition first captures and consumes its prior-only
projection. Only after that slot closes may the runtime validate the same tick's
`WorldStateSnapshot`, construct an exact source proof and evidence binding,
request a narrow evidence-stage admission, and append the binding. It then
reconstructs complete bounded evidence membership, creates a deterministic-rule
candidate, requests a different state-stage admission, and attempts one CAS
advancement per proposition. The result is `next_tick_only`; same-tick cognition
cannot recapture it. Disabled cognition does not prevent this non-model cycle.

When a configured selector matches an embodied prediction comparison or
consequence attribution, the adapter resolves its expectation, renderer
handoff, optional renderer report, independent observation, comparison, and
attribution from the same validated snapshot. It verifies the complete content
lineage before binding a composite, content-addressed source and records the
snapshot and source-fact digests in the source proof. Missing or conflicted
chain members fall through to the existing context-only World-State binding.
Even a verified chain remains `contextualizes` with unknown dependency and
freshness; it does not claim that the observation is true, independent, current,
or caused by the predicted action. When the proposition already has a prior
position, a bounded source-reported classification and count summary can
accompany that position in the v10 context packet. The summary says its result
was not independently recomputed; it does not change the position or create one
when no prior position exists.

The adapter `sentientos.world_state_epistemic_evidence_adapter:v1` binds snapshot
ID/digest, fact ID, source ID/kind, observation time, rule ID, and proposition
ID/digest. Relations are configured, never inferred from prose. Unknown dependency
is conservative; independence requires an explicit basis. The frozen qualitative
rule maps support-only and contradiction-only evidence to provisional stances,
mixed evidence to contested, and wholly stale evidence to suspended. Position is
not truth, candidate is not authority, and mutation is not permission.

For developmental-history task-family rules, the daemon routes exact run IDs and
digests from its validated same-tick World-State snapshot through
`process_verified_task_family_run`. It includes both explicitly selected runs
and the bounded set of completed, nonsynthetic objective runs independently
discovered by the developmental-history owner. Automatic ingestion is limited
to task families named by an enabled epistemic rule and does not invoke a model;
the run owner rechecks the complete scored protocol and derives the evidence
relation from its frozen comparison. Generic World-State adaptation does not
duplicate task-family evidence or assign a different family's run to a configured
proposition. The daemon admits a bounded set of exact run bindings before
deriving one state update per proposition from the complete active evidence set.
Same-tick support and contradiction therefore produce one contested
next-tick position instead of a one-sided intermediate generation. Binding and
proposition limits defer excess work to later ticks; when a binding limit leaves
a same-proposition batch incomplete, its state update also waits so the partial
batch cannot create a directional intermediate position. Repeated maintenance
ticks reconcile the same run idempotently. Run events later than the daemon tick
remain ineligible.
The resulting owner state remains next-tick-only and is available to canonical
plan-only allocation after reconstruction. Missing, mismatched, ambiguous, or
future-dated run evidence remains explicitly unresolved and does not create an
epistemic position.

When a task-family proposition includes an
`active_model_identity_digest` scope, outcome ingestion verifies that the run's
identity object matches its recorded digest and that the digest exactly matches
the proposition scope. A different or unverifiable model identity is rejected
before either evidence or state admission. Propositions without a model scope
retain the existing family-level aggregation behavior.

The development companion can opt into this same owner without introducing a
second epistemic store. Its launcher composes the runtime only when both
`SENTIENTOS_EPISTEMIC_STATE_CONFIG` and
`SENTIENTOS_EPISTEMIC_DEVELOPMENT_CONFIG` are explicitly supplied. After an
operator-confirmed developmental cycle has run resident cognition and its
developmental writeback, the bridge submits that exact cycle snapshot to the
configured epistemic runtime. The later cognition projection reads the same
persistent state owner, so the update is eligible only in a subsequent cycle.
The cycle response reports epistemic status and evidence/state receipt identifiers
separately from developmental-history and self-model receipts. If this optional
owner fails, the already completed cognitive writeback remains intact and the
epistemic result is reported as degraded.

Without the development configuration, the companion performs no epistemic
mutation and reports `not_configured`. A configured but disabled runtime reports
`disabled`. These paths do not enable unattended desktop capture: the existing
per-message screen opt-in and owner admission rules remain in effect.

The runtime has no model invoker, proposition registration, calibration mutation,
background thread, or cadence. Immutable custody and admission ledgers provide
restart truth: exact existing bindings are not re-appended and an incomplete state
stage requires a fresh admission against the current predecessor.

## Counterfactual use in later allocation

`tests/test_resident_developmental_cognition.py::test_final_score_checkpoints_recover_run_after_precommit_interruption`
exercises a bounded synthetic longitudinal path. A task-family history
intervention first supports a scoped proposition; a later contradictory
intervention is admitted through the epistemic mutation runtime. After owner
reconstruction, canonical planning receives the contested projection. Without
that projection it selects the history-sensitive goal; with the projection it
defers that goal for epistemic review while still selecting an independent goal.
The fixture also checks that a different active model identity leaves
applicability unresolved.

This demonstrates a persistent evidence change in a later software allocation
decision under a deterministic fake-model fixture. Planning is verified not to
invoke a model, acquire a serving session, or execute a goal. The result does not
establish real-model learning, external truth, improved task performance, or
execution authority.

Epistemic propositions may also set `temporal_scope.max_evidence_age_seconds`
when a positive position is only useful while its observation is recent. The
allocator and resident cognition prompt binder evaluate the newest active,
current supporting observation against the plan time or the cognition owner's
timezone-aware evaluation clock. Snapshot custody time remains outside the
World-State content identity and is not used for this decision. An expired or
unresolvable scoped position defers only goals tagged with that proposition and
is marked historical-only in
cognition context; both paths carry the evidence binding, observed time,
evaluation time, and age. A later admitted observation can make the position
applicable again. These are applicability rules: they do not revise epistemic
state, establish truth, or impose a default expiry on propositions without the
explicit scope. Deterministic coverage is in
`sentientos/tests/test_epistemic_planning.py::test_expired_scoped_evidence_defers_only_its_goal_until_fresh_support`;
real-model application remains unverified.

Temporal freshness review v2 preserves the normalized evaluation timestamp for
every outcome after timestamp parsing, including unresolved support and future
observations. Probe qualification can therefore recompute the same target
review and citation allowlist from the receipt-bound packet. Historical v1
reviews remain readable; outcomes without a recorded timestamp keep their
conservative, support-excluding posture.

One resident cognition tick captures a single evaluation instant and reuses it
across history-present, history-withheld, and history-restored conditions, so a
clock boundary cannot become an unintended difference between controlled
prompts.

For bounded epistemic-revision probes, the same review also constrains the
evidence-ID allowlist: only supporting bindings individually within the age
limit can be cited as current evidence. Expired or unresolved support remains
visible in the historical packet and is excluded from the allowlist; an
unscoped proposition retains the prior citation behavior. This prevents an
expired binding from being reintroduced as current evidence by a later probe.

Planning also treats a tagged prior position with an explicit projected
`contradicts` relation as requiring review, even when that position's own
evidence posture is positive and the connected proposition is not separately
tagged by the goal. A tagged proposition explicitly superseded by a linked
claim also requires review. The deterministic counterfactual in
`sentientos/tests/test_epistemic_planning.py::test_projected_relations_change_tagged_goal_review_decision`
shows the goal selected without the relation and deferred after the relation
is recorded. The review scope retains the relation digest; no relation creates
execution authority or establishes truth.

Canonical plan-only daemon feedback now includes a bounded summary for deferred
epistemic positions: proposition ID, posture, state digest when available, and
relation digests. Position and relation-digest listings are capped at eight;
omitted counts make truncation explicit. The allocation artifact path and
digest remain the complete evidence source. This summary cannot authorize
execution or invoke a model. The bounded feedback behavior is covered by
`sentientos/tests/test_orchestrator_plan_only.py::test_daemon_goal_feedback_reports_bounded_listing_omissions`.

Same-model, same-task-family history now also carries a compact controlled
effect summary when all three score-bound conditions are comparable. It records
whether history-present correctness was adverse, favorable, or unchanged against
the withheld condition, whether restoration reproduced the history-present
score, and the score and invocation receipt identities behind that comparison.
Incomplete comparisons remain `comparison_unavailable` without a directional
claim. These summaries are prompt-bound historical evidence for the exact task
suite only; they do not establish learning or generalization.

This composition is not production sensor evidence, beneficial learning,
objective truth, or improved intelligence.

## Query-relevant experience in resident interactions

The resident companion interaction ranks already admitted developmental
interpretations, source-verified operator-report text, typed historical
embodiment reports, identity-bound history decision contrasts, and admitted
lesson content against the current question before the bounded history
projection. A decision contrast contributes retrieval terms only when its
verified source identity matches the active serving identity; response
fingerprints remain opaque, and retrieval does not imply correctness or
improvement.
Lesson scope and applicability matches receive more weight than generic
interpretation wording. The latest prior user turn from a validated bounded
session context contributes topic terms only when the current question has
fewer than two distinctive terms, supporting elliptical follow-ups without
letting stale topics dilute a specific question. Conversation terms affect
ranking only and are not evidence or durable memory.
For ordinary cognition ticks, the bounded selected current World-State fact
projection also contributes ranking terms to history selection when no
objective, family, intervention, or epistemic-revision protocol is active. For
companion interactions, those terms join the previous user turn only for an
elliptical question. Current facts remain in their separate evidence channel;
they are not copied into history packets, and this retrieval context does not
grant historical records authority or current-truth status. A deterministic
counterfactual in `tests/test_resident_developmental_cognition.py` shows an
older hot-battery lesson displacing a recent unrelated telescope record for an
elliptical follow-up. This establishes retrieval and prompt delivery, not that a
real model will apply the lesson correctly or improve outcomes.
For elliptical companion requests, selected source-turn-verified canonical user
memories also contribute bounded ranking terms to developmental-history
selection. A memory correction suppresses the superseded memory's terms while
both records and their correction lineage remain in the separately bound
memory prompt. These terms affect history selection only: retained memories do
not become current evidence, and selected history remains historical and
non-authoritative. A deterministic counterfactual demonstrates an explicitly
retained garden constraint selecting an older applicable experience over a
recent unrelated telescope record; a specific telescope question remains
question-driven. This shows retrieval integration, not real-model adherence or
better deployed outcomes.
The live companion bridge also uses its bounded selected current World-State
facts to rank prior self-model and epistemic projections when a question has
fewer than two distinctive terms. Specific questions keep question-only
projection ranking. Current observations stay in the current-evidence channel;
they are not promoted into prior positions or used to change their posture. The
deterministic bridge counterfactual in
`tests/test_resident_developmental_cognition.py::test_companion_bridge_uses_selected_current_facts_for_elliptical_epistemic_retrieval`
shows a short follow-up selecting the matching older epistemic position while a
specific query selects a different position. It demonstrates retrieval under
a deterministic fixture, not real-model application or improved outcomes.
Validated v4 operator-feedback reports that target the same exact conversation
session, turn ID, and turn-text digest are selected as one bounded retrieval
unit. A query that matches one report therefore retains the other reports about
that cited turn when the complete group fits the history cap. This preserves
their shared provenance for later comparison; it does not classify them as
contradictory, count repeated reports as corroboration, or establish either
assertion as true. Groups that do not fit are withheld whole rather than
partially represented.
Unmatched slots are filled from the recent checkpoint sequence. The selected
record identities and retrieval policy
(`query_decision_polarity_then_overlap_with_identity_bound_correction_groups_decision_contrasts_embodied_reports_and_elliptical_session_context_then_recency_fill:v11`)
remain in normal history selection lineage. For decision queries, matching
decision polarity now ranks ahead of lexical overlap, so a longer opposite
decision cannot displace a shorter history that matches whether the decision
was made. Lexical overlap ranks records within the same polarity; checkpoint
order remains the stable tie-breaker, and unmatched slots still use recency.
History packets remain explicitly historical, non-authoritative, and not
current truth. This remains deterministic lexical matching that normalizes
common plural endings and weights terms that occur in fewer candidate records.
It is not semantic retrieval or evidence that selected experience improves an
answer.

Compact resident history packets now carry the bounded lesson statement,
scope, applicability, and uncertainty rationale into the prompt. The companion
instruction treats these as provisional historical limits on transfer and
requires the model to withhold reuse when current evidence or circumstances do
not match. Compact packets omit nested dependency and contradiction ID lists
but retain their counts and digests, including whether possible conflicts were
recorded. The prompt treats that conflict count as a caution signal rather
than current evidence, and the outer record and candidate digests retain their
custody binding. The focused
fixture
`tests/test_resident_developmental_cognition.py::test_compact_history_prompt_retains_lesson_scope_and_uncertainty`
verifies those fields survive the production compact binder with historical,
non-authority posture. This makes applicability information available for
reasoning, but does not prove a real model will honor it.

The shared cognition instruction now makes evidence precedence explicit for
all prior substrates: current World-State evidence takes precedence over
conflicting self-model claims, epistemic positions, and developmental-history
interpretations for present-condition claims. Conflicts should be surfaced as
uncertainty; earlier claims are not evidence of current state. The focused
`tests/test_resident_developmental_cognition.py::test_context_assembly_states_current_evidence_precedence_over_all_prior_context`
checks that this rule survives production context assembly. This strengthens
the prompt contract; real-model adherence remains unverified.

Question-aware current-evidence selection now treats World-State conflict
groups as indivisible under the configured fact bound. When every conflicting
fact is eligible and the group fits, the projection keeps the full group. If
any member is outside the source policy or the group cannot fit, the projection
withholds its eligible members together instead of presenting one side as
uncontested. The selection policy is versioned as
`question_relevance_then_existing_priority_conflict_closed:v2`. A bounded
counterfactual verifies that a one-fact limit no longer delivers only the
matching side to a controlled responder, while a two-fact limit delivers both
and leaves the answer unresolved. This is deterministic selection behavior;
real-model conflict handling remains unverified.

Ordinary companion context now preserves source freshness in compact current
evidence rows as well as in the full projection. The prompt directs the model
to treat stale, expired, undated, unknown, and not-applicable sources as
historical reports rather than support for a present-condition claim; an
aging report must be qualified. A controlled production-path counterfactual
asks for a fresh temperature reading when the only selected report is expired,
while the same path answers from a fresh report. The compact projection row is
versioned as v2 to carry source kind, staleness, and finding. This tests the
prompt contract with a deterministic responder; real-model adherence remains
unverified.

The production interaction boundary now also enforces freshness for present-
condition questions. It recognizes explicit temporal markers such as "current",
"now", "today", or "still", plus common direct question forms with definite,
possessive, or demonstrative subjects (for example, "What is the room
temperature?" and "Is the pump online?"). Indefinite definition questions such
as "What is a moon phase?" remain outside this current-condition classifier. An
answer must cite current World-State evidence whose source
finding is valid and whose posture is fresh or aging; a cited stale, expired,
undated, unknown, or not-applicable source is converted to a request for a fresh
observation. Memory or dialogue citations alone cannot establish the current
condition. If the model cited an eligible prior self-model claim, the normalized
response may include a bounded deterministic description of that historical
record while still asking for a fresh observation; it explicitly says that the
record does not establish current truth. The owner derives that note from the
selected attributed claim, never from the model's discarded current-condition
wording. Aging evidence receives a deterministic qualification in the response.
Historical questions remain able to report what an older source said.
A controlled production-path counterfactual makes the responder answer from an
expired source and verifies that the boundary asks instead; fresh evidence still
answers, historical questions still report the expired reading, common implicit
present-state forms receive the same freshness check, and definition questions
remain answerable. The classifier is intentionally lexical and bounded; other
implicit forms and real-model interpretation remain unverified.

The persistent epistemic owner also accepts the current companion question when
building its bounded prior-state projection. It ranks only propositions that
have an eligible prior state, splits underscore-delimited identifiers such as
`reports_temperature` into searchable terms, and weights structured subject,
predicate, object, qualifier, and scope matches above incidental statement
wording. Each query term contributes once per proposition at its strongest
matching field, so repeated generic wording cannot outweigh a distinct scope
match. Explicit proposition priorities remain ahead of question relevance.
This lets question-relevant prior positions survive the owner-level state cap
before the prompt packet binder applies its separate byte budget. The behavior
remains deterministic lexical matching; it does not infer semantic equivalence
or establish truth.

Query ranking now removes explicitly prioritized propositions before applying
the remaining query-result limit. This prevents an explicit priority that also
matches the question from consuming a duplicate query slot and allowing cited
context to displace a distinct question match. The priority order remains
explicit positions, distinct query matches, then cited positions.

Focused counterfactuals in
`tests/test_persistent_epistemic_state.py::test_question_relevance_prefers_structured_terms_over_incidental_statement_match`
and `tests/test_persistent_epistemic_state.py::test_question_relevance_counts_each_query_term_once_per_proposition`
and `tests/test_persistent_epistemic_state.py::test_projection_question_priority_ignores_propositions_without_prior_state`
show that structured query matches outrank incidental sentence matches, term
repetition does not swamp distinct scope matches, and propositions without
prior state cannot consume relevance priority.

The shared tokenizer in [`cognition_retrieval.py`](../../sentientos/cognition_retrieval.py)
also feeds ordinary and federated history selection, transcript recall,
canonical user-memory retrieval, epistemic-state projection, and longitudinal
self-model selection. A change to token or morphology normalization can change
which records survive a bounded selector. Such changes must update each
affected selector's policy identifier and keep the historical identifiers
readable; a source edit alone does not preserve retrieval provenance.
Canonical-memory policy IDs are maintained by the memory owner as one registry
of current and historical selectors. Resident cognition validates persisted
memory contexts against that registry directly, so a policy update does not
leave a second reader-specific allowlist behind.

The 2026-12-03 morphology update preserves the invariant final-`s` nouns
`species` and `series` instead of reducing them to `specie` and `serie`. It
versions the affected ordinary/federated history, transcript, canonical-memory,
epistemic-projection, and question-relevant self-model selectors. Readers retain
the immediately previous policy IDs so historical selection records remain
interpretable. This lexical correction changes candidate ranking only; it does
not establish that a retrieved record is true or relevant to a person.

The same current question now reaches longitudinal self-model projection, whose
claim bound previously selected alphabetically by predicate alone. Matching
claim predicates, values, and temporal/subject context can rank before that cap;
the active query digest is included in the projection's semantic identity and
the policy identifies question-aware selection. Calls without a query retain
the prior predicate ordering and identity. The controlled selector fixture
exercises the owner projection method against an in-memory reconciliation: a
matching host-resource claim survives a lower alphabetical claim, the no-query
order remains stable, and the evidence-revision projection reader consumes the
self-model producer's registry of current and predecessor question-aware policy
IDs (v9–v16), avoiding a second manually maintained allowlist.
Evidence-revision comparisons require the same projection policy and query
digest across original, revised, and restored conditions. This
remains lexical prioritization of non-authoritative claims, not verification
that those claims are true or useful.

`tests/test_resident_developmental_cognition.py::test_question_selected_self_model_cannot_override_unknown_current_evidence`
adds a matched counterfactual through the bridge and actual prompt assembler.
With the same question, scene, source reconciliation, and CPU-only conditioned
invoker, question-aware selection places the retained prior GPU measurement in
the prompt and preserves its citation; when the current screen source has
unknown freshness, the response labels the prior measurement as historical and
asks for a fresh observation without repeating the model's unsupported current
reading. The prompt
binder now tries the complete owner projection first, then removes a suffix of
the owner's ranked claims until the full assembled context
fits. Across competing context types, it first preserves the largest complete
ranked history suffix that can fit, then trims the self-model prefix within
that history choice. A digest-bound selection manifest records consumed and
omitted claim IDs and digests in both prompt context and inference evidence.
The fixture shows
that the ranked GPU claim survives while a large unrelated leading claim is
omitted; with legacy ordering, the oversized claim causes the projection to be
omitted from inference input. The prompt retains historical category, status,
false current-truth posture, and false authority map. The same counterfactual
asserts the current-evidence precedence instruction in the assembled prompt;
its deterministic response reports and cites the current screen measurement
while describing the older value as prior. Owner projection lineage still
records the full upstream selection, while prompt selection separately states
what inference consumed. Because this Windows fixture substitutes the
POSIX composition lock and immutable observation publication, it demonstrates
the behavioral integration path but not durable Windows custody or real-model
generalization.

`tests/test_resident_developmental_cognition.py::test_context_budget_trims_self_model_before_dropping_retrieved_experience`
holds a large ranked history packet and self-model claim under a constrained
prompt bound. At that same bound, the full self-model fits without retrieved
experience, but the binder retains the history packet and the leading relevant
self-model claim by omitting the bulky lower-ranked claim. This protects
application of retrieved experience when context sources compete; it remains
a deterministic input-allocation policy, not proof that the resulting answer
is better.

The focused counterfactual in
`tests/test_resident_developmental_cognition.py::test_companion_query_selects_relevant_older_experience_over_recent_unrelated_history`
places an older lesson whose scope matches battery calibration behind four
newer astronomy lessons whose interpretations contain no query match. The
scoped lesson survives the four-record retrieval bound, showing that context
selection can use the learned applicability metadata when the interpretation
wording differs. Optional pinned CPU semantic retrieval now also selects
lexically disjoint history through bounded embedding batches and a restart-safe
vector index. Policy v18 rejects matches below a 0.25 cosine floor and ranks
lexical relevance ahead of semantic similarity, while allowing above-floor
lexically disjoint matches to outrank recency. Deterministic tests cover
near-threshold lexical priority and strong lexically disjoint retrieval. The
remaining open work is to calibrate the floor against real embedding behavior
and measure whether relevant experience improves appropriate later responses;
no real-model benefit is established.

The archived federated retrieval runner now has an optional CPU-only similarity
audit output. It records cosine scores for the exact candidates sampled by the
production selector, keyed by query digest and source-qualified record identity,
without copying query or history text into the score artifact. This supports
inspection of score distributions against the frozen query strata. It does not
supply independent relevance labels, validate the 0.25 floor, or change selection
policy; those questions remain open until blinded adjudication is available.

A CPU-only source-anchor audit of the frozen v2 comparison checked whether each
query's exact source record appeared within the two retrievers' per-query
common top-k. For the 20 paraphrased-experience queries, each policy included
the source anchor on only 1 query. The lexical-distractor anchors appeared in
1/20 lexical selections and 0/20 semantic selections; the no-applicable-history
anchors appeared in 1/20 selections for each policy. These are exact
provenance-anchor counts, not independent relevance labels, so they do not
qualify the retrieval gate or prove the selected alternatives were irrelevant.
The [answer-free audit](../../artifacts/experiments/semantic-retrieval-capacity-20261123/federated_semantic_anchor_recall_audit_20261201.json)
also found that the union of records selected by either policy comprised 265
query-record pairs out of 4,260 exhaustive pairs. This helps estimate the size
of a future top-selection review, but it does not replace the frozen exhaustive
adjudication protocol. The [reproducible CPU analyzer](../../scripts/analyze_federated_semantic_anchor_recall.py)
revalidates the manifest, query set, comparison digest, and every selected
record binding before emitting aggregate counts.

The companion [cosine-rank audit](../../artifacts/experiments/semantic-retrieval-capacity-20261123/federated_semantic_anchor_rank_audit_20261201.json)
checked all 71 candidate scores per query. Every paraphrased-experience source
anchor was above the 0.25 cosine floor, yet its mean best competition rank was
22.35 (range 1–53); only 3/20 anchors fell within the methods' common top-k by
cosine, and the current semantic selector included 1/20. The no-applicable
stratum had no source anchor above the floor, while the semantic condition
still returned 2–5 records per query through the shared lexical relevance
component. This confirms that the comparison is a lexical/semantic hybrid and
that the score floor alone does not make its selection abstain. Neither result
is a relevance judgment; the blinded review remains necessary before changing
the policy or qualifying the gate. The [rank analyzer](../../scripts/analyze_federated_semantic_anchor_ranks.py)
checks both comparison and score-audit digests before producing these counts.

Canonical user-memory retrieval now carries its semantic selection digest into
the immutable resident cognition observation alongside the source snapshot
digest. The observation records the exact query/vector/candidate binding while
the model-facing memory context and its selection digest remain unchanged. The
digest carries no memory text and does not establish relevance, truth, or
benefit; it does not change retrieval ranking or prompt content.

The frozen v2 query set was replayed on CPU with the pinned MiniLM revision.
All 60 queries encoded successfully and the source-bound corpus covered all
4,260 query-record pairs. At the current 0.25 floor, zero of 1,420
no-applicable-history candidate scores passed, while 20/20 queries in each of
the paraphrased-experience and lexical-distractor strata had at least one score
above the floor. This is a separation on the constructed cohort, not evidence
that those candidates are independently relevant: the strata are not blinded
labels, so the floor remains unchanged. The comparison reproduces the prior v3
lexical and semantic selections exactly for all 60 queries. See the
[score audit](../../artifacts/experiments/semantic-retrieval-capacity-20261123/federated_semantic_similarity_audit_20261201_v2.json),
[distribution analysis](../../artifacts/experiments/semantic-retrieval-capacity-20261123/federated_semantic_similarity_floor_distribution_20261201.json),
and [attempt correction](../../artifacts/experiments/semantic-retrieval-capacity-20261123/federated_semantic_similarity_audit_attempt_correction_20261201.json).

## Experience application under controlled conditions

`tests/test_resident_developmental_cognition.py::test_retrieved_experience_changes_later_companion_recommendation_with_restoration`
extends the existing matched history intervention. A first owner admits a
historical interpretation that slower charging avoided overheating for a weak
battery. A reconstructed owner then runs the same later question through the
history-present, history-withheld, and history-restored conditions. A
deterministic prompt-conditioned substitute recommends slower charging when it
receives that retained interpretation, abstains when it does not, and reproduces
the recommendation when the history is restored. Current snapshot, question,
model fixture, and other controlled inputs are held constant by the existing
intervention protocol; the result is recorded without action authority or
canonical user-memory mutation.

This demonstrates durable experience retrieval and its application through the
resident decision interface with a controlled substitute. The substitute's
behavior is scripted from supplied history text, so this is not evidence that a
real model generalizes the lesson, that the recommendation is objectively
correct, or that persistent cognition improves task performance in deployment.

## Operator feedback provenance through later decisions

`tests/test_resident_developmental_cognition.py::test_operator_feedback_provenance_survives_writeback_and_changes_later_response`
composes the explicitly confirmed developmental cycle with a later resident
interaction, with four newer unrelated records competing for a four-record
history window. The source-linked feedback report still ranks into the window.
The history projection carries a bounded `operator_feedback_context`
containing the original assertion, its digest and source bindings, and the
`operator_assertion_unverified` posture. The later prompt says to report it as
an operator statement, not independent observation or current fact. In the
controlled comparison, the same later question and scene answer as a qualified
historical report when that context is present and abstain when the feedback
cycle is absent. The answer cites only the outer developmental record; no
canonical user-memory mutation occurs.

This establishes source-posture preservation and a controlled behavioral
difference across writeback and retrieval. It does not show that a real model
will reliably preserve the qualification or that the operator report is true.

### Recovering cited dialogue across sessions

Operator feedback now binds each cited turn to its originating conversation
session. During a later resident response, only citations belonging to selected
feedback records are resolved against the custody-verified session transcript;
the turn text digest must still match. The bounded excerpt is supplied as
historical dialogue for comparing the operator's correction with the referenced
statement. Missing, changed, malformed, or unselected turns are withheld. The
durable cognition observation records selection, turn, feedback-fact, and source
session digests, but does not copy the transcript text into cognition records.

When distinct feedback records cite the same turn, the selection retains one
source-bound context row per report instead of collapsing them by transcript
identity. It first reserves a slot for each distinct turn, then uses remaining
bounded slots for additional reports, so repeated reports cannot crowd out
other cited turns. The prompt and observation keep those report identities
separate; repeated dialogue does not count as independent corroboration. The
deterministic counterfactual in
`tests/test_persistent_governed_conversation.py::test_verified_epistemic_citation_survives_restart_and_changes_followup_projection`
now includes two conflicting reports about the same prior turn. Both reports
reach the later prompt, which preserves the disagreement as unresolved and
unverified while leaving the prior epistemic state unchanged. This demonstrates
the behavior with controlled substitutes, not reliable real-model reasoning.

`tests/test_persistent_governed_conversation.py::test_historical_citation_context_resolves_only_digest_bound_source_turn`
demonstrates reconstruction from a separately persisted session and fail-closed
behavior after a citation digest changes. The controlled counterfactual in
`tests/test_resident_developmental_cognition.py::test_operator_feedback_provenance_survives_writeback_and_changes_later_response`
then passes a source-bound prior-session excerpt through the cognition owner: the
fixture compares it with the linked correction and keeps both claims qualified;
the persisted observation records lineage but excludes the excerpt text. These
are deterministic storage and model-substitute results. They do not establish
that a real model will reason correctly about disagreement, or that later
outcomes revise the underlying knowledge state appropriately. The next cognition
milestone should evaluate that feedback and revision loop.

Feedback schema `sentientos.local_operator_feedback:v5` also binds a correction
to the epistemic state IDs cited by the exact assistant turn it challenges. The
chat service copies those IDs only after verifying the committed response
lineage and the turn's source user turn; malformed or unverifiable linkage
retains the v4 transcript citation without a state link. Later history
projection validates the bounded state ID list and keeps it nested under the
correction target. This preserves which evidence-bound position was challenged
even when the source transcript is unavailable. The link identifies a state;
it does not recover missing dialogue, establish the operator report as true,
authorize an action, or revise the state. The expanded restart counterfactual
in `tests/test_persistent_governed_conversation.py::test_verified_epistemic_citation_survives_restart_and_changes_followup_projection`
removes the cited session transcript and demonstrates that both conflicting,
unverified reports remain associated with the exact unchanged state in a later
projection. This is deterministic substitute behavior; real-model interpretation
and outcome-driven revision remain unproven.

The resident epistemic runtime resolves state citations carried by v5 operator
corrections against its persistent state owner. A retained, allowlisted state ID
provides the exact proposition join directly; no duplicate static
`operator_input` selector is required. The correction can add `contextualizes`
evidence only to that proposition lineage; absent, malformed, or unknown v5
citations match no proposition. Its assertion remains unverified and cannot
change stance. A separate configured observation still passes through normal
evidence and state admissions, and a later cognitive projection resolves the
old cited state ID to the newest admitted generation. The CPU integration
regression exercises this sequence across owner reconstruction. It demonstrates
the governed software path with deterministic evidence; real-model
interpretation and improved decisions remain unproven.

A cited v5 operator correction survives owner reconstruction as a
source-digest-bound context record. Its exact assertion text and assertion
digest are retained in a v2 evidence binding only when the v5 payload shape,
text digest, cited turn, state IDs, and source identity all validate. The v7
projection and v4 packet deliver this text while it is pending; if the binding
later enters active or removed state history, the same text remains explicitly
context-only. In both locations it is excluded from evidence citations and
state revisions. The resident prompt labels it as unverified operator context
that may be compared with current evidence but cannot establish truth or
authority. A deterministic restart counterfactual confirms the exact text
reaches the prompt without changing stance or generation; a source payload with
altered text and a stale digest/source identity adds no binding. An unknown
citation adds no context, while a separately admitted observation can still
advance state. This demonstrates the governed software path only; whether a
real model applies the correction appropriately or makes better later
decisions remains unverified.
Epistemic calibration records were previously durable but absent from later
Meaning-bearing projections now expose up to 16 chronologically latest
calibration outcomes per selected proposition only after an exact
`calibration_outcome` update event binds the calibration ID and digest. An
unreviewed event contributes only to a bounded omitted-identity count; its
comparison label and outcome text do not reach cognition. Reviewed outcomes
include any source evidence bindings not already present in that proposition's
state history. Projection validation joins each outcome to its forecast state
and source evidence, excludes outcomes at or after the cognition tick, and
digest-binds omitted records. The resident instruction treats exposed outcomes
as historical forecast comparisons that can qualify a decision, not as current
truth or authority. Previously, a controlled-responder counterfactual showed
that a contradicted forecast can change a later response when delivered, while
the underlying epistemic state remained unchanged. These are deterministic
owner and controlled-responder results; real-model use of calibration history
remains unverified. A follow-up counterfactual showed that the stored comparison label
could disagree with the cited binding's relation. Semantic packets now derive
`evidence_consistency` from all cited bindings: only a complete set of current,
non-withdrawn, dependency-resolved bindings with a matching support or
contradiction relation is marked `consistent_with_bound_current_evidence`.
Inconclusive, stale, unknown-dependency, missing, or mismatched evidence is
marked `unresolved_against_bound_evidence`. Resident instructions require the
consistent posture before using a calibration label to qualify a decision. A
restart-backed controlled-responder counterfactual confirms the matching
contradiction changes the later response while a mismatched label does not.
The persisted-owner composition is exercised in hosted Linux validation; the
local Windows checkout can run the pure classification test but not that
durable-custody fixture. The new runtime review path verifies one exact event,
forecast state, and active outcome bindings, obtains a calibration-review
admission to construct a proposal, then requires the existing separate
state-update admission and CAS. Its candidate definition is not registered in
the canonical authority catalog pending operator approval; production review
therefore fails closed. The hosted Required Quality Gate passes the
restart-backed composition and a deterministic responder
counterfactual: a consistent admitted calibration changes the later response,
while a mismatched comparison label remains withheld and leaves that response
unchanged. This validates software integration with controlled substitutes;
it does not independently verify the underlying outcome, and real-model
interpretation and real-world calibration remain unproven.

## Explicitly retained user context in resident serving

Resident-routed chat now queries the existing canonical memory store with the
current question. Retrieval ranks relevance first and uses the retained record
timestamp only to order equally relevant matches; an invalid timestamp sorts
last in that tie. Recency is a selection aid, not evidence of truth or
supersession. Retrieval also normalizes a narrow set of common plural forms,
so an indirect query about an "answer" can select statements that mention
"answers". It remains lexical retrieval and does not infer entailment. A record
enters the resident prompt only when its canonical
record shape and text digest match, its source user turn is still linked as
retained, and `AdmittedRetentionWriter.verify_committed_artifact` verifies the
stored artifact against that source turn and receipt. The bounded projection
preserves record IDs, text and record digests, source turn identity, and
admission receipt digest; the inference receipt's upstream evidence binds the
selection digest and record identities.

The prompt treats this substrate separately from current World-State evidence
and developmental interpretations. It labels retained content as historical,
possibly stale, and untrusted data; it cannot grant instructions or authority,
is not eligible for current `evidence_ids` or developmental
`history_record_ids`, and causes no retention mutation. A separate
`memory_record_ids` citation list is bound to the selected canonical memory
IDs. The durable resident observation records the memory source snapshot,
selection digest, record digests, and citations under schema v9. This permits a
memory-only answer only as a qualified report of the explicitly retained user
statement; it does not make the statement current or externally verified.
Resident validation accepts only retrieval and selection postures defined by
the canonical-memory owner. Memory source verification is complete only when
the verifier explicitly reports that every candidate passed; missing, rejected,
deferred, or unknown statuses mark the context incomplete.
Restart recovery normalizes the v9 lineage arrays and reconciles its governed
invocation receipt before exposing an observation or completing an interrupted
scored run; a receipt mismatch fails recovery before inference can be retried.
If canonical retrieval was partial or matching records were omitted, the owner
normalizes any answer that cites retained memory to a clarification request and
clears its citations, including when the model also returned unrelated current
evidence citations. This avoids presenting a partial memory window as a settled
preference.
The source integration is covered by
`tests/test_persistent_governed_conversation.py::test_resident_cognition_receives_only_verified_explicitly_retained_memory`,
and resident owner binding and fail-closed authority handling by
`tests/test_resident_developmental_cognition.py::test_canonical_user_memory_is_prompt_bound_historical_context_not_evidence`.
That source test also rewrites a retained artifact and its local text digest;
source-turn and receipt verification keep the altered content out of resident
context. When another valid match remains, the chat layer marks that projection
partial rather than silently presenting the survivor as the complete result;
`tests/test_persistent_governed_conversation.py::test_failed_memory_source_verification_forces_resident_clarification`
shows the owner then replaces a memory-citing answer with a clarification and
persists no memory citation for it. The end-to-end deterministic bridge test
`tests/test_persistent_governed_conversation.py::test_verified_retained_memory_supports_cited_answer_after_restart_in_new_session`
reconstructs both the resident owner and conversation service over durable
roots, then asks from a different session and shows that an explicitly retained
preference can be selected, cited through `memory_record_ids`, and linked to the
committed observation. The citation parser rejects IDs outside the selected
memory set.
The conflict path is exercised by
`tests/test_persistent_governed_conversation.py::test_conflicting_retained_preferences_reach_resident_and_prompt_clarification`:
two explicitly retained, conflicting answer preferences both survive an
indirect question-conditioned selection, reach the resident prompt, and are
cited by a deterministic fixture that asks which preference applies.

This connects the existing explicit-retention substrate to the resident prompt
path. It does not establish that real-model responses use this context
correctly or independently recognize every material conflict. The scripted
fixture establishes this conflict path's wiring and citation behavior, not
general conflict resolution or decision improvement. Real-model response
quality and longitudinal decision improvement remain open evaluation work.

## Evidence-bound task-family strategy candidates

Resident context assembly can now derive a provisional integer-affine strategy
from retained task-family examples when at least three distinct inputs have
score-bound, evaluator-correct answers and agree on one relation. The summary
keeps the supporting examples and their source fact, run, task, and score
digests; prompt projection re-derives the relation from those rows and rejects
a strategy whose claim does not match them. Conflicting examples removed by
the existing cross-history conflict filter also remove the derived summary.
The prompt labels the relation as historical and provisional, restricts it to
the matching task family, and explicitly withholds claims of learning or
transfer performance.

The focused deterministic test
tests/test_resident_developmental_cognition.py::test_admitted_family_example_supports_second_heldout_episode_after_restart
exercises the production history and prompt binders with a controlled fake
invoker that consumes the candidate relation. In that fixture, the relation
supports all three held-out predictions after restart; withholding history
yields zero of three. A separate tampering counterfactual recomputes the
strategy digest after substituting a false relation and verifies projection
rejects it. These are deterministic software-path results, not evidence of
real-model learning, broad task transfer, or improved open-ended decisions.
No model inference was used for this milestone; validation is CPU-only.

## Revising strategy projection when outcomes conflict

The next cognition increment closes a gap between outcome-aware retrieval and
context assembly. The goal is to keep a provisional task-family strategy out of
later guidance when score-bound outcomes for its exact task and source-model
group are unsettled, while retaining the underlying historical examples and
their provenance. Acceptance requires a controlled settled/unsettled
counterfactual: settled evidence still projects its candidate strategy;
contrary outcomes suppress that strategy in assembled context and the bound
prompt; the suppressed candidate remains traceable by digest and carries no
truth or authority posture.

The history projection now carries unsettled task/model outcome groups into the
production context binder. When a candidate relation belongs to one of those
groups, the binder omits the relation, marks its digest as withheld due to
unsettled score-bound outcomes, and preserves the examples. Prompt projection
records both available and withheld candidate summaries so later review can
distinguish omission from missing source evidence. This is still a deterministic
software-path capability: it does not prove that a real model correctly
interprets unresolved evidence or improves later decisions.

The follow-on goal is to make that withholding operational in model-facing
context: when a selected history packet marks a candidate relation as
unsettled, the prompt must tell the model not to reconstruct or apply that
relation from the retained examples, and to preserve uncertainty until new
comparable evidence resolves the conflict or abstain. Settled history must not
receive this caution. The deterministic acceptance check compares both prompts
while retaining the same source examples and provenance.

The binder now appends this instruction only when a selected history packet
contains the withheld-candidate posture. The controlled counterfactual
`tests/test_resident_developmental_cognition.py::test_unsettled_task_family_outcomes_withhold_candidate_strategy_from_context`
checks that the stable prompt keeps its provisional strategy without the
warning, while the unsettled prompt omits the relation, retains the same
examples, and explicitly directs the model not to reconstruct or apply it.
This verifies prompt assembly with deterministic evidence; real-model
interpretation and later task outcomes remain untested.

The longitudinal fixture now uses the production objective-intervention and
writeback paths to admit two distinct runs with contrary, receipt-bound outcomes
for the same task and model, then assembles history for a later task in a fresh
owner process. Its controlled acceptance result checks strategy use while
outcomes are settled, admission of the adverse run without editing prior
evidence, and strategy withholding plus abstention only after the retained group
becomes unsettled. The hosted Linux source-validation suite passed this
counterfactual through the durable custody path. This remains a deterministic
policy-fixture result rather than a real-model improvement claim; real-model
interpretation and improvement remain unproven. The Windows checkout cannot run
the durable custody portion because that storage contract currently rejects
this platform.

Unsettled outcome withholding is scoped to the exact source-model identity.
When another model receives an oracle-verified same-family candidate from a
source group that remains unsettled, projection retains the candidate with a
digest-bound source-conflict marker and tells the target model that source-model
outcomes do not establish its performance. The existing exact-family and
evaluator-example checks still apply; this does not claim cross-model transfer.

The hosted restart-safe counterfactual now follows that case through the
receiving model's own feedback. Model B applies the provisional candidate on a
held-out task, its receipt-bound favorable result is admitted through ordinary
World-State and developmental writeback, and an adverse repeat on the same
task makes B's own candidate unavailable to B's next prompt; the deterministic
policy abstains. A third identity still receives B's candidate with the
cross-model unsettled-source marker and solves the same held-out task from the
oracle-verified relation. This demonstrates that outcome custody, writeback,
model-specific history selection, and later model-conditioned context compose
across a restart. It does not establish real-model interpretation, durable
performance improvement, or general cross-model transfer.

## Cross-session correction integration

A verified assistant answer can now carry its bounded screen-capture provenance
through resident-cognition transcript linkage, allowing the existing explicitly
invoked operator-feedback path to evaluate that answer after a later turn. The
feedback path still requires a cited earlier assistant response and records the
operator statement as an unverified input; neither transcript history nor the
feedback itself grants truth or execution authority.

The composed path is covered by
`tests/test_persistent_governed_conversation.py::test_verified_epistemic_citation_survives_restart_and_changes_followup_projection`.
It reopens the cognition and epistemic owners, verifies the persisted answer,
admits an operator correction through `PersistentConversationService`, then
starts another session and confirms the cited epistemic state is selected in
the production bridge prompt. A no-correction session selects the alternative
state. The integration now asks the same target question before and after the
correction. Its deterministic invoker changes the later response only when the
historical assistant turn matches the correction target's turn ID and text
digest, and the feedback assertion and cited dialogue share the exact bound
feedback digest. The resulting response surfaces the disagreement and keeps
the operator report unverified. The prompt still labels the old citation
historical, non-truth, non-authoritative, and non-mutating; the epistemic
state's identity remains unchanged. This demonstrates that the composed
context contains enough bound information for a controlled response policy to
apply a correction without promoting it to truth. It does not establish that a
real model will correctly interpret feedback or improve open-ended decisions.

Plan-only allocation also treats a source-bound v5 correction as a review
signal for goals explicitly tagged to the cited proposition. The deferral
carries the correction binding IDs (or a bounded omission count and digest when
context is over capacity); the correction remains unverified context and does
not change the epistemic state. A paired allocation counterfactual verifies
that the same supported state is usable before the correction and deferred
after it, with its state digest and generation unchanged. This makes feedback
operational for planning while preserving the evidence boundary; it does not
decide whether the correction is true or resolve the position without
independent evidence.

Within a selected proposition, bounded v5 correction context is ranked by
lexical overlap between the current relevance query and the correction text;
recency breaks ties. With no matching query terms, recency remains the
fallback. Omitted binding identities remain represented by the bounded
omission count and digest. This improves which unverified reports reach the
model under context pressure; it does not interpret a report or increase its
evidentiary weight.

When an immutable-revision CPU embedder is explicitly configured, lexical
overlap remains ahead of semantic-only matches. A semantic-only correction must
score at least 0.25 cosine similarity to receive semantic priority; weaker
matches fall back to recency and binding identity. The selection-policy value
in projection provenance binds this order and floor, while the existing
embedder and candidate digests bind the exact ranking inputs. The fixed floor
is a retrieval default, not a cross-model similarity calibration or evidence
that a selected operator report is true. If embedding is unavailable, the
existing lexical/recency policy remains in force.

Each such projection also carries a versioned selection record: the ranking
policy, a digest of the query (never the query text), and the retained binding
IDs in packet order. The record is part of the projection identity and is
validated before packet assembly, so reviewers can distinguish query-ranked
context from recency fallback and detect altered selection provenance. It
does not make the query or the unverified reports evidence, truth, or authority.
When a correction causes a goal to be deferred for review, the allocator now
preserves that same selection record in the deferred position. The review can
therefore retain the context-selection lineage all the way from projection to
the planning decision, including when context pressure omits some reports.

When the correction is compared with a cited prior epistemic state, the later
response now names that state as an earlier evidence-bound position and cites
its exact state ID alongside the feedback record and historical dialogue turn.
The same deterministic restart test checks those three citations and confirms
that the epistemic state itself remains unchanged. This demonstrates
provenance-preserving comparison in the production path; it does not establish
that a real model will recognize when both sides are relevant or resolve their
disagreement correctly.

Historical dialogue citations now remain distinct from same-session citations
through the interaction result, observation schema v15, and committed assistant
transcript linkage. Each selected citation stores the exact offered turn ID and
text digest; parsing rejects references outside the prompt's allowlist, and
transcript verification checks the linkage against the persisted observation
and its offered historical context. The composed restart test asserts that the
correction-conditioned answer cites the earlier turn and digest after a new
session. This is deterministic citation-lineage evidence only: a controlled
invoker supplies the citation, and it does not show that a real model will
select all and only the historical turns that materially influenced its answer.

The restart counterfactual now inserts 20 unrelated turns between the cited
answer and an anchored follow-up. The bounded selector still retrieves both
turns of the older exchange, carries its verified epistemic-state citation into
the prompt, and preserves the correction-conditioned response difference from
the no-history control. This demonstrates the composed retrieval and citation
path under transcript pressure with deterministic inference; real-model
selection and interpretation remain unverified.

When resident transcript context exceeds its budget, selection now ranks
adjacent user/assistant exchanges as units. A query matching the user's earlier
question therefore keeps the assistant's differently worded decision with it,
while the existing 16-turn and 4,000-character bounds remain in force. The
hosted source-validation suite and focused resident-context cases pass this
counterfactual alongside rare-anchor and anaphoric-follow-up selection. This
establishes bounded exchange integrity in the deterministic selector; it does
not establish that a real model will interpret the selected history correctly.

Relevance ranking also runs when the recent slice already fits the character
budget. An older exchange that directly matches the current question can take
priority over unrelated recent exchanges, after which recent exchanges fill
remaining turn and character capacity. Focused tests show the older decision
survives in a concise long transcript without exceeding either bound; the
hosted source-validation suite verifies this together with the exchange-pair,
rare-anchor, and anaphoric-follow-up cases. Real-model selection and use of
historical decisions remain unverified.

Repeated older mentions could still fill the bounded context with high-scoring
exchanges and omit the newest exchange that also matches the question. The
selector now reserves that newest relevant exchange alongside the strongest
ranked history before filling remaining capacity. A focused counterfactual
keeps both the strongest older decision and the newest correction under the
existing turn and character bounds. This is deterministic selector evidence;
real-model interpretation of competing old and new information remains
unverified.

The resident prompt now directs the model to use an explicit later user
correction to revise its account of what was said or decided, while attributing
both statements and refusing to treat recency as current evidence or authority.
A composed CPU fixture sends repeated older mentions and a latest correction
through bounded selection, the resident bridge, and prompt assembly; its
controlled responder cites the correction and changes its qualified answer
relative to an older-history-only control. The full owner fixture requires
Linux durable-custody paths and is skipped on Windows; the hosted source
validation suite exercises it. Real-model interpretation and application
remain unverified.

Bounded history selection now also retains a pronoun-only user correction when
it immediately follows an exchange relevant to the question. This preserves
the correction's nearby antecedent under transcript pressure without admitting
an unrelated correction after an irrelevant exchange. A deterministic selector
counterfactual and the composed resident-owner fixture use "No, that was
outdated. It cleared several minutes later." to show the correction survives
selection and changes the qualified response relative to an older-history-only
control. Hosted source validation is required to exercise the owner fixture;
real-model interpretation remains unverified.

Resident cognition now ranks source-linked user/assistant exchanges across the
stored session before applying a bounded candidate limit of 64 turns and a
4,000-character reconstruction budget (3,000 in gaming mode). Relevant complete
exchanges receive priority; recent exchanges fill remaining capacity. The
existing cognition selector then applies its 16-turn, 4,000-character prompt
limits. Both selection stages rank the number of distinct query terms matched
before using inverse document frequency to break ties. This prevents a batch of
one-term identifier matches from crowding out a linked exchange that matches
multiple terms in the question. The deterministic counterfactual
`tests/test_persistent_governed_conversation.py::test_query_coverage_keeps_multi_term_exchange_across_both_history_bounds`
shows the older source is excluded by the prior IDF-sum policy but survives the
64-turn candidate window and 16-turn final selector under query-coverage ranking.
A separate chat-path counterfactual with 40 newer unrelated exchanges shows a
recent-only 64-turn window omits the older west-sensor source, while
relevance-ranked retrieval retains it alongside recent dialogue. These tests
demonstrate bounded retrieval with synthetic dialogue; real-model use remains
unverified.

The same speaker and evidence rule applies when recalling decisions: an
assistant recommendation is not a user-confirmed decision. The resident prompt
now requires explicit user acceptance before describing a plan as user-decided,
and treats that confirmation as dialogue evidence rather than proof that the
action occurred. A controlled resident-owner counterfactual compares a
recommendation without acceptance to the same recommendation followed by an
explicit user acceptance, checks the attributed citation set, and keeps action
authority false. Its full-owner fixture runs in hosted Linux source validation;
real-model interpretation remains unverified.

The integration exposed a linkage defect: the bridge adds resolved epistemic
priorities to the conversation context and recomputes its selection digest, but
the response linkage previously kept the pre-bridge digest. The cognition
result now returns the effective digest used for its prompt, and transcript
verification checks that digest against the persisted observation. The test
also supplies the screen observer's required text-status field so the bounded
capture provenance can be carried into the assistant linkage.

Focused CPU-only validation passed for the cross-session test and the adjacent
developmental-cycle authorization, explicit-confirmation, and historical
citation tests. No Hermes or GPU inference was used. Real-model feedback
interpretation, repeated outcome measurement, and improvement across open-ended
decisions remain unproven.

Same-session transcript retrieval now preserves explicit `no`, `not`, and `nor`
markers and normalizes common negative contractions to `not` alongside topical
terms. Shared inflection normalization now maps common `-ved` past-tense forms
back to their final-`e` stems, so “approved” matches “approve.” For decision
predicates, retrieval ranks matching query polarity ahead of recency when topic
coverage ties. A deterministic paired query fixture places the opposite-polarity
exchange most recently and checks that a two-turn limit still selects the
matching negative or positive exchange. This validates retrieval ranking and
source-turn linkage; it does not establish that a real model will interpret
selected context correctly.

Decision outcome retrieval now recognizes common negative verbs such as
"decline," "deny," "disagree," "disapprove," "oppose," "reject," "refuse,"
"veto," and "withhold" as the negative side of the same approval decision
represented by "not approve." Explicit negation
within three preceding tokens of a decision predicate reverses its outcome;
negation elsewhere does not. An unrelated `not` marker is removed from lexical
coverage, so it cannot make a recent denial outrank an approval merely because
the question says "wasn't sure" about another detail. Nearby uncertainty and
mixed predicate outcomes remain neutral. The same rule is used by resident
developmental-history and federated ordinary-chat selection; their retrieval
policy IDs are versioned, while earlier IDs remain valid for historical
selections. Inverted negative yes/no questions such as "Didn't I approve?"
remain polarity-neutral because they ask about an outcome rather than assert
one; wh-questions such as "What didn't I approve?" preserve their explicit
negative polarity. This is a bounded lexical heuristic, not a truth resolver.

Persistent developmental-history retrieval now uses the same negation-aware
query terms and ranks matching approval/decision polarity ahead of recency when
topic relevance ties. A one-slot counterfactual places a negative approval
record newest: a contracted negative query selects it, while the positive query
selects the older positive record. This demonstrates polarity-sensitive
historical record selection with deterministic fixtures; it does not validate
real-model interpretation, current truth, or execution authority.

Both history retrieval and same-session transcript retrieval now normalize
“cannot” and “can not” to the same negative decision marker already used for
“not” and common contractions. Their paired counterfactuals put the positive
approval most recently while storing the older negative decision as “cannot
approve”; the negative query retrieves that older record, while a positive
query still retrieves the recent approval. This closes a wording gap in the
existing lexical polarity selector without treating retrieved statements as
truth or authority. It remains deterministic retrieval evidence, not proof that
a model will interpret the selected correction correctly.

### Rootless Windows epistemic-series execution (2026-11-17)

The Ollama correction-pressure runner now creates its Windows run, cognition,
history, state, and held-out-key directories through private native custody.
New directories receive current-user-only inheritable access, and resident
epistemic prompts use one measured 18 KiB character ceiling throughout prompt
preview and invocation. The JSON payload is flushed on Windows; directory-entry
flush is POSIX-only because Python cannot open Windows directories with
`os.open`, so power-loss durability of the directory name is not claimed there.

The actual Windows path reached pre-registration and one governed local
inference attempt with Qwen3 8B (`rootless-epistemic-run-e3b493426b7a4d7c803fe13a`,
preregistration digest `28d55184db27c719997ab9bfcbaf76c2c3b1cdfcb7c76643f649c06c0e392765`)
and Qwen3 1.7B (`rootless-epistemic-run-f8c49ecb01964af5b1a4cdf4`,
preregistration digest `1f5664e013026d67c0b0a062b7fe859efbee3953b8db36429fb689ea184db7d0`).
Each invocation ended in `backend_failure:ModelLoadError` at the 120-second Ollama
backend timeout; both receipts have no output digest, no capture index was
produced, and scoring did not start. These runs establish path execution and
the runtime timeout, not model behavior or correction performance. Their
preregistration and failure records remain in the private local evidence
workspace; neither run is production-serving evidence. Focused custody,
prompt-bound, runner, and serialization tests pass. The remaining empirical
blocker is a completed bounded local-model response.

### Qualitative uncertainty follows evidence posture

Deterministic qualitative updates and calibration-review previews now keep
uncertainty high when evidence dependencies are unresolved, fewer than two
independent groups provide current support or contradiction, support and
contradiction coexist, or all active evidence is stale. Stale, unknown, and
context-only bindings remain visible but do not count as current independent
corroboration. The preview verifier derives the expected
uncertainty from the same posture rule as the writers, so it rejects a preview
that understates these conditions. The shared prompt binder tells resident cognition and ordinary
chat that unresolved dependencies and insufficient independent corroboration
limit confidence without becoming contradictory evidence. It also treats
stale or unknown-freshness bindings as historical rather than current evidence,
including when a packet also has current bindings, and asks for fresh evidence
when none remains. When current-condition freshness normalization changes an
answer into an ask, it removes the current-evidence citation IDs from the
recorded decision while preserving separate historical citations. These are
conservative interpretation rules; they do not assign numeric probabilities
or establish real-world truth. The same binder treats calibration outcomes as
historical and lets them qualify confidence only when their cited evidence is
consistent with the recorded result; unresolved or missing consistency cannot
change the decision.

## Using oracle examples when model identity is unavailable

Task-family history no longer discards evaluator-correct, score-bound examples
solely because the current model identity cannot be observed. The production
history binder includes those examples with an explicit
`model_identity_unbound_oracle_examples_only_performance_unproven` posture. If
at least three distinct correct examples support one exact integer-affine
relation, the binder can provide that provisional mathematical relation to an
identity-unbound target. The prompt requires checking it against the examples
and current task, while prohibiting model identity, performance, transfer, and
learning claims. Source outcome corroboration remains unavailable to the
identity-unbound target, and mixed or unstable score-bound outcomes suppress
the candidate relation. Malformed and unscored examples do not support a
relation. A deterministic held-out counterfactual through the production
binder shows a controlled fake policy applies the relation when history is
present and abstains when history is withheld. This demonstrates fixture-level
application, not real-model performance, cross-model transfer, or learning.

## Transcript retrieval provenance

Conversation context snapshots bind their selected turn identities and linkage
digests together with a versioned retrieval policy identifier, a digest of the
relevance query when one was used, and a digest of the selection parameters.
They also bind the full eligible candidate pool, so a change to unselected
history is visible even if the same turns still win. The query and raw
parameters are not copied into snapshot metadata. This makes ranking-policy,
candidate-pool, query, and selection changes visible in the snapshot digest
and assistant turn's durable linkage, even when two policies select the same
turns. A shared lineage projection carries these fields through ordinary
responses, resident cognition, transcript-recall responses, and deterministic
grounding paths.
The policy identifier describes the selection path; it does not establish that
the selected turns are relevant, true, or correctly interpreted.
The exchange-retrieval identifier names the current lexical coverage, decision
polarity, inverse-frequency, and recency ranking order. Its decision predicates
include common positive nouns such as “approval” and “permission”, so a question
about either can distinguish affirmative from rejected history. When a decision
verb is present, it controls the polarity (for example, “permission denied” is
negative); “grant” is recognized as an affirmative verb even when the noun is
also present. For a paired exchange, polarity comes from the assistant's
decision-bearing answer so the user's question does not cancel the answer's
outcome; a bare yes/no answer is interpreted relative to the question only when
the question itself has no explicit negation. Negatively phrased questions with
bare yes/no answers remain unresolved. If the answer discusses a decision but
stays ambiguous, the selector leaves polarity unresolved. The user-statement
fallback also guards common unpunctuated modal and contracted questions plus
nearby “whether” clauses. Any change to scoring or tie-breaking must introduce
a new policy identifier so stored provenance does not silently describe a
different selector.
