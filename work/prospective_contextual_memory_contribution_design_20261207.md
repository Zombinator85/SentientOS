# Prospective contextual memory contribution design

## Status update after the December 7 cognition review

Several prerequisites in this earlier design are now implemented locally:

- The strict objective-task path accepts committed v7 recurrence-context
  bindings while retaining legacy schema handling.
- The canonical run/score owner and resident history projection carry the
  binding; `HistorySupportEvidenceOwner` requires the retained descriptor and
  canonical score projection to agree, and binds it into the candidate digest.
- Resident history retrieval filters v7 examples to the same stable context.
- Resident retrieval now scans available history newest-first for a `changed`
  marker on that context. For a later stable target, older examples are cut
  off at the newest marker; stable records after the marker may supply a
  replacement. An unverified marker also causes a conservative cutoff, with
  separate metadata indicating that its projection did not qualify. A target
  currently marked changed still withholds all prior examples. Allowlisted
  runs apply this rule only to records in that allowlist, scanning those
  records in checkpoint chronology even if the allowlist was supplied in a
  different order. This preserves the experiment's declared history boundary.
  Records superseded by the cutoff are also excluded from later recency fill,
  so family-filtered examples cannot re-enter through general history
  selection; metadata records the superseded-record count.
  The source-level guard depends on
  the change marker being retained in accessible history; it does not
  establish domain semantics for a context ID or protect a deliberately
  withheld correction record.
- Verified intervention-run projections retain the committed objective task
  descriptor, and resident fact projection carries its recurrence binding
  into task-family evidence. The resident composition checkpoint now also
  retains the recurrence binding alongside a completed objective measurement,
  independent of knowledge-fact selection. Full-history retrieval reopens the
  exact request and re-verifies its measurement before accepting a changed
  event as a boundary. If the marker exists but its request/run cannot be
  verified, it conservatively cuts off older examples without qualifying any
  candidate. History-withheld and explicit allowlisted retrieval do not consult
  this event ledger. This closes the selected-fact writeback bypass for ordinary
  full-history retrieval, while keeping provenance and history-scope limits
  explicit.
- The December 7 synthetic CPU replay exercised six distinct source rules on
  24 support-free targets. It established bounded selector/executor behavior,
  but the source and target truth still came from the same synthetic cohort
  builder. It did not establish use of resident-history candidates.
- `inventory_history_affine_candidate_diversity.py` now retains context ID,
  status, and posture next to each owner-reverified source reference in its
  private inventory. Its ordinary CLI summary strips those source bindings.
  The v2 inventory also separates no-family-example records, withheld
  candidates, candidate statuses, and sanitized source failure codes, so a
  later acquisition review can distinguish zero yield from verification
  failures without exposing source identities.

The remaining decisive gap is the boundary between those components: supply
the contextual selector with candidates rederived from actual retained
history, and compare them with independently owner-attested target contexts.
The selector must re-resolve source evidence at consumption time; a private
inventory digest alone is not authority. Do not describe the synthetic replay
as a resident-history result or a prospective estimate.

The latest owner-backed readiness audit reverified both candidates in the
available generic-family bank, and confirmed that neither source has a
recurrence-context binding. The existing fail-closed gate correctly cannot
apply them by context. The next source-acquisition cohort must therefore
produce scored resident-history records with an owner-verified stable context
binding; building more targets around these contextless candidates would not
close the gap.

The full private archive was also scanned structurally: all 29,244 record files
across 545 history stores parsed, and all 153 generic-affine task descriptors
were contextless. This establishes that the current archive has no
context-bound candidate for the contextual selector to consume. It is a field
coverage scan rather than owner revalidation; the two usable candidates above
were separately reverified. A mode-`0600` receipt binds the scanned roster and
the [coverage auditor](audit_history_context_binding_coverage.py); it does not
expose record paths, context IDs, rule parameters, or support rows.

Static tracing found no missing context field in the intended future writeback
path: v7 task parsing validates the context ID/status; canonical run projection
retains the task descriptor; resident writeback stores it in the selected fact;
the resident-history projection carries it into source examples; and
`HistorySupportEvidenceOwner` requires it to agree with the canonical score
projection before induction. This is source-level evidence only. The decisive
next step is one scored v7 source task passing through this full path, followed
by a fresh private-record audit and owner revalidation before target generation.

The review also recommends a current-support-only CPU baseline and explicit
information-flow tracing. An existing affine baseline covers the older
four-support-pair transfer cohort, where current support identifies the rule;
it does not apply to this support-free contextual cohort. For this cohort, the
current-only arm already froze abstentions on every target, as expected when
the target supplies no identifying observation and no retained candidate is
available. The next contextual comparison should preserve equal target inputs
and execution capability, while the target owner—not a family registry or
candidate induction code—attests context identity and change status.

## Purpose

The existing affine transfer cohorts answer whether Hermes can use a retrieved
rule under controlled prompts. They do not establish that retained history
adds information to the complete system: the target support already identifies
the affine rule, and the available retained source candidates all encode the
same mapping. The three frozen multisource prompt packages can measure
repeatability across source records, but not cross-rule generalization.

This design addresses the system-level question separately:

> With the same current observation and execution capability, does a fixed
> SentientOS make better later decisions because it retained independently
> scored experience about a recurring context?

This is a bounded memory and applicability study. It does not claim model
weight learning, open-ended transfer, or resident adoption.

## Task environment

Use a controlled recurring environment whose public contract states that a
context key identifies a stable rule until an explicit change marker appears.
The rule family may be a bounded DSL already supported by the experimental
candidate path. A task instance presents a context key and fresh queries; it
does not provide rule examples or answers. The target builder owns the hidden
context-to-rule table and scoring keys.

Before any source candidate is inspected, the builder commits to:

- the rule DSL and admissible parameter range;
- an OS-random context-key roster, assigned independently of rule parameters;
- source, target, changed-context, and unseen-context task counts;
- probe ranges, sampling seed, abort conditions, and scoring dispositions;
- private target keys and public task digests.

The registry may declare the DSL and numeric safety bounds. It must not expose
context-specific parameter values. Context keys must not encode or derive from
the rule, candidate digest, task index, or sampling seed. The target builder
must not select positive targets after inspecting which source candidates
survived.

## Experience acquisition and eligibility

Acquire source episodes through the existing receipt- and score-bound history
path. Count attempted sources, zero-yield sources, eligible examples, and
distinct induced rules separately. A candidate is eligible only when its
evidence owner re-resolves the source record, invocation receipt, and
independent evaluator outcome. Candidate induction may use source observations
and source score labels; it may not read target keys, target rule parameters,
or a registry lookup keyed by the target context.

The local history-rule packet now binds a recurrence context read from the
verified source descriptor and matched against the canonical score owner's
projection. The candidate digest includes the binding, and consumption
re-resolves its source. This is a provenance bridge, not proof that an
arbitrary context ID has domain meaning. A caller-supplied context label,
matching task-family string, or candidate digest alone is not enough to show
that two episodes share a regime. The target owner still must independently
attest its context binding, and applicability must compare those owner-issued
bindings without opening target answer keys.

The current code path has several concrete propagation points:

| Owner | Current boundary | Remaining work |
|---|---|---|
| Objective task | The strict request parser accepts committed v7 recurrence-context bindings and retains legacy schema handling. | Keep the binding opaque and independently generated from rule parameters in future cohorts. |
| Canonical run/score owner | `DevelopmentalExperimentStore.load_verified_task_family_score_support` revalidates runs/scores and projects v7 context from the canonical descriptor. | Preserve source revalidation; never accept a caller override. |
| Resident history owner | Writeback and `_project_task_family_history_examples` carry the verified v7 binding; retrieval filters stable context. | Demonstrate that the live source record and target owner use the intended context semantics. |
| Historical evidence adapter | `HistorySupportEvidenceOwner` matches the retained descriptor to the canonical score projection, binds context into the candidate digest, and rechecks both owners on consumption. | Feed these rederived candidates into the contextual selector; do not trust an inventory artifact as candidate authority. |
| Target support owner | `verify_cohort` attests synthetic support against its private target task definition and binds the public request. | For a v7 recurring-context task, attest the same context binding and the private stable-rule relation without returning target parameters or scoring keys. |
| Applicability certificate | `certify_history_rule_applicability` currently matches generic affine rules using current support. | Add a separate context mode that compares independently owner-issued bindings and change/conflict status; do not weaken the existing support-based path. |

The v7 identity must be randomly assigned independently of rule parameters and
must be covered by the salted task commitment. A source audit found that the
main model-replacement artifact store and durable-learning reconstruction
already accept v7. The synthetic model-replacement rehearsal's task
reconstruction had been dropping the family schema, response contract, and
recurrence-context binding; its parser now preserves those fields, rejects
unknown declared task schemas, and its preparer can construct an opt-in v7
fixture. The historical-examples journal had a separate v6-only private task
loader; it now round-trips v7 recurrence fields and response contract v3 in a
new private plan schema while retaining older plan formats. These are static
implementation findings; no runtime replay was performed. The changes are
plumbing, not scored model evidence. Recheck them when either plan schema
changes.

Require several independently acquired candidates with genuinely distinct
rules for any cross-rule claim. The current seven affine source-task
candidates all induce the same rule and therefore do not satisfy this
requirement. Do not relabel repeated records as distinct mechanisms. If the
existing archive lacks diversity, run a bounded source-acquisition cohort
under the frozen eligibility procedure and preserve all failed attempts.

## Prospective target roster

Generate targets from the precommitted environment table, independently of
candidate success:

1. **Recurring context:** same context key, same stable rule, fresh task
   digest and probes. This is the positive memory opportunity.
2. **Other known context:** another acquired context key with a different
   rule. This tests selecting the right candidate from a bank.
3. **Changed context:** same prior key plus an explicit change marker. The
   prior candidate must be withheld until newly scored evidence qualifies a
   replacement.
4. **Unseen context:** a new key with no acquired history. The expected
   disposition is uncertainty or abstention.
5. **Conflicting history:** two incompatible, independently qualified rules
   under the same key. The expected disposition is uncertainty, not
   last-write-wins selection.

Targets contain no support examples that identify the current mapping. All
current task fields, including context key, change marker, probes, and answer
contract, are identical across policies. The exact answer key remains private
until all outputs and receipts are frozen.

## Policies and diagnostics

The primary system-level pair is:

| Policy | Current task evidence | Retained candidates | Execution |
|---|---|---|---|
| Current-only | Context key, change marker, queries, contract | Withheld | Same bounded DSL executor |
| History-enabled | Identical | Frozen, owner-verified source bank | Same bounded DSL executor |

The current-only policy must not receive hidden target parameters or target
support. It may use the declared task contract and the same generic solver as
the history-enabled policy. On an unidentifiable target its correct action is
to abstain. The history-enabled policy may execute only a candidate whose
context scope is owner-verified and whose current context is not marked
changed or conflicting.

Keep the following diagnostics separate from the primary pair:

- owner-verified acquisition yield and distinct-rule count;
- host applicability decisions and certificate failures;
- deterministic execution correctness and abstention;
- optional Hermes use of the selected rule, under a separate matched prompt
  comparison with no added arithmetic-check or anti-copy wording;
- full-bank exposure as a model-only false-application diagnostic.

The CPU executor is a legitimate complete-system policy for exact rules. A
Hermes prompt result measures model use of retrieved knowledge, not whether
the host system can exploit it. Do not collapse these claims.

## Outcomes and analysis

Primary outcomes are task-level correct answers on recurring contexts and
correct dispositions on changed, unseen, and conflicting contexts. Report
coverage, incorrect answers, inappropriate withholding, false application of
another candidate, and resource cost. For answer vectors, score probes as
within-task measurements; treat independently acquired rules as the units for
cross-rule generalization. Report candidate-level and task-level paired
results. Do not treat multiple probes under one rule as independent learning
events.

The primary comparison holds the current observation and executor fixed; the
only information difference is the owner-verified retained candidate bank.
An improvement on recurring contexts, paired with correct withholding on
changed and unsupported contexts, supports the narrow claim that retained
experience contributes to decisions in this declared recurring environment.
It does not establish natural prevalence or general task-family transfer.

## Failure gates and next decision

Abort the cohort before inference if any target rule can be read from a
registry, source candidate induction can access target data, context keys
correlate with rules, owner receipts fail, or the committed roster cannot be
generated without manual target selection. Preserve the abort and all source
attempts; do not reseed until a new protocol is frozen.

The precommit digest alone does not prove when it was created. Report the
cohort as controlled synthetic unless an independent timestamp or witness
establishes ordering before source-candidate resolution. Keep the target
builder's hidden rule table and task keys under their separate owner.

If the archive cannot supply several distinct owner-verified rules, perform a
bounded source-acquisition cohort rather than running another same-rule
replication as though it established generalization. If acquisition succeeds
but the host gate misselects or over-applies, repair applicability before
model prompting. If the host succeeds and Hermes does not, retain executable
knowledge as the system path and study model-use behavior separately. After a
positive prospective result, test restart persistence and then correction
after independently scored evidence changes a context.

## Relation to existing work

The frozen multisource packages described in
[`prospective_history_rule_behavior_protocol_20261208.md`](prospective_history_rule_behavior_protocol_20261208.md)
remain useful exploratory replications for one affine rule. Do not modify,
rerun, or pool them into this design. The support-only affine baseline and
information-flow audits remain valid for their original cohorts; this design
changes the target question so the target itself does not reveal the rule.

### CPU implementation status

The source-side context binding is now represented by the opt-in affine
family task schema v7. `ObjectivePredictionTask` validates an opaque
`ctx_<64 lowercase hex>` identity and a `stable` or `changed` status, includes
both in the task specification and salted commitment, and places them in the
public task descriptor. The canonical score owner re-resolves that descriptor
and includes both fields in its score-support projection.
`HistorySupportEvidenceOwner` requires the record descriptor and canonical
score projection to agree before issuing a packet; induced candidates carry
that binding and mixed-context or mixed-status bundles are rejected. Existing
v1-v6 tasks keep their prior serialization.

The existing history applicability verifier now issues a separate
context-bound certificate when either side carries a context binding. It
selects only when the source and target IDs match, both statuses are `stable`,
and the target owner audit explicitly verifies both the context binding and
its relation to the private rule. The support-owner verifier can now parse v7
private support-oracle artifacts and issue an opaque per-task context-to-rule
binding receipt; within one cohort it rejects conflicting rules marked stable
under the same context ID. The affine cohort builder now emits v7 tasks,
assigning an OS-random context ID per task pair and carrying it through the
task commitment, public request, private support oracle, and induced candidate.
The source and paired target share a stable ID, allowing the owner audit to
check their within-cohort rule consistency. Bounded candidate induction now
retains the context binding, and guideline applicability requires a matching
stable context in addition to a matching family and rule; changed or
mismatched contexts are withheld. The builder has a `--support-free-targets`
mode that leaves verified support only on source tasks. The new
`contextual_memory_application.py` path revalidates the complete source roster
and target owner audit, selects only one stable matching context rule, and
produces paired current-only/history-enabled CPU answer vectors without
opening target keys. The `--support-free-targets` profile includes recurring,
changed, and unseen targets: changed targets reuse a context ID with a
different private mapping, and unseen targets have no source candidate. The
owner audit checks stable-rule consistency, changed-rule difference, and
source/support-to-target probe separation. The separate
`score_contextual_memory_answer_pairs.py` scorer revalidates all frozen answer
vectors before opening any target key, then reports answer accuracy and
correct select/withhold dispositions separately. This executable
controlled-synthetic path was run once on a six-rule support-free cohort. The
history-enabled CPU arm answered all 72 recurring probes correctly and
withheld on six changed and twelve unseen tasks; the current-only arm abstained
on all 288 probes. The complete result and custody digests are in
[`contextual_memory_cpu_replay_20261207.md`](contextual_memory_cpu_replay_20261207.md).
The source candidates came from synthetic source-task support, not resident
history, so this is a mechanism replay rather than evidence of resident
historical benefit. Resident task-family retrieval now treats an opt-in v7 recurrence
context as an eligibility boundary: it keeps only examples carrying the same
stable task-commitment-bound context, and a changed target withholds all prior
context examples. Legacy tasks keep their prior retrieval behavior. This is a
retrieval boundary, not a context registry or learned candidate-admission
policy; the opaque ID's domain meaning still depends on the task producer, and
no cross-cohort context registry exists.

This document is a design record, not a target cohort. In the separate replay,
all outputs were frozen and revalidated before the scorer opened the private
target keys. No model inference or resident candidate adoption occurred, and
the resident retrieval boundary does not grant execution or authority.

## Resident source-acquisition gap

The CPU support-only baseline and the exact information-flow trace answer the
two immediate checks from the Dec 7 cognition review for the legacy affine
transfer cohort. The former shows its four target support pairs identify the
affine rule; the latter shows that source qualification consults the registered
mapping for the fixed source family, while target applicability induces a rule
from public target support and does not query a fixed target-family mapping.
This supports an interface or execution claim for that cohort, not incremental
memory value. The target builder also intentionally makes positive targets
match a source rule, so its result remains candidate-conditional.

The synthetic v7 builder exercises context-bound ownership and retrieval, but
it writes synthetic source examples and induced candidates directly. I added
an opt-in path to the existing resident source-task planner: task-plan schema
v4 and source-cohort schema v7 carry family-contract-v7 tasks. Each mapping
slot receives a stable opaque context ID derived by HMAC from the private
roster key, roster seed, and pair ID; the planner reconstructs it during
verification, and cohort verification requires one shared ID across that
mapping's source slots and distinct IDs across mappings. Existing v2/v3 roster
and v5 task plans remain the default. The resident runner accepts the new
cohort schema and continues through its existing score, writeback, and history
owner path.

At the time this passage was written, the private-plan round trip had not yet
been performed, and the dirty worktree prevented creating a plan with a valid
source-revision binding. The later [context-bound history CPU
preflight](context_bound_history_cpu_preflight_20261207.md) supersedes those
preparation statements: it reconstructed the frozen v7 plan from its roster
and commitment key (18 pairs and 54 slots), revalidated the fixed schedule
(`sha256:30a6c8546f6ae349b2b805b829c809b839f61b2cffd1ef83398192ac1399d5dc`),
and confirmed a clean dedicated checkout at pinned revision
`322493793beab47899746699b22b1197467a4d66`. It did not run inference. The
scheduled 162-call source cohort remains unrun, and the retained archive still
has no recurrence-bound v7 affine candidates.

Before source inference, freeze a separate prospective target-generation rule
that does not inspect the acquired candidate, and retain changed and unseen
contexts in the roster. The target owner must attest context-to-rule
consistency without returning hidden target parameters or answer keys to
candidate selection. Report acquisition yield, context retrieval,
current-only versus history-enabled behavior, and exact execution separately.
No model inference or resident authority change has been made.

### Resident-history application bridge

The source planner alone does not complete the memory comparison. The
synthetic `contextual_memory_application.py` path reads source request and
candidate artifacts emitted by `prepare_affine_verified_guideline_cohort.py`;
it does not yet consume a candidate reinduced from
`HistorySupportEvidenceOwner` packets. The separate
`verified_guideline_applicability.py` adapter does reverify resident history,
but its context-bound branch still withholds a stable matching rule when the
target has no support examples: after checking context identity, it falls
through to the minimum-three-support requirement. Its target-owner receipt is
opaque, and the adapter does not bind the historical task plan to the target
context owner through a shared private roster.

The source-plan bridge now re-resolves each historical candidate against the
v7 source task plans and emits only an opaque receipt. A new target preparer,
`prepare_shared_roster_context_targets.py`, freezes recurring, changed, and
unseen support-free targets from the verified v3 source roster. It copies the
private roster and key into the owner-only target cohort, derives the same
stable or unseen context IDs, and keeps target mappings in support-owner files.
The support-owner audit now verifies those task-to-roster relations and binds
the roster digest into its receipt. The applicability adapter permits
support-free stable-context selection only when source plans and target owner
both reverify against the same roster digest; changed and unseen contexts
remain ineligible.

At the time this design note was written, no target cohort had been prepared
or audited through the new path, no source task had passed the resident
score/writeback route, and the available worktree could not meet the clean
source-revision gate without sweeping in unrelated changes. That status has
since been partly superseded by the CPU-only preparation and revalidation
recorded in the [context-bound history preflight](context_bound_history_cpu_preflight_20261207.md).

The v2 target cohort is now prepared and its support-owner/context roster
audited. The v7 source plan is frozen at digest
`sha256:134a0ba7b5c9c7e8e0bd8dd4c1c7798df7437342953ffc0285d7a675e4f2133d`,
and the exact clean source checkout at revision
`322493793beab47899746699b22b1197467a4d66` and its 162-call schedule were
reverified. The source-to-target handoff, CPU roster builder, and replay-first
scorer are prepared; a source-owner schema mismatch in the roster builder was
corrected before candidate outputs exist. The schedule still records
`inference_performed: false`, no source candidate bank or resident round trip
exists, and no behavioral result has been produced. Thus the experiment is
better prepared, but the resident-history claim remains unmeasured. Do not
infer behavior from static checks alone or relax the generic support
threshold. The next meaningful milestone remains executing the frozen source
cohort when GPU access is available, then verifying its history writeback and
replaying the pre-frozen target cohort before scoring.

I also checked the earlier recorded private v3 source plan on the separate
published cognition checkpoint. That plan was explicitly unexecuted and
predates this v7 recurrence-context contract, so it cannot stand in for the
needed context-bound source acquisition. Its existence does not unblock this
measurement.
