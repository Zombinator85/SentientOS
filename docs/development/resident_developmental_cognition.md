# Resident developmental cognition composition

Resident cognition may receive a separately keyed `prior_self_model` only under
explicit longitudinal runtime configuration. It is never merged into
`current_evidence` or `developmental_history`. The daemon runs cognition before
same-tick reconciliation, and receipts bind the exact earlier projection and its
claim/source identities. Current evidence controls current-condition reasoning;
prior representation may be useful, stale, contradicted, incomplete, or
irrelevant. Neither substrate grants authority.

Persisted developmental records, writeback receipts, and the runtime-admission
ledger reject duplicate JSON keys and non-finite numeric values before their
canonical bytes, identities, or admission bindings are reconstructed. Model
outputs interpreted by this writeback path pass through the same strict
parser.

The resident owner applies the same strict numeric and duplicate-key parsing to
its persisted composition checkpoints, cognition observations, objective
requests, and probe captures. JSON constants such as `NaN` and `Infinity`, as
well as numeric exponents that overflow to infinity, fail closed before state
reconciliation or prompt reconstruction.

For an explicitly selected configured proposition, the read-only epistemic
trace emits schema v2 after non-repair verification of mutation receipts and
owner transactions. Incomplete recoverable custody remains unresolved during
inspection. Each update generation includes its added and removed
evidence-binding IDs and the active binding set reconstructed from the
append-only event lineage. The trace checks immutable evidence, state, and event
identities; contiguous state generations; predecessor links; and event-to-state
coverage. Each reconstructed set must match its successor state's evidence-set
digest, support and contradiction references, freshness, and unresolved
dependency posture. The final replay must match current owner membership and
state. Owner and receipt inventories are compared across reconstruction to
reject a concurrent append. When a cognition tick is supplied, the optional
prior projection is selected for the traced proposition, uses non-repair
verification, and is omitted when that state is not prior to the tick. The
tick must be a nonnegative integer and is validated before projection work
begins. These
checks connect recorded evidence to state without establishing that a
proposition is true, that a model relied on the evidence, or that learning
occurred.

The optional [developmental cognitive-model replacement experiment](developmental_model_replacement_experiment.md) consumes frozen read-only projections and separately governed endpoints. It is not part of resident cadence and cannot mutate activation, serving, history, or canonical explicit-user retention.

When a selected historical model-replacement fact contains a verified v3, v4, v5, or v6
writeback projection, resident cognition can retrieve its five-condition
selective measurements as a typed `model_replacement_selective_measurements`
report. The reader rechecks the projection's fact, source-record, projected
payload, and projection digests, then checks the condition order and count /
coverage consistency, including that selective accuracy is undefined exactly
when no probes were answered, before exposing the metrics. The report remains
historical, non-authoritative, and explicitly does not establish improvement;
coverage and abstention are measurements, not objectives. Raw run payloads,
unbound projections, and v1/v2 interpretation-projection schemas do not enter
this report. Run record v2 additionally carries the digest-bound actual
condition execution order; resident cognition checks it against the four legal
counterbalanced schedules and preserves it in the typed role. Historical run
record v1 retains canonical order. The role treats execution order as schedule
metadata for reading call-position effects, not as evidence that position
caused an outcome. It also preserves whether v3 condition-start digests link the
observed sequence, whether v2 starts bind positions without linking them, whether
legacy starts lack that witness, or whether an older World-State projection
contains only the run-level order claim.
Interpretation projection v6 is required for run record v2 and retains that
order and its evidence posture under the projected-payload digest.
Campaign World-State record v3 carrying report schema v7 is separately
validated before becoming a `model_replacement_condition_order_evidence` role.
The reader recomputes each embedded condition-start digest and predecessor link,
checks that each predecessor was recorded completed, and requires five completed
condition rows for a completed run before retaining its order-evidence posture.
Report v6 records remain
readable with the weaker run-record-only interpretation. Prompt-budget compaction
also retains posture counts and the explicit authentication/time limit so
writeback does not upgrade a legacy order claim.
The chain posture describes digest-linked journal structure under the runner
protocol; it is not a trusted timestamp or an externally authenticated log.
The reader recomputes position counts from the trial schedules and checks that
every condition's output digest and bounded score summary matches its trial and
execution position. The role can be retrieved and retained under prompt-budget
compaction, but is described only as historical schedule evidence; it does not
estimate or establish an order effect. The writeback selector gives this
versioned campaign record its own bound aligned with the campaign projection
limit, rather than the smaller generic single-fact allowance. Before writeback
inference, a deterministic aggregate summarizes schedule-variant coverage and
condition-by-position output diversity and score counts; the complete
digest-bound campaign fact remains in the stored candidate.
The historical lexical ranker also recognizes the typed condition labels,
metric names, and lineage / evaluator field names, so questions about model
identity, continuity assessment, score provenance, coverage, accuracy, and
abstention can retrieve the report without using opaque digests or score values
as relevance signals. When prompt-budget compaction is needed, query-relevant
selective-measurement summaries can be retained alongside compact receipt
summaries; the packet binds the full report set and records per-type omissions.
Primary resident-cognition and ordinary-chat instructions direct the model to
use this typed role for measurement questions while keeping correctness, answerability, coverage, and
selective accuracy distinct and avoiding claims of learning, transfer, or
model preference. The role also carries the bounded model A / model B lineage
and an identity-digest comparison when both identities are available. This
comparison identifies only the recorded identity relation; it does not prove
model use, cognitive continuity, or cross-model transfer. The typed report also
retains the experiment's bounded continuity assessment so later cognition can
see which links were assessed and which remain unestablished. A valid ordered
score-digest vector is retained as provenance. When the score contract is also
present and internally consistent, the report includes its evaluator, task
digests, and contract digest; neither form independently attests model
behavior. The report labels unavailable or invalid digest vectors and contracts
explicitly.
It also preserves the experiment's aggregate restoration-correctness status
and endpoint behavior posture; a null restoration status is unavailable, not
evidence of stability.
V4 and v5 projections also retain exact per-condition correct counts and
validate them against selective accuracy; v3 projections remain readable
without those counts for backward compatibility. V5 can retain answer-free,
within-suite-indexed per-probe correctness / abstention outcomes and restoration
matches after it rechecks their alignment and aggregate counts against the five
condition score rows. Probe rows use within-suite indices, and their five
outcome labels follow the declared condition order once, keeping the per-probe
vector compact without exposing low-entropy probe hashes. This distinguishes equal totals from equal probe
outcomes while keeping the private probe inputs and answers out of later
cognition context.

This surface is an explicitly configured, bounded bridge in the real
`sentientosd` maintenance cadence. It does **not** close the broader
developmental organism and does not activate the legacy dream, curiosity,
goal-curation, self-narrative, value-drift, or inner-world loops.

## Configuration and cadence

`SENTIENTOS_RESIDENT_DEVELOPMENTAL_COGNITION_CONFIG` names a JSON file using
the exact v1 through v5 configuration shape. V1 retains the original enabled
posture, separate history and composition-state roots, allowed World-State
source kinds, fact/retrieval bounds, and opt-in paired comparison. V2 adds the
separate model-replacement artifact root. V3 adds
`max_inference_timeout_seconds`, bounded from 1 to 120 seconds; older
configurations preserve the 30-second default. This setting bounds each
governed cognition invocation, including controlled-history conditions and
objective protocol probes. It does not authorize additional calls or change the
separate per-session call count and workload gates. An absent or disabled
configuration performs no developmental model call, admission issuance, or
write. Unknown, malformed, contradictory, or unusable configuration degrades
only this surface and records the reason.
V4 can configure the semantic-history retrieval model and immutable revision.
V5 can additionally configure a separate resource-strategy comparison root and
up to eight exact campaign IDs. Both fields must be supplied together; an empty
campaign list disables this source. The owner never scans that directory. Only
an explicit preregistered objective plan can retrieve these campaigns; ordinary
interaction and other non-objective calls record `non_objective_cognition_call`
in invocation evidence without opening campaign artifacts. For an eligible
objective cognition call, each configured campaign is reopened and reconstructed
through its comparison loader, then projected only if task family and observed
serving-model identity exactly match, the task digest differs, and source/current
probe inputs are disjoint. Same-digest or probe-overlapping campaigns are
withheld from objective prompts so source-suite outcomes do not contaminate a
held-out evaluation; artifact digests, task-digest relations, and probe-overlap
counts for withheld sources are recorded only in upstream evidence.
A disjoint-probe, different-digest task in the same task family is marked as
unverified transfer evidence, not current-task performance. Matching projections
enter the prompt as tentative historical context and are copied into upstream
invocation evidence with their campaign artifact digests. The aggregate
projection is capped at 8 KiB and further limited by the configured input bound
after reserving space for the base task context and developmental history;
configured order breaks ties between the remaining family-level projections.
Campaign IDs that cannot be validated or fit are retained as
unavailable IDs in invocation evidence, together with the
`configured_campaigns_same_family_different_digest_disjoint_probes_exact_model_dynamic_budget_with_history_reserve:v5`
retrieval policy ID. Unprojectable campaigns are counted explicitly. This
context is not itself learned or
persisted as a developmental fact; the invocation evidence records that it was
available to the reasoning that did occur. Invocation evidence includes a
per-ID retrieval audit for invalid, out-of-scope, overlap-withheld,
prompt-budget-excluded, and included campaigns; it also covers unavailable
task/model scope. The evidence binds the exact governed request prompt digest
and the owner checks that binding before inference. This proves prompt exposure
commitment, not attention, strategy use, or improvement.
When `with_history` is false, no campaign projection or campaign-specific status
is added to the prompt. Upstream invocation evidence records the configured IDs
and the no-history exposure posture. The controlled `history_withheld` arm is
identified explicitly; unrelated no-history calls, including `prior-context`
epistemic probes, are not mislabeled as that comparison condition.

`sentientosd` retains the exact validated in-memory `WorldStateSnapshot` that
it writes for the tick. Immediately after building that board, it calls the
owner once with the same object and tick ID. The JSON board artifact is never
used to reconstruct authority, and existing board feedback is unchanged.

## Deterministic selection and temporal boundary

Selection filters facts by the exact configured source-kind allowlist, orders
them by source kind, source ID, and fact ID, and takes at most the configured
count. A digest-sealed, atomically replaced state records exact per-fact
selection identities and completed ticks, so identical evidence is not
reinterpreted after restart. This is structural deduplication, not forgetting,
motivation, importance scoring, preference, identity, or reward.

At the beginning of tick N, the owner reconstructs a bounded recent projection
only from records named by earlier completed ticks. It captures that projection
before interpreting or writing tick N. Therefore a record written on tick N is
ineligible for tick-N cognition and becomes eligible no earlier than a distinct
later tick. Reconstruction from the same roots proves process-reconstruction
continuity, not universal crash recovery.

## Authority and cognition boundaries

The existing `ResidentDevelopmentalWritebackController` still validates the
selection, performs governed interpretation, constructs the typed candidate,
verifies admission, appends immutable history, and writes the durable receipt.
A separate `RuntimeAdmissionAuthority` issues an exact candidate-bound,
operation-bound, configuration-digest-bound, one-sequence admission only after
the candidate exists. The model and World-State cannot choose admission fields.

Later-tick cognition uses an exact bounded current-evidence projection containing
fact payloads, source provenance, and applicable conflicts, rather than snapshot
identifiers alone. It uses the local governed purpose
`resident_developmental_retrieval_cognition`. Its durable observation binds the
model/artifact, request and receipt, current snapshot and projection identities,
exact current fact IDs, tick/correlation, and
exact retrieved record IDs/digests without retaining the raw prompt. It is an
observation only: no effect, goal, policy, authority, action, self-model, or
canonical memory mutation follows.

When `comparison_enabled` is true and prior history exists, a protocol is
persisted before three fixed-order calls: history present, history withheld by
projection only, and exact history restored after durable re-read and digest
verification. Existing `measure_changed_cognition()` reports only observable
output-digest differences and restoration stability. Difference is not improvement,
correctness, learning, sentience, selfhood, or consciousness. Comparison is
off by default.

### Fresh companion consequence-store setup

The local companion runner can be configured for a first operator-confirmed
embodied consequence cycle before any consequence chain exists. Use the v5
World-State projection schema with `enabled: true`, an explicit `store_root`,
empty evidence-selection lists, and `live_consequence_store_enabled: true`.
This mode creates the dedicated consequence store for writes while returning
no prior consequence facts to cognition. It does not discover or import history;
later reads still require an explicit projection configuration selecting
verified chain IDs. Earlier projection schemas retain their nonempty-selection
requirements.

### Request-scoped companion interaction

The owner also exposes an opt-in run_companion_interaction boundary for a
caller that already holds a validated in-memory World-State snapshot. It
retrieves only completed developmental history, accepts separately keyed
self-model and epistemic projections, and invokes the same governed
resident_developmental_retrieval_cognition purpose. The model must return a
bounded decision with exact citations to current fact IDs; unbound answers are
rejected. This path does not run the developmental writeback transaction or
mark an interaction tick complete. Invocation receipts and cognition
observations retain identities and digests, not raw prompt, screen text, user
question, or response text. The response is returned to the caller in memory
for immediate delivery. The chat service commits the assistant turn with the
observation, inference receipt, and response digests, then verifies those bindings
on idempotent recovery instead of invoking cognition a second time. This stored
reply remains distinct from developmental-history writeback.

### Semantic history beyond the per-query sample

The embedding runtime is opt-in. Run `python -m pip install ".[semantic-history]"`
with Python 3.10+ to provide the CPU sentence-embedding package. This extra is
excluded from the base and `full` installs because it brings the PyTorch runtime.
The model itself
must already be present in the local Hugging Face cache at the configured
immutable revision. Retrieval pins loading and encoding to CPU and does not
download a model; if the package or cached revision is unavailable, selection
uses the explicit lexical fallback policy. The process keeps at most two pinned
CPU embedder revisions in a synchronized least-recently-used cache and admits
at most two semantic encoding batches concurrently. A request waits at most 30
seconds for an encoding slot before taking lexical fallback; this bounds queue
delay but does not cancel an encode already in progress. A model already in an
active encode call remains alive until that call releases it. The embedding API
caps a request at 257 strings (one query plus at most 256 records) while
collecting an iterable, consuming at most one item beyond the cap to reject an
oversized request. The pinned model ID and revision are validated before the
iterable is touched. A scalar string is rejected as an invalid batch instead of
being expanded into one-character inputs.

When an immutable-revision CPU sentence embedder is configured, each query still
embeds at most 256 records: the newest 192 and up to 64 older lexical/stratified
candidates. Resident retrieval verifies the returned embedder identity and digest
against the configured model ID, pinned revision, provider, and CPU device before
using any batch vector; a mismatch falls back to lexical retrieval. Successfully
embedded records also enter an immutable derived vector
cache under the cognition-state root. Each entry binds the exact durable history
record digest, the digest of the text projection supplied to the embedder, the
embedder identity, the tick when it was first indexed, and the vector digest; it
stores no history text. A later tick may rank all matching cached vectors, up to
the 4,096-record history bound, while current-tick additions remain unavailable
to same-tick ranking. Cache reuse also requires the stored vector dimension to
match the query vector dimension, so a stale or inconsistent entry cannot make
the ranked subset depend on directory order. Non-finite, malformed, or numeric
values too large to convert to finite floats are rejected as unusable cache
entries, and embedding batches with dimensions above the shared 1,024-value
limit are rejected from the model's declared output dimension before encoding
when that declaration is exposed; otherwise the observed batch dimension is
checked before float conversion, ranking, or cache publication. These bounds
keep unexpected embedder output from expanding resident retrieval work. The
index loader now brackets each immutable-file scan with directory-generation
signatures and retries up to three times if another publisher changes the
collection during the scan. If the generation keeps changing, the derived cache
is treated as unavailable for that retrieval; the current bounded embedding
batch can still rank its candidates. This prevents a partial scan from being
cached under the newer generation signature and then silently reused as complete.
Persistent cache scope also includes a digest of the semantic encoder source,
the Python implementation/version and platform, the index implementation source,
and the installed sentence-transformers, transformers, torch, tokenizers, and
NumPy versions. A change in that runtime creates a cold cache; old immutable
entries remain on disk but cannot be reused under the new scope. The snapshot
digest binds the runtime-scoped cache even when no cached vector contributed.
Vector publication now uses one lock-scoped batch and a stable post-publication
scan before marking the in-memory cache current. A standalone publication
invalidates its cache snapshot until the next stable load. If another process
keeps changing the collection during the final scan, the local cache is dropped;
the exact current embedding batch remains usable for ranking. This closes the
concurrent-publisher window without rescanning the full index after every
candidate vector. `semantic_index_snapshot_digest` identifies the cached entries
that contributed vectors to a selection; it is not an index-health status. An
empty-entry digest means no admissible cached vector contributed and does not
distinguish an empty index from an unavailable or rejected cache. The exact
current-batch vectors remain separately bound by the semantic selection digest.
The
v18 retrieval policy identity binds the embedder and
the exact cached/current vector inputs used for selection. Decision polarity
ranks first, then lexical relevance, then semantic similarity. Thus an
above-floor semantic-only record can still outrank the recency fallback when
no lexical match exists, while it cannot displace a lexically relevant record.
A semantic score below 0.25 is excluded; the policy version binds both this
fixed cosine floor and the ranking order. Cache custody or validation failure
does not discard the current bounded semantic batch, and an unavailable or
malformed embedder still selects under the explicit lexical fallback policy.
The v4 owner-side retrieval comparison binds a bounded `semantic_attempt_status`
to the comparison digest (for example, `encoder_queue_timeout`,
`model_unavailable`, `model_dimension_unavailable`,
`encoded_vector_shape_invalid`, or `available`). A configured model whose
dimension getter cannot be accessed, throws, or returns no dimension is reported as
`model_dimension_unavailable`; a wrapper with no dimension getter can still
report `available_dimension_observed` when it returns a valid bounded batch.
This keeps queue saturation, unavailable metadata, and malformed output
distinguishable in experimental evidence without exposing exception text.
Encoder-call exceptions produce `encoding_failed`; malformed batch dimensions
produce `encoded_vector_shape_invalid`; and vector values that cannot be
converted or fail finite/normalization checks produce
`encoded_vector_values_invalid`. The
encoder validates its bounded status vocabulary when an attempt is created and
requires a `SemanticEmbeddingResult` exactly for the two success statuses. The
result object independently verifies and freezes its CPU model identity, digest,
vector dimensions, finite values, and normalized-vector bounds. The owner-side
report verifier derives its accepted encoder statuses from that same vocabulary
and adds only its local retrieval/configuration outcomes. The public wrapper
clears its context-local status before every call, so an unexpected exception
cannot leave a prior request's status attached to a later request.
The v4 verifier requires a configured model for every attempt status except
`model_not_configured`, and requires that status exactly when no model is
configured. It also requires a successful status exactly when a runtime
embedder identity digest is present; failures cannot carry a success identity.
The verifier checks the persisted status type before vocabulary membership, so
malformed structured values fail as invalid evidence rather than leaking a
container-membership exception.
Comparison schema v5 binds `history_state_digest` to the verified durable
record-and-receipt inventory used by retrieval. Legacy v3/v4 reports remain
verifiable under their original contracts; they are not relabeled as v5.
Legacy v3 comparison reports remain verifiable with their original fields.
The floor is a software default, not a claim that every embedder has equivalent
similarity calibration.

`tests/test_resident_developmental_cognition.py::test_weak_semantic_matches_do_not_displace_lexical_or_recent_history`
checks that a sub-floor match falls back to recency and that an above-floor
near-match cannot displace exact lexical relevance. Strong lexically disjoint
retrieval is covered by
`test_semantic_history_retrieval_recovers_lexically_disjoint_experience`.
`tests/test_resident_developmental_cognition.py::test_indexed_semantic_history_changes_later_fake_decision_across_restart`
uses deterministic vectors to place a lexically disjoint old record in one
tick's bounded sample, then demonstrates that a fresh owner can retrieve and
apply it on a later tick even when it is absent from that tick's embedding
batch. Withholding removes the decision effect; restoring the history and
reopening the owner restores it. This is a synthetic retrieval/application
counterfactual. It does not establish real embedding quality, real-model
adherence, generalized learning, or improved decisions.

An explicitly operator-confirmed companion developmental cycle can also use a
configured longitudinal self-model owner. The bridge captures the eligible
prior self-model and epistemic projections after constructing the cycle's
validated World-State snapshot and before cognition. Bounded selected snapshot
facts provide relevance terms for those prior projections; the facts remain in
their separate current-evidence channel and do not alter prior posture. The
bridge then runs the existing governed
interpretation/writeback owner, then reconciles the same bounded World-State
snapshot through that existing self-model owner. The reconciliation uses the
snapshot's timestamp boundary rather than the request's opaque cycle ID. As in
the daemon cadence, that same-cycle reconciliation cannot enter the cognition
that preceded it; only a later cognitive tick can select it. The cycle response
reports reconciliation status and identity separately from developmental
writeback, including a degraded status if reconciliation fails after writeback.
This does not roll back or misreport an already committed writeback.
The deterministic integration test
`tests/test_resident_developmental_cognition.py::test_confirmed_developmental_cycle_uses_current_observation_to_retrieve_prior_epistemic_state`
demonstrates a current observation selecting the matching prior position in the
production cycle path. This proves selection and prompt delivery under a fake
invoker; it does not establish that a real model applies the position
appropriately.

On Windows, longitudinal self-model reconciliations now use the existing
handle-bound immutable publisher when the configured custody root already
exists and passes the private ACL check. A directory-identity-bound local
mutex serializes reconciliation generations across processes, and restart
recovery verifies the resulting immutable chain.

The developmental-history store now also publishes immutable learning records
and writeback receipts on Windows when its configured root exists with a
verified private ACL. Records and receipts use the existing handle-bound,
no-replace publisher, and the writeback operation lock is scoped to the verified
root identity. A deterministic native test writes both artifacts, acquires the
lock, reconstructs the store, and verifies their record/receipt linkage after
restart. This enables durable history storage on Windows; the resident owner
also persists its mutable composition checkpoint with atomic replacement and
serializes ticks through a state-root-identity-bound local mutex. Runtime
admission ledger updates use the same private-root discipline, and cognition
observations are durably published and recovered from their own private child
directory. Exact-name reads now tolerate bounded sibling entries in shared
state roots while still enforcing the selected-file count and byte limits.

A native Windows integration test exercises two ordinary `run_tick` calls from
separate owner instances. The first tick admits and retains a lesson; the second
reconstructs checkpoint, observation, admission, record, and receipt custody
after restart, selects the earlier record, and changes a deterministic fake
invoker's interpretation only when that history appears in its prompt. This
demonstrates the integrated software path with a controlled substitute; it does
not demonstrate real-model learning or improved real-world decisions. A second
native Windows integration test now persists and reloads the controlled A/B/A
history comparison protocol and outcome run. It verifies that the deterministic
fake's present and restored outcomes differ from withheld history and match one
another; the result remains a bounded observed association, not a learning or
causal claim. Objective-task plans and score checkpoints now use the same
private Windows state-root custody policy and recover with the run after owner
restart. A deterministic objective-transfer fixture demonstrates that scored
history-present and restored answers are correct while the withheld answer is
not; this is a controlled software result, not evidence of real-model learning
or generalization. No GPU or real-model validation was performed.

A renderer's proprioceptive report remains a report from the renderer, not an
independent measurement of the avatar's actual effect. The self-model owner
preserves that provenance and uncertainty; these claims are read-only,
non-authoritative, and do not establish action, consequence, learning, or
improved performance. This bridge connection is opt-in and does not reconfigure
a running companion.

The local companion launcher keeps ordinary serving and controlled comparison
in separate `ResidentDevelopmentalCognitionOwner` instances when
`comparison_enabled` is explicitly enabled. The serving owner is always
constructed with comparison disabled; the comparison owner shares the exact
history root, state root, writeback controller, and governed model invoker, and
is used only by the local, operator-confirmed history-intervention endpoint.
Both owners use the resident composition lock and one durable store, so this
split does not create another memory or admission system. Without the explicit
flag, the comparison owner is not constructed and the UI does not offer that
experiment.

A saved resident-cognition reply may expose an explicit **Compare history impact
(4 inference calls)** control when the existing comparison owner is configured and the
workload gate permits cognition. After operator confirmation, the local-only
endpoint verifies the saved reply, captures one fresh consented screen observation,
and calls the existing history-present / history-withheld / history-restored owner
with the original bounded question and one matched World-State snapshot. A
request-driven screen capture is correlated to a one-time capture request; its age is
bounded monotonically from before authenticated request dispatch through
observation receipt, so bridge-send delay is included and Windows/WSL wall-clock
comparisons are avoided. The World-State snapshot retains the
capture request ID, bridge message provenance, process and consent digests, and OCR
or vision status. The cognition bridge does not independently reauthenticate the
bridge message, so evidence remains qualified as a bounded local capture. Fallback
caller-provided timestamps must be within 60 seconds and no more than 5 seconds in
the future. Raw frames are not retained. The result reports response-text stability
and measurement identity, not performance improvement.
The three comparison conditions run after the normal developmental interpretation,
so the experiment may make up to four local inference calls. It remains unavailable
during a gaming workload. It grants no action authority and is not automatically run
during chat.

The local development companion runner can opt in to this owner-level bridge
with `--enable-resident-cognition`. It requires an explicit resident-cognition
configuration, automatic foreground-game workload detection, and the supervised
Windows observer edge. The bridge reuses the companion's governed local model
invoker and the same resident history and state roots. Ordinary chat does not
write developmental history automatically. The **Learn from current scene
(governed writeback)** control appears beside a verified resident-cognition
reply as before. It now also appears beside a screen-bound `model_generated`
reply only after the stored invocation receipt verifies against the session,
source user turn, client request digest, exact transcript text, and saved output
lineage. The ordinary reply is an anchor for an explicit cycle, not evidence for
the developmental interpretation. The operator must confirm before the cycle
requests a fresh consented observation. It serializes the request with
conversation work and invokes the existing owner's ordinary `run_tick` and
governed developmental-writeback controller. It creates no additional memory
store or admission authority. The result distinguishes a retained record and
receipt from a completed tick with no eligible lesson. For a receipt-verified
ordinary reply, any operator report remains a separate
`operator_assertion_unverified` World-State report. A screen-bound report is
bound to the assistant response digest and both screen-capture digests. For an
ordinary `model_generated` reply, the report also carries the assistant turn's validated
developmental-history exposure: selection posture, selection digest, and the
bounded record IDs and digests presented with that reply, or the recorded
reason no history was selected. This binds later feedback to the context that
was available at the time; it does not establish that the model relied on that
context, that the report is accurate, or that development occurred. It has no
conversation correction target and cannot claim epistemic-state authority.
For a text-only model-generated reply, schema v9 records
`source_capture_posture: conversation_turns_only`, the exact source user turn
ID, and the cited user/assistant turn digests; it leaves the source capture
digest absent. The fresh follow-up capture is retained separately and does not
verify the report. The report cites the exact source user turn and assistant
reply by turn ID and text digest, so later cognition can recover the exchange
being discussed.
These report-context citations do not imply that the earlier answer cited or
relied on those turns, and they do not validate the report. The owner must
already allow `operator_input`; otherwise feedback remains unavailable. The
immediate interpretation treats a report as an assertion rather than direct
observation and preserves conflict with scoped sensor or owner evidence.

On a later resident-cognition turn, history selection can retrieve those exact
dialogue citations from the feedback-linked session. The bridge rechecks each
turn's text digest and binds the excerpt to the feedback record, its digest, and
the session snapshot before adding it as historical cited dialogue. For v9, it
also verifies that the bound source user turn is still a user turn. The prompt
labels the excerpt as dialogue rather than current evidence, and separate
reports citing the same turn are not counted as corroboration. This lets later
cognition compare the report with the actual exchange while retaining
uncertainty about the report's truth and the earlier model's reliance.

For a verified resident-cognition reply with capture lineage, the operator may
also enter a bounded correction when `operator_input` is explicitly included
in the resident cognition owner's `allowed_source_kinds`. If that reply cited
prior conversation turns, the UI lets the operator optionally bind a correction
to one cited turn. The report carries that turn ID and exact text digest, and
later history context prioritizes the targeted excerpt when it is available.
General observations may remain untargeted. The target identifies the
operator's intended referent; it does not establish the dialogue or correction
as true. Cognition compares the cited turn with a correction only when that
exact dialogue text is available. When they conflict, the prompt directs
cognition to surface the disagreement
and preserve uncertainty instead of automatically accepting either source. The
report is not independent sensor
evidence or proof that an action occurred. The UI asks for explicit confirmation
before capture and writeback. Repeating the same request identity cannot reuse
a completed tick. No gameplay action is authorized by this control. Cognition inference is
serialized against model-profile changes and unavailable during gaming workload
mode. The option remains off by default and does not reconfigure a running
companion.

This integration is not evidence of learning. Demonstrating development still
requires the full sequence of a real observation, prediction or decision, an
action, an independently observed consequence, a governed update, and a later
decision comparison with history present and withheld under controlled
conditions.
The embodied strategy scorer evaluates proposed decisions against admitted
consequence history; it does not observe an action. Its
`repeats_previously_contradicted_action` field is derived from the proposal's
`retry_prior_strategy` self-report and must not be read as an executed-action
finding. The single-consequence scorer also emits a separately named
`proposal_to_prior_command_comparison`: it compares exact proposed pose and
expression fields with the retained command record when those fields overlap,
and reports matching or differing fields by digest. Its execution posture is
`not_observed_by_this_comparison`; it does not establish that the prior command
was executed or that the new proposal was acted on. Scoring v2 separately
reports the proposal's retry self-report and whether any compared field matches
a command from a contradicted expectation; the latter names matching fields
and does not upgrade field agreement to a repeated action. Scoring v3 also
rejects every body or rig modification proposal because this scorer has no
evidence channel for establishing the modification's effect; citing a
consequence proves its identity, not that effect. Both single- and multi-event
comparisons now reject proposals from different situations or body generations,
so the history conditions remain anchored to one frozen decision context.
`compare_strategy_proposal_to_consequence_set` applies the same comparison to a
bounded selected event set and keeps each event's citation and unverified
applicability posture beside its field comparison. This can reveal which
command details a proposal matches without treating the comparison as event
relevance, action, or outcome evidence.
When a v2 consequence attribution receives an embodied fulfillment receipt, it
verifies and retains that receipt only when its correlation ID matches the
expectation. Later cognition receives a bounded receipt summary with the
receipt's explicit non-effect flags and the `digest_verified_self_report_non_effect`
posture. This is local digest validation, not independent issuer authentication;
neither the receipt nor its reported fulfillment outcome establishes that a
physical action occurred. The cognition prompt labels the outcome as an
`unverified_fulfiller_self_report` and instructs the model not to upgrade it to
an observation. Shared receipt verification, including World-State projection,
rejects receipts that add contradictory true effect or authority fields despite
a valid self-digest.
Retrieval can match experience using the reported outcome and
its uncertainty posture while excluding opaque receipt IDs and digests from
lexical ranking. Typed embodiment fields enter lexical and semantic retrieval
in a fixed order so process hash randomization does not reorder semantic model
inputs. Lexical IDF contributions are also summed in sorted term order in both
developmental-history and current-fact ranking, avoiding hash-order variation
in close score ties. The compact ordinary-chat prompt retains at most four
typed receipt summaries per selected record, preferring query-term matches on
reported outcome and uncertainty posture with stable source-order ties. It
keeps the record citation and explicit self-report/non-effect posture, with a
digest and total/omitted summary counts; other embodiment details remain
omitted. The history projector re-verifies the enclosing v1/v2 attribution and
its nested receipt before exposing receipt fields; an invalid attribution does
not contribute a receipt summary. This lets a receipt
outcome that affected retrieval also inform the response as an attributed
historical report. The ordinary-chat history instruction explicitly says that
the reported outcome is not an observation or proof of action and requires the
containing history record citation. Historical v1 attributions remain readable.

### One explicitly staged objective intervention

The ordinary daemon configuration never receives a persistent objective task.
For a single same-model history experiment, an operator may stage one bounded
request in the configured cognition `state_root`:

```sh
python scripts/stage_resident_objective_intervention.py \
  --request-id history-transfer-20261013-01 \
  --multiplier 3 --offset 2 \
  --probe 7 --probe 8 --probe 9
```

The command uses `SENTIENTOS_RESIDENT_DEVELOPMENTAL_COGNITION_CONFIG` (or an
explicit `--config`) and only writes
`pending_objective_intervention.json` under that configuration's state root.
Before writing, it read-only verifies that a completed cognition checkpoint
names at least one record whose writeback admission and receipt still verify;
uncheckpointed or interrupted record publication is not treated as eligible,
and staging is refused when no such history exists. The check never repairs
composition or history custody. Its output says `staged_not_authorized`: it
does not load a model, admit a call, or grant serving authority. On the next
operator-triggered run with an exact World-State snapshot, the configured
resident owner reads the request through bounded custody. Windows staging and
recovery require an existing private state root; a state-root-bound named mutex
serializes staging with resident ticks, and request replacement and archival use
the Windows handle publisher. If eligible prior developmental history exists, the
owner binds the request and its public descriptor into a durable objective
plan before the three existing governed inference calls. If no prior history
exists, it records a terminal blocked request without inference. The request
identity is persisted with the tick, so an interrupted or completed trial is
never replayed; the staged file remains as custody evidence. An exact restage
is idempotent, while replacing the occupied slot with different bytes is
rejected until its identity is terminal. Before staging a different request,
the prior request bytes are published into a separate immutable archive under a
bounded 1,024-file limit; a new request ID cannot reuse an identity already in
the durable tick ledger. A later experiment therefore requires a new request ID
and separately reviewed history/context.

The experiment tick produces scored experiment custody only. It does not create
a developmental-history writeback, update canonical explicit-user memory, alter
the recurring owner configuration, or activate/replace serving. Per-call
inference admission and the resident cognition quiescence gate remain in force.
Choose a task only when its examples are already present in the retained history
available to the present/restored conditions and are absent from other current
context; the staging command does not manufacture training examples or certify
that scientific-contamination check. The answer oracle remains private to the
durable plan and is not included in the model's task descriptor. This handoff
makes the existing trial path callable; it does not demonstrate actual model
acquisition or performance. New objective run records and the result inspector
carry a task- and current-projection-bound `not_assessed` contamination posture;
the intervention owner does not claim that historical examples or answers are
absent from other context. Older runs without that field are reported as legacy
with no recorded contamination assessment.

After a completed request, daemon feedback includes a bounded score summary
reloaded through the existing run verifier and the configured invocation-receipt
verifier. It contains receipt/output digests, per-condition score status and
correctness, plus a separate `actual_nonsynthetic_inference_verified` flag; it
does not include prompts, output text, or the oracle. After restart, a fully
checkpointed interrupted trial can be reconstructed and summarized without
repeating inference. Missing or unbound receipts leave the actual-inference
flag false, and failure to render this optional summary does not change the
already completed trial result. For each condition it also compares the
receipt-bound effective `max_new_tokens` ceiling with the preregistered request
budget and reports output-byte truncation. A reduced ceiling is visible in the
result; there is no independent verification of a natural-stop reason, so this
summary does not claim that the model used the entire budget or stopped before
the token ceiling. When the llama.cpp response includes its own completion
reason and token usage, the governed v3 invocation receipt retains those
bounded backend-reported values. A reported `length` finish is treated as
truncated and cannot produce a valid objective score; the receipt binds this
report but does not make the backend an independent observer. Older receipts
and backends without completion metadata retain an explicit unavailable posture.

An operator can retrieve the same result after the transient daemon feedback is
gone, using the exact request ID and digest printed by staging:

```sh
python scripts/inspect_resident_objective_result.py \
  --config <resident-cognition-config.json> \
  --serving-config <resident-model-serving-config.json> \
  --request-id <staged-request-id> \
  --request-digest <staged-request-digest>
```

This command reads the sealed cognition tick ledger, the active or archived
request, the immutable scored run, and the explicitly configured installation's
serving and inference receipts through a read-only installation view. It never
constructs a serving controller, loads a model, admits inference, repairs
custody, or writes a new experiment. It returns an incomplete/unavailable status
when a scored run or required receipt cannot be verified; it does not replay an
interrupted request. The report separates score validity from actual governed
inference verification and omits raw prompts, outputs, and oracle data.

The read-only `objective_task_family_progression:v3` report orders episodes by
the sealed completed-tick journal. For every referenced history record created by
that owner, it verifies the record's completed-tick ordinal precedes the
objective episode that reports using it; a same-tick or future record makes
the chronology invalid. Records imported outside that journal remain
historical but have no owner-established relative tick order, so the report
lists them separately and does not count them as verified prior task-family
history or mark history retrieval as fully matched when they are present. This
prevents a later memory write from being presented as experience that shaped
an earlier episode, without treating the report itself as evidence of learning.
If any requested episode is incomplete, v3 returns the incomplete episodes and
marks chronology as not assessed instead of emitting scored progression data.

Progression output keeps the requested `max_output_chars` limit separate from
receipt-reported output bytes. It carries allocation, attempt, and consumption
receipt identities only as invocation-receipt linkage until the resource ledger
is independently reconciled. CPU, GPU, energy, and generated-token measurements
remain unknown when this result path has no corroborating measurement owner.

Resource-aware task-family recommendations compare the exact
`history_present`/`history_withheld`/`history_restored` score and resource joins.
They require a distinct verified inference receipt for each condition and
distinct measured-consumption receipt IDs and digests across all conditions;
repeated receipts make the comparison incomparable instead of counting the
same cost more than once. The full-suite correctness threshold comes from the
salted preregistered task descriptor, and a score's observed coverage cannot
lower it. Timezone-aware per-receipt event times are preserved into the later
history projection and recommendation when supplied by the ledger; malformed
times make the comparison incomparable, while legacy receipts without event
times remain explicitly undated. For the current ledger chain, the sole
`reconciled` receipt must point to the exact inference receipt and its one
`measured_*` predecessor; both rows are retained, but only the reconciled row
contributes cost. A legacy multi-row set without state cannot be counted and
becomes incomparable. Among options meeting the frozen correctness requirement,
the bounded evaluator ranks higher correct-probe count first, then lower measured
`call_units_consumed`. It never infers shared-host CPU/GPU use, or treats
expenditure as a reward or authority signal.
The strategy/model invocation-resource join also checks the exact ledger chain:
the invocation-linked measured and reconciled rows must be unique, the owner
projection must retain their `attempt_begun` predecessor, both predecessor
digests and the inference effect digest must link in order, and the reconciled
measurement must equal the measured row. Each projected receipt is also checked
against the resource owner's closed receipt schema and digest before admission.
Incomplete or substituted chains stay degraded and are withheld from verified
resource evidence; malformed receipt collections cannot abort later cognition
projection.
In cognition prompts, the three condition names are explicitly described as
experimental history-exposure labels, not current-task directives. A surfaced
recommendation remains tentative, task-family-scoped retrospective evidence;
it does not establish learning, improvement, transfer, causal benefit, or
resource savings. `call_units_consumed` is identified as ledger-reported
invocation cost and not host compute, energy, or cognition quality.
The current objective intervention invokes each of its three history-exposure
conditions once, and the governed ledger records backend entry as one call unit
per attempt. A completed three-condition run therefore cannot demonstrate
resource savings between conditions. Ledger receipt validation requires
`call_units_consumed` to equal one when `generation_attempted` is true and zero
when it is false; inconsistent measurements cannot enter later resource
recommendations. If a unique correctness score selects a
condition, that is a quality result; cost selection is demonstrated only when
owner-reconciled call counts vary between correctness-equivalent alternatives.
Synthetic fixtures that vary costs establish evaluator ordering only. Actual
resource-allocation learning needs preregistered task-strategy alternatives
with variable measured call counts and independent held-out quality scoring.
The separate [resource strategy comparison protocol](resource_strategy_comparison.md)
specifies the required invocation bundles and owner-reconciled receipt joins;
it is a construction contract, not evidence that such a comparison has run.
The recommendation artifact also types its role as a historical condition
comparison, marks the selected value as a history-exposure condition rather
than a task strategy, and limits the claim to the exact task family. It also
records `selection_reason`: either a unique highest correctness score selected
the condition, or measured cost broke a tie between equally correct
conditions. Prompt projection re-verification requires and preserves these
semantic fields.
This semantic contract is `sentientos.resource_strategy_recommendation:v3`;
older v1/v2 recommendations remain historical data but are not admitted into
later prompts as verified recommendations because they lack the typed selection
rationale.
Malformed or duplicate condition rows now produce an incomparable
recommendation posture instead of raising during historical-context
reconstruction; missing resource evidence remains unknown.
Before task-family history reaches a later cognition prompt, the recommendation
digest and full-suite requirement are checked and the recommendation is rebuilt
from the retained three-condition score and ledger evidence. A mismatch removes
the recommendation from the prompt and records a rejected-reverification
posture; it does not suppress the underlying historical evidence.

Before staging, an operator can run a bounded read-only preflight against one
explicitly selected model file:

```sh
python scripts/doctor_resident_objective_experiment.py \
  --config <resident-cognition-config.json> \
  --serving-config <resident-model-serving-config.json> \
  --model-path <operator-selected-model.gguf> \
  --allowed-root <narrow-authorized-model-root>
```

The doctor validates the bounded developmental-history records, candidate
lineage, exact writeback receipts, and recorded runtime admissions through the
existing writeback recovery verifier in read-only mode. It never creates an
admission authority or repairs a missing receipt; an interrupted
record/receipt publication is reported as unavailable until the normal
cognition recovery path reconciles it. If a concurrent writer publishes while
the inspection runs, the bounded snapshot may be reported incomplete and can
be inspected again. This check confirms recovery eligibility at inspection
time, not that a later task will retrieve the record. It also checks the
selected artifact through
`local_model_commissioning.inspect_artifact`; it never searches model roots.
It also reports the current Python executable/version, operating-system and
architecture identifiers, whether the `llama_cpp` package is discoverable, and
whether the process exposes the POSIX descriptor, no-follow, fsync, and flock
primitives used by existing custody owners. The WSL field is only a host-marker
observation. GPU offload, filesystem crash durability, daemon identity, serving,
and inference admission remain explicitly unobserved; a listed primitive does
not prove that a particular mount implements the required durability.
When an explicit serving configuration is supplied, the doctor resolves its
installation identity through `InstallationStateRegistry.open_read_only` and
checks that exact installation root without constructing a serving controller
or scanning alternate roots. `ready_for_operator_review` means only that these
preflight observations passed. If the explicit serving configuration is
omitted or its installation root is unavailable, the doctor returns an
actionable blocked finding rather than suggesting staging is ready. Its JSON
identifies the configured history and cognition-state roots separately from the
exact installation identity/state root, and supplies a bounded
`next_operator_actions` list. These paths are configuration observations; they
do not prove that the running daemon loaded the same configuration or that the
filesystem roots share an authenticated process lifetime. The report keeps
that process/configuration binding in `unobserved_runtime_gates`; the final
operator action requires checking the daemon's actual configured environment
before staging.
The report always sets `trial_execution_ready` false because this separate
process cannot observe the daemon's World-State tick, its actual loaded model
identity, task-specific history/current-context contamination, or the effective
generation budget, and it requests no `LOCAL_MODEL_INFERENCE` admission. It
does not check the separate v3 two-model commissioning and serving gates. A
127-byte Git LFS pointer is reported as
`git_lfs_pointer_not_model_payload`; this says nothing about artifacts on another
host. The existing `scripts/local_model_commissioning.py doctor` is a legacy
discernment-calibration doctor, not an experiment readiness assertion; its
calibration fields now remain false until a process-real load verifies the exact
active identity.

#### Acquiring the first retained record

The staged history-intervention request is deliberately not a history-seeding
operation. With no eligible prior record it terminates without scoring and does
not write developmental history. The existing way to acquire a first record is
an ordinary configured resident-cognition tick: after a real source owner has
published a fact to the same tick's World-State, `ResidentDevelopmentalCognitionOwner`
selects only unprocessed facts from configured `allowed_source_kinds`, obtains
one bounded interpretation through the governed local invoker, and passes the
candidate through the existing writeback admission and durable-history owner.
The candidate and admission receipt are separate from the source event; neither
turns the interpretation into current truth, policy, authority, or a measured
task outcome. A later completed tick may retrieve the retained record.

For an acquisition-and-transfer study, the World-State fact must already carry
the actual earlier task or consequence and its independently observed outcome.
For the bounded affine task-family experiment, the history-present score row
also carries its verified score schema, evaluator identifier, plan/task digests,
and invocation output digest; each example references that score digest. This
identifies the deterministic benchmark measurement, not an external event, and
does not publish the private answer oracle.
Later task-family retrieval independently reconstructs the examples from the
score's ordered probe results, recomputes the digest over the compact persisted
score projection, requires distinct integer probe inputs, and checks the
score's correct, answered, and abstained counts. The original score digest is
preserved as a reference to the run-verified score; it is not recomputed from
the compact projection. A matching digest label alone cannot turn altered
projection metadata or examples into future mapping guidance.
Calibrated selective score v6 is also accepted when its compact projection
digest verifies, its per-probe confidence values align with the ordered
outcomes, every aggregate confidence entry has the exact integer-or-null type
and allowed basis-point range, and the confidence vector and Brier sum/count
recompute from those outcomes. The reader also rebuilds aggregate `status` and
`correct` from the probe results, preserving v4's legacy abstention classification
separately from selective v5/v6 semantics. Per-probe confidence values remain omitted from affine mapping examples. For
v6 history-present scores with at least one answered confidence value, resident
history now exposes a compact `historical_confidence_calibration:v3` summary:
the Brier squared-error sum and scored-answer count, plus a normalized mean
Brier score in millionths on the 0-to-1,000,000 scale. These values are bound
to the source score and source model identity, plus whether that identity is
the same as, different from, or unbound to the reasoning model receiving the
summary. History prompt projection v21 records its provenance, and the
post-inference audit reconstructs those references from the exact selected
history packets and requires an exact match. This is
descriptive evidence about that historical score, not a calibration diagnosis,
target-model result, or direction to raise or lower future confidence. Matching
identity makes it historical evidence about that model only; a different or
unbound identity cannot establish this model's calibration or cross-model
calibration transfer. A Brier
summary alone does not establish calibration, and no summary is emitted when
there are no scored answers. Correctness, abstention, and confidence remain
separate evidence channels.
For calibrated v13 history-intervention records, the owner also retains
score-digest-bound paired Brier differences for history-present versus
withheld and restored versus original history-present. When those records are
later projected into a matching task-family prompt, the answer-free comparisons
include matched-probe coverage and the source-to-target model identity relation.
They remain separate from correctness guidance and are not used to rank history
records; the prompt treats them as task-scoped historical evidence, not as a
current calibration estimate or a direction to change reported confidence.
When repeated same-task, same-model outcomes conflict or restoration is
unstable, the prompt labels the paired confidence comparison as unsettled;
cross-record conflicting correct answers also mark it before use. Opposing
paired Brier directions across distinct source runs, or within duplicated
records of one run, also mark only that named confidence comparison as
unsettled. This is a conflict flag for historical evidence, not a statistical
significance or calibration claim. Confidence-only disagreement remains in its
own outcome group, so it qualifies confidence comparisons without suppressing
answer strategy evidence or changing answer-outcome retrieval priority.
If no probe has an answered response in both conditions, the comparison is
marked unavailable and explicitly supports no confidence lesson. This rule
also applies independently to each comparison: coverage in one pair does not
make a zero-coverage comparison usable.
Task-family prompt projection v23 records these effect references, their
source score digests, model-identity relation, matched coverage, and unsettled
posture in the structured audit receipt. It names Brier-direction conflicts
per comparison, keeping a conflict in one pair from marking the other pair
unsettled. Projection validation recomputes
whether any paired answers exist and requires the use posture to agree with
both that coverage and the unsettled flag. The post-inference verifier rebuilds
those references from the exact prompt packets and checks the enclosing
projection digest. Existing v21 receipts retain their calibration-only shape;
v22 receipts retain the original whole-effect unsettled posture.
The controlled task-family history effect now also carries answer-free
per-probe correctness and abstention outcomes for all three conditions when
each verified score retains a complete aligned probe list. It identifies
history-present versus withheld gains, costs, ties, and restoration matches
per exact input, with score and receipt bindings in the enclosing effect
digest. Older records without complete per-probe rows retain the aggregate
effect shape. These transitions are retrospective evidence about the recorded
suite; they are not current correctness claims, transferable rules, or proof
that learning occurred. During later task-family guidance construction, an
example whose restored outcome differs from its history-present outcome is
withheld from both positive mapping guidance and prior-error interpretation;
it remains in the controlled comparison as contextual, restoration-unstable
evidence. This applies per input even when aggregate scores match.
Task-family retrieval and repeat-run corroboration now use the same per-probe
restoration check for controlled-effect v2: an aggregate score match cannot
give the run restoration-stable ranking when any bound probe's present and
restored correctness or abstention outcomes differ. The owner recomputes those
matches from the condition outcome maps and rejects incomplete or contradictory
transition rows for stable ranking. Legacy v1 effects retain their
aggregate-only posture, as do older schema-less score summaries with no
per-probe signature.
New task-family prompt projections v24/v25 bind the current probe-list digest
and report exact overlap with score-bound correct, incorrect, and abstained
examples in the selected prompt. The owner recomputes the overlap from those
packets; missing probe keys leave the measurement incomplete rather than
asserting no overlap. A malformed prior-incorrect or prior-abstained section
also makes the measurement incomplete instead of being silently skipped or
aborting measurement on a malformed wrapper or row. This records reuse without
filtering valid history or claiming model attention.
During guidance classification, every row not explicitly marked abstained
must carry an integer `observed_answer` and literal-boolean
`evaluator_correct`. A present marker must be literal `false` for an answered
row; legacy rows may omit it only when the scored answer fields are valid.
Malformed rows are withheld from both positive and negative guidance and
counted as unavailable correctness evidence, including when persisted
candidate rules are rederived.
Older projection schemas remain readable with overlap posture unmeasured.
Projections v26/v27 bind the accumulated strategy's v8 schema and its
deterministically selected pair of probe-diverse anchor runs; v27 retains the
confidence-history effect fields. Projections v28/v29 additionally verify that
the canonical strategy serialization appears in the exact governed prompt and
record that substring-binding posture; v29 retains the confidence-history
effect fields. This makes both the multi-run support pair and prompt inclusion
auditable while later overlapping runs remain available as corroborating
examples. It does not establish model attention or use.
When a task-family run is translated into evidence for epistemic-state
revision, the present and restored arms must match on each probe's correctness
and abstention outcome before a score delta can support or contradict the
proposition. A restoration mismatch is retained as contextual evidence. This
keeps a non-reproduced condition difference from becoming a directional belief
update while preserving the measured result for later review. A malformed
answer has no probe-level signature, so it also remains contextual rather than
supporting or contradicting the proposition.
Family-suite v4 selective results remain eligible for that probe-level
comparison when all three arms have complete, coherent correctness, answered,
and abstained counts; an undefined aggregate binary-correctness value alone
does not discard verified per-probe evidence. In the cognition prompt,
coverage and selective accuracy remain separate evaluator measurements:
greater coverage is not treated as a reward, and abstention is not treated as
a failure or preference.
The repository does not expose a generic command that can manufacture such an
event; use its real source owner. If no suitable source fact is present or its
kind is not configured, no initial record is produced. Do not stage the
three-condition objective request to seed history or hand-edit the history
store. The bounded history-present/withheld/restored experiment starts only
after the first record and its source and writeback custody have been
independently inspected.

#### Exact operator handoff

Run these commands from the same supported POSIX installation that owns the
daemon's cognition state and serving receipts. Replace each placeholder with
the exact configured file/root and operator-selected model path:

```sh
python scripts/doctor_resident_objective_experiment.py \
  --config <resident-cognition-config.json> \
  --serving-config <resident-model-serving-config.json> \
  --model-path <selected-model.gguf> \
  --allowed-root <narrow-model-root> \
  --task-family-id <source-backed-family>

python scripts/stage_resident_objective_intervention.py \
  --config <resident-cognition-config.json> \
  --request-id <unique-request-id> \
  --multiplier <operator-selected-integer> --offset <operator-selected-integer> \
  --probe <held-out-integer> [--probe <additional-held-out-integer> ...] \
  --task-family-id <source-backed-family> --require-task-family-history

python scripts/inspect_resident_objective_result.py \
  --config <resident-cognition-config.json> \
  --serving-config <resident-model-serving-config.json> \
  --request-id <staged-request-id> --request-digest <printed-request-digest>
```

Only `ready_for_operator_review` permits an operator to consider staging; the
doctor deliberately never reports execution-ready because it cannot inspect the
daemon's live tick, loaded identity, task contamination, effective generation
parameters, or inference admission. Staging reports `staged_not_authorized` and
waits for the already configured daemon's next ordinary tick. That owner still
requires eligible retained history and all existing serving and per-call
inference gates. Retain the request ID/digest from the staging output, then
inspect the terminal result with those exact values. The inspector itself
reports `model_invoked: false` and `write_performed: false`; repeated reads of
the same request return the same measurement digest and cannot replay inference.
The result's separate inference flag describes only whether the three
historical invocation receipts independently reconcile to completed
nonsynthetic local-model inference.

When `--task-family-id` is supplied, the doctor uses the same read-only
completed-tick and verified-writeback selector as staging and reports the
matching admitted record IDs and digests. A generic valid history record no
longer makes a family-specific preflight appear ready. This is still a custody
check, not a claim that the selected observation is true, useful, or learned.

For a transfer task that must consume a matching admitted source outcome, pass
both `--task-family-id` and `--require-task-family-history`. The family is an
operator-declared protocol label, not evidence by itself; staging checks that a
completed tick and verified writeback receipt name a retained record containing
that exact family observation. Omitting both flags preserves the historical
general-history behavior. Supplying a family without the requirement influences
retrieval when a matching record exists but does not block if it is absent.

Windows staging now uses private ACL checks and the native handle publisher;
it fails closed if those custody checks are unavailable. WSL is only a
candidate supported host when both the daemon and all three commands run inside
that same POSIX installation and share its exact custody roots. No
cross-environment request copying or Windows/WSL handoff has been verified here.
Model-serving activation and each inference
remain subject to their existing independent authorization and custody paths;
these commands create no grants.

Every projection and observation declares historical context to be read-only,
non-authoritative, non-policy, non-current-truth, and outside canonical explicit
user retention. Developmental history uses a physically separate configured
root and does not widen canonical retention semantics.

Explicit retained-memory corrections are now represented as immutable links from
a newly retained user statement to up to eight previously retained memory IDs.
The request must name those IDs; each target is checked against its source turn,
retention receipt, and exact stored-record digest. The correction bindings are
included in request idempotency and durable turn/record provenance. Retrieval
omits linked older statements from ordinary personalization, while explicit
historical-recall queries can still retrieve them. The cognition context carries
the relation as unverified user history: it does not establish objective truth
or currentness. Deterministic fake-model tests cover the storage and selection
counterfactual; real-model application and long-term behavioral improvement
remain unverified.

When resident cognition receives one of these verified links, its prompt now
uses the linked later statement as the user's updated preference when that
preference directly applies, and cites the correcting memory. The older linked
statement remains historical; the relation does not establish truth,
currentness, instruction, or authority. Unrelated unresolved conflicts still
require clarification. A restart-spanning production-path counterfactual
compares corrected preference retrieval with the same unlinked conflicting
statements using a deterministic responder. This verifies context integration
and citation lineage, not real-model adherence or improved decisions.

For task-family prompts under an input budget, invocation-receipt IDs and
digests are omitted from each condition row and represented by a digest over
the complete ordered binding set. Per-condition identity-verification status
and posture remain visible, and the containing durable record retains the
complete receipt bindings. The full source-model identity mapping remains in
the prompt because accumulated-strategy validation recomputes its identity
digest. This is prompt-only compaction and does not rewrite history. An offline
comparison of one retained task-family example measured 219 fewer serialized
characters after compaction; the measurement did not include the full prompt or
test model use or learning.

## Fourth substrate: prior epistemic state

Cognition can receive a separately typed, prior-tick epistemic projection binding exact proposition IDs, state IDs/digests, generations, and evidence-set digests. Current World-State evidence outranks a conflicting stale position for current-condition reasoning. Same-tick projections fail closed, so a cognition cannot certify its own update. See [persistent epistemic state](../architecture/persistent_epistemic_state.md).

Large current World-State evidence may use a typed bounded prompt projection while
remaining bound to the exact source projection digest. Every selected fact ID,
source freshness, and typed report value remains represented. When selected facts
conflict, the compact view preserves each complete conflict row and all member
fact IDs so context pressure cannot turn a contradiction into a one-sided report.
Unknown fact schemas or conflict rows remain in full form instead of being
silently summarized. This compaction changes prompt size only; it does not
resolve a conflict, establish current truth, or grant authority.

When the inference input cannot carry every complete semantic packet, selection
prioritizes proposition terms matching the current question before epistemic
severity and stable identity. Matching also preserves typed identifiers such as
`facility-1` and `exact-window-1`; discarding numeric suffixes can otherwise
make distinct propositions look equally relevant. Omitted packet identities and
digests remain bound in the observation. A deterministic budget counterfactual
checks that the matching complete packet is selected while an unrelated query
retains the established severity ordering.

Current resident cognition observations use schema V12. The V10 selection manifest preserves the self-model claims chosen for the bounded inference prompt. It binds selected and omitted claim identities to the source projection digest, appears in the inference request's upstream evidence, and is checked against the recovered observation. V11 adds companion response citations for selected self-model claims. V12 adds companion citations to exact prior conversation turn IDs. The selected turn IDs and text digests remain bound to the source snapshot and context selection digest, and recovery checks each cited digest against that selected set. Older V9 through V11 observations retain their historical field shapes and remain recoverable. These records show which context was supplied and cited; they do not establish that a model used it correctly or that it improved a decision.

The companion's committed-response verifier accepts V8 through V12 observations. For V9 and later, it checks memory citations and the memory selection digest against the durable observation. V11 also records prior self-model citations: the model may cite only selected claims in the prompt allowlist, and recovery and transcript verification bind those citations back to the recorded selection. V12 applies the same lineage check to cited conversation turns and their exact text digests. Self-model and conversation citations identify earlier context; they do not establish current truth or verified capability.

Resident-companion chat now passes up to 16 prior turns from the current
conversation snapshot, capped at 4,000 text characters. Each turn carries its
text digest and a digest of its existing linkage; the selected set has its own
digest and remains bound to the source conversation snapshot. The cognition
prompt treats this separate `session_conversation_context` as untrusted,
historical dialogue: assistant statements are not verified facts, and transcript
text is neither current evidence nor canonical retained memory. The invocation
receipt binds the exact prompt and upstream context; the assistant transcript
linkage records the snapshot digest, selection digest, and supplied turn IDs.
This enables same-session follow-up resolution without copying ordinary
conversation text into developmental history or canonical memory. A controlled
counterfactual test demonstrates that an earlier sensor statement is available
to the resident route when included and absent when withheld. It uses a test
double and does not establish real-model accuracy or improved decisions.

When an admitted operator correction cites a prior assistant response, the
service may carry its cited epistemic state IDs into the next cognition request
only after verifying the durable response linkage. These IDs remain bounded
retrieval priorities: the bridge resolves them to proposition priorities without
changing epistemic stance, evidence bindings, or execution authority.
Unverified linkage contributes no priority. CPU-only counterfactual tests show
the verified handoff reaches the bridge and the production bridge selects the
cited proposition over an unrelated state; they do not establish that a real
model will apply the selected state correctly.


History selection for ordinary cognition ticks now also considers bounded
selected current World-State facts as ranking context, except in objective,
family, intervention, and epistemic-revision paths. Companion retrieval adds
those facts only for elliptical questions, alongside the previous user turn.
The context affects which historical packets are selected; current evidence
remains separate and history remains non-authoritative. A CPU-only deterministic
counterfactual shows a matching older experience reaching the real companion
prompt and changing the fake invoker's decision over a recent unrelated record.
Real-model use of that context and longitudinal decision improvement remain
unverified.

The long-running daemon cognition path applies the same bounded selected
World-State context when ranking prior self-model claims and epistemic states.
It does so after the same-tick snapshot exists and before cognition, while
staged objective requests and comparison cycles retain their experiment-specific
projection selection. The selected observations stay in current evidence; the
retrieved projections remain historical and non-authoritative. A deterministic
daemon-path counterfactual shows a battery-overheating observation selecting
the matching prior epistemic position over a newer unrelated telescope
position, with the selected packet digest reaching the production cognition
prompt and the epistemic owner state unchanged. A paired old-ordering control
uses the same current evidence but selects the unrelated telescope position;
the CPU fake invoker then gives a different recommendation and higher
uncertainty. This demonstrates current-context retrieval changing a later
daemon cognition result while preserving the evidence boundary. It does not
establish real-model application or improved outcomes.

Elliptical companion history selection also uses bounded text from the selected,
source-turn-verified canonical user memories. When a selected memory correction
marks an older memory as superseded, only the correcting memory contributes
ranking terms; the bound memory prompt still preserves both records and their
correction lineage. These terms only rank developmental history and do not
become evidence or authority. A deterministic counterfactual shows a retained
garden constraint selecting a matching older experience over a recent unrelated
record, while a specific telescope question stays question-driven. The
experiment uses a fake invoker and does not establish real-model adherence or
improved outcomes.

The canonical-memory semantic reranker also embeds bounded superseded wording
as a retrieval alias when following a verified correction chain. The selection
digest binds the exact projected embedding text, while the resident prompt
continues to receive the current memory and correction relation. The old text
does not become current guidance or evidence. This improves retrieval coverage;
real-model application remains unmeasured.

In the chat path, canonical-memory source receipts are checked before the
retrieval candidate cap. If the memory directory contains more than the normal
1,024-record bound, this verified path scans at most 4,096 entries and 16 MiB,
then keeps at most the 1,024 newest source-verified records for relevance
selection. Invalid records therefore cannot consume the ordinary record bound
and hide a verified match. Generic retrieval without source verification keeps
the original 1,024-record bound, and directories exceeding the scan or byte
limits still fail closed. A CPU fixture with 1,024 invalid decoys and one
verified target demonstrates this bounded behavior; it does not establish
real-model use or decision improvement.

Source-session receipt verification is also bounded per retrieval: at most four
distinct source sessions are loaded, each through the existing 8 MiB session-file
limit, for a maximum reserved read budget of 32 MiB and no more than four cached
session payloads. Repeated records from a cached source session do not spend another
reservation. Candidates beyond that bound are recorded as deferred and omitted as
unverified; they are not labeled invalid or allowed to affect selection. A CPU-only
counterfactual checks this distinction. The bound is a conservative reservation
based on each file's maximum size, not a measure of actual bytes read. Real-model
application remains untested.

The ordinary `PersistentConversationService` prompt path now uses the same source
receipt verifier before canonical memories enter a normal chat prompt. Exact
transcript recall and check-ins that intentionally suppress memory do not scan
retained records. For other requests, records with invalid or deferred source
verification are omitted before the four-record selection cap, and the ordinary
prompt's retrieval status reports partial verification. A deterministic fake
invoker counterfactual places four newer, altered records ahead of one valid
retained statement: raw lexical retrieval selects the altered records, while the
interactive chat path supplies only the receipt-verified statement and the fake
decision changes accordingly. This establishes source-governed context assembly
for both ordinary chat and resident cognition; it does not establish real-model
interpretation, current truth, or improved outcomes. Direct low-level
`CanonicalMemoryStore.retrieve` calls without a validator remain unverified
retrieval results and must not be treated as prompt-safe evidence.

Ordinary chat forwards the existing resident bridge's pinned semantic-memory
configuration to verified canonical-memory retrieval and the pinned semantic
history configuration to developmental-history retrieval. Bounded semantic
scores can admit lexically disjoint paraphrases into developmental-history
ranking, but lexical overlap remains the primary sort key and semantic score
breaks ties; a lexical match may therefore still outrank a stronger paraphrase.
Canonical-memory receipt validation still filters records before semantic
candidate selection. Developmental-history selection binds the pinned embedder
identity and semantic selection inputs in its retrieval-policy ID; derived
vectors remain a bounded cache and do not become evidence. If a configuration
is absent or an encoder is unavailable, the relevant retrieval path falls back
to its existing lexical behavior. This describes selection mechanics, not
embedding quality, model interpretation, or improved outcomes.

Canonical-memory policy v20 records the shared term normalizer's noninflecting
s-final anchors, explicit irregular plurals, stop-word preservation before
inflection reduction, and exceptions for common `-ie` and `-ves` plurals. This
prevents matches such as "news" collapsing to "new," lets pairs such as
"bus/buses," "movie/movies," and "scarf/scarves" share a retrieval term, and
keeps stop words such as "does" from becoming false content anchors. Policy
versions v16 through v19 remain accepted when reading already captured contexts.
The proposed [semantic developmental-history retrieval experiment](semantic_developmental_history_retrieval_experiment.md)
separates a retrieval-only relevance gate from any later matched response
experiment; neither phase has been performed for developmental-history
semantic retrieval. A first immutable Phase C preregistration helper now freezes
disjoint deterministic acquisition and delayed-probe tasks plus a minimum-delay
contract. It also verifies supplied digest-only fixture outcomes and computes
paired delayed-probe correctness deltas. A pre-effect guard can enforce a
minimum receipt-completion interval before a probe call. Its gate record is
persisted in owner-side custody bound to the final invocation receipt and
request; verification requires the exact gate digest in the delayed outcome.
The module now also provides `DurableDevelopmentalLearningRunner` for resumable
acquisition and delayed-probe execution over a persisted protocol, plus a
stored-chat receipt verifier that binds prompt and output digests to the
conversation transcript, serving receipt, and pre-effect evidence. Acquisition
history and scored-feedback exposure are re-resolved through injected source
verifiers; a production runtime factory wires these owners without starting
inference. Protocol v6 assigns each task's condition order from a nonce-derived
task-digest ranking, balanced across both orders; protocol v5 keeps its original
alternating schedule when reverified. The `NO_FEEDBACK_POLICY_DIGEST` permits a
first matched Phase C study before any scored Phase C outcome exists, with the
empty feedback set bound and checked throughout prompt, receipt, and outcome
verification. Scored-feedback policies still require nonempty source-verified
records. These mechanisms address schedule assignment and first-run
bootstrapping, but do not attest independent scorer operation, authenticate the
operator-supplied nonce, or establish external clock custody. No Phase C run or
learning result is documented; controlled production execution and empirical
evidence remain outstanding.
Protocol v7 remains limited to receipt-bound exposure and descriptive delayed
performance. Its branch IDs do not route delayed probes to isolated state or
orchestrate post-acquisition writeback. Protocol v10 adds condition-owned state
and transcript branches, receipt-bound consolidation, bounded strategy
projections with a preregistered answer-exclusion audit, and delayed-probe
consumption gates. Its v6 branch preflight now
seals state, conversation, and writeback root identities and rejects local
cross-branch storage overlap. These are local custody checks, not independent
filesystem or process isolation attestations. V10 therefore still reports
`retention_contrast_eligible=false`; no V10 Phase C run or retention result is
documented, and the remaining independent isolation and answer-exclusion
evidence has not been established. See the
[condition-branch design](durable_learning_condition_branch_design.md) for the
implemented path and its remaining eligibility requirements.
Protocol v11 adds an opt-in preregistered minimum for correct withheld-condition
acquisition probes; the frozen denominator counts probe presentations across
acquisition tasks, even when tasks repeat an input. After verified acquisition
and before any delayed probe,
the runner persists a digest-bound, answer-free competence assessment. An
unscoreable or below-threshold baseline stops delayed execution; resume,
finalization, and the owner-side evaluation store reload and reconstruct the
same assessment before accepting delayed evidence. The persistence boundary
also rejects a delayed outcome without a qualified assessment and rejects
persisting a delayed-probe start gate or invocation attempt before that
assessment exists. It also rejects creating the assessment after a delayed
outcome or invocation attempt exists. Independent outcome-set verification
applies the same qualification rule. V11 outcome-set and evaluation reports
use schema v34 to include the assessment and direct authorization references;
independent outcome-set and evaluation verification now require the full
authorization receipt set. V5-v10 retain the v32 report shape.
The [evaluation v32 schema](durable_learning_evaluation_v32.schema.json)
describes the compatibility envelope, and the
[evaluation v33 schema](durable_learning_evaluation_v33.schema.json)
records the earlier assessment-only envelope. The
[evaluation v34 schema](durable_learning_evaluation_v34.schema.json) requires
authorization references bound to each delayed attempt; metric correctness
and digest reconstruction remain the runtime verifier's responsibility.
The standalone [outcome-set report schema](durable_learning_outcome_set_v34.schema.json)
reuses the same v34 report definition embedded in that evaluation envelope.
This classifies baseline task competence only; it does not show
that history caused later performance, establish durable learning, or confer
authority. Protocols v5-v10 retain their original contracts and identifiers.
Call `make_durable_learning_protocol` with public argument
`protocol_schema=PROTOCOL_SCHEMA_V11` and a study-specific
`minimum_withheld_acquisition_correct_probe_count` to opt in.
The answer-free assessment artifact shape is specified by the
[competence assessment JSON Schema](durable_learning_competence_assessment.schema.json);
schema validation complements, but does not replace, digest reconstruction
against stored outcomes. The read-only retained-gate inventory schema v5 now
reports acquisition and delayed-probe counts, invocation attempts, evaluation
presence, authorization receipt references, and whether the assessment is not
applicable, not yet assessable, missing, or present with its qualification and
score counts. It does not turn execution progress into a learning claim.
V11 remains unrun: the threshold is now enforceable in the protocol, but its
value still needs preregistration for a specific study and the independent
scoring and isolation requirements remain outstanding.
Protocol v13 is now the public default; v12 remains available for legacy
protocol verification and explicit construction. V13 requires the resident
history experience source during protocol construction, atomically derives the full
integer probe-input set from receipt-verified retained records, and freezes
both that set and the inventory digest with the protocol. The verifier rejects
acquisition or delayed probes that reuse any frozen historical input. V11
remains explicitly selectable with its original digest contract. V13 also
requires delayed probes to use declared task-family IDs disjoint from all
acquisition families and freezes those sets in the protocol digest. Verification
also names the mechanism on each side: every current registered family uses
`affine_integer_prediction`. Thus v13 separates registered families and ranges
while explicitly recording that it does not test a different task mechanism.
Generalization, a history effect, and durable learning remain unestablished.
Protocol verification reports that semantic-transfer preregistration is still
missing. It also recomputes phase mechanism IDs from the restored task schemas
and family IDs from restored task descriptors, checking both inventories
against the frozen policy before reporting separation. A future protocol
version still needs a separate task schema, oracle, scorer,
restored-plan path, answer-exclusion handling, and independent verification
before it can preregister a genuinely different mechanism.
This is distinct from the rootless Hermes cognition cycles, which have their
own persisted, objectively scored observations. Earlier cycles showed
acquisition without transfer and unstable restoration. A new source-bound
cycle on 2026-11-21 corrected the objective-family projection bound and reached
disjoint transfer: acquisition scored 3/3 in all conditions, while transfer
scored 0/3 in all three. A later custody audit found that the transfer prompt
projection had zero task-relevant records/examples in both history-present and
history-restored, despite selecting the acquisition record. The compact stored
score rows had dropped the probe results that the task-family reader required
to admit the retained examples. This makes the transfer comparison
unqualified; the score tie is not evidence for or against history use. The
projection now retains the validated history-present probe rows, and the
pre-inference path fails closed if a history-required prompt has no relevant
record or if a selected task-relevant experience is absent from the exact
request-bound prompt. A separate embodied decision probe was
ineligible because the record did not match its preregistered consequence
pattern; the companion-history comparison also rejected an invalid withheld
response. See the
[Hermes cycle evidence and limitations](rootless_hermes_developmental_cycle_gpu_placement.md)
for run identities, scoring records, and protocol details. Future work should
test how retained experience can change a disjoint decision while keeping
correctness restoration, output restoration, and eligibility as separate
measurements.
`tests/test_persistent_governed_conversation.py::test_ordinary_chat_semantic_retrieval_applies_only_verified_paraphrased_memory`
uses deterministic vectors to show a paraphrased older memory displacing a
newer weak lexical match in ordinary chat, verifies the unavailable-encoder
fallback, and rejects a tampered source record. This demonstrates the software
path with controlled substitutes; it does not measure real embedding quality,
real-model interpretation, or improved outcomes.

Ordinary chat now uses the existing bounded exchange-aware selector for
same-session dialogue when no narrower recall, check-in, self-contained, or
runtime-context policy applies. Relevant complete exchanges are considered
before recent dialogue fills the configured character budget, with at most 64
candidate turns. The deterministic
`tests/test_persistent_governed_conversation.py::test_ordinary_chat_uses_relevant_older_exchange_before_recent_fill`
counterfactual shows recent-only reconstruction omitting an earlier decision,
then ordinary chat selecting that source-linked exchange and changing a fake
decision while preserving the same budget. This is controlled retrieval and
application evidence; real-model interpretation remains unverified.

When resident cognition cannot handle a turn, ordinary chat can now consume an
already-enabled epistemic projection through the same complete-packet binder
used by resident cognition. The bridge applies the question relevance bound,
temporal freshness review, omission accounting, and source-bound packet format;
ordinary chat omits this context when epistemic consumption is disabled, on
narrow recall/check-in/runtime requests, or in the compact gaming prompt. The
projection is historical, non-authoritative, read-only context and does not
activate calibration review or revise epistemic state. The CPU counterfactual
in `tests/test_persistent_governed_conversation.py::test_ordinary_fallback_applies_bounded_prior_epistemic_context`
shows the supplied position changing a fake ordinary-chat decision.
`::test_bridge_binds_only_verified_prior_epistemic_context` checks that the
existing verified packet reaches this adapter and leaves admitted state
unchanged; `::test_local_chat_prompt_rejects_epistemic_context_with_authority_flags`
checks prompt assembly rejects self-authorizing flags. Real-model application
and improved longitudinal outcomes remain unverified.

When an ordinary fallback includes the projection, its selection digest is
also carried in the governed invocation linkage and saved assistant-turn
linkage. This gives later review a durable identity for the prior packet that
was presented alongside that response, without claiming that the model relied
on it. Responses without a selected packet do not receive this field. The
ordinary fallback counterfactual checks that the digest matches in both
places and is absent when no projection is selected.

The ordinary-chat history selection now also binds the selection digest to the
target model identity digest used for model-aware ranking. The assistant-turn
linkage carries that digest, and stored-invocation recovery recomputes it from
the receipt-verified serving identity before accepting the exposure. This
establishes which model identity the retrieval request targeted; it does not
establish model reliance, transfer, or cognitive continuity. Legacy v1
selection packets remain accepted without this identity binding. Response
exposures use schema v4 for target-identity binding; schema v5 additionally
preserves the owner history-state digest in later operator-feedback context.
The operator-feedback route verifies the original
stored invocation and its serving identity before it copies that exposure into
a new feedback record, keeping the model-target binding attached to the cited
assistant response.

New ordinary-chat history selection schema v3 also binds the owner's durable
history-state digest at selection time. The digest follows the selected record
references through the governed invocation linkage, saved assistant turn, and
later operator-feedback exposure (schema v5). This identifies the exact
reconciled history inventory from which the packet was selected; it does not
indicate which records influenced the answer or prove learning.

For sparse ordinary fallback questions, epistemic packet ranking also receives
the latest digest-verified prior user topic from the already selected session
history. Short acknowledgments and turns with invalid text digests do not
replace that cue; specific questions remain unchanged. The deterministic
`tests/test_persistent_governed_conversation.py::test_ordinary_fallback_applies_bounded_prior_epistemic_context`
counterfactual shows the same sparse follow-up receiving the west-sensor prior
only when that topic exists in history. The portable
`::test_sparse_ordinary_epistemic_query_uses_only_latest_verified_topic` checks
the digest and acknowledgment filters. This demonstrates query construction
and prompt application with controlled substitutes; it does not establish
real-model interpretation or improved outcomes.

When the latest prior user turn is itself sparse or elliptical, ordinary
epistemic ranking also includes its immediately preceding assistant question
when that turn's text digest verifies and it contains a question mark. The
assistant text is only a topic cue;
it is not treated as evidence or authority, and invalid assistant digests are
ignored. `tests/test_persistent_governed_conversation.py::test_sparse_ordinary_epistemic_query_resolves_elliptical_answer_antecedent`
shows a verified question plus "That one" selecting the west-sensor prior while
the answer alone does not, and confirms a tampered antecedent is excluded. The
real-owner counterfactual in
`tests/test_resident_developmental_cognition.py::test_sparse_session_topic_changes_real_prior_epistemic_projection_selection`
also confirms the resolved query changes selection among persisted epistemic
propositions.

The ordinary fallback budgets this optional epistemic projection against the
complete chat prompt. It reserves framing space when asking the shared packet
binder to select prior state, then checks the serialized prompt against the
governed 8,000-character limit before keeping the projection. If there is not
enough room, the projection is omitted so it cannot make an otherwise
admissible ordinary prompt oversized. The CPU test
`tests/test_persistent_governed_conversation.py::test_ordinary_epistemic_context_uses_only_remaining_prompt_budget`
checks that a bounded prior packet remains available under the total prompt
limit, while `::test_ordinary_epistemic_context_is_skipped_without_prompt_headroom`
checks the no-headroom boundary. This establishes prompt-budget compatibility
with a controlled bridge; real-model interpretation and improved outcomes
remain unverified.

Ordinary fallback can also receive bounded developmental history through the
existing resident owner. The owner performs the existing durable-record
verification and question-relevance ranking, then emits compact packets bound
to exact record and digest identities. This ordinary-chat path deliberately
uses lexical retrieval only, so it does not invoke a configured semantic
embedding model; insufficient prompt headroom, disabled ownership, or an empty
verified projection leaves the prompt unchanged. Context assembly checks the
selection and packet identities and rejects authority flags or tampering. The
packet is historical experience, not current evidence, policy, an instruction,
or permission to update any state. Selected identities and the selection digest
are saved on the invocation and assistant turn. The model-aware owner entry
point receives the active serving identity, allowing scored task-family
examples to carry exact same-model, different-model, or unbound applicability
posture. Missing identity remains explicitly unbound and does not disable
history retrieval. This describes provenance and does not imply successful
transfer. The prompt treats these relations as applicability metadata, not
performance evidence. The provider also accepts an optional bounded record
allowlist and matching record-digest allowlist for controlled callers. The
owner revalidates that every requested record is in completed history and that
each reloaded digest matches before projecting it. The returned selection
identifies the allowlist policy and any records omitted for prompt budget, so a
future ordinary-chat intervention can verify that present and restored
conditions used the same exact content.

Ordinary chat currently consumes verified developmental history but does not
itself write a developmental record: the chat response contract binds
`developmental_history_writeback_performed` to false, and transcript retention
is a separate store and policy. A chat turn or assistant answer is therefore
not automatically treated as a learned experience. A separate local,
operator-confirmed developmental-cycle route can take bounded operator feedback
about a verified chat exchange, bind it to the cited conversation turns, capture
a fresh screen observation, and submit the resulting report through the existing
governed writeback owner. The cycle response returns the report's stable
content-derived source ID and assertion digest so an operator can correlate it
with later audit records without echoing the assertion text. The feedback is
recorded as an unverified report; its presence or successful writeback does not
establish that the system learned.
Evidence of development still requires a later scored follow-up. Ordinary
history retrieval alone establishes none of these steps.

The CPU-only
`verify_ordinary_chat_history_projection_triplet` helper validates both
projection digests, the available/selected/omitted record partition, its
prompt-budget omission digest and reason, and confirms the withheld context is
absent. Its result explicitly leaves effect and learning unestablished.
`build_ordinary_chat_history_intervention_prompts` assembles the three prompts
from one fixed context argument set, verifies present and restored prompts are
identical, and checks that removing only the developmental-history block from
the present prompt yields the withheld prompt. It binds digests for each full
prompt, the shared non-history prompt, and the exact inserted history block,
along with the intended condition order. Legacy deterministic bundles use
`sentientos.ordinary_chat_history_intervention_prompts:v3`; newly prepared
seeded bundles use v4. Each bundle includes one digest that binds the prompt
digests and verification metadata. Legacy bundles retain their deterministic
cycle through all six condition permutations,
placing each condition in each position twice per six-trial block. Protocol v6
uses a pseudorandomized ordering of those six permutations in each block: every
complete block still contains each order exactly once, while an immutable
randomization-seed artifact chooses the order within the block. The seed is
persisted before inference, and the schedule cohort digest, prompt bundle, and
protocol bind its digest. Reload verifies the persisted seed artifact against
the protocol rather than regenerating a missing seed. Previously prepared
bundles remain auditable under their original deterministic or alternating
schedule. This randomizes condition order while preserving position balance; it
does not establish a causal effect or learning. The durable runner persists and
assigns trial indices across trials.
`verify_ordinary_chat_history_intervention_prompt_bundle`
revalidates the prompt and schedule bindings after handoff. The bundle returns
prompt digests, not model outputs. This is prompt-control preparation, not yet
an inference runner or scored result. The deterministic
`tests/test_persistent_governed_conversation.py::test_ordinary_fallback_applies_verified_developmental_history`
counterfactual demonstrates a changed fake fallback answer when the relevant
verified history is present, and the paired prompt test checks tampering is
rejected. This proves the software path and its controlled decision effect;
real-model use, beneficial transfer, and long-term outcome improvement remain
unverified.

`build_ordinary_chat_history_intervention_protocol` now creates a digest-bound
pre-registration object from that bundle. It binds the source session and turns,
prior response digest, serving-model identity, generation-configuration digest,
task commitment, independent scoring-plan digest, and seeded, balanced trial
index. Its verifier rechecks the prompt bundle and keeps authority, effect, and
learning claims false. `OrdinaryChatHistoryInterventionStore` publishes and
reloads this object immutably under the existing custody-checked experiment
protocol store. The governed chat adapter and condition runner now consume the
protocol, though no live experiment has used them.

The result-side contract is now available through
`build_ordinary_chat_history_intervention_result` and
`OrdinaryChatHistoryInterventionStore.persist_result/load_result`. A result
packet binds all three condition prompt digests to output digests, invocation
receipt references, and blinded score artifact references, and binds the packet
back to the exact protocol and prompt bundle. The packet is immutable in the
experiment run collection. The store reloads and verifies every referenced
score artifact's digest and output/plan binding. Result reload accepts the same
optional owner-backed receipt verifier used at persistence; without that
callback, receipt references are not independently reverified. Evaluation and
cohort persistence/reload forward this optional verifier, so a cohort can
recheck every invocation receipt when its verification owner is available. New
result persistence requires a receipt verifier and publishes one immutable
per-protocol finalization index bound to the execution claim and result digest;
a competing result packet cannot replace the finalized result. Finalization
also derives an immutable evaluation from
the reverified scores. It reports per-condition correct counts and the two
preregistered paired count deltas, retains within-suite-indexed per-probe outcomes,
keeps selective abstentions and invalid answers distinct, and marks unavailable
or truncated outputs unscoreable. Per-probe correctness deltas expose whether
aggregate changes came from broad shifts or a small subset of probes. Evaluation reload
recomputes the digest and score semantics from the stored plan and score
artifacts. These are descriptive outcomes for one preregistered task, not
evidence of effect, improvement, or learning.

`build_ordinary_chat_history_intervention_cohort_summary` combines verified
evaluation artifacts from one session, task, scorer, serving-model identity,
generation configuration, shared non-history prompt, and exact selected-history
projection. It requires a complete trial sequence from
index zero in full six-trial counterbalance blocks, so an interrupted or
omitted trial prevents a seemingly complete cohort summary. It verifies that
the six scheduled orders are distinct and each occurs once per block. It
reports paired correct-count deltas and paired per-probe outcomes for every
trial, aggregates
correctness and outcome transitions per probe across scoreable repetitions,
reports paired probe gains, losses, ties, and outcome-transition counts, and
reports restoration-score stability while retaining unscoreable outcomes in
the trial count. Each planned comparison is also stratified by the six exact
condition orders, with condition positions, paired score deltas, and per-probe
outcomes in each order, so position-dependent patterns stay visible instead of
being hidden in the pooled aggregate. It verifies paired probe identities and
probe-level deltas across trials and against aggregate deltas. This is a
descriptive within-task summary; it does not establish transfer, generalization,
improvement, or learning. Restoration reports aggregate score stability, exact
output-digest stability, and whether the same per-probe outcome pattern
returned as separate measures. The cohort rebuilds
restoration flags from paired condition metrics and rejects inconsistent score
or output-digest stability claims. Restoration stability is also stratified by
condition order, including per-probe outcome transitions. New summaries use
schema v6; v2 through v5 summaries remain verifiable in their original shapes.
`OrdinaryChatHistoryInterventionStore.persist_cohort_summary` reloads each
evaluation through its protocol, result, scoring plan, and score artifacts
before publishing the summary immutably. `load_cohort_summary` repeats those
checks and verifies the summary digest on reload.

`execute_ordinary_chat_history_intervention` now supplies the dormant
three-condition orchestration boundary. It follows the frozen randomized,
position-balanced
order, requires a separate receipt-verification owner to bind every receipt to
the exact prompt, output, serving identity, and generation configuration, then
passes outputs to a scorer under freshly generated opaque sample IDs and a
shuffled order. The runner rejects anything other than completed,
non-truncated, non-fallback inference and requires the scorer to echo the bound
scoring-plan digest, scorer identity digest, and blinded-scoring posture. Score
artifact IDs and digests are copied into the result packet; output text and
score values are not retained by the runner. The runner does not
instantiate a model, and no live run has been performed. Integrators must
provide owner-backed callbacks; a callback's presence alone is not proof, and
the persisted result verifier continues to distinguish internal linkage from
independent artifact verification.

Before the first inference call, the runner publishes one immutable,
nonce-bound execution claim for the protocol. A second execution attempt is
rejected even if the first process stopped before producing a result. Such a
trial is censored as interrupted; continuing requires a newly scheduled trial,
so an operator cannot silently rerun the same preregistration and retain only
the more favorable outputs. Result persistence also requires that execution
claim. This is a one-shot custody boundary, not crash-resume support.

Protocol v3 binds a distinct scorer identity digest and a cohort digest over
the session, task, scoring plan and scorer,
serving-model identity, generation configuration, shared prompt, and
selected-history projection. The result v2 packet binds each condition's
outputs and scores back to that protocol. The
`build_ordinary_chat_history_objective_scoring_plan` helper freezes an existing
deterministic affine prediction task and evaluator source identity. The scoring
plan's question must occur in all three matched prompts, and
`persist_protocol(..., scoring_plan=...)` stores the private oracle plan before
the intervention runner can start. `OrdinaryChatHistoryAffineObjectiveScorer`
receives the shuffled, opaque samples and reuses SentientOS's deterministic
integer oracle. It publishes immutable `ordinary-history-score-*` artifacts
with the protocol and plan digests, output digest, opaque sample ID, bounded
score payload, and scorer identity digest. Result persistence and reload
recompute each score against the stored task plan. This verifies score
semantics under the bound local evaluator source; the source digest is not a
cryptographically authenticated scorer identity. New score artifacts require
protocol v5; protocol v1 through v4 artifacts remain readable for audit. V5
can additionally bind a numerically passing semantic-history retrieval
evaluation, including its conditional source-independence qualification, exact
query-set and target identity, and an exact held-out task question; the store
revalidates that immutable Phase A evidence on protocol reload and execution.
The verified evaluation summary also returns the bound gate status and
qualification posture with the protocol digest that carries them, so callers
can display a conditional pass as conditional without reopening the protocol
artifact. This is provenance visibility, not an added evidence-independence
claim or a learning result.
After
evaluator source changes, prior plans and score artifacts remain loadable and
retain their digest bindings, but automatic
semantic revalidation reports false; new scoring refuses a source mismatch.

The intervention store allocates a durable sequential schedule per source
session, task commitment, scorer plan and identity, serving-model identity,
generation configuration, shared prompt, selected-history projection, and any
bound semantic-retrieval Phase A evidence. It
creates an initial matched prompt bundle to derive that cohort identity before
allocating a trial index.
`next_trial_index` exposes the next slot before final condition ordering;
protocol persistence claims that slot immutably and
rejects skipped indices and a different protocol reusing a slot. The runner
requires the matching sequential schedule claim before executing. Existing v1
and v2 protocols and v1 schedule claims remain readable for audit; only v3
protocols use model-and-context-scoped schedules.

`OrdinaryChatHistoryInterventionStore.prepare_intervention` now joins the
preparation path: it builds the deterministic affine task and private scorer
plan, requires that task's question to be the exact current message, reads the
next scheduled index, creates the verified history-present/withheld/restored
prompt bundle, and persists the scorer plan, protocol, and schedule claim. It
returns the frozen artifacts with `inference_started=false`; calling it does
not invoke a model.

`OrdinaryChatHistoryChatInferenceAdapter` now adapts the existing `ChatInference`
and `verify_stored_chat_invocation` interfaces. It binds calls to the protocol's
source session and user turn, adds protocol and condition lineage to each call,
checks the current model identity and exact prompt digest before each
generation, and validates the persisted
receipt's model identity, prompt and output digests, generation configuration,
completion status, truncation state, and fallback state. The receipt verifier
returns those digest fields as part of its verified summary. This is a code
integration only; it has not been called against a live model or serving
session.

Ordinary fallback turn lineage also records a bounded retrieval posture:
`selected`, `provider_returned_no_context`, `provider_unavailable`,
`provider_failed`, `context_validation_failed`, `prompt_budget_unavailable`,
`prompt_budget_rejected`, or `not_considered`. This distinguishes a verified
history exposure from common absence and omission paths during later audit. It
does not claim that the model used the selected context. The selected IDs,
digests, and posture are copied to the assistant turn and compared with the
receipt's caller lineage during idempotent recovery; legacy turns without this
lineage remain recoverable under their earlier contract. Provider failures
remain non-blocking for ordinary chat, and no raw prompt or exception text is
retained. When a history packet is selected, the exact prompt block's digest is
also saved on the assistant turn and checked through the receipt's caller
lineage. The response exposure has additive versions: v2 adds the prompt-block
digest, v3 the retrieval policy, v4 the retrieval target identity, v5 the
history-state digest, and v6 the actual serving-model identity digest. Older
lineages retain their earlier shape. The exposure reports
`influence_posture` as `not_measured`, so
the digest establishes what was presented, not whether the model used it. When
operator feedback cites a v2 exposure, its v7 feedback record preserves the
same prompt-block digest with the existing unverified-report posture. The digest
is an opaque content identity: consumers cannot reconstruct prompt text from it,
and it does not show attention or influence. The v7 reader also requires the
report's conversation citations to include the assistant turn and response
digest that the exposure describes.
The literal record-ID citation audit's v3 form also records the canonical
assistant-turn digest alongside the raw response-text SHA-256; v4 adds the
serving-model identity digest carried by the selected-history exposure. Saved
transcript diagnostics recompute this audit from the saved response and turn
linkage, and the response view displays these digests. The scan only
establishes whether exact record IDs appeared in the response text; it is not a
measure of attention, influence, accuracy, or learning.
When an operator supplies feedback about that response, the validated audit is
copied into the attributed feedback record under schema v12. The resident
feedback reader verifies that every cited record ID and digest belongs to the
same selected history packet before including the report in later historical
context, and binds the audit's response digest to the exact assistant response
cited by the feedback record. The audit remains an observation about response
wording, not proof of reliance or developmental improvement.
The resident cognition prompt explicitly tells later responses how to interpret
the serving and target identity digests and the citation audit, including that
absence of a literal citation is not evidence that history was unused.
The feedback-to-history path now accepts two distinct source postures. A
screen-bound report retains the cited response's source capture digest and a
fresh follow-up capture. A conversation-only report instead binds the source
user turn ID, the exact cited user and assistant turn digests, and session; its
absent source-capture digest is explicit in schema v9, while the follow-up
capture remains separate context. Both remain `operator_assertion_unverified`, claim no proven effect,
and grant no authority. The conversation-only source does not turn a user
correction into independently verified truth; it makes the reported
correction available as attributed experience for later cognition.

Ordinary-chat prompt guidance now distinguishes digest-verified record
integrity from the truth of claims inside a record. When a selected packet
contains nested operator feedback, ordinary chat is instructed to retain its
`operator_assertion_unverified` posture and describe it only as an operator
report. It may use the linked history-exposure metadata to understand what was
available to the earlier assistant turn, but that metadata is not evidence of
model reliance, report accuracy, or learning. Conversation citations in that
packet identify turns by digest; ordinary chat does not infer their text from
those identities and compares a report with prior dialogue only when the exact
cited text is present in its session history.

The companion bridge now forwards the exact serving-model identity to the
resident owner's model-aware ordinary-history projection. This lets the
existing retrieval use exact-identity relations where source records carry
model bindings, without treating model identity as proof of transfer or
correctness. Older owners that implement only the model-independent provider
remain usable through the legacy bridge method. The serving identity and
selected record references continue to be bound by ordinary-chat invocation
lineage; history exposure still does not show that the model attended to or
learned from the records. Selected ordinary-chat history now also records a
separate `serving_model_identity_digest` for the identity captured at the
invocation boundary. It is distinct from `target_model_identity_digest`, which
describes the identity supplied to model-aware retrieval. The v6 exposure
includes the serving digest, and receipt-backed recovery checks it against the
verified serving identity. This makes legacy model-independent retrieval
auditable across model replacement without implying that retrieval was
model-aware or that the selected history influenced the response. The
operator-feedback bridge preserves this field under feedback schema v11, and
the resident reader verifies its shape before projecting the report as
historical context. Older feedback versions remain readable under their prior
contracts.
When operator feedback carries this exposure, schema v10 preserves its
`target_model_identity_digest` through the bridge and the resident feedback
reader. The reader revalidates the digest's shape while retaining the report's
operator-assertion posture; it does not treat the identity as corroboration of
the reported content.
Ordinary-chat guidance also treats a task-family example's
`model_identity_relation` as source-model applicability metadata. Matching or
different identities do not establish that its performance transfers to the
current task or model. Material claims that rely on a developmental record now
cite its containing `record_id` and remain identified as historical claims.
Ordinary-chat response diagnostics and the local saved-transcript view include
a bounded literal `devrec-*` token scan against the selected record IDs,
pairing each selected-ID match with that record's digest. The v2 audit binds
the scan to the exact response text digest, history selection digest, prompt
block digest, and retrieval policy ID when available. It distinguishes
selected-ID, outside-selection, and no-explicit-citation cases and reports
whether the bounded scan completed. This measures citation-format compliance
and exposure provenance only; influence and learning remain unmeasured. The
display is a review aid, not a learning score or a proxy for model attention.

Ordinary-chat history selections also carry the explicit
`ordinary_chat_query_decision_polarity_then_lexical_overlap_with_identity_bound_correction_groups_and_embodied_reports_then_recency_fill:v2`
retrieval policy ID. The ID makes the deterministic ranking path auditable
instead of labeling it `owner_default`; it identifies how records were ranked,
not why the model used them or whether they helped.
Version 2 canonicalizes explicit negative forms such as `never`, `neither`,
`no`, `none`, `nor`, `not`, contractions, and `cannot` to a shared
decision-polarity marker, so lexically different negative decisions can match
during retrieval.
The policy ID is now retained in the assistant turn's invocation lineage and
the v3 ordinary-history exposure. When a later operator feedback record cites
that exposure, schema v8 preserves the policy ID with the selected record and
prompt digests; legacy exposure and feedback schemas remain readable. This
strengthens selection provenance only and does not upgrade operator feedback
from an unverified report.

Resident prompt assembly selects at most four verified memory records. Omitting
additional records because of that context cap or the character budget is a
selection limitation, not incomplete source verification: the context reports
`matching_records_omitted` while retaining the underlying retrieval posture when
every inspected source passed. Actual rejected or budget-deferred sources still
produce a partial-verification retrieval posture. A receipt-backed CPU fixture
checks five verified records from one source session against the four-record
prompt cap.

When selected task-family history contains score-bound incorrect examples, the
live cognition prompt now explicitly identifies them as source-task records of past errors,
not mappings or answer keys. It directs the model to reason from the current
task and evaluator-correct examples, and to preserve uncertainty or abstain
when those sources do not support an answer. This clarifies how negative
experience can inform later reasoning without turning a failed output into
positive guidance. Before a governed request is admitted, the task-family
prompt projection also verifies that this exact instruction appears whenever
the selected packets contain prior incorrect examples; the projection binds the
same request prompt digest recorded by the invocation receipt. This verifies
delivery into the prompt, not model attention or learning. The invocation
request also carries an answer-free v1 evidence row binding the instruction
digest and prior-error count to the task-family projection and exact prompt
digest. The cognition owner reconstructs the row before inference, and the
governed invocation receipt binds it as request evidence.

Every companion-history intervention now reconciles its live condition captures
with the reloaded run's verified observations and decision packet before
returning a result. The owner checks observation and receipt identities, prompt
and generation controls, retrieved record IDs and digests, current-fact IDs,
response digest, disposition validation, and evidence/history citations. It
also validates the digest-bound matched-input packet against the question,
snapshot, current projection, and supplied prior self-model and epistemic state,
then requires that packet to match across all three conditions. This applies
equally to history-recall and action-transfer probes; callers cannot
qualify a live capture that is absent from or inconsistent with the persisted
experiment evidence. The check establishes provenance, not that the historical
decision was correct or that it caused an external effect.

Ordinary-chat history intervention verification now binds each persisted model
invocation receipt to the exact protocol condition as well as its prompt and
output digests. It checks the receipt's session and source-turn linkage and the
caller context inside the serving request linkage, including protocol ID,
protocol digest, and condition.
This prevents a valid receipt from another intervention condition from being
reused as evidence for the current one. It strengthens attribution only; it
does not establish a history effect or durable learning.

Task-family history selection now quarantines
`rootless_integer_affine_transfer_low_range_v5`. That family ID was reused by
rootless runs with different hidden affine mappings, so its examples cannot
safely support one persistent mapping or cross-run strategy. The immutable
records remain available to audit tools, but resident cognition returns no v5
examples for prompt projection and the candidate, rejected, and accumulated
strategy builders refuse that family ID. New rootless trials use the v6 family
with a stable hidden mapping and varying disjoint probes; the family ID check
keeps quarantined history out of those trials. If a required v5 history request
reaches the owner, it fails with
`task_family_history_quarantined_unstable_mapping_family` rather than the
generic empty-history error, preserving the distinction between quarantined
experience and retrieval failure. The read-only task-family history audit uses
schema v5 to report `task_family_contract_quarantined` and the bounded reason
code, separately from a family with no selected projectable history. Its
`audited_legacy_*` counts and source-run score projection are explicitly
audit-only; all projectable counts remain zero. This preserves retrospective
score binding without reopening the old records to prompts or strategy fitting.
The cognition projection helper has no quarantine-bypass option; only the
separate `_task_family_history_examples_for_audit` path can read those rows.
The v6 mapping and condition-specific probe ranges are enforced by the shared
`ObjectivePredictionTask` contract: acquisition tasks must use inputs 2–5 and
history-required transfer tasks must use inputs 6–9. A wrong multiplier,
offset, or condition/range pairing fails before the task plan is persisted.
Changing either range or the mapping requires a new family ID and explicit
migration or quarantine policy; changing the runner's constants while keeping
v6 would invalidate the family contract.

The v7 family `rootless_integer_affine_transfer_wide_range_v7` keeps the same
fixed mapping but registers acquisition inputs in `[2, 9]` and history-required
transfer inputs in `[10, 1000]`. Its seeded constructor is opt-in through a
v6 campaign plan; the no-argument family constructor continues to produce the
historical v6 tasks byte-for-byte for existing seed replay. The separate
ranges remove exact acquisition/transfer input reuse by construction and put
the transfer in an extrapolation range. They do not guarantee disjointness from
all accumulated v7 history across later cycles, so every seeded preflight and
completed transfer must still measure exact overlap against the bound history
and selected prompt records.
The rootless launch validator now performs a fail-closed overlap measurement
against all owner-projectable v7 examples in the frozen prior-history boundary
before model setup. It binds the result and the prior boundary digest into run
preregistration; incomplete measurement or exact reuse rejects launch. This
prevents a later campaign cycle from labelling a reused historical probe as
held out, while preserving the separate exact prompt/delivery audit required
after acquisition. The gate is v7-only and does not assert model attention,
causal use, or learning.
The campaign audit v8 independently recomputes overlap for completed runs from
the manifest-bound prior record bytes. An incomplete launch that did not copy
those records can retain only a plan-bound, self-digested preflight; its audit
marks overlap as unrecomputed rather than upgrading that claim.

For wide-range v7 campaigns, an optional plan-bound initial-history seed bundle
now lets the offline campaign audit recompute first-cycle overlap even when an
incomplete launch stopped before copying history into its run root. The v9
audit records the verified bundle digest and overlap-recomputation status.
Bundle creation copies developmental records and receipts into a private output
location; it establishes byte-level overlap evidence only, not model attention
or learning. If no bundle is supplied, the incomplete-cycle result remains
unrecomputed.

The prepared first-cycle v7 preflight's source history has since been recovered
from the ext4 mirror and reopened against its exact 46-file frozen boundary.
The v5 independent source audit reprojected 36 prior v6 examples (inputs 2–9)
and found no overlap with the planned v7 transfer inputs `[125, 178, 921]`.
It binds the family projection implementation digest and verifies that the
history boundary remained stable during the read. This upgrades the held-out
input-disjointness evidence for that frozen history; the campaign cycle has not
run, so model use, transfer performance, and learning remain unestablished.

The first campaign plan failed CPU identity replay and remained immutable. A
second wide-range v7 plan fixed the identity digest but omitted its recipe and
also remained unlaunched. The first recipe-bound schema-v7 plan then exposed
launch-gate omissions for runtime-admission and per-cycle identity bindings;
after those were fixed, the runner stopped before inference because Linux Git
could not read the Windows worktree pointer. A private Git-for-Windows wrapper
now produces complete source provenance from the WSL runner. A fresh plan,
`rootless-history-campaign-9cf3b1f3bff547c1820b`, includes the same exact
manifest, model tag, GPU layers, runtime/generation options, and normalized
identity implementation hashes. Its digest is
`944a645d8b7b387632851ce19fde9842dc8aa0e3c5307bb10b6b88df2db64a05`; its plan,
CPU owner/binder preflight, source-history audit, and private seed bundle are
documented under `artifacts/experiments/rootless_history_campaign_9cf3b1f3bff547c1820b`.
The owner selects no initial records; transfer probes `[66, 711, 820]` have
zero overlap with the initial history and all 16 alternate seed sets. The fresh plan reached launch preflight, where schema-v7 boundary, identity, history, held-out, and source-provenance checks passed. It stopped before model loading because the RTX 3060 had only 6,436 MiB free and 87% utilization; its cycle ID is now occupied by an incomplete failure artifact. The second planned cycle was not launched. These checks do not demonstrate model attention, durable learning, or transfer; learning remains unestablished.

Cross-run affine strategy accumulation now also resolves rootless family IDs
against that shared fixed-mapping registry. It rejects unregistered rootless
families, source examples outside the registered probe ranges, and a fitted
relation that differs from the family mapping, even if a subset of persisted
answers would fit some other affine rule. This keeps accumulated cognition
bound to the preregistered family contract instead of inferring the contract
from whichever examples happen to survive filtering. A deterministic anchor
pair must each contribute one evaluator-correct probe input absent from the
other member of the pair, with at least three distinct inputs in their union.
The selected pair maximizes union size, then combined unique-input count, with
sorted run digests breaking ties. Repeated probe inputs remain visible in the
overlap evidence; other source runs can corroborate the deduplicated examples
without changing the anchor pair. A run may contribute three or more distinct
probes: the gate is on support across multiple runs, not on limiting how many
valid examples one run can contain.

Interactive prompt selection now carries bounded coverage counts rather than
repeating every available and omitted record ID and digest in the model input.
Exact identities remain in the durable cognition selection and source packets;
selected records and citation allowlists still bind the history the model can
cite. A history-neutral prompt comparison removes these condition-dependent
counts along with treatment and record identities. This is context compaction,
not evidence of model attention or learning.

The 2026-11-22 rootless cycle advanced past the prior input-budget failure after
this compaction, then stopped while projecting a retained
`developmental_history_intervention_run:v3` whose digest-bound summary
classification agreed with its fact disposition but lacked the newer explicit
top-level classification bindings. The prompt projection now preserves such a
summary only as `legacy_summary_only` with
`legacy_summary_unavailable`; it does not infer the underlying structured
output or response-text decisions. Partially present or inconsistent bindings
remain fail-closed. This compatibility path was exercised by the first cycle
of the next prepared campaign (`rootless-cognition-cycle-d014bdb4dd2b3f9c8a71`).
That cycle completed with stable source provenance and verified copied
history. Its transfer probe recorded correct counts `[3, 0, 3]` for history
present, withheld, and restored, with restoration matching the present
condition. This is one synthetic, same-model task-family episode; it establishes
neither durable learning nor general performance improvement. The companion
history intervention rejected an invalid withheld-condition response, so its
outcome remains `invalid_condition_response_rejected`.

The campaign's second cycle persisted objective transfer artifacts, including
`devexp-run-01c201546e2fada86793595b`, whose recorded correct counts are
`[3, 0, 3]` and whose restoration matches the present condition. The parent
cycle nevertheless terminated at a later writeback tick with
`experiment_history_binding_drift`: the preregistered selection expected three
history records while the live selected set contained two. Since the cycle did
not publish a completed result and the run artifact has not passed semantic
loading with a receipt verifier, retain its score as **recorded but not
independently verified** evidence. Do not pool it with completed episodes or
make a learning claim.

The drift diagnostic now reports the durable selection summary and separate
prompt-selection counts, protocol selection digests, bounded prompt-size
attempts, and input lengths. It excludes prompt text and model output. This is
intended to locate whether the mismatch arose during selection, compaction, or
prompt construction without weakening history binding. The diagnostic was
exercised by a later cycle, documented below; the earlier campaign audit
correctly reported its own planned cycles incomplete and learning unestablished.

The objective history preflight now uses the same compact history packet modes
as objective inference. Previously preflight enabled compaction only for
companion interventions even though `_cognize` also enabled it for objective
tasks, which could size a different history suffix than the inference path.
The exact-set drift rejection remains in place; a fresh cycle must exercise the
alignment.

The first cycle after that change still failed during acquisition writeback.
Its diagnostic showed four available records, three admitted by protocol, two
selected by inference, and a 22,978-character prompt under the 24,576 limit.
Preflight had omitted the active-model identity that `_cognize` adds to the
actual context. Comparison ticks now capture that identity before retrieval,
include it in preflight sizing, and pass the same identity to every condition;
the existing probe-identity check rejects any change. The following campaign
completed without a history-selection mismatch.

Campaign `rootless-history-campaign-c1fdeb89b42fb7d4fd96` was prepared against
the most recent retained history boundary and verified before inference. Its
plan digest is
`4065d0960ce1b16caa45748db09711237aeb4b7659db73aacf229042ce6f833e`; the
append-only and seed-boundary audit digest is
`6bf43f8a1527217592e87dcac13de50abf524f1d0e64a10d309a9ebdde8af03e`. Both
planned cycles completed with stable source provenance and verified copied
history. The second cycle seeded from the first cycle's retained history. Each
objective transfer run passed controlled-observation validation, and its
history-present and restored conditions used the same selection digest; the
withheld condition selected zero records. This exercises the aligned preflight
and identity context without weakening exact history binding.

The first transfer scored `[3, 0, 3]` correct probes for present, withheld,
and restored conditions, with full answer coverage and stable restoration. The
second scored `[0, 0, 0]`, also with full answer coverage and stable
restoration. Both had zero abstentions. The first episode therefore showed a
history-associated correctness difference; the next did not reproduce it.
These are two synthetic, same-model task-family episodes, not evidence of
durable learning, general improvement, or a stable benefit from history. The
campaign audit reports `learning_established: false` and
`all_planned_cycles_completed: true`.

A subsequent fixed-mapping v6 campaign completed two more same-model cycles.
Its history-chain audit verified both cycles and append-only history; the v17
retrospective audits verified receipt and owner-run reloads. Cycle 1 transferred
at 3/3 with history present, 0/3 withheld, and 3/3 restored. Cycle 2 did not
qualify for transfer because its withheld baseline scored 1 against the
preregistered threshold of 2. This is one history-associated episode without
replication; model attention, durable learning, and stable improvement remain
unestablished. See the [campaign record](rootless_hermes_developmental_cycle_gpu_placement.md#fixed-mapping-v6-replication-campaign)
and preserved [plan](../../artifacts/experiments/rootless_history_campaign_4e092c83fada7a3dba01/plan.json),
[campaign audit](../../artifacts/experiments/rootless_history_campaign_4e092c83fada7a3dba01/audit.json),
[cycle 1 audit](../../artifacts/experiments/rootless_cognition_cycle_a02be6d3b0e82fe59391/retrospective_acquisition_history_audit_v17.json),
and [cycle 2 audit](../../artifacts/experiments/rootless_cognition_cycle_baf4c2d89e35592a4c01/retrospective_acquisition_history_audit_v17.json).

The receipt-bound strategy projection produced no candidate from cycle 1's
available history, and cycle 2 had no transfer projection. The next check is to
verify that a frozen history boundary contains receipt-verified examples with
independent run anchors before allocating another transfer comparison; details
are recorded in the [projection follow-up](rootless_hermes_developmental_cycle_gpu_placement.md#accumulated-strategy-projection-follow-up).

Cycles 1 and 2 each retained verified acquisition records with complementary
correct input sets: `[3, 4, 5]` and `[2, 4, 5]`. Both records and receipts are
present in cycle 2's history store. A two-cycle follow-up plan is prepared from
that boundary to inspect whether the resident projection jointly admits those
examples and binds a provisional candidate into the exact prompt. See the
[prepared plan and review gate](rootless_hermes_developmental_cycle_gpu_placement.md#two-run-accumulated-history-follow-up-plan).
The plan has not been executed; candidate formation, transfer, and learning
remain unestablished.

The read-only task-family history audit now reports independent-input anchor
coverage by source run, including counts and digests for correct inputs and
whether two runs contribute distinct correct inputs across at least three
inputs. It excludes input and answer values. This makes evidence sufficiency
reviewable while keeping anchor availability distinct from a fitted strategy
or a learning claim.

The prepared follow-up boundary has now passed this offline inventory: all 23
record/receipt pairs verified, and 11 score-bound source runs contribute 8
distinct correct inputs with no conflicting correct answers. The audit does not
establish joint retrieval or exact-prompt delivery; that must be inspected in
the later cycle. See the preserved
[boundary audit](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/initial_history_anchor_audit_v3.json)
and [full review](rootless_hermes_developmental_cycle_gpu_placement.md#offline-anchor-audit-of-the-prepared-boundary).

### Compact per-record strategy projection

The exact-prompt history projection now stores a compact, digest-bound summary
for each provisional affine strategy when input-budget compaction is enabled.
It keeps the fitted relation, supporting-example count and digest, source
fact/run/task/score bindings, model-identity relation, original strategy
digest, and explicit historical/non-authoritative claim flags. The projection
auditor re-derives the full strategy from the score-bound examples and verifies
that summary before accepting it. The accumulated strategy builder continues
to derive its result from examples across selected records; it does not treat a
per-record summary as independent evidence.

The compact packet also omits the verbose source model-identity map after its
canonical digest and applicability have been checked. It retains that digest,
binding posture, target identity digest, and an explicit omission marker. The
execution-condition list is represented by a count and a digest over the
ordered receipt bindings. Full examples, score digests, and durable record
bindings remain available to the projection and are not removed from stored
history.

This removes repeated derived fields from each compact record so the bounded
suffix selector can spend more of its prompt allowance on independent source
runs. The pre-change owner receipt selected 1 of 4 available records because
of the inference input budget. The compaction's effect on the selected suffix
and exact prompt still requires a later owner receipt; it does not establish
prompt delivery or learning by itself. The budget reprojection below is CPU
only; no Hermes inference was run for it.

An offline CPU reprojection of the exact four available records from owner
receipt `lmrec-61e79ae1e1777a744d728a10` measured compact packet sizes of 4,876,
4,876, 3,986, and 4,846 characters. The pre-change request used 20,270 of
24,576 input characters and selected one record. Using its 5,936-character
selected packet to estimate the unchanged remainder, the two-record newest
suffix projects to 23,166 characters (1,410 remaining); the three-record
suffix exceeds the bound. This is a CPU-only budget estimate, not an assembled
prompt or a new owner receipt. Both compact packet modes produced the same
sizes for these records. The preserved [reprojection artifact](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/compact_packet_budget_reprojection_v1.json)
records source bindings, mode comparison, packet sizes, and these limitations.

The projected newest two-record suffix contains three score-bound incorrect
examples from `devrec-d476d487664a5dc051c71d75` and three correct examples from
`devrec-6e3f64dbeb9ae7ae911631c3`. The aggregate builder correctly produces no
fit from that suffix because only one run contributes correct examples. A
separate, non-suffix CPU diagnostic pairing `devrec-4fd52036e8b17c28ac02994c`
with the newest record yields a provisional relation from six distinct inputs
across two runs, while both source comparisons remain unavailable. The
aggregate schema v9 records that limitation, and its compact prompt summary is
re-derived from the selected packets by the projection auditor. That pair is
not admitted by the current recency-suffix policy; using the prior fixed-prompt
remainder, its compact summary still puts the estimate above the input bound.
No transfer, model attention, or learning claim follows from this diagnostic.
See the [expanded budget and evidence audit](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/compact_packet_budget_reprojection_v2.json).

The read-only CPU reprojection is now reproducible with
[`audit_compact_history_packet_budget.py`](../../work/audit_compact_history_packet_budget.py).
Given the owner cycle directory as `<cycle>`, rerun it with the bound receipt
and the pre-change selected packet size:

```powershell
python work/audit_compact_history_packet_budget.py `
  --history-root <cycle>/resident-cognition/history `
  --owner-receipt <cycle>/inference-custody/receipts/lmrec-61e79ae1e1777a744d728a10.json `
  --previous-selected-packet-chars 5936 `
  --output artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/compact_packet_budget_reprojection_v3.json
```

The new [reprojection report](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/compact_packet_budget_reprojection_v3.json)
revalidates all four available record bindings and reports packet sizes of
4,876, 4,876, 3,986, and 4,846 characters. Under the same fixed-remainder
estimate, the newest two-record suffix remains below the limit with 1,410
characters estimated spare; three records exceed it. Its two-record suffix
still contains correct examples from only one run, alongside the three
incorrect examples, so it does not support a multirun candidate. The report
explicitly records that it did not assemble the exact prompt, observe a new
owner receipt, run inference, establish learning, or confer authority. A fresh
governed owner receipt is required to measure the actual prompt after these
projection changes.

The subsequent Hermes transfer cycle and its receipt-bound prompt audit are
documented in the [GPU placement and cycle notes](rootless_hermes_developmental_cycle_gpu_placement.md#prompt-audit-of-the-next-transfer-cycle).
That audit verifies a present/restored versus withheld projection contrast,
but finds only the newly acquired record in each exposed prompt and no
accumulated multi-run candidate. The score pattern is therefore one
history-associated observation; it does not show durable development. A
stale projection-version allowlist caused the cycle runner to stop after
inference. The validator now accepts the v32 evidence already emitted, and the
immutable [offline audit artifact](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/cycle_63d115b84ec6036b2bdd_prompt_audit_v1.json)
preserves the repaired validation without replaying inference.

A subsequent fresh Hermes cycle exposed a second validator assumption: present
and restored history may include older retained records alongside the latest
acquisition record. Its saved projection receipts verified equal
present/restored selections and an empty withheld condition; the old singleton
check rejected that valid selection shape. The runner now permits additional
records while requiring the acquisition record in both matching conditions.
The transfer scored 0/3 in every condition and delivered no accumulated
multi-run candidate, so this is a runner fix rather than evidence of transfer.
See the [answer-free audit](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/cycle_48dcc6e5c13a544f9b5a_prompt_audit_v1.json)
and [cycle notes](rootless_hermes_developmental_cycle_gpu_placement.md#additional-retained-records-in-transfer-retrieval).

The follow-up CPU audit found the prompt-budget ranking then preferred an
exact-probe history row with no usable correct examples over source records
with score-verified positive inputs. Task-family retrieval now prioritizes the
number of distinct evaluator-correct inputs before exact-probe overlap, while
retaining the source outcome, model identity, and negative-history qualifiers.
A reprojection of the unchanged 13-record boundary puts two independent
correct runs in the simulated two-record prompt suffix, and the existing
candidate builder accepts a provisional six-input strategy from them. This
only demonstrates that qualifying evidence can be selected and fit; it does
not show exact prompt delivery, model attention, transfer, or learning. See
the [counterfactual audit](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/cycle_48dcc6e5c13a544f9b5a_retrieval_rank_reprojection_v1.json)
and [retrieval notes](rootless_hermes_developmental_cycle_gpu_placement.md#correct-example-aware-history-ranking).
The resident owner was also replayed directly on its persisted composition
state: its new four-record selection contained evaluator-correct coverage
across all four records and omitted the score-incomplete exact-overlap record. The
history boundary remained stable. This verifies selector behavior at the
owner projection stage; exact prompt budget fit still needs a governed receipt.
See the [direct owner replay](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/cycle_48dcc6e5c13a544f9b5a_owner_reprojection_v1.json).


### Follow-up: retrieval ranking meets the prompt budget

The latest direct owner replay confirms that the corrected ranking returns
four records with positive evaluator-correct coverage, but it did not assemble
the actual prompt. The existing compact-packet budget audit shows why that
distinction matters: its newest two-record suffix contains correct examples
from only one run, while a diagnostic pair of two positive runs produces a
old compact aggregate of 1,184 characters and an estimated total prompt of
25,240 characters against the 24,576-character bound, 664 characters over. The
compact aggregate now uses schema v2, omitting duplicate example and anchor
digests that are rederived from selected packets and still committed by the
full strategy digest. A representative serialization saves 259 characters;
applying that reduction leaves an estimated 405-character overage. The exact
source payload was not available for this size comparison, so this remains a
projection estimate. It uses the earlier fixed-prompt remainder and the pair
`devrec-4fd52036e8b17c28ac02994c` plus
`devrec-6e3f64dbeb9ae7ae911631c3`; it is not an exact prompt assembly and is
not the newest suffix from the direct owner replay. Therefore the recent
ranking change improves the candidate pool, but prompt-level delivery of the
multi-run candidate remains unverified and may still be blocked by both
suffix-only selection and input size. The next improvement should address
budget-aware evidence selection and further prompt reduction, followed by a
governed receipt check when GPU access is available. No new inference was performed for this
audit, and it establishes no model attention, transfer, or learning. See the
[budget follow-up audit](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/compact_packet_budget_followup_audit_v1.json).


A CPU-only replay against the persisted cycle record store tightened this audit.
The exact saved receipt `lmrec-61e79ae1e1777a744d728a10` used a 20,270-character
prompt under a 24,576-character limit and selected only
`devrec-6e3f64dbeb9ae7ae911631c3`, despite four available records. Reprojecting
those four records with the current code measured compact packets of 4,862,
4,862, 3,981, and 4,860 characters. The positive pair
`devrec-4fd52036e8b17c28ac02994c` and
`devrec-6e3f64dbeb9ae7ae911631c3` forms a provisional six-input, two-run
candidate; its v2 compact summary is 856 characters. Using the prior fixed
prompt-remainder estimate gives 24,912 characters, 336 over budget. The shared
instruction text was shortened by 414 characters in this turn, producing a
nominal 78-character margin if that reduction applies to the saved prompt. The
prompt was not reconstructed, and the exact instruction baseline in that
receipt is unknown, so this still does not prove fit. See the updated
[budget follow-up audit](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/compact_packet_budget_followup_audit_v1.json).


The current-code replay also compacted each per-run strategy from 1,051 to 546
characters. Its parent history packet still carries the source identity and
score-bound examples, and the prompt validator rederives the full strategy
from those fields. The two positive packets now total 8,841 characters; adding
the v2 aggregate (856) and the prior fixed-remainder estimate (14,334) yields
24,031 characters, nominally 545 under the limit before the instruction-text
reduction. The current projection validator accepted both per-run v2 summaries
and the six-input/two-run aggregate during an offline CPU replay. The fixed
remainder is still an estimate and the pair is not confirmed as the actual
owner-selected suffix, so exact prompt fit and delivery remain unverified.


The current history binder then assembled the two source packets with the v2
aggregate into a 19,659-character prompt under the 24,576-character bound,
selecting both positive runs. This CPU replay used the persisted records and
target identity with the current instruction, but an empty current-evidence
placeholder; it is not an exact reconstruction of the historical cycle
prompt. The saved cycle receipt still shows that its then-current owner exposed
one record. A governed owner preflight must verify the new selection and full
prompt before inference. No inference or learning claim was made.


### Corrected pre-transfer owner replay

A first retrospective replay used the cycle's composition state after the full
cycle had completed. It selected `devrec-01e35780a28a539aee7c5fb6`, which is
the transfer writeback record. That record was unavailable at the transfer
request boundary, so the replay had temporal leakage and is superseded.

The corrected CPU replay restricts the completed state to the four record IDs
in the saved pre-transfer request selection, digest
`sha256:dfb46ac47ff4a192b86cb3aa6f493077fb7523c700e4af75f90678ff53fefcc8`.
This excludes the transfer writeback while retaining the acquisition record.
It verifies the state digest, uses the actual transfer probes `[6, 8, 9]` and
target identity, and disables semantic encoding. The current selector orders
the admitted records as `devrec-d476d487664a5dc051c71d75`,
`devrec-97839cfc90a8bd497154936a`,
`devrec-4fd52036e8b17c28ac02994c`, and
`devrec-6e3f64dbeb9ae7ae911631c3`. The prompt binder selects the last two,
which contribute six evaluator-correct inputs across two runs. With the cycle
result's 777-character evidence summary standing in for the unavailable full
current-evidence payload, the binder assembles a 20,312-character prompt under
the 24,576-character bound. This is not an exact prompt reconstruction or
evidence of model attention, transfer, or learning. The reproducible [CPU
preflight script](../../work/replay_task_family_owner_prompt_preflight.py)
regenerates the [pre-transfer report](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/pretransfer_owner_prompt_preflight_v2.json).
The corrected bindings and superseded replay are also captured in the [budget
follow-up audit](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/compact_packet_budget_followup_audit_v1.json).

The v2 report additionally verifies the task-family prompt projection against
its governed-request prompt digest (projection schema v32). The selected
provisional candidate still contains six evaluator-correct inputs across two
source runs, and the post-transfer writeback remains outside the saved
pre-transfer allowlist. The report records the evidence summary as a surrogate,
marks exact prompt reconstruction, model attention, and learning as
unestablished, and binds the owner state and report with digests.

### Preflight of the planned follow-up cycle

The first cycle of the prepared two-cycle campaign was replayed against its
frozen initial history. The v8 audit builds the same synthetic pre-action body
observation shape as the runner, with a fixed-length timestamp placeholder,
and uses the resulting current-evidence payload. The owner ranked four
records; the binder selected two records for a provisional strategy supported
by two source runs and four distinct correct inputs. The prompt used 22,836
of 24,576 characters, including 2,019 characters of current evidence. Adding a
synthetic extra-evidence field preserved the candidate through 1,696 padding
characters (1,729 additional serialized evidence characters and 11 prompt
characters remained). At 1,712 padding characters (1,745 serialized evidence
characters), it selected one record and emitted no accumulated strategy; the
prompt then fell to 19,247 characters because one history record was omitted.
A 16-character-resolution sweep found no strategy reappearance through the
2,048-character point. The
v3 sensitivity is superseded: it appended padding to `snapshot_id`, a committed
identity field. The v4 audit leaves evidence identities intact and counts the
synthetic field's JSON overhead; v5 adds the finer transition sweep. V7 also
checks 16 alternate deterministic task seeds (2026112212–2026112227) against
the same frozen history. They cover all four transfer probe triplets from
inputs 6–9. All 16 retain a provisional strategy supported by two source runs
and four distinct inputs, at the same 22,836-character prompt length. The
binder selects two different record sets across those seeds. The relation is
`output = 2 * input + 1` in every row and the normalized candidate-core digest
is the same; the full evidence-bound strategy digest has two variants, tracking
the differing selected history lineage. This is post-hoc owner/context
sensitivity, not a preregistered model outcome. The planned descriptor's
nonce-derived commitment remains zeroed for repeatability. The model-generated acquisition
record is absent and the timestamp is a placeholder, so exact cycle
reconstruction and learning remain unestablished. See the [plan-bound
preflight report](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/planned_cycle_c4e8743bad34018ac728_owner_preflight_v8.json)
and [replay script](../../work/replay_planned_cycle_owner_preflight.py).
Inference and learning remain unestablished.

The v9 CPU audit adds, for each alternate seed, the projected task-family
probe inputs present in each owner-selected history record and their
intersection with that seed's transfer probes. This is descriptive exposure
evidence only: it does not reconstruct all owner-ranking terms or show that
overlap caused a record to rank higher. The frozen plan and seed are unchanged;
the audit still performs no inference and establishes no learning. See the
[v9 report](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/planned_cycle_c4e8743bad34018ac728_owner_preflight_v9.json).

The v10 diagnostic trace exposes the owner's actual comparator values for each
matching family record: outcome priority, evaluator-correct distinct-input
coverage, target-model match, usable-input count, current-probe overlap, and
checkpoint order. It is returned only through the existing optional retrieval
metadata channel, and its rows are materialized only when that channel is
requested. It does not enter the cognition prompt or affect selection.
The CPU preflight verifies the trace's sort order and selected-record set
against the owner projection for the planned seed and all 16 sensitivity seeds.
Across the 16 sensitivity seeds, the binder's two retained records match the
owner's top two in every row. The owner probe-overlap term ties at 3 for all 12
eligible records in every seed, so it does not discriminate within this
cohort. The observed top-two usable-input pairs are `[2, 2]` and `[3, 2]`;
when those terms tie, checkpoint order completes the ranking. This explains
the observed seed-sensitive binder sets for this retained history, without
showing that the underlying records improve model performance.
These ranking terms describe retrieval behavior; they do not establish
learning or validate the historical outcomes. See the
[v10 report](../../artifacts/experiments/rootless_history_campaign_9cc30cb351fa44ad9d51/planned_cycle_c4e8743bad34018ac728_owner_preflight_v10.json).

A pre-inference GPU headroom failure now has a narrowly scoped recovery path:
`work/replan_unstarted_rootless_history_campaign.py` accepts only a complete,
source-bound, schema-v7 first-cycle failure with no result, no model residency,
and no receipt correlated to the failed cycle. It emits a retry plan with fresh
cycle IDs while preserving the task/backend seeds, model identity, initial
history boundary, and governance-state boundaries, plus a separate digest-bound
lineage record. The prepared retry campaign is
`rootless-history-campaign-c1e23b4a09872dd9ab53` (plan digest
`8f477ee16185e00829c81a5e4b3dc4afa6ed11efc227bdebad17e18878799ebf`). Its CPU
owner preflight and source audit pass, but inference remains unperformed while
the GPU is occupied. This operational recovery preserves the experiment plan;
it does not establish developmental learning.

### Observer receipt retrieval posture

Ordinary developmental-history retrieval now distinguishes observer receipt
provenance from environmental independence. A receipt marked
`same_process_synthetic_fixture` is described as a same-process fixture, does
not receive the independent-observer relevance bonus, and remains historical
provenance only. A receipt without that fixture marker is described as an
observer source claimed distinct at ingress; retrieval explicitly records that
independence is not reverified on load. Neither posture proves a physical
consequence or that a model relied on the retrieved report.

### Cross-model history projection preflight

To inspect the model-independence boundary without occupying the GPU, I
replayed the same frozen wide-range transfer history against a Qwen 3 8B
target identity. The history boundary and task-generation/backend seeds match
the Hermes-target plan. The two selected source records bind the Hermes
manifest digest `ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989`,
while the Qwen target is pinned to manifest digest
`500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`; the
owner therefore evaluates these examples under a different model identity.

Both Qwen-target cycle preflights select the same two source records and
reconstruct a provisional strategy from two score-bound runs and six distinct
correct inputs. All 16 alternate task seeds retain it, and the planned probes
remain disjoint from selected history. The plan digest is
`8de9a34f61362aae30b0ff609d9ec9901aeb8a4457f46e3ad1a58d2e83229593`.
See the [plan](../../artifacts/experiments/rootless-history-campaign-310583d7fb52477180e7/plan_v1.json),
[cycle 0 preflight](../../artifacts/experiments/rootless-history-campaign-310583d7fb52477180e7/owner_preflight_cycle0.json),
and [cycle 1 preflight](../../artifacts/experiments/rootless-history-campaign-310583d7fb52477180e7/owner_preflight_cycle1.json).

This establishes that owner retrieval and prompt preparation can carry the
bound source history across the pinned model-identity change. It does not show
that Qwen attended to the prompt, derived the relation, performed the transfer,
or preserved developmental continuity. The model was not loaded and inference
was not performed; the GPU remained untouched.

### Explicit source-to-target model identity audit

The CPU preflight now resolves each supporting strategy reference back to its
durable source record, verifies the source identity map against its stored
digest, and reports both exact active-identity and model-artifact relations.
The answer-free audit includes each source record reference, source and target
artifact identity digests, relation counts, and a digest over those rows. The
preflight report is now schema v15; this metadata does not alter history
selection or enter the cognition prompt. The nested audit contract is defined
in the [model-identity audit schema](rootless_planned_cycle_model_identity_audit.schema.json).

Matched Hermes and Qwen plans use the same initial history boundary and task
and backend seeds. In both plans, two score-bound source records support the
same two-run, six-input candidate strategy, and all 16 alternate seeds have
complete source identity audits. The Hermes-target audit reports two exact
active-identity differences while both source artifacts match the target
Hermes artifact. The Qwen-target audit reports two exact active-identity
differences and two different source model artifacts; every alternate seed
also preserves that artifact distinction. The updated [Hermes plan](../../artifacts/experiments/rootless-history-campaign-8701ff5021fc4fc6a193/plan_v1.json),
with plan digest `a7a24c91626e1d79fdd65ce2dfa8c4e1bc634260fb1fca88d779e9eaef190866`,
and [Qwen plan](../../artifacts/experiments/rootless-history-campaign-bd330a21e20b43f8a088/plan_v1.json)
with plan digest `560709a3888a24e72972425027c31df48e4467f589ed178a39a444f8165686bb`
bind the same implementation digest
`acd06992a53072e492ffea83b815c3b5f4d50c7b60ffb11e75a3280ee8b7026f` and frozen
history boundary. Their cycle reports are [Hermes 0](../../artifacts/experiments/rootless-history-campaign-8701ff5021fc4fc6a193/owner_preflight_cycle0.json),
[Hermes 1](../../artifacts/experiments/rootless-history-campaign-8701ff5021fc4fc6a193/owner_preflight_cycle1.json),
[Qwen 0](../../artifacts/experiments/rootless-history-campaign-bd330a21e20b43f8a088/owner_preflight_cycle0.json),
and [Qwen 1](../../artifacts/experiments/rootless-history-campaign-bd330a21e20b43f8a088/owner_preflight_cycle1.json).

This distinguishes portability of the history record format from a change in
the model artifact itself. It still shows only owner retrieval and prompt
preparation: neither model was loaded, and model attention, transfer, and
developmental continuity remain unestablished.

### Earlier refreshed preregistration bundle (superseded 2026-11-23)

The earlier matched plans were superseded after `verify-plan` found that their
1,200-file implementation pin no longer matched the working tree: the pinned
`sentientos/developmental_model_replacement_campaign.py` digest had changed.
At this stage, two fresh plans bound the same implementation digest
`e29d3f252388e5454e90e52dc530646b3b29937054b5320978930a5201d06c32` and the
same frozen history boundary
`f091bb019eaed937a347c4ac557ab970e93f92f7d7749852d97b85a5866d6d0e`. Both
passed `verify-plan`, including model identity recipe and implementation checks.

The [refreshed Hermes plan](../../artifacts/experiments/rootless-history-campaign-580f81667d4c2148e05a/plan_v1.json)
has digest `1281ec432329b3615c4960d6055abc9288e66a4ddf04fc48a79909c4d55e89c1`;
the [refreshed Qwen plan](../../artifacts/experiments/rootless-history-campaign-8800ae8cf285415ae44f/plan_v1.json)
has digest `b46766ac5239920518da7ce5a66a91451aa9bc3ac9297b2e9ae7c390f24645a0`.
Each cycle's CPU-only owner replay selected the same two prompt records and
derived the same provisional two-run, six-input relation. All 16 alternate
seeds retained that relation, each target probe set had zero overlap with the
selected history, and the governed prompt remained 23,513 characters. Source
active identities differed from both targets; source artifacts matched the
Hermes target and differed from the Qwen target. The four digest-verified
reports are [Hermes cycle 0](../../artifacts/experiments/rootless-history-campaign-580f81667d4c2148e05a/owner_preflight_cycle0.json),
[Hermes cycle 1](../../artifacts/experiments/rootless-history-campaign-580f81667d4c2148e05a/owner_preflight_cycle1.json),
[Qwen cycle 0](../../artifacts/experiments/rootless-history-campaign-8800ae8cf285415ae44f/owner_preflight_cycle0.json),
and [Qwen cycle 1](../../artifacts/experiments/rootless-history-campaign-8800ae8cf285415ae44f/owner_preflight_cycle1.json).
All four owner reports use the shared starting history boundary. The cycle 1
report is therefore an initial-state replay, not a reconstruction of history
after cycle 0. It also records `exact_cycle_prompt_reconstructed: false` because
the model-generated cycle record and observation timestamp do not yet exist.
After cycle 0 completes, rerun the cycle 1 owner preflight against that cycle's
retained `resident-cognition/history` before using the result to review cycle 1
retrieval. The actual cycle launch independently requires the prior cycle root,
rechecks its history, admission and recovery boundaries, and recomputes transfer
probe overlap from that live history. The plans bind launch inputs, but neither
the plans nor these initial-state reports are empirical outcomes: all four
reports record `inference_performed: false` and `learning_established: false`.

### Strategy-inclusion owner-preflight evidence (CPU-only)

The CPU owner replay now builds a paired prompt audit that removes only the
top-level accumulated candidate strategy while preserving the exact selected
history packets, record IDs and digests, current evidence, and per-record
candidate strategies. On both target model artifacts and both planned cycles,
the accumulated strategy is present in the baseline prompt and its removal
reduces the prompt by 1,097 characters. The selected history packet digest is
unchanged. This establishes that the derived multi-run candidate changes the
prepared input independently of record retrieval; it does not establish that a
model attends to the candidate, improves on held-out probes, or learns. The
nested report contract is defined in the
[strategy-inclusion ablation schema](rootless_planned_cycle_strategy_inclusion_ablation.schema.json)
and validated before the owner report is written.

The ablation contract and its schema are included in the current pin. The
refreshed [Hermes plan](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/plan_v3.json)
has digest `01a85fce313687712a876171b2953420aa7df68e3bab3cb6acf6f505d983f34c`;
the refreshed [Qwen plan](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/plan_v3.json)
has digest `db6c9bbe6266c56d68dae5f240fbe31cbe93bef4df7c18323f7afa21d7bd3cb2`.
Both verify against current implementation digest
`3975c835bd8128eba4f8f8f726177bdbb9235c3dfc41a58a00fbd3c826b4a27a`,
across 1,202 source and schema files, and their model identity recipes verify.
Their v16 CPU reports are [Hermes cycle 0](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/owner_preflight_cycle0_v18.json),
[Hermes cycle 1](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/owner_preflight_cycle1_v18.json),
[Qwen cycle 0](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/owner_preflight_cycle0_v18.json),
and [Qwen cycle 1](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/owner_preflight_cycle1_v18.json).
All four reports passed the read-only
[report verifier](../../work/verify_rootless_planned_cycle_owner_preflight.py),
which rechecks a saved report's content digest, plan and cycle binding, target model
identity, history boundary, current implementation and model-identity pins, and
the nested schema. It reads report and schema files through bounded,
reparse-safe file handles; its result includes the implementation and schema
digests it verified. The plans and reports are CPU-only and retain
`inference_performed: false` and
`learning_established: false`. Cycle 1 remains an initial-state replay until a
completed cycle 0 supplies its actual history. The Qwen preflights classify both
source artifacts as different from the target artifact; the Hermes preflights
classify the source artifacts as the same underlying artifact, despite distinct
active model identities. This is a useful preparation contrast, not evidence of
cross-model behavioral transfer: neither target model was invoked.
#### Behavioral follow-up: preregister the paired strategy contrast

The prompt audit is a candidate intervention, not a behavioral result. The
next strategy-specific experiment should compare two prompts for the same
target-model identity and task instance: (A) the exact governed prompt with the
accumulated candidate strategy, and (B) that prompt with only the top-level
accumulated strategy removed. Both arms must retain byte-equivalent current
evidence, selected history packets, per-record candidate strategies, task
instructions, and held-out probe set. A report with
`exact_cycle_prompt_reconstructed: false` is insufficient to launch this
comparison; first reconstruct the actual cycle prompt after its acquisition
record and timestamp exist, then bind both arms to that prompt digest.

Before inference, freeze the target artifact/configuration identity, generation
settings, task and hidden answer key, probe set, arm order, and scoring version.
Use the deterministic task-family evaluator to score exact held-out answers;
record abstentions separately and score confidence with the existing Brier
metric when the response supplies a scorable confidence. Keep each arm's
response out of the other's context and do not write either response into
developmental history until both arms have completed and been scored. Score
without revealing the answer key or arm label to the response evaluator. The
primary contrast is the paired difference in exact held-out probe correctness;
report per-probe pairs and counts, not only a pooled mean. If the two arms differ
in any bound input other than the accumulated strategy, reject the pair as
unmatched. If either arm lacks a scorable response, retain that as missing or
abstention evidence rather than imputing correctness.

This contrast estimates the incremental effect of supplying the accumulated
strategy on that pinned task and model. It does not by itself establish durable
learning, generalization, or model-independent continuity. A separate
history-present versus history-withheld comparison is needed to estimate the
contribution of historical examples; it must not be folded into this ablation,
which intentionally preserves those examples. The current CPU reports do not
register a behavioral comparison, and this design note authorizes no inference.

#### Owner implementation boundary

The current `run_objective_intervention_once` path preregisters the fixed
The existing `history_present`, `history_withheld`, and `history_restored`
conditions remain a separate intervention. `history_withheld` removes the
developmental-history packets before prompt construction, so it cannot stand
in for the strategy-omitted arm. Reusing that condition would confound two
interventions and make a strategy-effect claim invalid. The strategy mode
described below retains the selected history and per-record evidence while
removing only the accumulated candidate. Its resident owner path is implemented
but has not been run; matching invocation receipts and paired behavioral scores
are still required before interpreting it as evidence.

An initial CPU-only protocol/scorer primitive is now in
[`work/strategy_inclusion_intervention.py`](../../work/strategy_inclusion_intervention.py).
It prepares its protocol directly from the resident's owner-composed prompt
pair, taking exact context, prompt, preview-request, history, and ordered probe
bindings from that preview instead of requiring the caller to reconstruct the
baseline context. It binds those fields to model identity, task, and generation
settings.
Its scorer
accepts paired answers against one hidden deterministic key and reports
per-probe correctness and optional integer Brier scores without returning the
key or predictions.
`score_verified_strategy_inclusion_pair` additionally requires one validated
local-model invocation receipt per arm, checks each request's actual prompt
digest, task, model identity, and generation configuration against the pair,
and scores answers parsed from the receipt-bound output text. Its output carries
both receipt digests and marks paired delivery as verified. Preparation now
requires the resident's owner-composed prompt-pair preview and binds its exact
per-arm prompt digests and preview request digests alongside the shared task,
history, model identity, and held-out probe bindings. The resident's request
digests are retained as preview provenance; the scorer does not require them to
match live receipt digests because execution uses its own tick and protocol
linkage. The receipt scorer
checks each live request's exact prompt digest, task, model identity, generation
configuration, and output schema before scoring its bound output. It maps
ordered answer and confidence arrays onto the preregistered probe digests and retains
abstentions as outcomes and reports coverage separately from correctness. The
governed output schema allows nullable answers for v4-v6 family tasks and
requires aligned confidence values for v5/v6 tasks. This establishes which
requests were delivered and that the owner constructed the matched prompt
pair; it does not establish durable learning.
The refreshed rootless replacement campaign plans and owner preflights bind
the then-current source pin. Any later edits to pinned source require another
refresh before those reports can serve as current preflight evidence. No model
inference was performed for this prompt-preview change.

The resident now exposes `preview_objective_strategy_inclusion_pair`, a
CPU-only owner path that builds both governed requests from the same live task,
snapshot, selected history, and model identity before either arm invokes the
model. It checks the serialized prompts directly and accepts the pair only
when the included and omitted contexts differ in the single top-level
accumulated-strategy field. Its result binds each exact prompt digest and
request digest, plus the shared task, history, snapshot, generation budget,
and model identity. Raw prompts stay inside the owner call and are not included
in the returned pair artifact. Preview protocol and objective-task-plan payloads
are built in memory; the dry run publishes no experiment protocol, task-plan
artifact, or incomplete cognition tick, and does not advance the order-trial
ledger. The request capture occurs after request construction and owner binding
checks, before invocation or resource-context consumption.

This closes the task-commitment gap in CPU preflight. The new
`execute_and_persist_strategy_inclusion_pair` coordinator freezes the protocol
in the experiment store before calling the owner-supplied arm executor. It
executes the preregistered arm order sequentially, validates both returned
receipts, scores their outputs against the held-out key, then persists the
answer-free paired score. The callback receives one arm and the frozen
protocol, not the other arm's output. No model call was made while adding this
path.

Before each callback, the store publishes one exclusive immutable arm claim;
after receipt verification, it publishes that arm's receipt identity binding.
A repeated call skips arms with completed bindings and can reload their receipts
through a caller-supplied receipt loader. For a claim without a completion
binding, an optional read-only recovery callback may return candidate persisted
receipts. The coordinator validates every candidate against the frozen arm
prompt, task, model identity, generation configuration, output contract, and
receipt integrity, considers at most 256 candidates, and binds only when
exactly one candidate verifies. It
never invokes a model during recovery. Missing, invalid, or ambiguous matches
still fail closed and require manual receipt reconciliation; the coordinator
never replays that arm automatically. Even a verified paired score establishes
behavior only on its pinned task and model, not durable learning or
generalization.

`ResidentCognitiveInvocationReceiptReader.find_persisted_invocation_receipt_candidates`
now provides the bounded read-only discovery path over resident inference
receipt custody. It re-reads each candidate, validates its receipt and serving
session linkage, and only then applies the caller's predicate. It compares the
bounded receipt-name inventory before and after the scan and rejects recovery
if that inventory changes during discovery.
`build_strategy_inclusion_receipt_recovery_callback` adapts that reader to the
pair coordinator and filters candidates against the exact frozen arm binding.
This closes receipt discovery for the resident-serving path without granting
the reader model or invocation capabilities.

The existing custody-aware developmental experiment store now accepts these
pair protocols as immutable protocol artifacts and accepts a paired score only
after recomputing it from the supplied answer key and both supplied invocation
receipts. The score artifact keeps the answer-key digest, paired outcomes, and
receipt bindings; it does not store the answer key or model answer values.
Reload verifies the artifact digest, protocol link, and each arm's persisted
receipt binding. Full invocation receipts remain in governed invoker custody;
recovery therefore needs a receipt loader and, for a claim interrupted before
its result binding was written, the read-only resident receipt discovery
adapter. The pair store itself does not copy or independently authenticate
those source receipts. This does not
establish durable learning.

The resident objective owner now also accepts an explicit
`accumulated_strategy_inclusion` mode (`included` or `omitted`) on
`run_objective_intervention_once`. The mode is bound into the persisted
protocol's planned comparisons. In the omitted mode, history selection and
per-record evidence remain present, while only the aggregate strategy is
removed before prompt serialization. The task-family prompt projection uses a
separate v34/v35 posture and the owner rejects the arm if no derived strategy
exists to omit. The ordinary three history conditions and their scoring remain
unchanged. The owner still runs one mode per call; the coordinator joins those
calls only when the supplied receipts satisfy the frozen pair. The changed
owner, scorer, and campaign-pin code supersedes earlier frozen plan digests.

There is still no direct runner integration for the paired strategy
coordinator. `run_objective_intervention_once` runs the existing three history
conditions for each strategy mode, while the pair protocol and score bind one
receipt per arm. Calling that method from each arm callback would therefore
produce six invocations, of which four are outside the paired score. Do not
wire it directly as the two-arm executor. Before a behavioral run, either add
a governed single-invocation owner operation for the matched `history_present`
condition, or expand the preregistration and score to bind and interpret every
receipt produced by both three-condition runs. The CPU preflights above do not
resolve this execution-shape gap and authorize no inference.

### Current source-pin status (2026-11-23)

The previously listed Hermes and Qwen `plan_v3.json` artifacts no longer
verify against the current worktree. A CPU-only `verify-plan` invocation with
the experiment workspace configured stopped at
`history_campaign_experiment_implementation_mismatch`. Their earlier saved
preflight reports remain bound to their old plan and source pin; they are not
current implementation evidence. Any future model cycle must wait for a new
immutable plan and regenerated owner preflights after the current cognition
changes stabilize. No inference was performed during this verification.

### Current verified CPU plan bundle (2026-11-23)

After the worker and cognition changes stabilized for this pass, new immutable
Hermes and Qwen plans were prepared from the same frozen history boundary,
cycle IDs, task-generation seeds, and backend seeds. The new plans preserve the
same target model identities while pinning the current source tree. Both pass
`verify-plan` with all 1,202 implementation files and both model identity
recipes verified. The [Hermes plan v4](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/plan_v4.json)
has digest `3964e0449d811cfcc58fb5cf1cd555555be686c4e6ec64cda03257425c8e63a1`;
the [Qwen plan v4](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/plan_v4.json)
has digest `66df1640711fc79f76e01e997c9b1150aecb045dd12d7c0ee21925f6b46e8f88`.
Both bind implementation digest
`143753c3512a6e54f21c9a155bdc2988e4aceefaab836db66d821c90cfb621a1` and
history boundary
`f091bb019eaed937a347c4ac557ab970e93f92f7d7749852d97b85a5866d6d0e`.

Four new owner-only reports also pass the report verifier against those plans:
[Hermes cycle 0](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/owner_preflight_cycle0_v19.json),
[Hermes cycle 1](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/owner_preflight_cycle1_v19.json),
[Qwen cycle 0](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/owner_preflight_cycle0_v19.json),
and [Qwen cycle 1](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/owner_preflight_cycle1_v19.json).
They retain `inference_performed: false`, `learning_established: false`, and
`authority: false`. Each owner reconstruction removes 1,097 prompt characters
when the top-level accumulated strategy is omitted, with selected history
packets unchanged. Cycle 1 remains an initial-state replay because cycle 0 has
not run under these plans. The reports are current preparation evidence; they
do not establish model attention, cross-model behavioral transfer, or learning,
and they do not resolve the paired strategy runner's single-invocation gap.

### Exact request receipt binding and current plan v5 (2026-11-23)

A review of the paired strategy scorer found that it checked the invocation
prompt digest but did not compare the receipt's full request digest with the
arm's frozen owner-preview request digest. The paired scorer and interrupted-arm
receipt verifier now require that exact request-digest match, including the
upstream evidence and linkage carried by the invocation request. The fix binds
receipts more tightly to the owner-prepared arm; it does not implement the
single-invocation owner operation or authorize inference.

This source change supersedes plan v4. The current [Hermes plan v5](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/plan_v5.json)
has digest `80384f3dd032eab1fbcc34212ff9cb50f97a6d43b623cd625a36a5921b27c52d`;
the current [Qwen plan v5](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/plan_v5.json)
has digest `4fb08a6f0a8658269565731831f0f04c45b9a919d3d3d46e6dec902056367da3`.
Both verify with implementation digest
`a3616f70b5e365515a6aed756c85afe6eab15788449cecb4fcf2b6f26299d159`, all
1,202 source files, and verified model-identity recipes. The current owner
reports are [Hermes 0](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/owner_preflight_cycle0_v20.json),
[Hermes 1](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/owner_preflight_cycle1_v20.json),
[Qwen 0](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/owner_preflight_cycle0_v20.json),
and [Qwen 1](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/owner_preflight_cycle1_v20.json).
All four pass the report verifier and retain false inference, learning, and
authority claims. Cycle 1 is still an initial-state replay until cycle 0 is
actually run. No model was loaded during plan creation, preflight, or
verification.

### Single-invocation strategy arms (2026-11-23)

The strategy-inclusion owner now creates a dedicated v14 arm protocol whose
condition order contains only `history_present` and whose planned comparison
names exactly one arm. Both the CPU prompt preview and the executable arm use
this protocol, so the plan digest and request can be reconstructed identically.
The arm stores its task plan before inference, persists the resulting cognition
observation and completed-tick binding, and leaves paired scoring to the
strategy coordinator using the governed invocation receipt. It does not write
a fabricated three-condition run or claim learning. Non-strategy objective
interventions retain the existing three-history-condition protocol.

The prompt-pair preview and paired-intervention protocol are now v2 schemas.
Each owner preview carries an arm-specific execution tick ID, which the
frozen strategy protocol retains. `run_objective_intervention_once` requires
that protocol and the matching tick ID for a strategy arm. The owner compares
the newly constructed full request digest with the frozen preview digest before
calling the invoker; a changed prompt, linkage, or upstream binding therefore
fails before inference. `build_resident_strategy_inclusion_arm_executor` now
adapts the owner to the paired coordinator: it passes the frozen protocol and
tick ID, reopens the observation, and returns only the owner-verified persisted
invocation receipt. Request IDs and objective request digests remain explicit
per-arm inputs. No behavioral run has been performed here.

The strategy coordinator now independently checks each embedded owner protocol
before freezing the pair: schema v14, one `history_present` condition, exactly
the matching planned arm, the shared objective task digest, a valid protocol
digest and ID, a task-plan digest, and a distinct arm execution tick. The owner
preview includes the complete protocol so these bindings can be checked rather
than trusting only the preview's outer digest. The request digest is
reconstructible from stable semantic fields (including prompt, model identity,
and correlation ID); it contains no wall-clock timestamp. This closes a
protocol-validation gap but is not yet the separate live-owner CPU preflight
described below. No inference or behavioral result is implied.

This changes pinned cognition and protocol source. Earlier v5 and v6 campaign
plans and their owner reports predate these changes and must be regenerated
before any future model inference. No tests or model inference were run during
this implementation; only Python AST parsing was used to check syntax.

### Current CPU-only plan and preflight bundle (2026-11-23)

After the single-invocation owner and coordinator adapter changes, the previous
v5 source pins were stale. The owner verifier also depends on the WSL model
manifest and history workspace recorded by those plans, so verification was
rerun from WSL with the frozen environment path rather than rewriting those
inputs. The [Hermes plan v6](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/plan_v6.json)
has digest `0d883865ad101279ff04b456ecba0a0d842c848aa1d0e64650e1cf1d4a5cefef`;
the [Qwen plan v6](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/plan_v6.json)
has digest `d1e17eaa04a1f03c22f4279a2d6c9745b838bf7f6b3e91ee934a0756b03b04b`.
Both preserve the original cycle IDs, task-generation seeds, backend seeds,
target model identities, and history boundary while pinning implementation
digest `e79f90554d6dc2c603572ec1aa08c964ff4882747bd2b93b1f7fb9fb161a60ec`.
The plan verifier reports all 1,202 implementation files and both model
identity recipes verified, with `inference_performed: false`.

Four owner-only preflights were regenerated and independently verified:
[Hermes cycle 0](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/owner_preflight_cycle0_v21.json)
(`sha256:e5ba3c511114c946f8d9317f876e1e145f3d4a196de20a515b04008dfb415e6b`),
[Hermes cycle 1](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/owner_preflight_cycle1_v21.json)
(`sha256:d94085e553be8d97770af6ed0145922d336302f86b6f5914cd3e0de2d55a8ad7`),
[Qwen cycle 0](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/owner_preflight_cycle0_v21.json)
(`sha256:0b2ea00afa6771e7bd7ade806d177d46de68e77e230aedfc88c4c9d5abaa31ef`),
and [Qwen cycle 1](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/owner_preflight_cycle1_v21.json)
(`sha256:7a8eb89a48786d2577d7befbe43b2329b9296c3422ab80f7c00f74b91aed28bf`).
Each verifier reports `status: verified`, current implementation and model
identity matches, and false inference, learning, and authority claims. Each
CPU ablation removes 1,097 prompt characters while retaining the selected
history packets. These preflights still lack model-generated acquisition
outputs and use a timestamp placeholder; they do not establish exact cycle
prompts, behavior, or learning. They exercise the planned-cycle history binder
and its strategy omission projection. A separate owner-generated paired-arm
CPU preflight is now recorded below. No model was loaded for plan or preflight
work.

The v6 plans and v21 owner reports above also predate the v14 protocol-binding
validation change documented here. They remain useful history-selection
preflight evidence, but are not current source-pinned bundles. Refresh the pins
before scheduling any strategy-arm model calls.

### Resident paired-arm CPU preflight (2026-11-23)

[`preflight_resident_strategy_inclusion_pair.py`](../../scripts/preflight_resident_strategy_inclusion_pair.py)
copies one rootless cycle's resident cognition state into a temporary directory,
rechecks the selected historical invocation receipt, and uses a request builder
whose `invoke` method fails closed. It calls the resident owner's actual
`preview_objective_strategy_inclusion_pair`, freezes the coordinator protocol,
and independently validates the strategy protocol and both embedded v14 arm
protocol digests. The resulting
[preflight artifact](../../artifacts/experiments/resident-strategy-cpu-preflight-20261123/pair_preflight_v2.json)
has SHA-256
`cc505023b46c67298382ba08ace32c1469d78c4eb08b38222786d6ec43928e1a`.
It binds distinct arm request digests and execution tick IDs and explicitly
records false model-loaded, model-invoked, learning, and authority claims. The
artifact retains protocol digests and bindings but no prompts or model outputs.

This preflight surfaced and fixed two history-scope omissions: objective
retrieval now forwards a task descriptor's declared source history families to
the family ranker and accepts those same families when checking that retrieved
records satisfy the task. The owner preview also normalizes the World-State
snapshot digest to the prefixed digest format required by the coordinator.
The source history was copied before owner preview, and the preflight does not
write back to it. The snapshot is a fixed empty synthetic snapshot, and request
metadata is reconstructed from a historical receipt; therefore this validates
owner composition and protocol binding, not a current serving session, exact
planned-cycle prompts, model behavior, or learning. The campaign v6 plans and
v21 reports remain historical and stale. Current v7 plans have been regenerated
and verified against 1,203 implementation sources: [Hermes](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/plan_v7.json)
digest `4508937314ee534e6f1dd9a9f4d688d637f8bb3520d14dacba45bc298eac6994`
and [Qwen](../../artifacts/experiments/rootless-history-campaign-6f9be84d6b1c3eaa52d9/plan_v7.json)
digest `8879ee7a410f0f854ab50770e63e3759b498781c086d721a5916c7467f2090b5`.
Both retain their original cycle IDs, generation and backend seeds, and history
boundary; both model identity recipes and current source pins verify. Plan
creation and verification performed no inference. These plans permit renewed
preflight work, but do not make the paired CPU fixture an exact planned-cycle
prompt or justify model behavior claims.

### Current Hermes plan v11 and owner preflights (2026-11-23)

The v10 campaign plan no longer matched current model-identity implementation
sources, so it was preserved as historical evidence and replaced with
[Hermes plan v11](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/plan_v11.json),
digest `8428908a519ce649e5d6072a4310c621101e7d6f91f12875427a7be82af5c3fc`.
Its source pin was independently recomputed across 1,206 implementation
files, both model identity recipes verified, and inference remained false.
The ordered cycle IDs, task-generation seeds, backend seeds, initial history
boundary, task family, and Hermes artifact are retained from the prior plan.

Both owner previews were reconstructed from the live resident owner and
independently verified against v11:
[cycle 0](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/owner_preflight_cycle0_v22.json)
has digest `sha256:1f9f6430b459828d821a7a37ee90ba9af14595960bd8697250e5c7acc751bfa2`,
and [cycle 1](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/owner_preflight_cycle1_v22.json)
has digest `sha256:c94b91b8c5a818c9a375d4fa03fed83dc25397c4a4c328bd917442d630391b5f`.
Both pass current implementation and identity checks, retain the three
disjoint held-out transfer probes, and record false inference, learning, and
authority claims. Cycle 1 remains an initial-state preview; it must be rebuilt
after cycle 0 completes so it can bind the actual resulting history. No Hermes
model was loaded for plan creation, owner reconstruction, or verification.
The v11 cycle-0 ID was already present in custody under the older v10 plan:
its run reached objective transfer, wrote 167 inference receipts, and ended
incomplete with `developmental_history_task_score_lineage_invalid`. It is
historical failure evidence and cannot be reused under v11. The v11 plan and
previews therefore remain preparation evidence only.

### Fresh Hermes campaign and runtime refusal (2026-11-23)

The WSL runner could not fingerprint this Windows linked worktree with Linux
Git, and its 32 MiB fingerprint bound was below the checkout's 54.4 MiB of
untracked source and evidence files. The runner now accepts
`SENTIENTOS_SOURCE_PROVENANCE_GIT` and retains the complete fingerprint under
a 64 MiB bound. With native Windows Git configured, source provenance is
`observed` and `worktree_content_status: complete`; no paths are omitted.

A fresh campaign
[plan v1](../../artifacts/experiments/rootless-history-campaign-8aee6d5feda2453d9855/plan_v1.json)
has digest
`fb1ddde3fcd6fe7227f11816cdca252757a168ff4d27bd698eca924e3da167f9` and
verifies against 1,206 current implementation sources with both model
identity recipes verified. Its cycle-0 owner preview
([report](../../artifacts/experiments/rootless-history-campaign-8aee6d5feda2453d9855/owner_preflight_cycle0_v1.json))
has digest
`sha256:1a21d927a46760c21316fb347fe49e7ec50df763328b3af79c65a5ef8b917e60`,
passes independent verification, and retains three disjoint held-out probes.

The launch created an isolated run root and verified source provenance, then
stopped at `gpu_memory_headroom_insufficient` before model load or inference.
The host snapshot showed 5,770 MiB free, 81% utilization, and 63.5 C; the
runner requires the 9,001,755,690-byte model artifact plus a 2 GiB runtime
reserve, with a separate utilization ceiling of 25%. The cycle remains
incomplete with no behavioral result. Its write-once run checkpoint consumes
that cycle ID, so the next launch needs a fresh plan version, cycle ID, and
owner preflight after the runtime's GPU gates can pass.

The prior transfer failure's generic lineage error did not identify which
binding failed. Resident history writeback now attaches a bounded structural
diagnostic with one or more categorical checks (`lineage_field_shape_invalid`,
`score_schema_unsupported`, `evaluator_unrecognized`, `task_digest_mismatch`,
`output_digest_mismatch`, `lineage_digest_format_invalid`, or
`output_digest_format_invalid`). It retains no score values, answers, prompts,
or model output. This is an observability improvement, not a repair to the old
run's evidence. The shape is specified in
[`developmental_history_task_score_lineage_failure.schema.json`](developmental_history_task_score_lineage_failure.schema.json)
and is now part of the campaign implementation pin. The plan above pins the
prior writeback and campaign-builder sources and is stale after these changes;
prepare and independently verify a fresh plan and owner preflight before any
later model call.

## Fresh CPU-only campaign preparation (2026-11-23)

After adding the diagnostic schema to the campaign implementation pin, I
prepared a replacement campaign without loading a model. Campaign
`rootless-history-campaign-be667728b2c041fdbfc2` has plan digest
`10e755e4816f84f0b27b0844035197f30d518f228a7413cc31ea6df55d0ee133` and
implementation digest
`9a8f2ac24d7f7984f4fa82c6563d6e17b65c57103186192c2babd4117c46b152`, covering
1,207 implementation sources. The plan and its cycle-0 owner preflight were
independently verified; the preflight report digest is
`sha256:a6e30f54b905d602df29b77cb72665936dd81551559b089eafafc6cdac712e83`.
It reconstructs source preflight, verifies model identity, and reserves three
disjoint held-out transfer probes. Historical-example and strategy ablation
prompt reconstructions also verify, with six historical examples withheld and
zero probe overlap. Inference and learning are both explicitly unestablished.

The campaign is staged for a future run, not evidence of behavioral
improvement. GPU use is paused at the user's request, so no model load or
Hermes testing was started. The runner's GPU admission check remains required
before execution; if it fails, this prepared cycle must not be represented as
a cognition result.

The first prepared plan became stale after the runner diagnostic change and
after its seed history grew from 46 to 50 files. I regenerated [plan v2](../../artifacts/experiments/rootless-history-campaign-be667728b2c041fdbfc2/plan_v2.json)
against the current history boundary (`a0ad094c0f83595e9d4cdb0ff5542dffaf9ed2e4d74a83a388af68ead34f9d33`).
Its plan digest is
`99baefc20692b3132998cffdde213acbaaef94508df723647854e4e776a180e3`; its
1,207-source implementation pin independently verifies at digest
`0c4bbad57ee9bd4a224f3cff97ecccb2771e914da8531e49d229dfd26c3fecd6`.
The regenerated [cycle-0 owner preflight](../../artifacts/experiments/rootless-history-campaign-be667728b2c041fdbfc2/owner_preflight_cycle0_v2.json)
independently verifies with report digest
`sha256:b613532d81d5bc73f2f7c9413ca6f05b9a40254e5cfef2021f2c2702e4670940`.
It reserves three disjoint transfer probes, with zero exact historical-probe
overlap, and reconstructs both ablations. The projected prompt is 23,514
characters, within its bound. Inference and learning remain false; the new
cycle is prepared but unlaunched.

The failed historical cycle's score checkpoints show v5/v6 objective scores
with matching task and condition output digests, while its failure artifact
has no check-level diagnostic. A read-only reconstruction of both archived
score rows (acquisition v5 and transfer v6) passed all seven checks now
reported by the writeback validator: required-field shape, supported schema,
evaluator, task binding, output binding, lineage digest format, and output
digest format. This validates the stored score rows, but does not recover the
transient projected payload that failed at runtime or prove which older code
version rejected it. A wrapped writeback exception could also hide
the bounded diagnostic from the run-level failure writer. That writer now
walks at most eight causes and contexts, accepts only the known lineage
diagnostic schema and categorical check set, and reserializes only those
categories. It still excludes exception text, prompts, answers, and model
output. This gives the next failed transfer a more actionable artifact; it
does not retroactively identify the historical failure or repair its result.

The custody directory does retain both scored runs from that incomplete
cycle. I reconstructed their score digests and condition-output bindings
without retaining raw outputs in the audit artifact. The v5 acquisition run
scored 3/3 correct in all three conditions, including history withheld. Its
probe set is disjoint from the later transfer set. The v6 transfer run scored
0/3 correct with all three probes abstained in history-present,
history-withheld, and history-restored. Present and restored retrieved the
acquisition record; withheld retrieved none. This is a durable partial
behavioral result and negative evidence for transfer in this one episode, not
evidence of developmental learning. The cycle remains incomplete because the
subsequent history writeback failed. The exact failure revision is recorded as
`64844c0c49be1d972591d3fb39d52474345ad075`. At that revision,
`sentientos/resident_developmental_writeback.py` accepted task-score schemas
v3, v4, and v5 in the lineage validator, then added
`score_schema_unsupported` for any other version before raising
`developmental_history_task_score_lineage_invalid`. The transfer audit binds
the failed run's history-present score to schema v6 and verifies its task and
condition-output bindings. The source file at the pinned revision is Git blob
`4d1e3381f2776d11dec4178526008387eb9ef0c4`; its SHA-256 is
`5492c2fb02b20e30b8698beb87d0590d9ab7ec88601298e52f20f36729fa3611`.
Therefore, the old validator's v6 rejection is confirmed as a cause of the
writeback failure. Because the historical failure artifact omitted the
validator's `failed_checks`, this does not establish that schema rejection was
the only failing check. The current validator includes v6 in its accepted
lineage schemas; the old cycle remains incomplete and is not retroactively
repaired. The runner now records a distinct
`objective_task_family_transfer_writeback` stage immediately before the
post-score history writeback, so a later failure artifact can distinguish
transfer scoring from the writeback that follows it. This source change makes
previously prepared plans that pin this runner stale; regenerate and reverify
the plan and owner preflights before launching those campaigns.

The [enhanced partial transfer audit](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/partial_transfer_score_audit_v2.json)
also verifies each condition receipt's `task_family_history_prompt_projection:v33`:
the projection digest and governed-request prompt digest bind correctly, and
the retrieved IDs match the condition. Present and restored each projected
two selected records and the same accumulated strategy digest
`sha256:2cca9ada5e27d88ede1d88b8bacda5011c2ac52861e0128ad5e998501bc6fa1f`;
withheld projected no records or strategy. This verifies history-to-prompt
integration for this episode. It does not establish that the model attended
to or used the projected history: every transfer probe was abstained, and
transfer and learning remain unestablished. The audit digest is
`sha256:1ab255294f6443772046416e33c75b70b65f34ccb47b22c698b8f78eb27b2d10`;
raw prompts, answers, and model outputs are excluded.

The sanitized [partial transfer score audit](../../artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/partial_transfer_score_audit_v1.json)
binds source run and failure-file hashes under digest
`sha256:5c6ebd286ad8947eef2132b7f2888cb64a4ee7fd0c641dd01e15102b0b47b04a`.
It excludes raw prompts, task answers, and model outputs, and keeps learning,
transfer, and authority claims false.

The saved summary can now be checked against its custody files with
[`work/verify_rootless_partial_transfer_score_audit.py`](../../work/verify_rootless_partial_transfer_score_audit.py).
For this WSL custody root, run from PowerShell:

```powershell
wsl.exe env SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl PYTHONPATH=/mnt/c/Users/aprmu/Documents/Codex/cc-cognition-next python3 /mnt/c/Users/aprmu/Documents/Codex/cc-cognition-next/work/verify_rootless_partial_transfer_score_audit.py --audit /mnt/c/Users/aprmu/Documents/Codex/cc-cognition-next/artifacts/experiments/rootless-history-campaign-f0ba12e3ab4fce872a11/partial_transfer_score_audit_v2.json --workspace-root /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl
```

The verifier recomputes run, score, and audit digests; compares sanitized
score aggregates and source-file hashes; confirms that acquisition and
transfer use the same active model identity but distinct tasks and disjoint
probe inputs; and reconstructs all three prompt-projection digests from their
persisted transfer receipts. It checks the exact governed-request prompt
digest bindings and confirms that the acquisition record appears in
present/restored history but not withheld history. It reads persisted
artifacts only and emits no prompts, answers, or model output. This verifies
artifact integrity and prompt-context delivery, not attention, learning, or
transfer.

## Matched cross-model target prepared (2026-11-23)

The Hermes-target preflight's history sources share the Hermes model artifact,
so that campaign alone cannot test persistence across a different cognitive
model. I prepared a matched Qwen 3 8B target campaign using the same current
50-file history boundary and the same task-generation and backend seeds as
Hermes plan v2. The artifacts are [Qwen plan v1](../../artifacts/experiments/rootless-history-campaign-c4e72d1b9a8f4c6e2a10/plan_v1.json)
and its [cycle-0 owner preflight](../../artifacts/experiments/rootless-history-campaign-c4e72d1b9a8f4c6e2a10/owner_preflight_cycle0_v1.json).
The plan digest is
`f1e12b3cdb2e4bcb0759204004e28e9e0b54c7c632bb94d30e4729478ea8e6bf`; the
independently verified implementation pin is the same 1,207-source digest as
Hermes plan v2. The preflight report digest is
`sha256:dde47cb629282421e6c0bbdf73c875305377fe5308bed3566ee0d44ba851f8c2`.

The [matched-target comparison record](../../artifacts/experiments/rootless-history-campaign-c4e72d1b9a8f4c6e2a10/matched_model_target_pair_v1.json)
binds both plan and report file hashes under digest
`sha256:5c1941e0a716260cbca45370df826024a1b123ba59493e41fd8005c5fc85ddc1`.
An independent read-only check recomputed that digest, verified all four file
hashes, and reconfirmed the shared history, selected source records, task
family, seeds, implementation pin, and held-out probes alongside distinct
target artifacts and identities. Both reports and the pair record preserve
false inference and learning claims.

Its two selected strategy-source records have the Hermes artifact identity,
while the target manifest is Qwen's distinct artifact identity. The audit
confirms both source records differ from the target artifact and active model
identity. It reserves three disjoint transfer probes, finds zero exact probe
overlap, and reconstructs both ablations within the 23,514-character prompt
bound. This establishes only that the cross-model experiment is prepared and
its provenance is pinned. No Qwen model was loaded; inference, transfer, and
developmental continuity remain unestablished. The target cycle must also be
refreshed from the resulting history if run after another campaign changes
that history boundary.

## Successor Hermes campaign prepared (2026-11-23)

The later Hermes plan v11 was no longer launchable: its model-identity
implementation pin had drifted, and its first cycle ID already belonged to an
earlier inference attempt. I preserved that history and prepared a successor
with fresh cycle IDs and task/backend seeds against the same frozen 46-file
history boundary (`f091bb019eaed937a347c4ac557ab970e93f92f7d7749852d97b85a5866d6d0e`).
The [new plan](../../artifacts/experiments/rootless-history-campaign-8cd976412437a9540d25/plan_v1.json)
has digest
`e454e934e2ff6f598839b6452d27c528dfa3f119c8c613048af516b40d4ea304` and
independently verifies against 1,207 implementation sources at digest
`0c4bbad57ee9bd4a224f3cff97ecccb2771e914da8531e49d229dfd26c3fecd6`. Its
Hermes manifest and both active model identity recipes also verify.

The fresh [cycle 0 preflight](../../artifacts/experiments/rootless-history-campaign-8cd976412437a9540d25/owner_preflight_cycle0_v1.json)
and [cycle 1 preflight](../../artifacts/experiments/rootless-history-campaign-8cd976412437a9540d25/owner_preflight_cycle1_v1.json)
were independently reconstructed and verified against the plan and current
source. Their report digests are respectively
`sha256:aa6bd45d64f769bb56dc8880926df4ce170ef454e443e9d047e92a8931cd7bec`
and
`sha256:d2f627811a9077406c7313043804632eff47b83304e04dcfc93966d69b9e2a9d`.
Each selects the same two history records, keeps the prompt within the
24,576-character limit, and reserves three held-out transfer probes with zero
measured overlap against selected history or examples. Cycle 1 is only an
initial-state preview and must be rebuilt against cycle 0's resulting history
before it can guide a second launch.

No model inference was performed. At preparation time the GPU showed 63%
utilization and about 6 GiB used, so the configured 25% admission gate would
refuse launch. The plan and preflights are preparation evidence only; transfer,
learning, and model-independent continuity remain unestablished.

## Matched Qwen target for the successor plan (2026-11-23)

To make the next model-target comparison use the same experimental inputs, I
prepared a Qwen 3 8B plan against the successor Hermes plan's exact history
boundary, implementation pin, task-generation seeds, backend seeds, and task
family. The [Qwen plan](../../artifacts/experiments/rootless-history-campaign-f238563a8ea87aa4d6d0/plan_v1.json)
has digest
`c0d474b5ac3d0b84837976f652ba3b0972ec9d129e73858ba6301d320bd8c98e`; its
independent source and identity verification passes with the same 1,207-file
implementation digest as Hermes.

Both Qwen [cycle 0](../../artifacts/experiments/rootless-history-campaign-f238563a8ea87aa4d6d0/owner_preflight_cycle0_v1.json)
and [cycle 1](../../artifacts/experiments/rootless-history-campaign-f238563a8ea87aa4d6d0/owner_preflight_cycle1_v1.json)
preflights independently verify. The [matched-target record](../../artifacts/experiments/rootless-history-campaign-f238563a8ea87aa4d6d0/matched_model_target_pair_v1.json)
binds the Qwen and Hermes plan/report files. Its digest is
`sha256:700e7bf45fe03e68dda25047b3c123fd0adbc2c7abe2e110c33c74dcbed55272`;
the reusable [matched-target verifier](../../work/verify_rootless_matched_model_target_pair.py)
recomputed it, validated its closed [schema](rootless_matched_model_target_pair.schema.json),
and verified all four referenced file hashes and bindings. Cycle 0 has the same
three held-out probes and the same selected history records for both targets.
Their model artifacts and active identities differ. The Hermes source records
share the Hermes artifact,
while the Qwen target's sources come from a different artifact.

This is a matched preparation record, not a model-replacement result. No Qwen
or Hermes inference was performed, learning remains unestablished, and cycle 1
must be rebuilt after cycle 0 changes the retained history.

## Matched-target plans refreshed for transfer-writeback stage checkpoint (2026-11-23)

After adding the distinct transfer-writeback stage checkpoint, I regenerated
the matched Hermes and Qwen plans against the same frozen 46-file history
boundary (`f091bb019eaed937a347c4ac557ab970e93f92f7d7749852d97b85a5866d6d0e`),
task family, task-generation seeds, and backend seeds. The Hermes [plan](../../artifacts/experiments/rootless-history-campaign-d38358840a8e46dea1fa-hermes/plan_v1.json)
has digest `eb51cf1295fbae6b5f2d2e42f0487e7adde643485364f333274b6859079fb3e7`;
the Qwen [plan](../../artifacts/experiments/rootless-history-campaign-d38358840a8e46dea1fa-qwen/plan_v1.json)
has digest `1542bb3ed7b4d5e1f09fccb6b5116aa0c7a498af9f7eea4e4c8586f638c1d3e8`.
Both independently verify against the same 1,207-source implementation pin
`c16b822af1944ef9595e44eb85a8f4548df989feb36bae122064bff3054ea740`, and both
model identity recipes verify against their pinned manifests.

The four CPU-only [owner preflights](../../artifacts/experiments/rootless-history-campaign-d38358840a8e46dea1fa-hermes/owner_preflight_cycle0_v1.json)
([Hermes cycle 1](../../artifacts/experiments/rootless-history-campaign-d38358840a8e46dea1fa-hermes/owner_preflight_cycle1_v1.json),
[Qwen cycle 0](../../artifacts/experiments/rootless-history-campaign-d38358840a8e46dea1fa-qwen/owner_preflight_cycle0_v1.json),
[Qwen cycle 1](../../artifacts/experiments/rootless-history-campaign-d38358840a8e46dea1fa-qwen/owner_preflight_cycle1_v1.json))
independently verify under report schema v18. Both cycle-0 reports reserve
`[11, 978, 991]`, select the same history records, reconstruct both prompt
ablations, and measure zero exact overlap with selected examples. The
[matched-target record](../../artifacts/experiments/rootless-history-campaign-d38358840a8e46dea1fa-qwen/matched_model_target_pair_v1.json)
binds the plan and report file hashes; its independent verifier recomputed
digest `sha256:7400e3ca829200ee79c27e92b659754c14971a3134e611ddbfe106747b9b6e28`
and confirmed distinct target artifacts and active identities.

These artifacts only establish matched experiment preparation. No model was
loaded, inference was not performed, learning and transfer remain
unestablished, and cycle 1 must be rebuilt after cycle 0 changes history.

## Matched-target plans refreshed for semantic-index publication batching (2026-11-23)

The semantic-index concurrency fix changed implementation sources after the
previous matched plans were frozen. I regenerated both targets against the same
46-file history boundary, task family, and task/backend seeds, using fresh
cycle IDs. The Hermes [plan](../../artifacts/experiments/rootless-history-campaign-0e68855964bb43179daf-hermes/plan_v1.json)
has digest `aa1b4d20973803221517993341c938dcd881fb4e45bb17d9432e92a316ee7290`;
the Qwen [plan](../../artifacts/experiments/rootless-history-campaign-0e68855964bb43179daf-qwen/plan_v1.json)
has digest `6b50fbd0e2f8f4310dd1a4aaa892b2ec7e081353a2049ab265c32e25e8b96fec`.
Both plan verifiers and all four owner preflight verifiers pass against the
current 1,207-source implementation digest
`d80b0491c08ab52ca947e714e71a7ad621eca7142c7ffef8b1991d12188ead71`.
Cycle 0 still selects the same history records and held-out probes `[11, 978,
991]` for both targets, and the model artifacts and active identities remain
distinct. The [matched-target record](../../artifacts/experiments/rootless-history-campaign-0e68855964bb43179daf-qwen/matched_model_target_pair_v1.json)
independently verifies at digest
`sha256:9f086bbe3935c2d245ad55bc6205e821c1634ffab1ffd4d70ab0ebcdb0de18f8`.

This refresh keeps the experiment launchable under the current source pin; it
does not supply behavioral evidence. No model was loaded or inference
performed. Learning and transfer remain unestablished, and cycle 1 remains a
preview that must be rebuilt after cycle 0 changes the history.

## Semantic-index cache outcome is now explicit (2026-11-23)

Ordinary-chat semantic retrieval now reports `semantic_index_status` alongside
the digest of reusable cached entries. The status distinguishes a readable
empty index, a readable index with entries but no reusable vectors, an index
that supplied reusable vectors, an unavailable/custody-failed read, and a
retrieval where index loading was not attempted. The empty/nonempty distinction
uses the bounded scan's observed file count; it does not imply every nonempty
entry passed validation. This status does not change ranking: a failed derived-cache read
still leaves the exact current-query embedding batch available. Comparison
report schema v6 verifies the bounded status vocabulary, and cohort schema v13
records the sorted set of statuses observed across its questions and verifies
that set against the underlying reports. Older report and cohort schemas
remain readable under their original field contracts.

`readable_entries_without_reusable_vectors` remains broad: nonempty scans can
contain entries that failed validation, were stale or mismatched, or were
excluded by the current-tick rule. The snapshot digest continues to cover only
cached entries that contributed to ranking. No inference or learning claim
follows from adding this operational status. The entry-count refinement below
has its own updated matched-target source pin.

I refreshed the matched Hermes and Qwen preparation artifacts after this
implementation change. The Hermes [plan](../../artifacts/experiments/rootless-history-campaign-465871c0317396c16f7a-hermes/plan_v1.json)
has digest `51f4548594d20451892f8a68cf189a45a5cddd2e54ee4aca10fb5cdfce7e9122`;
the Qwen [plan](../../artifacts/experiments/rootless-history-campaign-465871c0317396c16f7a-qwen/plan_v1.json)
has digest `5295aabb0336a83db917518679d0e7324680a13deed5c215137f138a1eec5344`.
Both verify against implementation digest
`8364c356a5d96e559422fe6f2a6ffb0f803abb1aebdbd0dad5194bbc59ff2628` and the
same 46-file history boundary. All four CPU-only owner preflights independently
verify under report schema v18; cycle 0 has the same selected records and held
out probes `[11, 978, 991]` for both targets. The [matched-target record](../../artifacts/experiments/rootless-history-campaign-465871c0317396c16f7a-qwen/matched_model_target_pair_v1.json)
verifies at `sha256:70ace397da1a3fd025aab84be7d1d9eb5f25427bca0b4465c7dfb31942807f65`.
These are preparation checks only: no model was loaded, inference was not
performed, learning and transfer remain unestablished, and cycle 1 must be
rebuilt after cycle 0 changes history.

The observed-entry count was then added to the stable semantic-index snapshot
so a readable zero-file index reports `readable_empty`, separately from a
nonempty scan with no reusable vectors. I regenerated the matched plans and all
four owner preflights against implementation digest
`bc4114662071f0d012cf0cd2aab601f3f9378c7d5184ab05e4b8d942b6073a0a`. Both
plan verifiers and all four preflight verifiers pass; the independent
[matched-target record](../../artifacts/experiments/rootless-history-campaign-a78113d189d84ea6b52f-qwen/matched_model_target_pair_v1.json)
verifies at `sha256:a6d7389fc52dee12d9731a255cbc38f49554a12d95d0add5bb9655f9f2a114ba`.
The shared history boundary and cycle-0 probes remain unchanged. These remain
CPU preparation checks only; no model was loaded or inference performed.

## Semantic-cache exclusions are now distinguishable (2026-11-23)

Ordinary-chat retrieval now reports why a readable semantic cache supplied no
reusable vectors: every entry was invalid, no entry matched the available
history, cached record content was stale, all matching vectors came from the
current tick and were therefore excluded, or the vector dimension no longer
matched. Mixed or otherwise unclassified exclusions retain the prior broad
status. The index computes these categories from the same stable bounded
snapshot used for ranking; they do not alter ranking or fallback behavior.
Comparison report schema v7 accepts the refined status set, and existing cohort
schema v13 binds the observed sorted statuses through its underlying reports.
Older comparison reports remain valid under their original status vocabulary.
This makes future retrieval experiments able to separate index-custody/cache
problems from current-tick policy and history-version mismatches. It supplies
operational evidence only: no inference, retrieval-quality result, or learning
claim follows from a cache status.

In the configured WSL state root, a read-only scan found no persisted
`semantic_history_index_*` directories or comparison artifacts to exercise the
new classifications. The implementation has static Python compilation
evidence only; the new reason branches still need a real ordinary-chat
retrieval artifact before their runtime behavior is considered demonstrated.

The [refreshed Hermes plan](../../artifacts/experiments/rootless-history-campaign-eb7864354ba05c7c6721-hermes/plan_v1.json)
and [Qwen plan](../../artifacts/experiments/rootless-history-campaign-eb7864354ba05c7c6721-qwen/plan_v1.json)
supersede the prior matched plans because the retrieval report contract is
part of the pinned implementation. Both independently verify against source
digest `1c35974db2bbe8f98fa9241460ce5c7541b1024a507429abfabc6b571233ff89`
over 1,207 files and the same initial history boundary
`f091bb019eaed937a347c4ac557ab970e93f92f7d7749852d97b85a5866d6d0e`.
Their plan digests are
`4864221997da62c1a3183c82e514ab37b66747335e0ee78d7fc6e97ad6b4113a` and
`8eab0dc6a69ac5d01795c131c6b9ff36f8aaf449324396f48b5a98db33c618e7`.
The independently reconstructed cycle-0 owner preflights are [Hermes](../../artifacts/experiments/rootless-history-campaign-eb7864354ba05c7c6721-hermes/owner_preflight_cycle0_v1.json)
and [Qwen](../../artifacts/experiments/rootless-history-campaign-eb7864354ba05c7c6721-qwen/owner_preflight_cycle0_v1.json).
Both select the same four history records, reserve probes `[11, 978, 991]`,
reconstruct 23,511-character prompts, and measure zero overlap with the
historical examples. Their report digests are
`sha256:9ae0cdea115e913b6fbd849781a908f73d92dc307bdeed56419d73f4806d3389`
and
`sha256:dec2c904c9b23905ac93eddacd6a7854fd5429f4aa57245274be4c1b967d5370`.
The target model identities differ. These CPU-only checks do not run inference;
the cycle prompts are not exact because the planned acquisition records do not
yet exist. Cycle 1 must be rebuilt against cycle 0's resulting history.

## WSL source provenance with Windows linked worktrees (2026-11-23)

The WSL checkout is a Windows linked worktree whose `.git` pointer contains a
Windows path. Linux Git cannot resolve that pointer, so the bounded Hermes
runner records source provenance as unavailable unless
`SENTIENTOS_SOURCE_PROVENANCE_GIT` points to Windows Git. WSL interop supports
`/mnt/c/Program Files/Git/cmd/git.exe`; the runner then obtains the current
revision and worktree status while retaining only digests.

This worktree currently retains more than 64 MiB of untracked experiment
artifacts, while the tracked diff is about 2 MiB. The source fingerprint's
64 MiB bound therefore prevented complete worktree provenance even after Git
became available. I raised that bound to 128 MiB so the fingerprint covers the
full retained tree. This preserves the rule that inference requires a complete
source fingerprint; it does not omit artifacts or imply model learning.

Two launch attempts stopped before model loading and are retained as
incomplete, one-shot cycles. Cycle `rootless-cognition-cycle-260907ae1b8155b8de17`
stopped because the base WSL Python lacked `psutil`; cycle
`rootless-cognition-cycle-7e3b98d4a024ff19c68f` stopped because source
provenance was unavailable/incomplete. Neither attempt performed inference.
The dependency is now present in the isolated WSL experiment environment. A
fresh plan and cycle ID are required after this source-bound change, and the
next launch must set `SENTIENTOS_SOURCE_PROVENANCE_GIT` to Windows Git.

## Sequential Hermes history results (2026-11-23)

After adding the missing runtime dependency and making the full WSL source
fingerprint possible, two Hermes runs completed with stable source provenance
and governed unload. The first run used plan digest
`59cabac4ecb18901a302afc62471dbd1cc1d8f32f3d78bc96cbb0e5ca3852933`, seed
`13688478`, and cycle
`rootless-cognition-cycle-f7b0d61539a541b8a320`. Acquisition scored 0/3 in
history-present, history-withheld, and history-restored conditions, so the
held-out transfer task was withheld by the baseline-competence gate. It wrote
two records to its isolated history store. The synthetic embodiment fixture
reported `idle` after a `reach` prediction; the consequence was classified as
contradicted, with no physical action effect established.

I rebuilt the next plan against that completed history boundary. Its digest is
`52806ee5f0bb062c44f44b5a7bc72321965330b75be4e518b2a65d2b562ef34e`; the
cycle-1 owner preflight verified against the new boundary and reserved disjoint
probes `[23, 394, 499]`. Cycle
`rootless-cognition-cycle-622e5f90ab23477080cd` then copied 25 history records
and 25 receipts. On its same-seed acquisition comparison, the oracle scored
history-present 3/3, withheld 2/3, and restored 3/3. The outcome was
`history_associated_acquisition_gain_restored`: one extra correct probe with
history, with the score returning on restoration. The run’s own gates still
report that durable learning and performance improvement are not established.

The exact cycle-0 records were not selected by the cycle-1 owner preflight; it
selected two older records. The two runs also used different task-generation
seeds. Therefore the cycle-1 result is a bounded, same-run history-presence
association, not evidence that cycle 0’s specific experience taught the model
or that between-cycle performance improved. The cycle-1 transfer task recorded
zero correct held-out probes; two probes were unanswerable in history-present
and history-withheld conditions. Its new-action history gate also rejected the
same-process synthetic observer provenance. Separately, the companion
history-response comparison rejected the withheld output because it cited a
history ID disallowed in that condition, so that response comparison does not
qualify as a valid difference.

The compact, digest-bound [outcome summary](../../artifacts/experiments/rootless-history-campaign-eb7864354ba05c7c6721-hermes/hermes_sequential_history_observation_summary_v1.json)
binds both plans, owner preflights, cycle-result hashes, history boundaries,
task scores, intervention conditions, and limitations. Both runs recorded
complete, stable source provenance, `learning_established: false`, no
authority, and `governed_release_completed`.

The next useful experiment should make the exact retained record under study
survive owner selection and appear in the history-present prompt, then compare
it with withheld and restored conditions using the same task seed. For new
action decisions, use evidence with independently verified observation
provenance. The current two-cycle result is evidence that the owner can carry
history across isolated runs and that task scoring responds to history
presence in one controlled acquisition; it is not yet evidence of durable
development attributable to the preceding cycle.

## Interpreting invalid withheld-history responses (2026-11-23)

The companion history intervention uses the same structured-output schema in
history-present, history-withheld, and history-restored conditions. Its
`history_record_ids` field permits up to 16 well-formed IDs in every condition;
the owner then validates citations against the records actually delivered to
that condition. The withheld projection delivers no IDs, so a non-empty
citation is rejected as `companion_interaction_history_id_not_allowed` and
cannot count as a valid response or a history effect. The instruction already
tells the model that an empty allowlist requires an empty citation array.

Do not tighten only the withheld arm's output schema to `maxItems: 0`: that
would change the decoding constraint by condition and introduce a treatment
difference beyond history exposure. Preserve the invalid response and its
receipt-bound diagnostic as a protocol outcome. A follow-up comparison should
freeze a target record and matched task seed, verify the target appears in the
present/restored prompts, and report companion-response effects only if every
condition produces a valid owner-admitted decision. This does not establish
that the model attended to or relied on retrieved history.

## Post-cycle-1 owner preflight and verifier correction (2026-11-24)

I prepared a fresh two-cycle Hermes campaign against cycle 1's actual retained
history boundary and reconstructed the first planned task on CPU. The plan is
[plan v1](../../artifacts/experiments/rootless-history-campaign-25774eaa21c14617a0ce/plan_v1.json)
(digest `2de0a64533d843ae54ee70fc2181d584f6edf01c89b9c217c10ae057ad77ef0f`);
its initial history boundary is `a79308444da08ee4ec545c5e9f2210f3fe5bddd494de1db830b9b44d48c011af`.
The [owner preflight](../../artifacts/experiments/rootless-history-campaign-25774eaa21c14617a0ce/owner_preflight_cycle0_v1.json)
was independently reconstructed and verified against the current 1,208-file
experiment implementation digest
`79ab9abf555c48c196904a5a43fc4720fbed44d9ffd8cb76b29b81e5b0c27477`.

The owner selected four records; the prompt binder selected
`devrec-a2447a4bc199ed7f439a37e3`. This is cycle 1's own task-family
acquisition history record, bound to its 3/3 oracle-scored acquisition result.
The owner selection therefore carries that exact prior experience into the
new task's history context. The separate cycle 1 embodiment record
`devrec-efd126272f0bbf5589590938` was not selected. The three planned held-out
probes are disjoint from the selected record's recorded examples, with zero
exact input overlap. This gives the next cycle a valid test of task performance
with a specific prior acquisition record present, but does not establish model
attention, reliance, or durable learning until the inference and scored
outcomes are observed.

This preflight also exposed a verifier bug: when no accumulated candidate
strategy exists, the report correctly uses `accumulated_strategy_not_present`
and emits no paired-ablation fields, but the verifier compared those missing
fields to prompt bindings anyway. The verifier now skips only those paired
binding comparisons for that explicit no-ablation status; actual paired
ablations retain all existing prompt and record binding checks. The plan
verifier passed, and the owner preflight verifier passed after this correction.
No inference was performed; learning, authority, and performance improvement
remain unestablished.

## Cycle after selected task-family history (2026-11-24)

Cycle `rootless-cognition-cycle-8ce186644bf74366a1f0` executed the fresh,
source-verified plan
[plan v1](../../artifacts/experiments/rootless-history-campaign-7950cd081ae344fd89c2/plan_v1.json)
with a stable source fingerprint and governed model unload. The actual
history-present acquisition projection selected four records, including
`devrec-a2447a4bc199ed7f439a37e3`, cycle 1's own task-family record from its
3/3 acquisition. The prompt therefore carried that specific prior scored
experience into this cycle's task-family context. Model attention and reliance
remain unverified.

The fresh acquisition scored 2/3 correct in history-present, history-withheld,
and history-restored. Answerability was 2/3, 3/3, and 2/3; abstentions were
1, 0, and 1. The correctness delta was zero. Its score was selective, so no
new task-family record was admitted and the transfer stage was skipped. The
objective run's contamination assessment was `not_assessed` because leakage
from task-specific history/current context could not be verified. Thus this
run demonstrates delivery of the preceding record into the next task prompt,
but does not demonstrate improved accuracy, durable learning, or unconfounded
transfer. The [digest-bound outcome summary](../../artifacts/experiments/rootless-history-campaign-7950cd081ae344fd89c2/hermes_cycle0_outcome_summary_v1.json)
binds the plan, preflight, score counts, condition record selections, and
cycle-result digest without storing model answers.

The first launch for this plan stopped before model loading because the
synthetic pre-action prompt could not fit even one complete history packet
under its 24,576-character bound. The receipt-bound diagnostic recorded a
26,774-character prompt with one compact reference-only record. I added an
explicit `withhold_developmental_history` option to the companion bridge and
resident interaction path and used it only for the synthetic pre-action
decision, whose stipulated current goal does not require developmental
history. The cycle result records that withheld posture and an empty retrieved
record list. The separate scored acquisition retained its normal history
selection, including the prior task-family record. This let the controlled
task proceed without silently dropping history from a history-present arm.

The companion response intervention still rejected its withheld response for
an unallowed history citation; it does not qualify as a response-level effect.
The synthetic fixture again reported `idle` after a `reach` prediction, so no
physical effect was established. The completed result records
`learning_established: false`, `performance_improvement_established: false`,
no authority, complete and stable source provenance, and
`governed_release_completed`.

## Acquisition probe overlap audit (2026-11-24)

The cycle's completed result showed that acquisition contamination could not be
assessed. The CPU owner preflight now reconstructs acquisition selection and
prompt binding separately from transfer selection and reports exact overlap
between planned acquisition probes and selected task-family examples. The
[post-cycle preflight](../../artifacts/experiments/rootless-history-campaign-1dda676be6994d52b9f2/owner_preflight_cycle0_v1.json)
was independently reconstructed and verified with the updated tool.

For its planned seed `455077192`, acquisition probes `[2, 6, 9]` overlap the
binder-selected `devrec-a2447a4bc199ed7f439a37e3` examples at `[2, 6]` (two
inputs). The preflight therefore marks `no_exact_history_probe_overlap` false.
Its separate held-out transfer probes `[527, 767, 890]` have zero exact overlap.
This distinction explains why transfer was preregistered as held out while the
acquisition contamination status still remained unassessed at runtime. Future
acquisition comparisons should use a preregistered task seed with zero exact
overlap in the selected history context, and retain this audit in the plan
verification path. The audit is descriptive of potential prompt leakage; it
does not establish what the model attended to.

## Acquisition-disjoint seed preparation (2026-11-24)

The owner preflight now accepts `--alternate-seed-count` (1–2048), allowing a
larger deterministic seed screen when the default 16 candidates do not produce
a history-disjoint acquisition set. The verifier reconstructs the same count
from the report and compares JSON-normalized values, preserving equivalence
between tuple-valued in-memory summaries and serialized JSON arrays. The report
is bounded by the verifier's 4 MiB custody limit; a 512-seed screen exceeded
that limit, so the reviewed screen used 32 candidates.

The verified 32-seed screen found two acquisition-disjoint seeds, `799940803`
and `799940816`. The first candidate was chosen by seed order before inference.
Its prepared cycle-0 preflight confirms acquisition probes `[5, 8, 9]` have
zero exact overlap with the selected `devrec-a2447a4bc199ed7f439a37e3` examples
`[2, 6, 7]`; the prompt is 22,172 characters, within the 24,576-character
bound. The separate transfer probes are `[279, 602, 721]`. These are prompt
contamination controls, not evidence about model attention.

The first launch stopped before inference because the WSL process could not
resolve this Windows worktree's `.git` pointer. A fresh cycle ID and plan were
created after configuring the existing source-provenance Git override through
a temporary WSL-to-Windows Git bridge. The retry had complete, stable source
provenance and reached local model inference, but stopped at the synthetic
pre-action decision: the cognition owner rejected the proposal with
`companion_interaction_decision_invalid`. The cycle is incomplete; this run
establishes neither learning nor performance improvement. The failure artifact
records `target_model_not_resident`; the final GPU sample was 0% utilization.
Preregistration timing remains unattested.

Artifacts: [32-seed screen](../../artifacts/experiments/rootless-history-campaign-1f81a2e2670c477ca2ee/owner_preflight_cycle0_v1.json), [verified candidate preflight](../../artifacts/experiments/rootless-history-campaign-e0a9fbeef91e4c04b76c/owner_preflight_cycle0_v1.json), and [cycle outcome summary](../../artifacts/experiments/rootless-history-campaign-e0a9fbeef91e4c04b76c/hermes_cycle0_outcome_summary_v1.json).


The failure exposed a diagnostics gap: the owner had a categorical validation
error and output digest, but the runner retained only the generic rejection
code. The runner now carries forward a bounded diagnostic containing the
validation code, digest, and optional condition/protocol identifiers; it
explicitly excludes exception text and raw model output. The earlier cycle
cannot be retroactively given this detail. Future runs need a fresh source-bound
plan because this runner change alters the experiment implementation digest.

Seed `799940816` was subsequently run and rejected at the pre-action stage. The
bounded owner diagnostic records `companion_interaction_answer_requires_evidence`;
the response attempted an answer without a citation accepted by the owner. The
[cycle summary](../../artifacts/experiments/rootless-history-campaign-dc501499e03845929e14/cycle0_outcome_summary_v1.json)
binds that diagnostic to its failure artifact.

To give this synthetic decision an honest citable source, the runner added a
`scenario_fixture` embodiment evidence class. It records the stipulated pose,
target, objective, and transition table as a synthetic fixture input, separate
from external-world observation. The prompt asks for a citation to that fixture
and allows abstention when it is insufficient. On seed `799940824`, the owner
admitted a cited `ask` response; the runner then stopped because its pre-action
stage requires an answer before it can simulate the synthetic action. This is a
valid no-action outcome, not evidence of model failure or learning. The
[cycle summary](../../artifacts/experiments/rootless-history-campaign-2b9af50fd98c4cd0a129/cycle0_outcome_summary_v1.json)
records the receipt digest and confirms no action was executed. The runner had
included the raw response in its exception text, although the cycle artifact
omitted it. The current code removes response text from that error path and
persists only a bounded decision diagnostic. The failure artifact now also
retains a separate pre-action outcome record for admitted `ask` and `abstain`
decisions, including their evidence IDs, response digest, and lineage status;
it explicitly records that no action was authorized or simulated. This keeps a
safe no-action result distinguishable from a rejected answer without marking
the task as completed. A later inference exercised this path; its outcome is
recorded below.

A fresh 64-seed CPU screen found seven acquisition-disjoint candidates. Seeds
`799940803`, `799940816`, and `799940824` have already had inference attempts;
seed `799940834` was first among the remaining candidates. A fresh plan was
prepared after the runner's no-action diagnostic changed its implementation
digest. Its owner preflight independently reconstructs current source, verifies
the model identity recipe and frozen history boundary, and confirms zero
historical overlap for transfer probes `[103, 616, 859]`. The 64-seed screen
for alternate seeds found 15 acquisition-disjoint candidates.

The first launch attempt stopped before cycle-root creation or model loading
because system Python lacked `psutil`. The local virtual environment was
repaired with the locked compatible runtime packages, and the same preregistered
cycle ID was then run. The owner admitted a cited `ask` with verified response
lineage. The new failure artifact records `owner_admitted_ask_no_action`, the
evidence ID and response digest, and confirms that no action was authorized or
simulated. It contains no raw response. The model was released after the run.
The cycle remains incomplete because no synthetic action or downstream
transfer trials ran; this is not a learning or task-performance result. See the
[64-seed screen](../../artifacts/experiments/rootless-history-campaign-7fb58ec4a1ef414dbc1a/owner_preflight_cycle0_v1.json),
[fresh plan](../../artifacts/experiments/rootless-history-campaign-9fe7e11c0d974f7180c1/plan_v1.json),
[verified preflight](../../artifacts/experiments/rootless-history-campaign-9fe7e11c0d974f7180c1/owner_preflight_cycle0_v1.json),
and [cycle outcome summary](../../artifacts/experiments/rootless-history-campaign-9fe7e11c0d974f7180c1/cycle0_outcome_summary_v1.json), which binds the external failure artifact by path and SHA-256.

A second source-bound plan used acquisition-disjoint seed `799940840` and
transfer probes `[671, 759, 836]`. Its preflight again passed source and model
identity verification with no historical overlap. The owner again admitted an
evidence-cited `ask` and stopped before action. Its response digest exactly
matches seed `799940834` even though the current evidence fact ID differs. Since
the digest binds response text, these runs produced identical ask text under
two task seeds; this weakens a seed-specific explanation but does not establish
a general model tendency. Both failure artifacts record no action, verified
lineage, no raw response, and no learning claim. Seed `799940850` later captured
the exact ask text: the model said it lacked a fresh, cited observation of the
current condition. That clarifies the issue: the scenario supplied pose, goal,
target, and transition details as a `scenario_fixture`, while the decision
request called for reasoning about a current condition. A fresh, synthetic
`sensor_observation` is a distinct evidence source and should be supplied as
such, with its synthetic provenance kept explicit.

The runner now supports one bounded clarification call after an admitted ask.
It passes the model-authored ask only into that follow-up prompt, re-presents
the current synthetic evidence, permits another ask or abstention, and records
the prompt/output/response digests plus verified receipt IDs. It can persist at
most 1,024 bytes of lineage-verified ask text as explicitly untrusted content;
it does not persist answer text or grant action authority. On seed `799940847`, the
owner again admitted an ask. The initial and clarification prompt digests differ,
but the output digests are identical; no action occurred. This shows that
re-presenting the same facts did not change the response in this run. It does
not show that the model ignored the changed prompt or establish a general
behavioral rule. The cycle remains incomplete and establishes no learning. See
the [clarification-flow plan](../../artifacts/experiments/rootless-history-campaign-f6cc74a12f7b4ebfa15c/plan_v1.json),
[verified preflight](../../artifacts/experiments/rootless-history-campaign-f6cc74a12f7b4ebfa15c/owner_preflight_cycle0_v1.json),
and [outcome summary](../../artifacts/experiments/rootless-history-campaign-f6cc74a12f7b4ebfa15c/cycle0_outcome_summary_v1.json),
which binds the external failure artifact by path and SHA-256.
See the [second plan](../../artifacts/experiments/rootless-history-campaign-419ff8619cb74e4abc2b/plan_v1.json),
[verified preflight](../../artifacts/experiments/rootless-history-campaign-419ff8619cb74e4abc2b/owner_preflight_cycle0_v1.json),
and [outcome summary](../../artifacts/experiments/rootless-history-campaign-419ff8619cb74e4abc2b/cycle0_outcome_summary_v1.json).

Seed `799940850` exercised bounded ask capture and the one-turn clarification.
The model's exact ask requested a fresh cited observation; it asked again after
the same fixture was re-presented. The [outcome summary](../../artifacts/experiments/rootless-history-campaign-b938d0cc8d584f5b92f5/cycle0_outcome_summary_v1.json)
retains that short question as untrusted text and binds both prompts and
receipts. A follow-up plan added a current synthetic target sensor observation,
but the decision input exceeded the 24,576-character owner limit by 1,154
characters before inference. The [pre-inference summary](../../artifacts/experiments/rootless-history-campaign-2d2ec39411c444f8a003/cycle0_preinference_failure_summary_v1.json)
binds that budget failure. The working runner now omits the redundant
proprioception report from the decision-time context because the scenario
fixture already stipulates the initial pose; the separate proprioception
snapshot remains recorded for the cycle. The target sensor observation keeps
its deterministic synthetic provenance. Seed `799940857` then passed the
prompt-size boundary and completed both the initial decision and one bounded
clarification call. The model again asked for a fresh cited observation after
that synthetic sensor observation had been presented. Its captured question
was “I do not have a fresh, cited observation that establishes the current
condition. Could you provide a fresh observation?” The initial and follow-up
responses had the same response digest, while the follow-up prompt had its own
receipt and digest. No action was authorized or simulated, and the cycle is
incomplete; this is not evidence of learning or task performance. The run's
source provenance remained stable across its inference calls, but the campaign
preflight predates the final reduction of decision-time evidence and therefore
does not validate that final source revision. See the [plan](../../artifacts/experiments/rootless-history-campaign-d2154e298ead49cb8472/plan_v1.json),
[owner preflight](../../artifacts/experiments/rootless-history-campaign-d2154e298ead49cb8472/owner_preflight_cycle0_v1.json),
and [run-bound summary](../../artifacts/experiments/rootless-history-campaign-d2154e298ead49cb8472/cycle0_reduced_evidence_result_summary_v1.json),
which identifies the external failure artifact by path and SHA-256. A fresh
plan and preflight must bind the current source before another inference run.

A CPU-only replay of the exact companion bridge and cognition owner exposed a
second boundary: ask capture allowed up to 1,024 UTF-8 bytes, while the owner
rejects questions longer than 1,200 characters. JSON escaping can expand a
bounded ask beyond that owner limit. The runner now measures the assembled
clarification question before calling the owner and records an explicit
no-follow-up status when it exceeds the shared owner limit. The new
[decision-prompt preflight](../../work/preflight_rootless_embodied_decision_prompt.py)
uses a fake invoker that stops at the request boundary and persists only
digests, sizes, and current fact IDs. It measured 23,451 characters for the
initial request and 23,581 for a worst-case JSON-escaped clarification request,
both below the 24,576-character owner budget. The worst-case Unicode ask that
fit both limits was 104 source bytes and produced a 1,190-character owner
question. The report verifies complete, unchanged source provenance during
preview and records no backend entry, inference, authority, or action.

A final two-cycle plan binds the source revision after adding explicit
campaign/seed/model-identity binding to the decision-prompt preflight.
`verify-plan` matched the current implementation and both model identities.
The CPU-only owner preflight verified seed `799940892`, transfer probes
`[100, 309, 743]`, zero exact overlap with selected history, and a
22,172-character transfer prompt under the same limit. The embodied-decision
preflight names this exact plan digest and cycle ID, records stable source
provenance, and reports 23,451- and 23,581-character requests for the initial
and worst-case clarification turns. Both reports record no inference and no
learning. See the [campaign plan](../../artifacts/experiments/rootless-history-campaign-03b4e89ad31c4aa99214/plan_v1.json),
[owner preflight](../../artifacts/experiments/rootless-history-campaign-03b4e89ad31c4aa99214/owner_preflight_cycle0_v1.json),
[plan verification](../../artifacts/experiments/rootless-history-campaign-03b4e89ad31c4aa99214/owner_preflight_verification_v1.json),
and [plan-bound embodied-decision prompt preflight](../../artifacts/experiments/rootless-history-campaign-03b4e89ad31c4aa99214/embodied_decision_prompt_preflight_v1.json).
Hermes inference remains paused while the GPU is in use.

The next decision-path revision treats an admitted ask as an active-sensing
trigger. A bounded follow-up now receives a newly timestamped second synthetic
sensor sample (`hazard_status: clear`) instead of repeating the original
unknown-hazard reading. The clarification explicitly identifies this as a
deterministic test fixture and says it is not a physical-world observation.
The runner records the refresh source ID, schema, digest, timestamp, and
provenance in the bounded clarification metadata; this metadata carries no
authority. A plan-bound CPU prompt preflight captured the actual companion
bridge requests: 23,451 characters initially and 23,643 for the worst-case
bounded clarification. Both fit the 24,576-character owner limit. The report
binds campaign `rootless-history-campaign-20261124000000000001`, plan digest
`12d96994593175c000111f64fac04526df5bd290140ed5bd34bf8c2925f68598`, and a
stable source digest. It records no model inference, backend entry, authority,
or action. This validates the synthetic evidence-refresh path and its request
budget only; it does not establish that a model uses new evidence correctly,
that sensing works in a physical environment, or that learning occurred. See
the [campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000001/plan_v1.json),
[plan-bound prompt preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000001/embodied_prompt_preflight_v1.json),
and [preflight implementation](../../work/preflight_rootless_embodied_decision_prompt.py).

The first Hermes cycle reached both pre-action calls. The follow-up receipt
bound a different prompt digest, a different current projection, and a changed
current fact set after the synthetic sensor refresh. Hermes nevertheless
returned the same validated ask response as on the initial turn; the runner
recorded an incomplete cycle and executed no action. The follow-up prompt was
then revised to say that the fresh-observation request had been fulfilled,
prohibit repeating that request, and permit a different specific evidence
request or abstention. This wording remained under the owner cap and was bound
to a new campaign seeded from the prior cycle's recovery state (403 files,
5,960,661 bytes). The second Hermes cycle again received distinct prompt and
current-projection digests, but returned the identical validated ask response
digest across both turns. Both cycles persisted two cognition observations,
and neither executed an action. This is evidence that the bounded refresh is
delivered and retained while this Hermes configuration did not change its
response under the prompt revision. It is not evidence of learning or physical
sensing. See the [follow-up outcome report](../../artifacts/experiments/rootless-history-campaign-20261124000000000003/refresh_followup_outcome_v1.json),
[revised campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000003/plan_v1.json),
[owner preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000003/owner_preflight_cycle0_v1.json),
and [prompt preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000003/embodied_prompt_preflight_v1.json).
The two external cycle-failure artifacts are identified by SHA-256 in the
outcome report.

The runner now persists the current projection digest and current fact IDs in
each bounded pre-action decision diagnostic. A follow-up ask is classified as
`repeated_ask_after_new_current_projection` only when its response digest is
unchanged and the projection digest changed. The classification does not
authorize an action. The next Hermes cycle produced that exact outcome: its
initial and follow-up turns had different projection digests and fact sets,
but the same response digest. Two cognition observations were retained and
the cycle stopped before action. The plan, model identity, CPU owner preflight,
and embodied prompt preflight verify against this runner revision. See the
[projection-aware outcome](../../artifacts/experiments/rootless-history-campaign-20261124000000000004/projection_aware_repeat_ask_outcome_v1.json),
[campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000004/plan_v1.json),
[owner preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000004/owner_preflight_cycle0_v1.json),
and [prompt preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000004/embodied_prompt_preflight_v1.json).

The latest incomplete cycle also retained both pre-action ask turns as
`ResidentCognitionObservation` records in its recovery state. Their output
digests match the run's initial and follow-up ask diagnostics, and both records
bind verified inference receipt IDs/digests. A new sequential plan now seeds
from that cycle's history and recovery state: 29 history records, 29 receipts,
and the 399-file recovery-state boundary. The existing runner recovery copier
copied this state into a temporary isolated destination and reproduced the
boundary digest exactly. A CPU-only owner preflight for the next transfer seed
passed with zero exact probe overlap and a 22,172-character prompt. This
establishes durable observation and exact-copy continuity; it does not show
that later cognition attends to these observations or learns from them. The
pre-action decision still explicitly withholds developmental history. See the
[continuation plan](../../artifacts/experiments/rootless-history-campaign-d1ed9c4eb2bb4ff0a056/plan_v1.json),
[recovery-state copy verification](../../artifacts/experiments/rootless-history-campaign-d1ed9c4eb2bb4ff0a056/recovery_seed_copy_verification_v1.json),
[owner preflight](../../artifacts/experiments/rootless-history-campaign-d1ed9c4eb2bb4ff0a056/owner_preflight_cycle0_v1.json),
and [preflight verification](../../artifacts/experiments/rootless-history-campaign-d1ed9c4eb2bb4ff0a056/owner_preflight_verification_v1.json).


The no-action continuation revision was exercised in campaign 05. A lineage-verified pre-action ask left authority closed and skipped consequence writeback, while the cycle continued into independently scored task-family cognition. The completed cycle created no consequence record, then persisted one score-bound acquisition record with 0 correct and 3 incorrect answers. Transfer qualification was withheld and no learning or improvement claim is supported. The controlled history intervention also failed semantic qualification, and the direct action-decision intervention was skipped because no consequence record existed. This is useful negative evidence: continuation permits measurement without converting an ask into action, but this task/model combination did not demonstrate competence.

The planned cycle 1 CPU preflight could not use the newly accumulated cycle 0 history: the plan verifier requires the original seed boundary, and appending cycle 0 changed that boundary. The campaign boundary verifier also requires all planned cycle roots. The plan was left frozen rather than rebound after observing outcomes. Resume with a new sequential plan that explicitly seeds from cycle 0 if testing whether the failed examples alter later cognition is still desired. See the [campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000005/plan_v1.json), [cycle 0 outcome](../../artifacts/experiments/rootless-history-campaign-20261124000000000005/no_action_cognition_continuation_outcome_v1.json), and cycle 1 preflight rejection recorded in that outcome.


Campaign 06 starts from the completed cycle 0 history boundary and was verified without inference. Its CPU owner preflight confirms the score-bound 0/3 acquisition record is present in family-history ranking, but it appears at rank 13 (zero-based 12), beyond the four-record owner limit. The prompt binder therefore uses an older record with correct examples. Across 16 alternate task seeds the binder still selects one identical record set. Held-out transfer probes remain disjoint from all selected historical probes, and the prompt is within its bound. This shows durable storage alone is not enough: the current retrieval policy does not surface this recent negative task feedback in the bound prompt. It does not show what Hermes would attend to or whether performance would change. The next retrieval improvement should deliberately expose score-bound negative examples with their incorrect labels and existing no-imitation instruction intact, then prove delivery with a newly pinned CPU preflight before any GPU experiment. See the [campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000006/plan_v1.json), [verified owner preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000006/owner_preflight_cycle0_v1.json), and [retrieval outcome](../../artifacts/experiments/rootless-history-campaign-20261124000000000006/history_retrieval_projection_outcome_v1.json).


Campaign 09 applies a retrieval-policy revision to the score-bound 0/3 record. Family ranking now considers distinct evaluator-scored input coverage (correct, incorrect, or abstained) before exact-model and probe tie-breaks, with correct-example coverage only as the final tie-breaker. The ranking trace now reports score coverage, usable inputs, and probe overlap under the correct labels. A new CPU-only preflight, pinned after the change, selected the recent all-incorrect record at rank 1 and bound all three incorrect examples into the planned transfer prompt. Its projection verifies the existing no-imitation instruction and marks this material historical-only, not current truth, and without authority. The held-out transfer probes remain disjoint and the prompt remains within its bound.

The acquisition prompt in this preflight selected an older positive record and contained no negative examples; the transfer prompt carried the new failure record. This is delivery evidence for the transfer pathway only. The paired positive-example ablation correctly reports that no positive examples were present, and its verifier now treats that as an absent ablation rather than a malformed report. No inference was run, so attention, behavior change, learning, and performance improvement remain unestablished. See the [campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000009/plan_v1.json), [verified CPU preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000009/owner_preflight_cycle0_v1.json), and [delivery outcome](../../artifacts/experiments/rootless-history-campaign-20261124000000000009/score_bound_negative_history_delivery_outcome_v1.json).


Campaign 10 was the first pinned verification of the score-bound negative-history retrieval revision. The owner now ranks distinct scored input coverage before correct-example coverage, and the trace labels usable coverage and probe overlap accurately. The verifier independently reconstructs and compares the ranking trace and negative-example delivery diagnostic. It confirms that the cycle 0 0/3 record ranks first, is selected by the owner and transfer prompt binder, and contributes all three labeled incorrect examples with the no-imitation instruction in the prompt. The held-out transfer probes are disjoint from selected history, and the prompt remains within the input bound. The acquisition prompt still selects positive history and contains no negative examples, so delivery is established for the planned transfer pathway only. No model inference occurred; attention, adaptation, learning, and performance improvement remain unproven. See the [campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000010/plan_v1.json), [verified owner preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000010/owner_preflight_cycle0_v1.json), and [negative-history delivery outcome](../../artifacts/experiments/rootless-history-campaign-20261124000000000010/negative_history_policy_retrieval_outcome_v2.json).


Campaign 11 re-pinned the retrieval revision after restoring read compatibility for history records tagged with policy v9. The final verifier reconstructs and compares the ranking trace and negative-example delivery fields. It confirms the recent 0/3 record is selected into the transfer prompt with three incorrect examples and the no-imitation instruction, while held-out transfer probes remain disjoint and prompt length is within the bound. Both the acquisition and transfer prompts contain the three labeled incorrect examples and the no-imitation instruction for this planned seed. Across 16 deterministic alternate seeds, all 16 transfer binders select the failure record and retain zero historical probe overlap; acquisition binders select it for 5 of 16 seeds. The preregistered acquisition probes have one exact overlap with historical input 3, so acquisition performance would not be an independent held-out measure; the transfer probes are disjoint. No inference was performed, so model attention and developmental improvement remain open experimental questions. See the [campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000011/plan_v1.json), [verified owner preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000011/owner_preflight_cycle0_v1.json), and [outcome report](../../artifacts/experiments/rootless-history-campaign-20261124000000000011/negative_history_policy_retrieval_outcome_v3.json).


Campaign 13 also removes the seed-boundary dead end for sequential preflights. Cycle index 0 still has to match the exact preregistered initial history, recovery, and admission boundaries. For later cycles, preflight now requires the supplied root to be the immediately preceding planned cycle, then verifies the completed plan prefix is append-only across history files, campaign bindings, the runtime admission ledger, and cognition recovery state before building a prompt. The cycle 0 plan and CPU preflight verify. The prefix verifier also passed against the existing completed cycle 09 and reproduced the new campaign's seed boundary. End-to-end cycle-index 1 preflight remains pending until planned cycle 29 exists; no model inference was run. See the [campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000013/plan_v1.json), [verified cycle 0 preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000013/owner_preflight_cycle0_v1.json), and [prefix audit outcome](../../artifacts/experiments/rootless-history-campaign-20261124000000000013/sequential_history_prefix_preflight_outcome_v1.json).


Campaign 14 is a fresh sequential plan using an exploratory seed selected from campaign 13's 64-seed CPU screen. Its verified CPU preflight binds the cycle 0 0/3 score record into both acquisition and transfer prompts and verifies the no-imitation instruction in each. One acquisition probe (4) overlaps the historical negative examples; no screened seed made that acquisition overlap zero. The planned transfer probes have zero overlap, and the prompts remain within their bound. The plan and initial history boundary verify, but model inference and same-plan cycle 1 preflight have not run. The seed was selected post hoc from owner-only CPU evidence, so its timing is not independently attested. See the [campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000014/plan_v1.json), [verified owner preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000014/owner_preflight_cycle0_v1.json), and [seed follow-up outcome](../../artifacts/experiments/rootless-history-campaign-20261124000000000014/negative_history_seed_followup_outcome_v1.json).


## 2026-11-24: Negative-example ablation and sequential follow-up

The CPU owner preflight now builds a matched prompt reconstruction that removes only `prior_incorrect_examples` from selected history packets. It verifies that the no-imitation instruction remains in the baseline and ablated prompt, preserves selected record IDs and digests, and records the removed-evidence digest, prompt sizes, and held-out probes. Campaign 17 reconstructed this pair for both cycles. Each selected packet carried three projected negative examples; removing it shortened the prompt by 1,495 characters in cycle 0 and 418 characters in cycle 1. This remains an offline diagnostic, not a model condition.

The first Hermes launch exposed a compatibility bug before inference: recovery recognized the persisted task-family `...evaluator_correct_coverage...:v9` policy as valid but did not classify it as family-bound. The family validator now accepts that existing policy. The failed attempt is retained separately as campaign 16 cycle 0; campaign 17 used fresh cycle IDs and the same unchanged initial history boundary.

Campaign 17 cycle 0 scored 3/3 in acquisition under history-present, withheld, and restored conditions, then scored 0/3 on held-out transfer in all three conditions. Its transfer record became the selected historical source for cycle 1. The cycle 1 preflight verified that the same record and its three negative examples would be delivered, with three disjoint transfer probes reserved. Hermes then produced a `selective` acquisition result that was ineligible for developmental writeback, so the transfer stage did not run. The full-chain audit therefore rejected the completed cycle as lacking a retained eligible acquisition record. A separate cycle 0 prefix audit verified history append-only continuity, seed boundaries, runtime admission, and cognition recovery state.

These results establish that the failure record can be retrieved and projected into a later prompt. They do not establish model attention, a causal negative-example effect, successful learning, or improvement. The first cycle's perfect acquisition and failed held-out transfer are a reminder that acquisition performance alone is not evidence of transfer. The [negative-example ablation schema](rootless_planned_cycle_negative_example_ablation.schema.json), [campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000017/plan_v1.json), [cycle 0 preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000017/owner_preflight_cycle0_v1.json), [cycle 1 preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000017/owner_preflight_cycle1_v1.json), [verified cycle 0 prefix audit](../../artifacts/experiments/rootless-history-campaign-20261124000000000017/cycle0_prefix_audit_v1.json), and [campaign outcome](../../artifacts/experiments/rootless-history-campaign-20261124000000000017/negative_history_followup_outcome_v1.json) preserve the evidence.

### Strategy preview confidence-effect projection compatibility (2026-11-24)

The historical-examples pair preflight exposed a preview-only mismatch: selected
task-family packets carried historical confidence-history effects, but the
objective strategy preview projected them under a schema that omitted those
effects. The preview now requests the same effect projection for v5/v6 task
families as the governed scheduled-history path, so packet contents and
projection declarations stay aligned in both strategy arms.

The fresh current-identity historical-examples preflight stopped because the
ranked history selection contained no raw `examples` arrays. That raw-example
pair cannot measure compact `prior_incorrect_examples` guidance. I added a
separate owner-composed negative-guidance preview path that removes only the
compact incorrect-example packet, rebuilds its history projection and guidance
receipt, and checks that the no-imitation instruction, selected records, and
per-record strategies remain bound. CPU previews for seeds 151 and 153 both
selected the same score-bound transfer failure record and removed its three
incorrect examples. Both independently reconstruct with disjoint held-out
probes. The previews establish exact prompt composition only: no runtime
condition, model invocation, attention, learning, or improvement was observed.
The [seed 151 protocol and preview](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/preview_151_v5.json)
and [verification](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/verification_151_v5b.json),
and [seed 153 protocol and preview](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/preview_153_v5.json)
and [verification](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/verification_153_v5.json)
freeze and independently reconstruct the task, answer-key commitment,
generation settings, probe audit, exact prompts, and resident one-shot arm
bindings. The owner now has a protocol-gated execution method and history
inventory adapter for these distinct negative-guidance arms. The append-only
pair coordinator persists one-shot claims, verified receipts, the exact
owner-verified cognition observation and its digest, including the observation's
receipt ID, receipt digest, output digest, frozen tick, and request binding.
It also persists stable runtime history inventories, reconstructed paired
scores, and a terminal outcome. Reloading a completed pair rechecks those
bindings; a claimed arm without a durable result
is treated as consumed and is not retried. The score remains descriptive:
independent scorer attestation, learning, and improvement are not established.
The score now records paired correctness transitions, the omitted-minus-present
correct-count difference, and an exact two-sided McNemar probability as a
reduced integer fraction. Abstentions count as not correct in this paired
correctness comparison; coverage remains separate. The statistic is reported
descriptively and makes no inferential claim, especially given the small probe
suite. The first complete runtime pair and its reloaded journal verification are
recorded below. The failed raw-example preflight remains documented in the
[current-identity outcome](../../artifacts/experiments/historical-examples-negative-replication-20261124/current_identity_preflight_outcome_v1.json).

The rootless Ollama cycle runner now accepts this frozen preview through
`SENTIENTOS_HERMES_NEGATIVE_GUIDANCE_PREVIEW_PATH` and its private task-plan
store through `SENTIENTOS_HERMES_NEGATIVE_GUIDANCE_JOURNAL_ROOT`. Set
`SENTIENTOS_HERMES_PREREGISTRATION_DIGEST` to the protocol digest's 64
lowercase hexadecimal characters (without the `sha256:` prefix), and set
`SENTIENTOS_ROOTLESS_PRIOR_HISTORY_ROOT` to the source cycle's resident
`history` directory. It reloads
the source receipt and private task, reconstructs the protocol, predicts and
checks model identity before allocating the run root or loading Ollama, checks
GPU headroom before the one-shot slot, seeds the exact prior history, then
rebuilds the owner prompt pair. The runtime binding may refresh only the
session-specific owner protocol and request-envelope digests; task, history,
generation budget, ablation, probe bindings, and both exact invocation prompt
digests must remain identical to the frozen preflight. This binds the current
session before the first inference without treating old session linkage as
current. Both resident ticks execute through the durable pair journal under the existing
per-call resource gates. The runner records source-history, resource-gate,
model-identity, unload, and pair-terminal bindings. The first completed runtime pair used seed 167. Its [frozen preview](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/preview_167_v1.json)
and [CPU verification](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/verification_167_v1.json)
bind the task, answer-key commitment, selected history, disjoint held-out probes,
generation configuration, and both exact prompts. The [execution summary](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/execution_seed167_v1.json)
records runtime protocol `sha256:26f373f121b3e348c249995ad7c8e4445e1a882d7e03276d6c529f72c8d33f68`;
a fresh process reconstructed the journal score and terminal, and verified both
owner observations and inference receipts. The score was 0/3 correct in both
arms. Coverage was 3/3 with negative examples present and 1/3 with them omitted.
All three paired probes were incorrect in both arms. This single three-probe
pair establishes neither a causal effect nor learning or improvement; scoring
uses a same-process private answer key and is not independently attested.

A separately implemented [shadow scorer](../../scripts/verify_negative_guidance_pair_shadow_score.py)
re-parses both persisted outputs, rebuilds the committed answer key from the
private task, and independently recomputes correctness, coverage, confidence
error, and paired transitions. Its [seed 167 report](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/shadow_score_seed167_v1.json)
matches the journal's correctness, coverage, confidence, and paired-transition
fields. It stores no raw model output. This second implementation shares the
same machine, private task custody, and input receipts; it reduces single-code-path
risk but does not constitute an independent scorer attestation.
Hermes was unloaded after execution and its residency check reported it absent.

Five earlier one-shot launches on seeds 157, 159, 161, 163, and 165 stopped at
successive receipt, observation, or score-persistence bindings. Their runs remain
incomplete, and none of their arms was retried under the same protocol. Those
failures drove four corrections: fetch receipts before validating observations,
bind the frozen generation digest to the actual structured-output invocation,
reconstruct observation digests without the observation ID, and include the
negative-guidance arm in the resident score protocol identity. The runtime
projection also now carries the same confidence-history effects as the preview.
The runner uses the preview owner's 32-fact / 8-record selection limits, source
kinds reconstructed from the seeded history, and no history-order trial
override, matching the CPU preview configuration. Resource samples are
host-wide and do not attribute GPU memory to this process, so unload evidence is
reported separately from process-specific GPU accounting.

### Acquisition writeback readiness diagnostics (2026-11-24)

Campaign 17 showed that a `selective` acquisition was discarded before any
history record could preserve its answerable probes and abstentions. The cycle
runner now admits a complete, correctly aligned score vector when every probe
has either a typed answer with an evaluator Boolean or an explicit abstention
with null answer/correctness, and the score schema and aggregate counts agree.
Existing task-family projection code retains abstentions as correctness-unknown
examples. This makes the episode durable without treating abstention as an
error or as evidence of competence. Transfer still requires the existing
minimum of two accurate acquisition examples and a qualified history-withheld
baseline; selective scores with insufficient accuracy are retained but do not
trigger transfer. The runner also records answer-free readiness diagnostics
with row counts and blocker codes. This changes retention eligibility, not the
learning or performance claims: neither follows from writeback alone.

Campaign 20 cycle 0 (cycle43) exercised the updated path end to end. All three
acquisition probes had typed, score-bound answers, and the durable history
projection retained three incorrect examples. The transfer stage remained
skipped because no accurate acquisition examples met its two-example threshold;
the history record was explicitly historical-only, and the run made no learning
or performance claim. This run confirms persistence of a complete score vector
and preservation of the competence gate. It did not exercise the explicit-
abstention row case, so that branch still needs a governed run with actual
abstentions. Although the plan reserved held-out transfer probes, cycle43's
recorded no-overlap finding is invalidated by the empty projected-record set;
disjointness from its seeded history was not established.

The campaign uses a frozen ext4 source snapshot because the Windows checkout's
Git metadata cannot provide a complete source-provenance observation inside
WSL. The plan pins the expanded runtime source set, including root modules,
scripts, work modules, and direct runtime packages. Cycle43 completed with a
clean, complete source fingerprint. Its campaign-wide boundary audit awaits the
second planned cycle. An earlier cycle41 attempt stopped after three governed
model calls when the source snapshot omitted `hf_intake`; it has no completed
cycle result and is excluded from outcome evidence. The expanded source pin
includes that package, and the corrected snapshot imported the chat service
before cycle43.

The cycle44 CPU preflight then found that campaign overlap checks were given a
persisted history-record envelope instead of its nested cognition candidate.
As a result, they could miss existing task-family examples and report an empty
projected record set. The runner's campaign preflight now projects the nested
candidate and keeps the envelope record ID for lineage. Campaign 20 cycle44 is not being run:
its frozen source pin predates this correction, so it cannot provide valid
evidence for the corrected preflight. The next transfer cycle needs a new
source-pinned plan and a fresh preflight against the actual retained history.

### Corrected history-boundary campaign (2026-11-24)

The [campaign21 plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000021/plan_v1.json)
pins source revision `97a8f04aed6eede5ea926fcbaee3fbbf3e86bb4b`, the 2,517-file
runtime source set, and two cycles. Plan verification recomputed the source and
model identity pins before inference. Cycle45's corrected CPU preflight
projected seven seeded task-family records and found zero exact overlaps with
the held-out transfer inputs. The cycle retained three incorrect acquisition
examples; transfer was skipped because the history-withheld competence gate
was not met.

Cycle46's preflight projected those seven records plus cycle45's retained
record, again with zero held-out input overlap. Its acquisition score was 3/3,
but held-out transfer was 0/3 in history-present, history-withheld, and
history-restored conditions. The history-present and history-withheld answer
vectors differed, while all three conditions remained 0/3 correct. The
history-to-task-family lineage was verified, so this is evidence of response
sensitivity to the history condition without a correctness gain. The transfer
delta was zero, no history-associated decision difference was established, and
the cycle made no learning, performance-improvement, or real-consequence claim.
The two acquisition scores came from different task seeds and do not establish
improvement attributable to history.

A later answer-free audit of the persisted cycle46 score run independently
recomputed the score digests and per-probe transitions and validated all three
condition receipts against their requests, projections, and developmental
session binding. Its [digest-bound report](../../artifacts/experiments/rootless-history-campaign-20261124000000000021/historical_score_audit_cycle46_v1.json)
has digest
`sha256:461ed6bd1bae2898799f1efaacabda26c374ca825ff1837ce1ad60a979b3fc64`.
History-present and restored each answered all three probes incorrectly;
history-withheld answered two incorrectly and abstained on the third. Across
the probes, two had no correctness change and one was unscoreable for the
correctness contrast. History-present was answerable on that third probe while
withheld abstained, so the observed coverage difference brought no correctness
gain. Restoration matched history-present on all three probes. This is a
single same-model historical association, not evidence of learning or a causal
effect, and it does not repair Campaign21's incomplete preregistered overlap
scope.

The [answer-free cycle45 summary](../../artifacts/experiments/rootless-history-campaign-20261124000000000021/45_cycle_summary_v1.json)
and [cycle46 summary](../../artifacts/experiments/rootless-history-campaign-20261124000000000021/46_cycle_summary_v1.json)
preserve the score and history bindings without answer values. The
[campaign audit](../../artifacts/experiments/rootless-history-campaign-20261124000000000021/chain_audit_v1.json)
verified both planned cycles, the append-only history chain, and the seed
boundary chain (audit digest
`876e9bf618045ef4a62365bff00e7e09cd43099ec0c15908748e8cdddbd77452`). The
first audit attempt exposed the same envelope-versus-candidate bug in the
independent overlap verifier; that verifier was corrected before the successful
audit. These results validate history projection and boundary continuity, while
showing no transfer improvement in this two-cycle campaign.

A registered-family audit later found that the original v1 preflights checked
only target-family v7 history, although the transfer task also declares
low-range v6 history. A retrospective recomputation across both families found
zero exact overlaps for cycles45 and46, but it does not upgrade the original
preflight claim. Cycle46's 0/3 condition scores and history-sensitive answer
vectors remain valid outcome evidence; held-out status was not preregistered
against the full declared family set. See the [registered-family overlap
audit](../../artifacts/experiments/rootless-history-campaign-20261124000000000021/registered_history_family_overlap_audit_v1.json).

### Score-bound selective retention follow-up (2026-11-24)

Campaign22's cycle47 exercised the explicit-abstention retention path. Its
three acquisition probes scored 0 correct, 1 incorrect, and 2 abstentions.
The source-run score binding verified exactly, and the persisted history
projection retained all three examples without promoting abstentions to
errors. The transfer stage was skipped because there were no accurate
acquisition examples. The same later scope audit found cycle47's original
preflight omitted the declared low-range v6 history family. Its retrospective
all-family overlap recomputation found zero overlap, without upgrading the
preregistered claim. Cycle48 stopped before inference because the provenance
Git override pointed at the Windows working checkout instead of the frozen
source snapshot. The resulting campaign audit does not verify a complete seed
boundary chain. The [cycle47 summary](../../artifacts/experiments/rootless-history-campaign-20261124000000000022/47_cycle_summary_v1.json),
[cycle48 failure summary](../../artifacts/experiments/rootless-history-campaign-20261124000000000022/48_cycle_summary_v1.json),
and [campaign audit](../../artifacts/experiments/rootless-history-campaign-20261124000000000022/chain_audit_v1.json)
preserve that outcome. The [registered-family overlap audit](../../artifacts/experiments/rootless-history-campaign-20261124000000000022/registered_history_family_overlap_audit_v1.json)
records the corrected retrospective scope for cycles47 and48.

Two replacement plans were evaluated before campaign25. Campaign23's first
candidate seed failed the exact historical-probe overlap preflight, so no
inference was run. Campaign24 passed probe separation but its first launch
failed model digest verification because the runtime default model tag did not
match the full tag pinned by the plan; the second slot was not run. Both
failures occurred before task inference. These plans remain unchanged in the
[campaign23](../../artifacts/experiments/rootless-history-campaign-20261124000000000023/plan_v1.json)
and [campaign24](../../artifacts/experiments/rootless-history-campaign-20261124000000000024/plan_v1.json)
artifacts.

Campaign25 fixed the launch bindings and completed cycles53 and54 on the
frozen v6 source snapshot. A later scope audit found that both original CPU
preflights projected only the target v7 family, omitting the v6 family that
the transfer task declares as a history source. A retrospective CPU audit
recomputed exact overlap against both declared families and found zero overlap
for each cycle, but that cannot upgrade the original preregistered preflight.
Cycle53 retained 0 correct and 3 incorrect examples; cycle54 retained
1 correct example and 2 explicit abstentions. Both source-run score bindings
verified, and both history projection audits classified the records as
projectable. The transfer stage was skipped in both cycles because the
history-withheld baseline competence gate was not demonstrated. Consequently
the experiment has no transfer comparison and establishes no learning or
performance improvement. The cycle54 strategy-inclusion preflight failed
closed with `task_family_strategy_ablation_candidate_unavailable`; that
preflight did not emit a source-family eligibility breakdown, so its failure
does not establish that the cross-range examples were absent or ineligible.
The CPU strategy-inclusion preflight now attaches a bounded diagnostic to this
failure: per declared source family it reports matching record/experience
counts and whether that family independently produces a candidate under the
same fitter. These standalone checks are explicitly not a decomposition of
the joint candidate gate; raw answers remain withheld, and the gate is
unchanged. The preflight CLI emits the diagnostic as structured JSON on
stderr. The historical cycle54 artifact remains unchanged because the new
diagnostic was not captured during its original preflight.

A separate [receipt-bound CPU replay](../../artifacts/experiments/strategy-inclusion-preflight-replay-20261126/cycle54_receipt_bound_cpu_preview_replay_v1.json)
on the current checkout did construct a provisional strategy candidate from
cycle54's saved history: 3 supporting runs and 7 distinct inputs across the
declared v6 and v7 families. The model was neither loaded nor invoked, and the
source history was not mutated. The plan-bound replay stopped at the frozen
source-implementation check, so this is retrospective evidence about the
current checkout and saved history; it does not validate the frozen campaign
implementation, revise the original preflight rejection, or establish
learning.

The [cycle53](../../artifacts/experiments/rootless-history-campaign-20261124000000000025/53_cycle_summary_v1.json)
and [cycle54](../../artifacts/experiments/rootless-history-campaign-20261124000000000025/54_cycle_summary_v1.json)
answer-free summaries and [chain audit](../../artifacts/experiments/rootless-history-campaign-20261124000000000025/chain_audit_v1.json)
verify both planned cycles, their append-only history boundary, and the seed
boundary chain. The [registered-family overlap audit](../../artifacts/experiments/rootless-history-campaign-20261124000000000025/registered_history_family_overlap_audit_v1.json)
records the retrospective v6-plus-v7 overlap recomputation and explicitly
leaves the original preflight claim unupgraded. The [attempt registry](../../artifacts/experiments/rootless-history-campaign-20261124000000000025/attempt_registry_v1.json)
records the earlier failed launches and the [strategy-inclusion preflight
outcome](../../artifacts/experiments/rootless-history-campaign-20261124000000000025/strategy_inclusion_preflight_outcome_v1.json)
records the final CPU-only gate. The active runner and campaign auditor now
include every history family declared by the transfer task in their overlap
measurement; preflight schema v2 binds that family list. The next useful
experiment should freeze this correction into a new source snapshot and plan,
then recompute overlap before testing whether cross-range history supports
wide-range competence. The existing transfer path still requires the current
v7 acquisition task to meet both its accuracy threshold and its
history-withheld baseline threshold before the cross-range transfer request is
run. That keeps its incremental-transfer claim bounded, but it does not test
whether retained v6 experience can enable competence that the no-history model
does not already demonstrate. That question needs a separate preregistered
history-enabled-competence outcome with present, withheld, and restored
conditions, independent score-bound source runs, and exact all-family overlap
checks; it must not be smuggled in by lowering the existing gate. Even a
positive result would be evidence of history-conditioned capability in this
task, not by itself evidence of durable learning.

The active checkout now checks the runtime model tag and GPU-layer count
against the campaign's frozen identity recipe during CPU launch validation.
This guard addresses the campaign24 tag mismatch before model initialization.
It is a post-campaign source change: cycles53 and54 used frozen revision
`97a8f04aed6eede5ea926fcbaee3fbbf3e86bb4b`, so the guard has not yet been
included in a source-pinned experiment or exercised by inference.

### Three-pair preregistered follow-up (2026-11-24)

Before any inference, the [series plan](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/negative-guidance-replication-series_20261124_v1.json)
froze task seeds 169, 173, and 179, all CPU-verified prompt pairs, the common
model/history/generation bindings, and per-pair randomized arm orders. Seed 167
remains a pilot and is excluded from these totals. All three pairs completed;
a fresh-process shadow scorer matched each journal score. The [primary series
outcome](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/negative-guidance-replication-series_outcome_20261124_v1.json)
records 0/9 correct in both arms. Coverage was 9/9 with incorrect examples
present and 7/9 with them omitted. All nine correctness transitions were
neither-correct. Hermes was unloaded after each pair.

A separately labeled, post-hoc [response-dynamics analysis](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/response_dynamics_seed169_173_179_v1.json)
compared answer/abstention relations without retaining answer values. The arms
differed on 8/9 probes: six different numeric answers and two probes answered
only with examples present; one probe had the same answer. This shows response
sensitivity to the prompt intervention in these runs, without a correctness
gain. The [combined analysis record](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/negative-guidance-replication-series_analysis_20261124_v1.json)
keeps this exploratory result separate from the preregistered primary outcome.
Neither result establishes causal learning or improvement. The intervention
changes the prompt but performs no writeback, so it tests use of retained
negative evidence rather than developmental learning across experience.

A read-only cross-report verifier now binds the frozen series plan, primary
outcome, post-hoc response-dynamics file, and combined analysis by digest. It
joins each response relation to the scored probe identity, reconciles answered
and abstained counts with the primary coverage totals, and checks correctness
counts separately. The initial [cross-report verification](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/analysis_verification_v2.json)
reconciled three pairs and nine probe identities with primary coverage (9
answers versus 7) and correctness (0/9 in both arms), but left answer-value
relations source-reported. The enhanced [receipt-backed verification](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/analysis_verification_v4.json)
reopens the three append-only pair journals, validates both arm receipts and
their request and prompt bindings, and recomputes same-answer versus
different-answer relations in memory without persisting answer values. It
reproduces six different-answer probes, one same-answer probe, and two
present-only answers. The verifier checks these relations against the probe
identities and receipt bindings in the exploratory dynamics report. The v2
[verification schema](negative_guidance_replication_series_analysis_verification.schema.json)
closes the artifact shape; the receipt carries a self-digest
`sha256:850a6985189d0bcec600575cc17d11451193875bd071a99b485a902c6d0ca740`.
The schema and digest were checked against the persisted artifact. This improves
auditability of the response-change summary; it does not rescore correctness,
attest scorer independence, or establish causality, improvement, or learning.
The journal remains the private source of raw model outputs.

To repeat the receipt-backed verification from WSL, point `--journal-root` at
the experiment journal parent (the directory containing
`developmental_experiments`):

```bash
python3 scripts/verify_negative_guidance_replication_series_analysis.py \
  --plan artifacts/experiments/negative-guidance-prompt-preview-20261124/negative-guidance-replication-series_20261124_v1.json \
  --outcome artifacts/experiments/negative-guidance-prompt-preview-20261124/negative-guidance-replication-series_outcome_20261124_v1.json \
  --dynamics artifacts/experiments/negative-guidance-prompt-preview-20261124/response_dynamics_seed169_173_179_v1.json \
  --analysis artifacts/experiments/negative-guidance-prompt-preview-20261124/negative-guidance-replication-series_analysis_20261124_v1.json \
  --journal-root "$HOME/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/historical-examples-negative-replication-20261124/journal" \
  --output artifacts/experiments/negative-guidance-prompt-preview-20261124/analysis_verification_v4.json
```

### Campaign26 all-family CPU preflight (2026-11-24)

Campaign26 froze the corrected runner and campaign auditor before model
inference. Its [cycle55 owner preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000026/owner_preflight_cycle55_v1.json)
projected 25 prior records across both declared source families (low-range v6
and wide-range v7). The three cycle55 held-out inputs had zero exact overlap
with selected score-bound correct, incorrect, or abstained history examples;
the overlap measurement was complete. This qualifies the inputs as held out
under the registered comparison, but is not a competence result. The preflight
records `inference_performed=false` and makes no learning claim. Two cycle55
launch attempts stopped before inference, first on missing `psutil` and then
on incomplete source provenance. Their outcomes are retained in the [attempt
registry](../../artifacts/experiments/rootless-history-campaign-20261124000000000026/attempt_registry_v1.json)
and [failure summary](../../artifacts/experiments/rootless-history-campaign-20261124000000000026/55_cycle_failure_summary_v1.json).
Campaign26 has no completed model cycle and is not counted as an outcome.

### Campaign27 all-family developmental cycle (2026-11-24)

Campaign26 did not yield a model outcome. Its cycle55 launch first stopped
before inference because the selected system Python lacked `psutil`; the retry
then stopped before inference because WSL Git could not resolve the checkout's
Windows `.git` pointer. The [failure summary](../../artifacts/experiments/rootless-history-campaign-20261124000000000026/55_cycle_failure_summary_v1.json)
and [attempt registry](../../artifacts/experiments/rootless-history-campaign-20261124000000000026/attempt_registry_v1.json)
retain those attempts. The cycle56 preflight also confirmed that the next slot
must use cycle55's chained history boundary. Campaign26 therefore has no
completed model cycle and contributes no cognition outcome.

Campaign27 was preregistered from the same cycle54 history boundary after
selecting the installed SentientOS virtual environment and a Windows Git
wrapper that returned a complete source fingerprint. The [plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000027/plan_v1.json)
binds implementation hashes for 2,517 source files, the Hermes manifest, both
cycle identities, and all task/backend seeds. Cycle57's CPU preflight projected
25 records across low-range v6 and wide-range v7; cycle58's chained preflight
projected 26. Both measured all declared history families, found zero exact
probe overlap, and passed held-out input qualification. Per-cycle owner
preflights are [here](../../artifacts/experiments/rootless-history-campaign-20261124000000000027/owner_preflight_cycle57_v1.json)
and [here](../../artifacts/experiments/rootless-history-campaign-20261124000000000027/owner_preflight_cycle58_v1.json).

Both planned cycles completed with exact source-run score bindings verified.
Each scored 0/3 correct in history-present, history-withheld, and
history-restored conditions; each had 1 incorrect and 2 abstained acquisition
examples. The history-withheld baseline competence threshold was 2/3, so both
transfer stages were correctly skipped. The answer-free [cycle57](../../artifacts/experiments/rootless-history-campaign-20261124000000000027/57_cycle_summary_v1.json)
and [cycle58](../../artifacts/experiments/rootless-history-campaign-20261124000000000027/58_cycle_summary_v1.json)
summaries record the score bindings and gates. The [campaign chain audit](../../artifacts/experiments/rootless-history-campaign-20261124000000000027/chain_audit_v1.json)
verifies both planned cycles completed, the append-only history chain, and the
seed boundary chain. The [plan verification](../../artifacts/experiments/rootless-history-campaign-20261124000000000027/plan_verification_v1.json)
recomputed the model identity recipe and implementation map.

The full score ties across all three conditions provide no evidence of
history-conditioned correctness improvement in these cycles. The existing
baseline gate remains useful: retained cross-range history is not tested as a
substitute for competence when neither acquisition cycle demonstrates it.
Hermes was unloaded after each run. No learning, causal improvement, real-world
embodiment, or action authority is established. The next useful cognition
experiment needs a preregistered task with enough independent, score-bound
correct anchors to evaluate durable change, while retaining withheld and
restored controls and all-family overlap checks.


A separately labeled post-hoc [response-posture analysis](../../artifacts/experiments/rootless-history-campaign-20261124000000000027/response_posture_analysis_v1.json)
of the wide-range acquisition stage found the same answerability pattern in
both cycles: history-present and history-restored were answerable on 1/3 probes
and abstained on 2/3, while history-withheld was answerable on 3/3. Restored
answerability matched present on all probes. The cycles shared one probe input,
so this is not independent probe replication. All conditions scored 0/3
correct. This does not establish that history caused the change, that the
model relied on history, or that learning occurred.

The offline [same-family acquisition classifier](../../analysis/same_family_acquisition_competence_classifier.py)
and [output schema](same_family_acquisition_competence_analysis.schema.json)
make that scope explicit. Applied post hoc to campaign27, the classifier
returned `same_family_acquisition_competence_not_demonstrated`: present,
withheld, and restored each scored 0/3. It also records one shared probe
between cycles, so a positive pattern would not count as independent
replication. The [analysis record](../../artifacts/experiments/rootless-history-campaign-20261124000000000027/same_family_acquisition_competence_analysis_v1.json)
labels its timing as post-hoc analysis.

Campaign27 did **not** test whether low-range v6 history enables wide-range v7
competence. Each acquisition projection contains one projectable prior
wide-range v7 source run and zero correct examples. The all-family preflight
establishes held-out inputs, but it does not establish v6 prompt delivery; the
cross-range transfer stage was skipped by the unchanged withheld-baseline gate.
No evidence shows v6 examples were delivered in a scored transfer condition.
A distinct runtime path is still needed: it must preregister a
cross-range history-present / withheld / restored outcome, verify that exact
score-bound v6 history reaches present and restored prompts, require disjoint
transfer probes across cycles, and classify its outcome separately without
changing the incremental-transfer gate. That future outcome would establish
only a history-conditioned capability pattern; it would not by itself
establish durable learning or causality.

A new read-only [cross-range history projection audit](../../analysis/cross_range_history_projection_audit.py)
and [schema](cross_range_history_projection_audit.schema.json) make the first
pre-inference evidence gate inspectable. Applied to the cycle54 durable history
snapshot, it found 12 projectable v6 experiences with 32 correct score-bound
examples; 11 eligible source runs contribute eight distinct correct inputs,
with independent unique-input anchors available. The v7 comparison projection
also has independent anchors. This establishes only that prior score-bound
history can be projected for those family IDs. It does not establish that v6
history was delivered to a v7 prompt, that the model used it, or that transfer
occurred. The output explicitly leaves prompt delivery, overlap checking, and
capability evaluation false; no inference was performed. This audit is
post-hoc and is not a preregistered transfer outcome.

The next CPU replay identified a retrieval failure that the raw projection
audit could not expose: cycle58's owner selected four recent v7 records and the
binder produced no accumulated strategy, although the task declared v6 as a
source family. The [pre-change replay](../../artifacts/experiments/rootless-history-campaign-20261124000000000027/cross_range_prompt_readiness_cycle58_v1.json)
records that result against the campaign27 implementation map. Multi-family
retrieval now reserves the two records named by a verified independent
correct-input anchor pair from each non-target source family when that pair is
available and fits the retrieval limit, then fills remaining slots with the
existing ranking. Same-family retrieval keeps its existing ranking. The new
selection policy is recorded as
`task_family_source_family_anchor_reservation_then_evaluator_correct_coverage:v11`.

Campaign28 freezes this retrieval change against the history accumulated
through cycle58. Its cycle59 CPU owner/prompt preflight selected two v6 source
records and bound a candidate strategy supported by two independent v6 runs
and six distinct correct inputs. The exact prompt projection verified, the
transfer probes `[543, 666, 871]` had zero overlap with selected history, and
the prompt was 23,499 of 24,576 characters. The [campaign plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000028/plan_v1.json)
and [cycle59 preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000028/owner_preflight_cycle59_v1.json)
record this CPU-only result. The plan pins the updated implementation; no
inference was performed. This establishes that qualified v6 material can now
reach the candidate strategy and exact prompt projection. It does not establish
model use, competence, or learning. Campaign28 still uses the baseline-gated
transfer outcome, so the separate history-enabled competence path remains to
be preregistered and implemented.
# Plan-bound cross-range history-enabled competence path

The next rootless cognition campaign can preregister a separate v6-to-v7
history-enabled competence outcome. Its owner-side gate requires at least two
independent, score-bound v6 source runs contributing at least three distinct
correct inputs, exact source record receipts in the present and restored
conditions, and zero probe overlap with every declared history family. The
outcome is serialized separately from the existing baseline-gated transfer
result. Baseline competence is not required for this path; a scoreable current
acquisition stage remains necessary to preserve the runner's matched task
context. Present, withheld, and restored scores describe a history-conditioned
capability pattern only. They do not establish learning, causal attribution,
generalization beyond the preregistered probes, or authority.

The plan schema and implementation are bound before inference. A CPU-only owner
preflight must verify the selected source anchors, held-out probes, prompt
delivery receipts, and implementation digest before a model run is considered.
The initial v9 plan draft exposed an identity-digest reader that did not yet
recognize v9; that draft is retained as a failed pre-inference artifact and is
superseded by a fresh plan after the compatibility fix.
The two planned campaign cycles share append-only history, so they are repeated
opportunities within one evolving history chain, not independent replicates.
Campaign42 was the first eligible CPU-only handoff: its [v9 plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000042/plan_v1.json)
has digest `9a053007f9b8cd2d076558772a22b9d443e28690d002754985ed4098bcf13e28`,
and [cycle87 CPU preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000042/owner_preflight_cycle87_v1.json)
is eligible with the v6 anchor pair selected, six distinct correct source
inputs, zero exact overlap with all declared history families, and a 23,499 of
24,576 character prompt. The preflight audit digest is
`sha256:2feba60b811cb901f4a3489f9290e1c14abfa51484c5a7c3ac382c39229b7be4`.
Its cycle87/88 slots are superseded by Campaign46, so they must not be used
with the updated source.

Earlier launch attempts exposed two runtime issues. Cycle81 did not reach
inference because WSL Git could not interpret the mounted Windows-style `.git`
pointer within the provenance timeout; a Windows-Git provenance wrapper now
provides the required source receipt without changing the implementation
digest. Cycle83 reached objective acquisition but stopped on an undefined
local variable, which was corrected. Cycle85 completed three acquisition
condition inferences, then failed during acquisition-history writeback with
`experiment_history_binding_drift`; it produced no transfer outcome. The
failure diagnostic shows that preflight expected two records, while live
selection admitted those records plus `devrec-dec0f183ac5255063b0c87d8` from
four available records. Live selection reported no task family and used
`completed_tick_recency_suffix:v1`. The evidence establishes an exact-set
mismatch; it does not establish whether the available history or prompt
context changed between preflight and invocation.

Campaign43 factored retrieval-policy selection into the shared
`_developmental_history_retrieval_policy_id` helper. Its [v9 plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000043/plan_v1.json)
and [cycle89 CPU preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000043/owner_preflight_cycle89_v1.json)
were valid for that implementation, but are superseded by Campaign46. The
preflight was eligible with two source records, six distinct correct inputs,
zero probe overlap, and a 23,499-character projected prompt. It did not
reconstruct the exact cycle prompt or establish model-generated acquisition,
attention, or learning.

Campaign44 briefly implemented the exact-ID restriction by filtering the
binder's input records. Review of downstream run validation showed that this
would alter `available_records` and break the protocol's full-inventory digest,
so Campaign44 is superseded. Campaign45 preserves the full record inventory,
verifies the frozen record IDs and digests, and makes the binder select exactly
that planned suffix. It fails closed if the expected IDs are no longer the
available suffix or cannot fit the inference budget.

Campaign46 adds a CPU-only replay of this exact-suffix path to the planned-cycle
preflight. The replay runs the binder once with its ordinary selection and
again with those frozen selected IDs, then requires the selected IDs, digests,
full available inventory, and selection metadata to match. This checks the
deterministic binding path but does not execute a runtime condition or establish
that the model used the history. The [Campaign46 v9 plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000046/plan_v1.json)
has digest `af4a8d547ac9b49935048b2333ef93573226a10aa6274010c1fa237a4a7a28b2`.
Its source binding covers 2,517 implementation files; the implementation and
both model identity digests verify against current source and manifest. The
[cycle95 CPU preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000046/owner_preflight_cycle95_v1.json)
is eligible with six distinct correct source inputs, zero overlap across the
three transfer probes, and a 23,499 of 24,576 character prompt. Its exact-suffix
replay preserved the two planned record IDs, the full available-record
inventory, and unchanged selection metadata. The preflight audit digest is
`sha256:6d49194b4ce44889b6e78f413838fd62a5824d1dea63b10c144480ef38f81823`.
No Campaign46 inference has run. Cycle95 is the first planned slot; cycle96 is
an append-only continuation, not an independent replication. Campaign46
established exact binding at the binder boundary only; it did not run the live
resident owner or the three-condition campaign protocol.

Campaign57 first exercised the resident owner and binder through a no-inference
strategy-prompt pair. Campaigns58 through 60 superseded each other while the
condition-level preview path was developed; none ran inference.

Campaign61 adds `objective_history_conditions_prompt_preview` to the resident
owner and updates `work/preview_planned_cycle_runtime_owner.py` to preview the
actual three-condition cross-range protocol. The [Campaign61 v9 plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000061/plan_v1.json)
binds 2,518 implementation files and both target identity digests. Its plan
digest is `dafad2008d89f71888e1286a9914a5593d161ff27ac405763abaa2787ee2e22e`.
The [cycle125 CPU preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000061/owner_preflight_cycle125_v1.json)
projects a 23,497 of 24,576 character prompt with the two frozen suffix
records, six distinct correct source inputs, and zero probe overlap. The
independent persisted-preflight verifier returned `verified`; its report digest
is `sha256:3f0b551f710f04d5f7233ebb4e1220e3b47f622b30610270fb559277969be453`.

The [cycle125 runtime-owner preview](../../artifacts/experiments/rootless-history-campaign-20261124000000000061/runtime_owner_preview_cycle125_v1.json)
composed prompts for `history_present`, `history_withheld`, and
`history_restored` through the real owner. Present and restored expose the
same two record IDs and digests; withheld exposes none. The owner protocol and
all three request bindings were checked, and copied history, recovery state,
and the admission ledger remained unchanged. The adapter fails if inference is
attempted, and the report contains digests and condition metadata only. Its
audit digest is
`sha256:806955236482820c0400c46407b59f97dc9606546395e2682ce2853437984d8c`.

Campaign64 carries the prompt-preview work forward with a persisted,
independently checkable owner-preview report. Its [plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000064/plan_v1.json)
has digest `882ac1741138e8eaeccf3ae774001eb3c8e738c6efc20dc19278f21a88671697`
and binds 2,518 implementation files. The [cycle131 CPU preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000064/owner_preflight_cycle131_v1.json)
passed the independent persisted-report verifier with digest
`sha256:602c03c74b190a081ffa4eb12b8eba8263f55c4121f81ee65ad62568b31efb5d`.
It retains six distinct correct source inputs, zero held-out probe overlap,
and a prompt within the 24,576-character limit.

The [cycle131 runtime-owner preview](../../artifacts/experiments/rootless-history-campaign-20261124000000000064/runtime_owner_preview_cycle131_v1.json)
now has its own `--verify-report` path. That verifier checks the saved report's
digest, plan and preflight bindings, condition order and treatment, record IDs
and digests, request/prompt digests, state-mutation flags, and task binding.
Task probe inputs must match the preregistered preflight. The task digest uses
a private random commitment nonce and therefore cannot be regenerated from the
public seed; the verifier instead confirms that all three condition requests
carry the same digest generated for this preview. The report digest is
`22a1ebde1dbaf19313ae0d2ca55374f2abed8ea240982a41df5a0a2197437fcf`.

Campaign64 verifies the three-condition prompt protocol through the live
resident owner and binder without inference. Present and restored expose the
same two record IDs and digests; withheld exposes none. It does not run the
three-condition runtime experiment, call a model, establish model attention,
or demonstrate learning. Cycle131 is the first planned slot; cycle132 is an
append-only continuation, not an independent replication. The initial history
boundary remains the cycle58 state; the next cycle still needs a verified
cycle131 output boundary. Model execution remains paused while the GPU is in
use. The plan records
`preregistration_timing_independently_attested: false`; no external timestamp
receipt is attached to Campaign64.

Campaign65 strengthens the persisted preview verification. Its [plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000065/plan_v1.json)
has digest `a2f1646fbd8e7c481acac2e2f7dc4282b1e1ec68c21dbed4b251799762b4c50d`
and binds the current 2,518 implementation files. The [cycle133 preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000065/owner_preflight_cycle133_v1.json)
passed independent reconstruction with report digest
`sha256:31f4b0f9c6b7c145b22222c8cdae2410b26c8ca04842d79c835dc8880a145c69`.

The [cycle133 owner preview](../../artifacts/experiments/rootless-history-campaign-20261124000000000065/runtime_owner_preview_cycle133_v1.json)
now retains the owner's digest-only semantic payload alongside its flattened
summary. The offline verifier recomputes the resident owner's preview digest
from that payload and checks the snapshot, task, protocol, record selection,
condition order, treatments, request and prompt digests against the summary.
It also confirms the owner payload states exact present/restored history,
empty withheld history, no inference, no learning, and no authority. The saved
report passed with digest
`e5d283f112f3b3d0a65e464fa235cc62e55df2866ec3205ac1533d1a7f1ef7a1`.

This strengthens internal consistency and reproducibility of the stored owner
preview; it is not a cryptographic signature or an independent attestation of
who generated the report. No inference ran and learning remains unestablished.
Cycle133 is the first planned slot; cycle134 is an append-only continuation,
not an independent replication. A later continuation requires a verified
cycle133 output boundary. `preregistration_timing_independently_attested` is
false, with no external timestamp receipt attached to Campaign65.

Campaign66 makes verification scope explicit and preserves older reports. Its
[plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000066/plan_v1.json)
has digest `94d37787f0c53760ea4805422d6ede94574cc1243606bad07574bb3802f2f5fb`;
the [cycle135 preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000066/owner_preflight_cycle135_v1.json)
verified independently with digest
`sha256:7edfd02039a3d31e459193270b3f03fb3f6042060de5f96d64230fc1025039c0`.

The [cycle135 preview](../../artifacts/experiments/rootless-history-campaign-20261124000000000066/runtime_owner_preview_cycle135_v1.json)
uses report schema v2. It records that verification covers owner-payload
digest and flattened-report consistency, while report origin remains
unattested. Its verifier passed with digest
`ea9f1c7394b3d7f2f41ab2a0ebde6fdebe82448d2dce14b659a7b010179d5b54` and
confirmed the source implementation matches the plan. It also retains support
for prior v1 reports: Campaign64 verifies only at legacy report-digest and
plan/preflight-binding scope; Campaign65 verifies its included owner payload.
Both are correctly labeled as historical source revisions, not current-source
reproductions. These checks attest consistency with saved artifacts, not who
created them. No inference ran and learning remains unestablished. Cycle135 is
the first planned slot; cycle136 is an append-only continuation, not an
independent replication. The plan's
`preregistration_timing_independently_attested` remains false.

The Campaign64, 65, and 66 plan artifacts are schema v8. Although they preview
the cross-range owner prompts, they do not freeze the separate
`cross_range_history_enabled_competence` outcome contract. Campaign67 corrects
that preregistration gap with a [schema v9 plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000067/plan_v1.json)
whose digest is
`92a1b8d30dd6e1c133edc096353fed02954c26aca2a3a7c1630ccb2671142687` and whose
protocol fixes the v6 source family, v7 target family, three history
conditions, two independent score-bound source runs, three distinct correct
source inputs, exact source-record receipts in present/restored, all-family
zero-overlap, and a history-conditioned capability-pattern-only claim.

Campaign67's [cycle137 preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000067/owner_preflight_cycle137_v1.json)
passed independent reconstruction with digest
`sha256:04feecb89165e1cc3a34b3134d2b4f905464c92391e1d7c5c7e0783527bd3b4d`;
its cross-range eligibility gate is `eligible` and identifies the two frozen
source records. The [cycle137 owner preview](../../artifacts/experiments/rootless-history-campaign-20261124000000000067/runtime_owner_preview_cycle137_v1.json)
passed schema v2 verification with digest
`00dd172ea7779db614a4f5e820de072bfc7ee89856ea335a6201e9f3b577259f`.
This verifies preregistered prompt readiness only. No inference or score was
produced and learning remains unestablished. The v1 protocol and cycle137 plan
are retained as historical; cycle138 still requires a verified cycle137
output boundary before its continuation preflight.

Campaign69 advances the plan to cross-range protocol v2. Its [schema v9
plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000069/plan_v1.json)
has digest
`987f6a0389dc79ae8619fc19248ce2c82910177b3b3a4216f93034ab303f9889` and
requires answer-free per-probe correctness/abstention outcomes bound to each
condition's score digest. The [cycle141 CPU preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000069/owner_preflight_cycle141_v1.json)
passed independent reconstruction with digest
`sha256:9323dc829df672523ef1a53532965aadb2cf774835fa87bc2d80101b6771409a`;
the cross-range gate is eligible, its two frozen v6 source records are
identified, and the planned v7 probes `[129, 205, 910]` have zero measured
overlap with declared history families.

The [cycle141 owner preview](../../artifacts/experiments/rootless-history-campaign-20261124000000000069/runtime_owner_preview_cycle141_v1.json)
passed schema v2 verification with digest
`b2918936da45ca00d068ccbb3d02c09b65ebbc333cafcf770a5eb878667f2772`.
Campaign69 binds the runtime's future outcome summary to probe-level
correctness transitions without retaining answer values. It does not yet
contain any such scored transitions: no inference ran and no outcome score
exists. Campaign69 replaces Campaign68's source pin after a final report-shape
correction; neither plan has a completed model cycle. Cycle141 is the first
planned slot, and cycle142 needs a verified cycle141 output boundary before
continuation preflight. The model run remains paused while GPU access is
reserved by the operator.

Campaign70 adds an offline outcome verifier for the future scored phase. Its
[schema v9 plan](../../artifacts/experiments/rootless-history-campaign-20261124000000000070/plan_v1.json)
has digest
`9f1a8612b9640868f34881610020ccf48a7c3fc54117cde23fa74a63090d40cd` and
pins the verifier with the rest of the 2,519-file implementation. The
[cycle143 CPU preflight](../../artifacts/experiments/rootless-history-campaign-20261124000000000070/owner_preflight_cycle143_v1.json)
passed independent reconstruction with digest
`sha256:0ab586eb52d078b036b99d5a46fc86df9beb3facc17218be024f5706f6e09b82`.
Its gate is eligible, binds the same two source records as Campaign69, and
selects held-out probes `[117, 170, 601]` with zero measured overlap.
Each planned cycle measures three transfer probes. Cycles143 and144 form one
append-only history sequence, so the two slots are not independent
replications; even a repeated pattern across both can support only the
preregistered history-conditioned capability assessment, not durable learning.
The task generator now takes a transfer probe count while preserving the
three-probe default for existing plans. New Campaign71 schema-v10 plans can
freeze 4–16 probes when the cross-range outcome protocol is enabled; the CPU
preflight, sensitivity probes, owner preview, chain verifier, and runtime task
construction all consume that plan-bound count. Acquisition remains at three
probes. This change widens the scored sample without changing older plan
replays, and does not itself establish learning.

The [cycle143 owner preview](../../artifacts/experiments/rootless-history-campaign-20261124000000000070/runtime_owner_preview_cycle143_v1.json)
passed verification with report digest
`6e2102aa918b5f613f8c1da4268fa66fee6770866a6412dba1f09eb5327a9b12`. The
new `work/verify_cross_range_history_enabled_competence_outcome.py` will, once
a scored run exists, recompute answer-free per-probe correctness and
abstention transitions from the persisted score rows, verify their score and
task digest bindings, and cross-check the condition summaries against the
cycle result, plan, and preflight. It also reads each persisted local invocation
receipt, validates its receipt digest, and binds its request and history
projection to the corresponding condition and cycle's rootless developmental
session binding. It records raw receipt file hashes
alongside the plan, preflight, cycle-result, and score-run hashes. Its verdict
is limited to internal artifact consistency; it does not attest inference
origin, establish learning, or make a causal claim. With `--output`, it also
writes a create-only audit report containing raw hashes of the plan, preflight,
cycle result, persisted score run, and condition receipts, plus a digest over
the verification report. A compatibility audit against the saved cycle46
three-condition transfer run found all three persisted receipts valid and
matched their request, output, projection, retrieved-record, and zero-overlap
summaries. That earlier result is not a Campaign70 protocol-v2 outcome. No
inference ran for Campaign70 and no Campaign70 cross-range outcome exists yet.
Cycle143 remains the first planned slot, and cycle144 needs a verified cycle143 output
boundary before continuation preflight, and model execution remains paused
while the operator uses the GPU.

### Campaign71: larger preregistered cross-range sample

Campaign71 freezes 12 wide-range transfer probes per cycle in schema-v10 plan
[plan_v1.json](../../artifacts/experiments/rootless-history-campaign-20261124000000000071/plan_v1.json),
digest `1e48a747e0194cab60da5b5d283824e1416d2322635d9355e397c811ce5ae212`.
It binds cycles145 and146, starts from the verified cycle58 history boundary,
and retains the three-probe acquisition task. Plan verification recomputed both
model identity digests and all 2,519 implementation pins successfully. The
JSON Schema validates the frozen plan.

Cycle145's CPU owner preflight
([report](../../artifacts/experiments/rootless-history-campaign-20261124000000000071/owner_preflight_cycle145_v1.json))
was independently reconstructed with digest
`sha256:300559e949a3c6db56f36f7d1d0be9471ed435eda966fb95ae6baddd7c773d92`.
The gate is eligible, selects 12 probes
`[105, 144, 346, 439, 457, 503, 683, 758, 809, 816, 879, 994]`, and measures
zero overlap with selected historical examples across the declared task
families. The CPU runtime-owner preview
([report](../../artifacts/experiments/rootless-history-campaign-20261124000000000071/runtime_owner_preview_cycle145_v1.json))
has digest `3464eefcf85b7750d8f22382a96a9dfc72ec63f67f057b732977f6e74ce83f3d`;
it exercised the three-condition prompt and owner-to-binder path with no model
invocation or state mutation.

The first cycle145 launch stopped before model invocation and retained
`cycle-failure.json` with code
`source_provenance_incomplete_or_changed_before_inference`. The repo's
untracked experiment archive exceeded the runner's 128 MiB source fingerprint
bound, leaving source provenance incomplete. The plan slot is consumed and
must not be retried. The runner's bounded fingerprint allowance is now 256 MiB;
a read-only provenance capture completed over the current workspace with a
complete digest. Campaign72 is the fresh preregistration for another execution
attempt. Campaign71 produced no model outcome, and its two planned cycles are
not replications or evidence of learning.


### Campaign72: wider transfer projection bound

Campaign72 used the complete 256 MiB source fingerprint bound and the frozen
12-probe schema-v10 design. Its plan digest is
`0b9b703ebdb26c50693f6beb20c2b979e634624e6862f31ec2b0fb90fcfce9a2`.
Cycle147 passed model/runtime and source-provenance preflight, then completed
the planned inference work before stopping at
`objective_cross_range_history_enabled_competence` with
`run_projection_payload_over_bound`. The persisted transfer run has 12 probes
in each condition; all 12 were abstentions in history-present, withheld, and
restored conditions. The validated run artifacts therefore record no correct
transfer responses, and the cycle has no completed outcome or learning claim.

The projection failure came from duplicating withheld/restored probe rows in
the bounded developmental-history projection. The projection builder now
keeps per-probe answer-free transitions in the objective evaluation and stores
probe-result rows only for history-present when a family run has more than
three probes. CPU reconstruction of the retained cycle147 runs produced
projections of 32,367, 15,922, and 25,729 bytes, each within the 32 KiB cap.
This repairs projection capacity while retaining the comparison evidence; it
does not change the failed cycle or create an outcome that was not recorded.

### Campaign73: acquisition persisted, transfer retrieval missed

Campaign73 preregistered cycles149 and150 from the retained post-cycle147
history boundary. Cycle149 passed CPU preflight and owner preview. Its
acquisition run scored all three probes correctly in all three acquisition
conditions, and its exact source-run score projection was verified before
writeback. The resident history store then durably added acquisition record
`devrec-8d4bdcc40d2e871887858499`.

The transfer stage nevertheless omitted that newly written acquisition record.
CPU inspection of the persisted transfer run shows the record was present in
the available-history inventory; the history binder omitted it with reason
`inference_input_budget` and kept two older source-anchor records. The compact
model-facing packet for the acquisition record was 6,218 characters, compared
with 4,350 and 4,348 characters for those two anchors. The owner input cap was
24,576 characters. Persisted invocation receipts report a 23,799-character
history-present prompt with the two anchors and a 13,984-character withheld
prompt. Retaining the acquisition packet alongside both anchors would require
at least about 30,017 characters before accounting for any extra projection
metadata, so at least 5,441 characters must be recovered to fit the same
three-record history under the current cap. Most of the acquisition packet's
additional size comes from confidence-calibration and paired-confidence-history
summaries, which the current prompt-projection validators require in their full
schemas. The compaction change therefore needs a versioned, digest-linked
summary form and matching validation; deleting those fields ad hoc would break
the existing evidence checks. This locates the miss at prompt fitting, after
record retrieval, rather than at writeback or inventory admission. The run stopped
with `objective_family_transfer_history_not_retrieved`; its twelve transfer
probes were abstentions in each condition. The post-inference lineage gate
detected the omission only after the transfer inference had already been
spent. Cycle149 is consumed and cycle150 cannot be used as a continuation from
a completed cycle149 result. Neither cycle yields a transfer or learning
claim.

The runner now performs the resident owner's three-condition objective
history prompt preview before transfer inference. It checks that every
preregistered required acquisition/source record is among the selected
history-present records and stops with
`objective_family_transfer_history_not_retrievable_preinference` if not.
The preview invokes no model and records the required, selected, and missing
record IDs in the eventual cycle result when the gate passes. This is an
inference-cost and evidence-lineage guard; it does not yet make the required
history fit. The next retrieval improvement needs a smaller typed prompt
projection that retains exact score-bound input/output examples, source-score
identity, model-applicability, and confidence/uncertainty summaries while
removing redundant provenance detail already bound by the verified record
digest. Raising the character limit without measuring tokenizer and model
context headroom would not establish that the full required history can be
delivered safely. The guard has not been exercised in another model cycle.
Hermes and all other GPU-dependent runs are paused while the operator is using
the GPU. A fresh preregistration is required before any subsequent inference
attempt.

### Campaign74: compact typed confidence summaries

The numeric affine history packet now has a bounded form for score-bound
examples. It keeps the source record identity, exact input/output example,
score and model identity digests, the protocol-bound identity posture needed
to rederive applicability, candidate strategy, and task scope, while the source
record digest binds omitted custody and execution detail.
Confidence calibration is represented by a v4 prompt summary bound to a digest
of the validated v3 source report. Paired confidence history is represented by
a v3 compact summary bound to its validated v2 source report; each comparison
retains probe count, paired answered count, direction, and unsettled posture.
The projection verifier reconstructs the same typed receipt references from
these compact forms, including unsettled comparison names, so compaction does
not erase conflicting or mixed evidence from the prompt or its receipt.

CPU reconstruction of the three cycle149 history packets reduced their
serialized prompt projection from 14,916 to 11,050 characters. The acquisition
packet fell from 6,218 to 4,780 characters; the two source anchors fell from
4,350 and 4,348 to 3,136 and 3,134. Retaining source-run ID and model-identity
binding posture preserves the evidence needed to recompute strategy summaries.
This is a projection-size measurement,
not an exact governed prompt preview: dynamic confidence instructions and
accumulated strategy context also consume input budget. The 24,576-character
owner limit therefore still needs to be checked by the owner's no-inference
preview with all three records required. No model was invoked, no cycle was
started, and no transfer or learning claim follows from making the history
representation smaller. Hermes and other GPU-dependent testing remain paused
while the operator uses the GPU.

### Campaign75: budget replay with the full source-family set

The CPU budget replay now uses the transfer task's declared wide-range and
low-range history families, so the two source anchors are projected with the
same family scope as the owner. It also recomputes the compact accumulated
strategy for each candidate suffix and accounts for the confidence guidance
added by the compact calibration/effect summaries. Against the saved
23,799-character history-present prompt, the three required records project to
11,050 packet characters. Preserving source-run identity also restores the
1,051-character aggregate strategy summary; the shorter confidence guidance
uses 479 characters. The fixed-remainder estimate is 26,630 characters, 2,054
over the 24,576-character cap. Only the two-anchor suffix fits this estimate;
the required acquisition-plus-anchor suffix does not. The report is retained at
`artifacts/experiments/resident-history-budget-campaign74/compact_budget_postchange_v7.json`
with digest `sha256:3c89d8725f5c2a5804ff4732f9c08fec82db2bcce9965b7145ead3c7118c0dfe`.

This is a materially stronger CPU budget estimate, but it does not assemble the
exact current owner prompt: the fixed remainder comes from the prior receipt,
and owner-added context can still vary. A fresh no-inference owner preview with
all three required records remains necessary, but the current fixed-remainder
estimate already fails the cap. The next compaction must recover at least 2,054
characters while retaining score-bound examples, source binding, and the
aggregate strategy; the earlier pre-inference required-record gate remains in
force. No model was invoked, and this estimate alone establishes neither
transfer nor learning.

### Campaign76: compact suffix budget restored on CPU

A further compaction pass reduced the three required cycle149 packets to 8,525
characters while preserving source-run identity, model-identity binding,
score-bound examples, confidence calibration, and paired confidence effects.
The compact accumulated strategy remains 1,051 characters, and the current
confidence guidance contributes 433 characters. Reusing the prior receipt's
15,101-character fixed-remainder estimate gives 24,059 characters for the
acquisition-plus-two-anchor suffix, leaving 517 characters under the
24,576-character input cap. The four-record suffix remains over budget at
27,832 characters. The CPU replay predicts the required newest complete
three-record suffix; the direct prompt-projection reconstruction retained three
candidate strategy references, one calibration reference, and one paired
history-effect reference under projection schema v33.

The report is
`artifacts/experiments/resident-history-budget-campaign74/compact_budget_postchange_v12.json`
with digest `sha256:090a0a9af0c35d0ecf0a9d814cb9e24fb6dee40577e3233af368b195327f4132`.
This estimate uses the previous owner's prompt remainder and does not assemble
or verify a fresh owner prompt. The pre-inference required-record gate remains
necessary, and the next transfer attempt must first produce a fresh no-inference
owner preview confirming all three required records fit. No model was invoked;
no transfer, durable learning, or developmental improvement is established.
Hermes and other GPU-dependent testing remain paused while the operator uses
the GPU.

### Campaign77: receipt projection schema compatibility

Inspection of the failed cycle149 transfer found a valid owner receipt using
`sentientos.task_family_history_prompt_projection:v33`. Its request-prompt
digest, projection digest, history-selection digest, selected-record references,
and exact packet binding all recompute. The runner's incomplete-receipt
classifier accepted only projection schemas through v25, so it mislabeled this
v33 evidence as inconsistent. The classifier now recognizes supported v19
through v35 projections. A CPU-only replay against the saved receipt now marks
its projection binding consistent: two selected records contain two relevant
records and six score-bound examples.

The verification artifact is
`artifacts/experiments/resident-history-budget-campaign74/receipt_projection_compatibility_v1.json`
with digest `sha256:9e49acf11e92688ed1758947f8f2170ad8355a15ed0ef71d6e756e4e8d277e98`.
This fixes receipt interpretation and failure observability. It does not change
the separate transfer selection failure: cycle149 required three history
records but selected only two. The compact budget estimate predicts the newer
representation can fit the three-record suffix, but an owner preview against
the current implementation is still needed to establish that selection. No
model was invoked, and no transfer or durable learning is established.

### Campaign78: exact required-history owner preview

The cycle149 audit showed that the owner projected four family records, but
budget fitting kept only the two newest anchors: an intervening confidence and
abstention record made the required acquisition-plus-anchor set noncontiguous
under the strict suffix policy. The owner API now accepts an explicit
objective-history record allowlist. The cycle runner derives that list from the
verified acquisition and cross-range source records, uses it in the no-inference
present/restored preview, and passes the same IDs into the later transfer call.
The normal history store remains intact; the allowlist controls which verified
records enter this task's prompt.

A fresh v10 preview plan is pinned to the current 2,519-file implementation
snapshot. The owner and binder selected the exact three required records in
both present and restored conditions. Their prompt digests match, each prompt
measures 24,232 characters against the 24,576 limit, and the withheld control
contains no history at 14,020 characters. The present/restored prompts therefore
have 344 characters of measured headroom. The persisted owner preview is
`artifacts/experiments/resident-history-budget-campaign74/runtime_owner_preview_cycle150_current_source_v2.json`;
the exact prompt-size audit is
`artifacts/experiments/resident-history-budget-campaign74/owner_prompt_size_cycle150_current_source_v1.json`
with digest `sha256:b5178d37046e792da20352382d7a089f04c9c479784d7ec07f9dc5fbb9823e74`.

The preview verifier passed, including current-source implementation binding.
The plan records that independent preregistration timing was not attested. This
proves the current owner can compose and bind the required history under its
input limit; it does not establish model attention, a transfer result, durable
learning, or developmental improvement. No inference ran, and Hermes/GPU tests
remain paused.

### Campaign79: bind the pre-inference transfer gate to record contents

The cycle150 owner preview previously established the exact selected IDs and
matching present/restored prompt digests, but the runner's durable gate did not
record or compare the selected record content digests against the required
source records. The transfer preflight now resolves the required records from
the writeback store and requires exact ordered ID and digest equality in both
history-present and history-restored conditions. It also validates every
record and prompt digest as a lowercase SHA-256 value before allowing the
transfer request to be staged. The gate persists required, selected, and
restored IDs and digests, both prompt digests, and the verification result.

This makes the pre-inference lineage check sensitive to content changes and
prevents an absent or malformed prompt digest from passing by equality alone.
The existing cycle150 preview predates this final source change, so that
preview's source pin did not verify the new gate. No model was invoked, and
Hermes/GPU-dependent testing remained paused. This integrity improvement
establishes no transfer outcome or developmental learning.

### Campaign80: re-pin and verify the updated transfer preflight

A follow-up no-inference preview is pinned to the current implementation and
verified. Its plan is
`artifacts/experiments/resident-history-budget-campaign74/cycle150_current_source_preview_plan_v3.json`
with digest `5fffea1bd8d8e314977dd5998bafbee4437cc9d63cac258e05fb22e13add4049`.
The owner selected the exact three required records in both present and
restored conditions, with ordered digests matching the binder's source
digests; their prompt digests both equal
`sha256:baa3b18010691de9f265b510b3292ca33cf6974031af212ba4ca088719dfbafa`.
The report is
`artifacts/experiments/resident-history-budget-campaign74/runtime_owner_preview_cycle150_current_source_v3.json`
with digest `f5635183cc30e61a15c14c032774e8714ae0e7f77a82b512fa6386e59b6d1b0d`.
The independent report verifier confirmed the owner payload digest and
flattened bindings, and confirmed that the implementation digest matches the
current source. This verifies source-level owner composition and lineage for
the transfer gate; it does not run the transfer, establish model attention, or
prove learning. No model was loaded or invoked.

### Campaign81: persist measured owner prompt sizes

The current-source owner preview previously retained prompt digests without
the corresponding measured sizes, leaving the input-budget claim dependent on
the preview implementation's internal cap check. The preview report now
records per-condition prompt character counts and UTF-8 byte counts, joined to
the exact governed request digest. The report never stores prompt text. Its
verifier requires all three conditions to be present, checks the size fields,
and confirms each character count is at or below the configured 24,576
character limit. Older v1/v2 preview reports remain verifiable under their
original schemas; size evidence is required for v3.

The refreshed v3 report is
`artifacts/experiments/resident-history-budget-campaign74/runtime_owner_preview_cycle150_current_source_v4.json`
with digest `875fe5b340e251e547604bb232bc9780f1fc403a86180c9d5207da471938c25c`.
Present and restored prompts each measured 24,232 characters and 24,232 UTF-8
bytes, leaving 344 characters under the cap; the withheld prompt measured
14,020 characters and 14,020 bytes. The exact three history record IDs and
digests remain bound in both present and restored conditions, whose prompt
digests match. The report verifier confirmed the owner payload and current
implementation bindings. These measurements establish prompt composition and
budget fit only; no model was loaded or invoked, and no transfer or learning
claim is established.

### Campaign82: bind prompt-size evidence to each condition

Review of the v3 prompt-size report verifier found that it validated size
ranges and condition keys but did not cryptographically bind each size to the
condition's prompt digest, request digest, history treatment, and selected
record lineage. The preview now emits a per-condition binding digest over
those values and the measured character and UTF-8 byte counts. The report
verifier independently reconstructs each binding from the flattened evidence
and rejects mismatches.

The current-source v3 preview is
`artifacts/experiments/resident-history-budget-campaign74/runtime_owner_preview_cycle150_current_source_v5.json`
with report digest
`69ffac7e493886d68a0acfb9369d12cef4d87486b9c073149c8c7bd63612754f` and plan
digest
`9c9f9e02d59df7b33420f0e1a7e9c147e3dec50b237429bf8aef4c29f2544f90`. Verification
passed with current implementation binding. Present and restored prompts each
remain 24,232 characters; the withheld prompt remains 14,020 characters.
History IDs and content digests are identical between present and restored
conditions. This strengthens the integrity and auditability of the measured
prompt-size evidence; it establishes no model attention, transfer result, or
learning. No model was loaded or invoked.

### Campaign83: audit source evidence against held-out transfer probes

Before any cycle150 inference, a read-only audit reopened the 86-file cycle149
history boundary and checked the three preflight-selected records against the
owner preview. The selected records contain nine correct acquisition examples
across three source runs and seven distinct inputs. Each example's persisted
source score digest, input, output, and correctness match the record's
history-present score row; every source run contributes at least one input
that is unique across the three runs. Both preregistered history families are
represented.

The deterministic cycle150 transfer task has 12 probes, requires task-family
history, lists the same two permitted source families, and includes no
synthetic training examples. None of the 12 probes overlaps the seven correct
source inputs. The audit is
`artifacts/experiments/resident-history-budget-campaign74/cycle150_transfer_evidence_readiness_v1.json`
with digest
`sha256:57ef04a0607a9b1abae087877a7b3ee7aed046d971868eec60dcebd0ac4b8182`.
Its bindings to the plan, preflight, and verified owner preview were checked
again after writing.

This establishes readiness of the selected persisted examples and held-out
probe set against the campaign's source-count and overlap requirements. The
initial v1 audit referenced score digests from compacted rows; the v2 follow-up
below supersedes that limitation. The remaining evidence posture is that
validated owner receipts do not independently attest backend execution. No
inference ran.

### Campaign84: recompute source scores from original runs

The three source run artifacts were located in their persisted cycle trees.
Each run was reloaded through `DevelopmentalExperimentStore.load_run` with its
persisted inference receipts checked against the observations, requests, model
identities, and output digests. The store recomputed the run digest, all three
condition scores, and the objective evaluation. For each selected record, the
recomputed history-present score digest matched both the compacted history
record and all three acquisition examples. Nine invocation receipts and three
source run digests passed these checks.

The superseding audit is
`artifacts/experiments/resident-history-budget-campaign74/cycle150_transfer_evidence_readiness_v2.json`
with digest
`sha256:77eb1bec7670bb3ed50e596e04fb9cb56cb774a286b377dbc2a6d40daf8a5f9f`.
Its record IDs and digests match the current owner preview, and its 12 transfer
probes remain disjoint from the seven verified correct source inputs. The
audit digest and plan/preflight/preview bindings were independently
rechecked. This closes the compact-score recomputation gap but does not provide
independent backend observation, establish model attention, or demonstrate
transfer or durable learning. No model was loaded or invoked.

### Campaign85: bind score-bound examples to owner prompt projections

The cycle150 owner preview now persists an answer-free per-record projection
summary alongside its existing prompt and request digests. For every selected
record it records the prompt packet digest, projected example count and digest,
and the source run and score digests represented by that record. The
history-present and history-restored prompts each contain nine projected
examples across the same three records and score digests; the withheld prompt
contains zero records and zero examples. The owner constructs these summaries
only after checking that each complete selected-record packet is present in
the exact governed prompt. The offline verifier cross-checks the summary with
the selected IDs, record digests, condition, and owner payload digest. Prompt
text and answer values are not persisted.

The current-source artifacts are
`artifacts/experiments/resident-history-budget-campaign74/cycle150_current_source_preview_plan_v7.json`,
`artifacts/experiments/resident-history-budget-campaign74/cycle150_current_source_preview_expect_three_v7.json`,
and
`artifacts/experiments/resident-history-budget-campaign74/runtime_owner_preview_cycle150_current_source_v7.json`.
The plan digest is
`ed44a33871b6f6d1b14d62f33d280b9bd2a7719d9f0ea17c1819c4d35f1ea2b6` and
the preview report digest is
`dea0eb1b5d3914e97311650ee8a80440386bb15c89f06af6e0a95d14ae052a56`.
The verifier confirms the report against the current implementation and its
owner payload, with inference, learning, and authority all false. This is
evidence of prompt construction and record delivery, not evidence that a model
attended to or learned from those examples. Report origin is not independently
attested. No inference ran.

### Campaign86: reconcile prompt projections to recomputed source scores

A follow-up CPU-only audit links the cycle150 owner prompt projection summary to
the source-run reconciliation in Campaign84. For each of the three projected
records, its record digest, three-example count, source run digest, and
history-present score digest match the source run reload and score recomputation.
The present and restored conditions carry identical record-level projection
bindings; the withheld condition contains no record projection. The new audit
contains digests and counts only, without probe inputs or answer values.

The audit is
`artifacts/experiments/resident-history-budget-campaign74/cycle150_transfer_evidence_readiness_v3.json`
with digest
`sha256:b5f602e77c6616ae355e5e1e88117202dff641566dd27f294f1555523b98a74b`.
It binds the independently verified source-readiness audit and current-source
owner preview. The owner preview verifier reports current-source reproduction
and owner-payload digest verification. This strengthens the link from
persisted scored outcomes to constructed prompts; it still cannot establish
model attention, behavioral transfer, or durable learning. No inference ran.

### Campaign87: diagnose pre-inference history budget failures

A CPU-only sensitivity preview replaced the older wide-range record in the
prepared three-record history with an existing same-family record as a size
surrogate for a future acquisition. Under the 24,576-character owner limit,
the owner selected only the two cross-range anchors, so the required three
record set failed the runtime owner's history-binding check before inference.
With a higher measurement ceiling, the same three-record prompt measured
25,028 characters, 452 above the configured limit. This surrogate is not the
cycle150 acquisition record and does not establish its eventual prompt size.
It demonstrates that otherwise eligible score-bound histories can vary enough
to trigger the fail-closed pre-inference gate.

The answer-free sensitivity audit is
`artifacts/experiments/resident-history-budget-campaign74/cycle150_transfer_history_budget_sensitivity_v1.json`
with digest
`sha256:04e240b96368467921ab6e9de6627b536936aebe42ad6120a083bc8a31cbcb85`.
The transfer preflight now saves a bounded diagnostic on this failure path:
required, selected, restored, and missing record IDs and digests, plus prompt
digests and explicit false inference, learning, and authority claims. It does
not persist prompt text or model outputs. The failure-diagnostic code has not
yet been exercised by a live cycle; cycle150 and cycle151 remain unstarted.

After this runner change, the current-source preview was regenerated as
`artifacts/experiments/resident-history-budget-campaign74/runtime_owner_preview_cycle150_current_source_v8.json`
with plan digest
`df2b1c6a91a815dc3c6a336b09915f2b8beb221e34653089fbddc2a641055e5a` and report
digest
`36abec4de474cb9a7ded9c4bcc80907b6c2e77b4b60cd0b8c0fce5b8efe0655f`.
The v4 source reconciliation is
`artifacts/experiments/resident-history-budget-campaign74/cycle150_transfer_evidence_readiness_v4.json`
with digest
`sha256:15253543283e6a8dc56cfe46febdb50f19145c52c546ac5cf625c8c17300d281`.
The owner preview verifies against the current implementation; it still makes
no claim about attention, transfer, or durable learning. No inference ran.

### Campaign88: bind prompt sizes into owner preview evidence

The owner preview now carries prompt character and UTF-8 byte counts inside each
condition's digest-bound owner evidence. The offline verifier requires those
counts to match the flattened report's prompt-size bindings. If the
pre-inference transfer history gate rejects a required record set, its failure
diagnostic now also records the present and restored prompt sizes beside the
required, selected, restored, and missing record references. These counts make
a budget-driven omission distinguishable in the failure artifact without
retaining prompt text or model outputs.

The current-source owner report is
`artifacts/experiments/resident-history-budget-campaign74/runtime_owner_preview_cycle150_current_source_v9.json`
with digest
`180c1e8242a9c546b7b09aadada2e2406cfc34310660f12d8ef4567f7ddaf7cf` and plan
digest
`8595d1d3f785a00f91da12bc161c9234ccdf472f945eec6d6f6fd1c1e6cc2ddf`.
Its present and restored prompts each measure 24,232 characters; withheld
measures 14,020. The owner payload verifier confirms that nested prompt sizes
match the flattened report, and current-source reproduction succeeds.

The source reconciliation is
`artifacts/experiments/resident-history-budget-campaign74/cycle150_transfer_evidence_readiness_v5.json`
with digest
`sha256:befb6a0e9ff68464806489465383b64f8f7db9047ad5c04407f8189b18bce85b`.
It binds the measured prompts to the independently recomputed source score
records. The new failure diagnostic remains unexercised by a live cycle; no
inference ran and learning is not established.

### Campaign89: make transfer prompt-budget failures directly interpretable

The bounded pre-inference failure diagnostic now includes the active owner
character limit and the over-limit character count for both the history-present
and history-restored prompts. This lets an operator distinguish a budget-driven
record omission from another selection or restoration mismatch without
reconstructing the prompt. Missing required record IDs and digests are now
reported separately for present and restored history, with the aggregate
meaning “missing from either condition.” The diagnostic still excludes prompt
text and model outputs; inference, learning, and authority remain false on this
path. Diagnostic schema v2 includes both the budget and condition-specific
omission fields.

The limit is 24,576 characters. The Cycle150 current-source preview measures
24,232 characters for present and restored history, while the sensitivity
surrogate measured 25,028 characters, 452 over the cap. These are previews, not
a live failure reproduction: the diagnostic fields have not yet been exercised
by a cycle. The mounted Cycle149 failure artifact confirms the earlier
`objective_family_transfer_history_not_retrieved` failure has no
`failure_diagnostic`; that run predates the pre-inference diagnostic path and
cannot verify the new behavior. Cycle150 and Cycle151 remain unstarted. No
Hermes inference or live cycle was run while the GPU is reserved by the
operator.

### Campaign90: independently check persisted preflight failure evidence

Added
`work/verify_rootless_transfer_history_preflight_failure.py` to check future
v2 failure diagnostics. It verifies required/selected/restored ID and digest
pairings, the present and restored omission sets and their union, prompt digest
and size consistency, budget overages, and explicit false inference, learning,
and authority claims. It checks internal consistency only; it does not attest
the failure artifact's origin or prove the owner actually constructed the
reported prompts.

Running it against the mounted Cycle149 artifact returns
`legacy_diagnostic_unavailable`, as expected for the pre-gate failure. That is
historical context, not validation of the new v2 diagnostic. No GPU inference or
live cycle was used.

### Campaign91: replan and preview against the current implementation

The earlier Cycle150 plan no longer matched the current experiment source after
the transfer pre-inference gate and its verifier were updated. Since Cycle150
and Cycle151 had not started, a fresh two-cycle plan was created from the
unchanged Cycle149 starting boundary. Its plan digest is
`1d8b9e5fb5d6ed3e5de98d098ad41e62d2be9d8ef7fb68a3f8308dfda94c8450`; it pins
2,520 implementation files, the verified Hermes identity recipe, twelve
held-out transfer probes per cycle, and new cycle IDs 152 and 153. Independent
preregistration timing is not attested, and the plan grants no inference
authority.

The [owner preflight](../../artifacts/experiments/resident-history-budget-campaign75/cycle152_owner_preflight_v1.json)
verifies with digest
`sha256:c58c2c8d35800fcb3ef38a52b9c8234f8db6bb3b66e29ed7a3c8a159d969ab6a`.
It confirms the current source pin and model identity, a prompt within the
24,576-character bound, disjoint held-out probes, and zero historical probe
overlap. The [runtime owner preview](../../artifacts/experiments/resident-history-budget-campaign75/cycle152_runtime_owner_preview_v1.json)
verifies with report digest
`dce4736265a11d660c778a44e77b9e6c999c2f24d94414267ebba6ef5ea8e425`. The
owner-to-binder path selected the three score-bound history records in present
and restored conditions. Those prompts measure 24,214 characters; withheld
measures 13,982. Current implementation and owner-payload digest verification
both pass.

These CPU previews establish prompt construction, record binding, and plan
integrity only. Report origin is not independently attested; they do not show
model attention, transfer, or learning. Cycles 152 and 153 remain unstarted;
Hermes and all GPU inference stayed paused.

### Campaign92: screen acquisition overlap and match a Qwen target

An extended CPU-only seed screen examined 64 consecutive alternate task seeds
against the frozen Cycle149 history. It found no acquisition seed with zero
overlap in the selected history prompt: four candidates overlapped two inputs
and sixty overlapped three. The acquisition inputs are sampled from the fixed
2–9 range, while the planned held-out transfer set remains disjoint from the
selected history. This does not invalidate the transfer set, but it means this
plan cannot describe its acquisition probes as wholly novel relative to
prompt-visible history. The verified 64-seed report is
`artifacts/experiments/resident-history-budget-campaign75/cycle152_owner_preflight_64seed_sensitivity_v1.json`
with digest
`sha256:7b13e74d622b6621b3e2f2f4480df1627b6d2460fee144e58a6d1e9cb543863a`.
No model output was examined and no seed was selected based on behavioral
performance.

A matched CPU-only Qwen 3 8B plan now uses the same Cycle149 history boundary,
task-generation seeds, and backend seeds as the Hermes plan. Its target
manifest is
`500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41`, distinct
from Hermes. The [Qwen plan](../../artifacts/experiments/resident-history-budget-campaign76-qwen/plan_v1.json)
has digest
`761e43ed90a9260c818ba3ddf6ee935767db463a86846c86bef2117c6f07a891`.
Its [owner preflight](../../artifacts/experiments/resident-history-budget-campaign76-qwen/cycle154_owner_preflight_v1.json)
verifies the source pin and Qwen identity, and confirms zero held-out transfer
probe overlap with selected history. The [runtime owner preview](../../artifacts/experiments/resident-history-budget-campaign76-qwen/cycle154_runtime_owner_preview_v1.json)
has report digest
`427490df0b987bf82880eff04d5e8a9502eda597db21668dfac9b1d031c4602a` and selects
the same three source records as the Hermes preview. All three prompt sizes are
identical across the two targets: 24,214 characters present and restored,
13,982 withheld. The Qwen preflight binds all three source records to a model
artifact different from its target.

The matched previews establish current-source history projection across a
model-artifact change, not cognitive continuity or behavioral transfer. Neither
model was loaded. Cycles 154 and 155, like 152 and 153, remain unstarted; no
inference or learning claim is made. The acquisition overlap finding is a
design constraint to resolve before describing future acquisition as novel.

### Campaign93: preserve task-family semantics while resolving acquisition overlap

The Cycle152 Hermes and Cycle154 Qwen owner preflights both confirm that the
planned acquisition probes overlap prompt-visible history. Their held-out
transfer probes remain disjoint, so the plans can support a transfer comparison
but cannot support a claim that acquisition was evaluated on wholly novel
inputs. The 64-seed sensitivity report makes the same limitation explicit for
the screened range.

Do not widen or shift the v7 acquisition interval in place. The family ID,
probe ranges, history-family declarations, campaign plan versions, runtime
gates, and offline overlap reconstruction jointly define v7. Reusing that ID
with new ranges would make old and new plans look semantically identical while
their task-generation contracts differ. The existing campaigns remain valid as
registered; their acquisition overlap must stay visible in interpretation.

A future novelty-focused task family needs a new ID and a coordinated protocol
revision. Its preregistration must bind both acquisition and transfer ranges,
keep the affine mapping fixed, require acquisition probes to be disjoint from
the selected history projection, and retain the existing exact transfer
non-overlap audit. CPU preflight should reject an acquisition set that fails
that condition before any model is loaded. The planned v7 transfer work can
continue to answer its narrower held-out transfer question, but it must not be
reported as novel-acquisition evidence. No GPU inference was performed.

### Campaign94: preregister v8 novel acquisition and transfer

A new task-family version addresses Campaign92's acquisition overlap without
changing v7. The registered mapping remains `output = 2 * input + 1`; v8 samples
three acquisition inputs from 1001–10000 and three transfer inputs from
10001–1000000. The campaign plan uses schema v11 and pins the model identity
and 2520-file experiment implementation. Its CPU planner also rejects exact
probe reuse between planned cycles.

The runner and offline owner preflight now require the v8 acquisition probes
to have complete, zero-overlap measurements against selected history from the
v6, v7, and v8 families. The runtime check runs before inference; the campaign
chain verifier independently recomputes acquisition overlap from the prior
history boundary. A failed acquisition novelty check prevents the planned
comparison from proceeding.

The [Hermes plan](../../artifacts/experiments/resident-history-budget-campaign77-v8/plan_v1.json)
has digest
`46a8d92bd0df9ecdcfbbe0c72a0dd1377046feb695e0fe2f1d923b64d0aa67c8` and its
[Cycle156 owner preflight](../../artifacts/experiments/resident-history-budget-campaign77-v8/cycle156_owner_preflight_v1.json)
verifies with digest
`sha256:f25834b3ca744d23cb8c5e27821c2fc4bcccc6ccdf4f2ff998bfbfbfe47d5f06`. The
planned acquisition inputs `[4857, 8288, 9176]` and transfer inputs
`[67514, 728285, 839755]` are both disjoint from selected history. The plan's
second cycle uses acquisition inputs `[4295, 4657, 9011]` and has no overlap
with the first planned pair's acquisition or transfer inputs.

The matched [Qwen plan](../../artifacts/experiments/resident-history-budget-campaign78-v8-qwen/plan_v1.json)
has digest
`d27c7bb52d707caf63234337b01a41dbe96241d4e78fdc45149256b24ae412a0`; its
[Cycle158 owner preflight](../../artifacts/experiments/resident-history-budget-campaign78-v8-qwen/cycle158_owner_preflight_v1.json)
verifies with digest
`sha256:a0a5b008259e0ec20724a66b0b4418b7e2e163b3f50ac3aca179dbcc1eb419d8`. It
uses the same task-generation seeds, backend seeds, and history boundary as the
Hermes plan, with a different Qwen model artifact. Both verified prompts are
22,705 characters, and both select the same two historical records.

These are pre-inference artifacts. The 16-seed owner-only sensitivity screens
found all 16 alternate acquisition sets disjoint from selected history; that
post-hoc screen is descriptive and did not choose the preregistered seeds.
Neither model was loaded, and cycles 156–159 remain unstarted. The evidence
establishes that the new novelty gate and matched plan construction work for
this frozen history snapshot. It does not establish attention, behavioral
transfer, model-independent cognitive continuity, or durable learning. Future
campaign cycles must re-run the novelty gate against their then-current
history before each inference.

The first pair of v8 previews used an alias the matched-target verifier did
not recognize. Campaign95 below adds the configured Hermes alias and rebuilds
the source-pinned plans before producing a pair-level verification record.


### Campaign95: verify a matched v8 model-target pair

The matched-target verifier now recognizes the configured
`sentientos-hermes4:14b-q4km` alias alongside the existing canonical Hermes
name. Fresh plans and CPU owner preflights were generated after that verifier
change, so both plans pin the same current 2520-file implementation, including
the verifier itself.

The [Hermes plan](../../artifacts/experiments/resident-history-budget-campaign79-v8-hermes-paired/plan_v1.json)
has digest
`7e2ddf0cb38c47be9a5160f75b1f7e06bac5cd3b4556bdb4fc53925ce0b22677`; its
[Cycle160 owner preflight](../../artifacts/experiments/resident-history-budget-campaign79-v8-hermes-paired/cycle160_owner_preflight_v1.json)
records zero acquisition and transfer overlap. The [Qwen plan](../../artifacts/experiments/resident-history-budget-campaign80-v8-qwen-paired/plan_v1.json)
has digest
`56482960b75ca1e1fe9a4498c6858637cb5d49885271ad4337175a517602149e`; its
[Cycle162 owner preflight](../../artifacts/experiments/resident-history-budget-campaign80-v8-qwen-paired/cycle162_owner_preflight_v1.json)
also records zero acquisition and transfer overlap. Each prompt is 22,705
characters and binds the same two history records.

The [matched-target pair artifact](../../artifacts/experiments/resident-history-budget-campaign79-v8-hermes-paired/matched_model_target_pair_v1.json)
has digest
`sha256:88c7b5c88e476da311d5a8ef5e0aab323d35aa1a07ecfd6af9e03d15cb396ff2` and
verifies as `matched_preflight_verified`. Its checks bind the same task family,
seed pairs, transfer probes, history boundary, selected records, and implementation
pin while confirming distinct target identities and model artifacts. The
history source records share the Hermes artifact identity; they come from a
different artifact from Qwen. Cycles 160–163 remain unstarted. No model was
loaded, and the pair establishes neither behavioral transfer nor durable
learning.

### Campaign96: persist the acquisition novelty decision in cycle evidence

The v8 runtime preflight now emits receipt schema v3. Alongside transfer
history overlap, it binds the acquisition overlap measurement and the boolean
`novel_acquisition_qualified` into the preflight digest. The receipt is formed
before the novelty gate raises, so a rejected acquisition set can leave an
explicit incomplete-cycle artifact with its measured overlap and a false
qualification value. The [v3 schema](rootless_novel_acquisition_transfer_probe_preflight.schema.json)
requires zero overlap for qualification and preserves a false result when the
measurement is incomplete or finds reuse. The campaign chain verifier checks
these fields; when the prior history bytes are available from a completed cycle
or seed bundle, it independently recomputes the overlap.

Plans were refreshed after this runtime and receipt change. The [Hermes plan](../../artifacts/experiments/resident-history-budget-campaign81-v8-hermes-receipt/plan_v1.json)
has digest
`c239756cce7db49928dd7589d84c0f7ca4b5bbd25532febf2fd1454a3f285436`, and the
[Qwen plan](../../artifacts/experiments/resident-history-budget-campaign82-v8-qwen-receipt/plan_v1.json)
has digest
`4629aba5f4de522c32e2ed17f08299ccc73ec7eef9e507055bca21441338e6d9`. Both pin
implementation digest
`7e226d3c43ab4275eac16c79b204eba91a47517eb3c604cda7768091a5cf0df3` across
2521 files. Their CPU owner preflights again verify zero acquisition and
transfer overlap against the same Cycle149 boundary.

The refreshed [matched-target pair](../../artifacts/experiments/resident-history-budget-campaign81-v8-hermes-receipt/matched_model_target_pair_v1.json)
verifies with digest
`sha256:b4f0b46c3d95dcd9554ce5bcfb0ed1ec6d23d0914f90e752c1c7115511f4f95f`.
Cycles 164–167 remain unstarted; neither model was loaded. Receipt-schema
validation and source-pinned preflight verification establish protocol
integrity for planning, not model attention, transfer behavior, or durable
learning.

### Campaign97: expose acquisition novelty in chain audits

Campaign audit schema v11 and its chain rows now expose acquisition status for
v8 cycles: whether the preflight receipt verified, whether the overlap was
recomputed from available history bytes, the overlap count and completeness,
and whether acquisition novelty qualified. The chain audit derives these
fields from the digest-bound v3 receipt. For incomplete cycles without a seed
bundle, it records receipt validation separately from overlap recomputation;
completed cycles and cycles with seed history bytes can be recomputed.

The [Hermes plan](../../artifacts/experiments/resident-history-budget-campaign83-v8-hermes-audit/plan_v1.json)
has digest
`dca0bbdc561a5b0b7cf441b7d1fd23b3ecb3593e5555c1fb79391386ac8ca277`; its
[Cycle168 owner preflight](../../artifacts/experiments/resident-history-budget-campaign83-v8-hermes-audit/cycle168_owner_preflight_v1.json)
reports zero acquisition and transfer overlap. The [Qwen plan](../../artifacts/experiments/resident-history-budget-campaign84-v8-qwen-audit/plan_v1.json)
has digest
`9078f8283ba685c387d26aff56f1f15003e4362adc353dfde6f51f351658d6fc`; its
[Cycle170 owner preflight](../../artifacts/experiments/resident-history-budget-campaign84-v8-qwen-audit/cycle170_owner_preflight_v1.json)
reports the same. Both bind the Cycle149 history boundary and 22,705-character
prompts.

The refreshed [matched-target pair](../../artifacts/experiments/resident-history-budget-campaign83-v8-hermes-audit/matched_model_target_pair_v1.json)
verifies with digest
`sha256:5268d5e68ae6140ccd2aad4af75dec43efb120f122bf221f133cfc53a557cc0d`.
The v11 campaign audit schema passes Draft 2020-12 schema validation. Cycles
168–171 are still absent, so no campaign chain audit or runtime v3 receipt has
been produced. This turn verifies plans, owner projections, and pair bindings;
it does not establish model behavior or learning.

### Campaign98: reconstruct the v3 gate from frozen history on CPU

An offline reconstruction script now rebuilds the planned Cycle168 v3
preflight receipt directly from the frozen Cycle149 history bytes. It checks
the plan and implementation pins, verifies each stored history-record digest,
reprojects the task-family examples, recomputes acquisition and transfer
overlap, checks the history boundary stayed stable during the read, and
validates the reconstructed receipt against the v3 schema. The persisted
[reconstruction artifact](../../artifacts/experiments/resident-history-budget-campaign83-v8-hermes-audit/cycle168_v3_preflight_cpu_reconstruction_v1.json)
reports zero overlap for both probe sets and a qualified novel acquisition.

This is explicitly an offline reconstruction from existing history. It is not
a runtime receipt, does not create Cycle168, and did not load a model or perform
inference. Consequently it establishes protocol reproducibility against the
saved history snapshot, not model behavior, transfer, or durable learning.

### Campaign99: cross-check paired novelty gates from frozen history

The same CPU-only reconstruction was run against the paired Qwen Cycle170
plan. It independently reprojected the same frozen Cycle149 history and
validated a v3 receipt with zero acquisition and transfer overlap. The Hermes
Cycle168 and Qwen Cycle170 reconstructions bind the same history boundary and
the same acquisition and transfer probe inputs, while retaining separate
plan and reconstruction digests. Neither cycle directory exists, and neither
runtime receipt was emitted. This cross-target check confirms that both
prepared plans derive the same novelty decision from the shared history
snapshot; it does not provide a model comparison or learning evidence.

### Campaign100: verify saved reconstruction artifacts and plan bindings

A standalone verifier and a Draft 2020-12 schema now validate persisted CPU
reconstruction artifacts. The verifier checks both the outer reconstruction
digest and inner v3 preflight digest, validates each object against its schema,
and binds the plan digest, first cycle and seed, initial history boundary, and
projected record set. It also enforces the artifact's explicit no-runtime,
no-model, no-inference, no-learning, and no-authority scope. Both Campaign83
and Campaign84 artifacts pass with zero measured acquisition and transfer
overlap. This verifier checks artifact integrity and plan binding; it does not
reopen the history bytes or independently recompute overlap. That remains the
separate reconstruction step's evidence.

### Campaign101: expand novel-range transfer coverage to 12 probes

The v8 novel-range plan now supports an explicit transfer probe count in
schema v12. The runtime already consumes this planned count; the plan schema,
boundary auditor, and cycle runner now accept and validate 4–16 probes for v8
while preserving existing v11 three-probe plans. This prepares broader
held-out transfer coverage without changing the task mapping or novelty gate.

The [Hermes plan](../../artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/plan_v1.json)
has digest `1a83e3c6a397b2c648d68174a6f67a2f2a2e2de1fe2315a5701f4b830dbf2c92`;
the [Qwen plan](../../artifacts/experiments/resident-history-budget-campaign88-v8-qwen-12probe/plan_v1.json)
has digest `8dc65a5748f4e33ea51edb6a85c0d8361508071304c1e11110a1a4e3897f4330`.
Both bind the same Cycle149 history boundary and 12-probe task seeds, with
distinct target identities and a shared 2521-file implementation pin. Their
CPU owner preflights for Cycles176 and178 verify zero historical overlap for
both the acquisition and transfer sets. The planned prompts each measure
22,839 characters against the 24,576-character limit.

The [matched-target pair artifact](../../artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/matched_model_target_pair_v2.json)
passes the v2 verifier with digest
`sha256:4c17891497dbb536a5445754425b9cf2f6752fdd7caf92f087bffeddb853e386`.
This verifies plan and owner-prompt parity for a 12-probe comparison; it does
not demonstrate model behavior, transfer, or learning. Cycles176–179 remain
unstarted. No model was loaded or invoked, and independent preregistration
timing is not attested.

### Campaign102: verify exact three-condition v12 runtime previews

The current runtime owner was exercised in no-inference preview mode for
Cycles176 and178. The verifier independently reconstructed both reports and
confirmed current-source binding, owner-payload digest, and the condition
order `history_present`, `history_withheld`, `history_restored`. For both model
targets, present and restored prompts have matching digests and each measures
22,999 characters; withheld measures 14,156. The owner-to-binder path was
exercised and the three required history records were delivered in the
present/restored conditions.

The Hermes [runtime preview](../../artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/cycle176_runtime_owner_preview_v1.json)
verifies with digest `926249009542558f7d04f94c1e2241a3beb280624334973d0d809f3f83727d9d`;
the Qwen [runtime preview](../../artifacts/experiments/resident-history-budget-campaign88-v8-qwen-12probe/cycle178_runtime_owner_preview_v1.json)
verifies with digest `bd70ca395908bf34a529580fa4016244b073afad63dd4b9bace1fb4f70249ef1`.
This confirms exact prompt construction and budget fit only. Report origin is
not independently attested, no model was loaded, and no transfer or learning
claim follows from these previews.

### Campaign103: check campaign evidence portability across environments

The Campaign87 matched-target and Campaign87/88 runtime-preview verifiers were
rerun from the Windows workspace without loading a model. The matched-target
verifier could not run because `jsonschema` is unavailable in this Python
environment. Both runtime-preview verifiers rejected the plans' recorded WSL
manifest paths: the path is outside the Windows experiment custody root or is
absent, and that root contains no manifest with the plan's pinned SHA-256.
The Windows custody directory currently has only its placeholder manifest.

This does not invalidate the previously recorded source-environment preview
digests, but those previews are not independently reproducible from the files
available in this workspace. The verifier must continue to require the exact
digest-pinned manifest under the active custody root; accepting a similarly
named file or dropping custody checks would weaken model identity. To resume
cross-environment verification, transfer the original digest-matched manifests
into the Windows experiment custody root and provide the verifier dependency.
No model was loaded, no inference was run, and the campaign remains unstarted.

### Campaign104: verify the matched preflights against the pinned source

The original WSL data root was reachable from Windows. Cycle149's history
snapshot contains 86 files (1,150,574 bytes) and reconstructs the exact
plan-bound boundary digest `b07e5b0563223aef824b2bb4eae70569c7c379564aa25eed1a20f9994bce176e`.
Both target manifests also match their plan-pinned SHA-256 values. No history
or model bytes were copied into the experiment bundle.

The active checkout matched 2,519 of the plan's 2,521 implementation files.
The two remaining files were recovered from the retained
`rootless-history-fix-source-v6` snapshot. An isolated source overlay then
matched all 2,521 pinned hashes. The persisted matched-pair schema was aligned
with the v2 artifact and its 12 held-out probes, then validated as Draft 2020-12.

Running the matched-target verifier from that exact source overlay reproduced
both owner preflights and returned `status=verified` for pair digest
`sha256:4c17891497dbb536a5445754425b9cf2f6752fdd7caf92f087bffeddb853e386`.
The [verification receipt](../../artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/matched_model_target_pair_portable_replay_v2.json)
binds both plan/report digests and the Cycle149 history boundary. The
[source closure bundle](../../artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/matched_model_target_pair_source_bundle_v1.zip)
and [bundle manifest](../../artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/matched_model_target_pair_source_bundle_v1.manifest.json)
preserve the pinned source closure and preflight evidence; the original history
and manifest files remain in the WSL data root.

The [bundle replay launcher](../../analysis/replay_matched_model_target_bundle.py)
now validates the archive and receipt, extracts only digest-matched files, and
reruns the frozen verifier in WSL. It reproduced the same pair digest and
history boundary without loading a model. The [launcher execution receipt](../../artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/matched_model_target_pair_bundle_replay_v1.json)
binds the launcher hash, source-bundle digest, and replay result. To repeat
without writing another receipt, run:

```powershell
py analysis/replay_matched_model_target_bundle.py --bundle artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/matched_model_target_pair_source_bundle_v1.zip
```

This verifies matched preflight construction, source pins, model identity
manifests, and the shared history boundary. It does not load a model, run
inference, establish transfer or learning, or attest independent
preregistration timing. The result has no model authority.

### Campaign105: compare the history delivered to both target prompts

The [runtime-preview parity audit](../../artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/matched_runtime_owner_preview_parity_v1.json)
joins the verified Cycle176 Hermes and Cycle178 Qwen no-inference previews to
the matched pair. Both targets' present and restored conditions deliver the
same two record IDs and digests, with matching score-bound example digests,
source-run digests, and score digests. The withheld condition is empty in both
previews. The shared 12 transfer probes and condition order are bound to the
pair.

The owner preflight had selected four records; the prompt binder projected two
of them to each target. The parity audit makes that distinction explicit.
Although the score-bound source records and examples match, their projected
prompt-packet digests and task digests differ across targets. Source inspection
explains the expected differences: the history packet adds applicability
metadata for the target model identity, and each seeded task commits its public
task digest to a fresh private nonce. The registered task family, generation
seeds, backend seeds, and requested probes match. Full prompt digests differ
and prompt sizes match. The previews do not export full prompt text, so this
audit establishes parity of delivered scored-history evidence and task
inputs, not identical prompt serialization or model attention. A future
cross-model replication can remove the nonce-derived text variation by sharing
one secret task-commitment nonce across its targets while retaining that nonce
in scoring custody. The task-pair factory now accepts an optional private
acquisition/transfer nonce pair for independently constructed matched plans;
omitting it preserves the existing fresh-nonce behavior. Campaign87/88 remain
unchanged and retain their target-specific commitments, so this is a path for
a newly frozen pair rather than a retrospective correction. The audit also
reconstructs both nonce-free task
specifications from each shared generation seed using the plan-pinned task
factory. It confirms the task specifications and seed-zero probe list match
without publishing the oracle parameters or commitment nonce. A pinned-source
runtime replay receipt verifies both saved preview payloads against the source
closure and plan inputs, and confirms the preview implementation matches the
pinned implementation. The receipt does not attest where the original preview
reports came from. No model was loaded, no inference occurred, and learning or
transfer remains unestablished.

The historical-examples preflight can now consume the same private key file
for each target using `--shared-task-commitment-key-file`. The key tool
[`create_task_commitment_key.py`](../../scripts/create_task_commitment_key.py)
creates a 0600, create-only 256-bit key without printing its contents. The
preflight derives role-separated nonces from the key, task family, and task
seed; its report includes only the key-file hash and a digest of the derived
nonce pair. The preflight verifier must receive the same key file to rebuild
the saved report. New v7 preflight reports bind the task factory, preflight,
and resident cognition implementation hashes. When a plan's only stale
identity-source pin is the campaign planner, `--allow-recomputed-identity-recipe`
permits an explicitly recorded replay only if current code rederives every
planned identity digest exactly; all other source-pin mismatches still reject.
Both original and replay source hashes are retained in the report.

After both target preflights are frozen, the CPU-only
[matched commitment verifier](../../analysis/verify_matched_task_commitment_pair.py)
reopens the same private key, checks that both reports bind it, the same
seed-scoped nonce pair, the same cycle root and source receipt, and identical
current task-factory, preflight, and resident cognition source hashes. It also
checks each target's plan-bound identity replay evidence and recomputes the
registered task's public digest. Its self-digested receipt contains the shared
source binding, report/source/key hashes, task digest, and target identity
digests; it does not contain the key, nonce values, oracle parameters, or model
outputs. Use
`--left-report`, `--right-report`, `--key-file`, and an optional create-only
`--output` path. The [closed output schema](matched_task_commitment_pair_verification.schema.json)
defines the receipt shape and no-inference posture. Verification now requires
each preflight to explicitly bind `model_loaded`, `model_invoked`,
`inference_performed`, `runtime_condition_created`, and
`learning_established` to false, alongside `authority`. Missing or positive
flags reject the pair, so the receipt cannot infer a no-inference posture from
only the final learning claim. It also requires both previews to bind the same
cycle root and source receipt digest. Campaign87/88 predate this protocol and
are not expected to pass it.

For a new pair, create one pair-scoped key in private WSL custody and pass
that same path to both target preflight commands and each later
`--verify-report` command:

```bash
python3 scripts/create_task_commitment_key.py \
  --output "$HOME/.local/state/matched-v7-task-commitment.key"
```

Do not copy the key into the repository or publish it with the preflight
reports. The task-plan journal stores the derived transfer nonce in scoring
custody so the frozen task can be reconstructed after restart.

To repeat the read-only parity check without writing another receipt:

```powershell
py analysis/verify_matched_runtime_owner_previews.py --pair artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/matched_model_target_pair_v2.json --left-preview artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/cycle176_runtime_owner_preview_v1.json --right-preview artifacts/experiments/resident-history-budget-campaign88-v8-qwen-12probe/cycle178_runtime_owner_preview_v1.json --pinned-preview-replay artifacts/experiments/resident-history-budget-campaign87-v8-hermes-12probe/matched_model_target_runtime_preview_replay_v1.json
```

### Campaign106: freeze a cross-model shared-task preflight pair

The CPU-only [matched task commitment pair](../../artifacts/experiments/matched-task-commitment-20261124-v4/matched_pair_verification_v2.json)
verifies two v7 historical-examples preflights against the same completed
source cycle, `rootless-cognition-cycle-20261124000000000009`, and the same
source receipt digest. One target identity was reconstructed from the saved
Hermes 4 plan and the other from the saved Qwen 3 plan. Both model identity
recipes were replayed with current code and reproduced their plan's identity
digests exactly; the plans' only stale identity implementation pin was the
campaign planner source. The reports preserve both the old pin and the replay
source hashes. No model was loaded for this reconstruction.

Both preflights use task family
`rootless_integer_affine_transfer_wide_range_v7` and seed `13688478`. They
share task digest
`sha256:baa38da07a3d7d31aea4f8dfe38ff6b0c0c2da08284050210212d7cecd4f77dc`
and nonce-pair digest
`sha256:07875fdaf93d75927330005ade4094e3407aff2beea3c3f9e116c975ffcedb20`,
while binding distinct model identity digests. Each saved preflight was
reconstructed from the private task journal and source history. The pair
receipt confirms the same source, matching task commitment, no inference, no
learning claim, and no authority. The private key remains outside the
repository; reports contain only its digest.

The digest-only [prompt parity audit](../../artifacts/experiments/matched-task-commitment-20261124-v4/matched_prompt_parity_v2.json)
is produced by the CPU-only
[`audit_matched_task_commitment_prompt_parity.py`](../../analysis/audit_matched_task_commitment_prompt_parity.py)
and conforms to the [v2 audit schema](matched_task_preflight_prompt_parity_v2.schema.json).
It shows that Hermes selected three scored history records and Qwen selected two.
The two shared records have identical source-record digests; one additional
record was selected only for Hermes. Both arms withheld the same six examples
by digest, while both included-arm and omitted-arm prompt digests differ across
targets. The audit makes no claim about prompt-text equality or model
attention. The Hermes-only record is a wide-range example whose recorded source
model identity digest matches the Hermes target and not the Qwen target. This
is consistent with model identity binding affecting retrieval, but does not
prove the selection rule or model use. Because selected record sets differ,
these previews are not a matched-history performance comparison; a future
comparison needs a fixed shared history set or a separately preregistered
selection policy.

The new v7 report schema also requires explicit `inference_performed: false`
and `runtime_condition_created: false`, alongside the model-load, model-call,
learning, and authority flags. During preflight replay, an owner validation
bug was corrected: negative-example guidance must match the final projection
for included and negative-guidance arms, while the raw-examples omission arm
must not retain guidance metadata from the pre-ablation prompt. These checks
validate preflight comparability only. No target model was invoked, so this
pair provides no evidence of learning, transfer, or surviving cognitive
continuity.

### Campaign107: constrain both previews to the same verified history

The v4 parity audit showed that target-conditioned retrieval selected different
history sets, so the next CPU-only step froze their intersection as an explicit
record allowlist. The [allowlist](../../artifacts/experiments/matched-task-commitment-20261124-v5/shared_history_allowlist.json)
binds the v4 source cycle and receipt, task digest, and each included record ID
and source digest. Its semantic digest is
`sha256:c37ad5b231c97398740a31073b2527138b32bd765c9fcf44bbc43cd4969e0829`.
Both v5 preflights consumed that same file and the same v4 task commitment.
Their independently replayed owner previews selected exactly the same two
records with matching source digests.

The [v5 pair receipt](../../artifacts/experiments/matched-task-commitment-20261124-v5/matched_pair_verification_v3.json)
now binds both the semantic allowlist digest and the exact allowlist file hash.
The [v5 parity audit](../../artifacts/experiments/matched-task-commitment-20261124-v5/matched_prompt_parity_v3.json)
also checks those bindings against each preflight before comparing selection.
This closes a provenance gap: pair equality is tied to the actual frozen list
used by both previews, not just to a matching list label. The optional output
fields are defined in the pair-verification and parity v2 schemas.

This controls selected history content for a future cross-model comparison;
it does not make target-specific prompts byte-identical, prove either model
attended to the records, or establish learning or transfer. Both v5 reports
remain CPU preflights with no model load, inference, runtime condition, learning
claim, or authority. The parity audit reports unequal prompt digests for both
the included and omitted arms, despite identical task commitments and selected
history. Source inspection identifies a target-specific active-model identity
digest in each model-visible history projection as a remaining prompt confound.
The new [parity readiness audit](../../artifacts/experiments/matched-task-commitment-20261124-v5/matched_prompt_parity_v4.json)
replays the sealed inputs and records
`cross_model_prompt_comparison_ready: false` with posture
`blocked_model_visible_prompt_digest_mismatch`; its digest is
`sha256:e81756dcd1be77b654a4102a751578d1040d10f021e2799c075c746c73b20f45`.
The auditor now makes this gate explicit in
[`audit_matched_task_commitment_prompt_parity.py`](../../analysis/audit_matched_task_commitment_prompt_parity.py),
with its [v3 report schema](matched_task_preflight_prompt_parity_v3.schema.json).

The v4 audit schema adds a source-to-target applicability parity precondition.
For each selected record it records whether each bound source identity matches
the left and right target, then requires those relations to agree before prompt
digest parity can mark a pair ready. It fails closed when a selected source
identity is missing or the two target relations differ. The existing v5 report
remains the earlier v3 audit result and remains blocked on prompt digest
mismatch; it has not been rewritten or promoted by this schema change.

The opt-in policy is now bound by the objective plan digest. The resident
history binder removes target identity digests from model-visible history and
removes the target identity and target-conditioned retrieval-policy ID from
the top-level prompt context. It fails closed unless every selected scored
example has a verified source identity distinct from that target. Under that
condition the model-visible `different_active_model_identity` category and
its score-bound summaries are common across a matched pair. The controller
request evidence retains the full target identity, source identity digests,
and each recomputed relation in the [identity binding v1 schema](history_prompt_identity_binding_v1.schema.json);
the binder also checks that the target digest does not occur in the final
prompt. It adds a shared conservative instruction
that this applicability does not establish target-model performance, learning,
or transfer.

The parity audit v4 schema adds the source-applicability equality condition
described above. Before using a pair for cross-model inference, rebuild both
CPU preflights under the policy and require equal prompt digests within each
arm plus the existing shared-history and shared-task checks. This is a new
protocol: Campaign87/88 and matched-task-commitment v5 remain unchanged and do
not satisfy it. No model was loaded and no inference occurred. GPU inference
stays paused while the GPU is in use.

When this v5 record was first written, the objective-task descriptor accepted
`matched_cross_model_identity_omitted:v1` only for family contract v6 with
required task-family history, but the policy had not yet been exercised in a
CPU preflight. That gap is closed by the later identity-neutral preflight
below. The original v5 pair remains ineligible because its reports predate the
policy and its prompt digests differ.

### 2026-11-25: identity-neutral matched CPU preflight

The policy is now exercised against the same v7 wide-range objective task for
the archived Hermes and Qwen targets. Initial no-policy previews showed that
the targets selected different histories; a verified intersection allowlist
therefore freezes the two shared records before the policy-enabled previews.
The runtime recomputes each source-to-current-target relation from the
controller-validated source and target identity digests. This avoids trusting
an experience relation that was formed against a different historical target.
Missing, malformed, or same-target source identity still fails closed.

Both v8 CPU reports were independently reconstructed from their journals. The
[shared-history allowlist](../../artifacts/experiments/matched-task-commitment-20261125-identity-neutral-v5/shared_history_allowlist.json),
[v3 pair receipt](../../artifacts/experiments/matched-task-commitment-20261125-identity-neutral-v5/matched_pair_verification_v3.json),
and [v4 parity audit](../../artifacts/experiments/matched-task-commitment-20261125-identity-neutral-v5/matched_prompt_parity_v4.json)
verify the common two-record history set, matching withheld examples, distinct
target identities, equal controller binding per arm, cross-model source
applicability, and equal model-visible prompt digests for both arms. Audit
digest: `sha256:33bbf4655a8858a65f42da10f1d91b21e1d4cb6da35b0ca15d2b8c68dfecde85`.
The target identity remains in controller evidence and is omitted from the
model-visible prompt. Model load, invocation, inference, learning, and authority
are all false. Prompt digest equality establishes input parity only; it does
not establish model attention, improved performance, transfer, or learning.

The governed pair runner now requires the parity audit and shared allowlist
paths for identity-neutral tasks. Before model load, it rechecks both canonical
digests, the allowlist file digest cited by the audit, task and target binding,
and exact ordered record IDs and digests against the frozen execution protocol.
The resulting proof is included in run resource evidence. This prevents a later
scored run from silently using a different history set than the CPU parity
reproduction; it does not establish behavioral parity or learning.

### Current-source identity-neutral cross-model replay (2026-11-26)

After the cycle runner added a per-cycle GPU-availability confirmation, the
Hermes and Qwen owner preflights were reconstructed from the clean WSL source
checkout at commit `a2e976ee`. Both v7 report verifiers passed, and the
matched-task verifier confirmed distinct target identities, a shared task
commitment, the same source cycle and receipt, and the same two-record history
allowlist. The reports use wide-range task seed `13688803`, 12 held-out probes,
and task digest
`sha256:14a17b925dad093bd39a8cba4f55d71b35024ac2a5286302db89392a109d07ab`.

The v4 prompt-parity audit reports
`cross_model_prompt_comparison_ready: true`. Hermes and Qwen selected the same
two verified records and produced equal model-visible prompt digests in both
the examples-included and examples-omitted arms. The source record identities
are distinct from both targets, and the identity-neutral policy keeps target
identity out of the shared prompt. Audit digest:
`sha256:308cb615a7d5e2aa57e4bb2e089ba6f6ba12436eecf5ebf9d95f83e579d03357`.

The six files in
[`identity-neutral-owner-gate-preflight-20261126`](../../artifacts/experiments/identity-neutral-owner-gate-preflight-20261126/)
preserve both reports, their verifications, the pair receipt, and the parity
audit. No model was loaded or invoked, no runtime condition was created, and
learning and authority remain false. This establishes current-source owner
prompt parity only. It does not prove either model uses the history or that
cognitive continuity survives model replacement. The two-seed execution-plan
refresh and its remaining evidence limits are recorded below.

### Current-source two-seed cross-model execution plans (2026-11-26)

The follow-up restored the `Ubuntu-24.04` WSL workspace and used a clean LF
source worktree at commit `d735b62f`. This matters because the Windows checkout
uses CRLF working files, while the source-pinned preflight records raw file
hashes. Replaying against the CRLF checkout changed those hashes despite an
unchanged task; that report was excluded from the final cohort. The final
preflights bind source hashes `e5a990ac…`, `18d41d80…`, and `bbafe63c…` for the
preflight, resident-cognition, and task-factory implementations.

Both target-specific cohorts contain task seeds `13688801` and `13688803`,
12 held-out probes per task, and 24 unique probe inputs per model. Seed
`13688801` was reconstructed from the shared private journal with the frozen
arm-order seed; seed `13688803` uses the previously verified identity-neutral
cross-model preflights. The Qwen seed-3 protocol was replayed into the same
private journal before cohort construction. Cohort digests are:

- Hermes: `sha256:d08469bc296833497440eeae06455b2eb8dc4f9baba865dc485df004c78aa5bf`
- Qwen: `sha256:902459f1ce449e8765849d5b1ef344c063dfec2992f1da7245f70ab154cd6ef2`

Independent-rescoring analysis plans were frozen before inference. The Hermes
and Qwen execution-plan digests are
`sha256:5d63748b19f844bd0e41a17f87de13b5cb3fa34bf6d3b06c1c349f3509625574`
and
`sha256:976cc175a49f3e5890913c822b640cc82066523d4bea1654256386d453e286aa`.
Both CPU slot audits report `all_slots_verified: true`. The plans require all
four model-arm slots per target to complete; they prohibit replacing an
incomplete trial or retrying an ambiguous invocation.

The frozen cycle IDs, in task-seed order, are `592bae58895244a78566` and
`213f7c6c602c4a71abd5` for Hermes, then `b839e396debd4ec3a0be` and
`c17201efc98f485da836` for Qwen. The reports, cohorts, analysis plans,
execution plans, and slot audits are preserved in the
[`identity-neutral-current-source-refresh-lf-20261126` artifact directory](../../artifacts/experiments/identity-neutral-current-source-refresh-lf-20261126/).

#### Correction after reading the arm journals

The v1 slot audit checked the protocol, task and model bindings. Its result
was previously described here as launch readiness. The journal keys each
one-shot arm by protocol digest and condition. Assigning a new cycle ID to
the same protocol leaves its existing claim and receipt in place.

All four Hermes arms have verified receipts from the November 25 runs. The
new Hermes IDs are superseded for execution. All four Qwen arms were
unstarted in the shared journal at the time of the audit. The runner on
commit `0db806e9` rejected both Hermes slots before model load and reproduced
the Qwen target identity for both slots on CPU. A Qwen launch still requires
the operator's GPU window and the per-cycle resource checks.
[Hermes arm states](../../artifacts/experiments/identity-neutral-arm-attribution-20261126/hermes_journal_slots_v2.json)
and [Qwen arm states](../../artifacts/experiments/identity-neutral-arm-attribution-20261126/qwen_journal_slots_v2.json).

Independent CPU rescoring reproduced the original Hermes score. The
execution-aware cohort scorer follows each receipt to its run's preregistration
and from there to the original execution plan. It rejected the same receipts
under the November 26 Hermes plan. In both tasks, coverage was identical
between arms. On three probes the omitted arm was correct and the included
arm was incorrect. On all other probes both arms had the same outcome class.

| Task seed | Correct with examples | Correct without examples | Answered per arm |
| --- | ---: | ---: | ---: |
| 13688801 | 0/12 | 1/12 | 1/12 |
| 13688803 | 3/12 | 5/12 | 12/12 |

The descriptive mean accuracy difference was −12.5 percentage points across
two tasks. This result belongs to the original run IDs and source revision.
[Hermes score with receipt origins](../../artifacts/experiments/identity-neutral-arm-attribution-20261126/hermes_original_runs_score_v4.json).

For the next GPU window, execute the two Qwen slots only. Independently
rescore each pair and pass `--execution-plan execution_qwen_v1.json` and
`--cycle-roots` (the directory containing the run preregistrations) to
`score_historical_examples_pair_cohort.py` along with the frozen cohort,
analysis plan, journal and independent verifications. Compare the
included-minus-omitted accuracy difference within each seed against the
archived Hermes difference. Report both paired comparisons and label the
Hermes baseline retrospective. The omitted arm comes first on both seeds,
and the two models run at different times. These design choices limit causal
attribution. Durable learning would require a subsequent task that measures
the effect of retained experience after this immediate intervention.

**What the examples change.** A retrospective CPU check reconstructed the
six withheld examples from the two selected records using the owner's
guidance projection. The ordered examples reproduced the frozen ablation
digest on both seeds. Each record's three examples independently fit the
same affine rule, and that rule matched the private target specification on
both tasks. This follows the task generator's design: the low-range and
wide-range families share coefficients, and the seed selects probe inputs.
Both arms also retained the per-record candidate strategies. Thus the paired
contrast measures the effect of displaying six supporting examples alongside
an available strategy on new inputs. The three lost correct answers cannot
be explained by applying a conflicting rule from those six examples. Which
strategy Hermes actually used remains unknown.
[Task generator](../../sentientos/developmental_model_replacement_experiment.py)
and [frozen example and strategy bindings](../../artifacts/experiments/identity-neutral-current-source-refresh-lf-20261126/hermes_13688801_preflight.json).

The preflight run also found and fixed policy restoration across objective
request reconstruction and private journal reload. The private task-plan record
now has a v2 form that durably stores the policy under the [closed task-plan
schema](historical_examples_private_task_plan_v2.schema.json); v1 plans still
load as policy-free tasks. The final replay reconstructs the policy from the
private journal without a preflight-side reattachment. The identity-recipe replay gate
now permits only the reviewed source-path set when recomputing archived target
identities, and still requires the recomputed identity outputs to match the
plan. Hermes/GPU testing remains paused while the GPU is in use.

Task-plan storage is keyed by both the oracle digest and private plan digest,
so a policy-enabled plan and a policy-free control can share the same oracle in
one journal without colliding. The [CPU coexistence
preflight](../../artifacts/experiments/matched-task-commitment-20261125-identity-neutral-v6-coexistence/hermes_control_preflight.json)
and [policy replay](../../artifacts/experiments/matched-task-commitment-20261125-identity-neutral-v6-coexistence/hermes_policy_verification.json)
reconstructed both plans with the same task digest and distinct private plan
digests. Legacy v1 path lookup remains available for existing journals.

The follow-up v4 audit now binds every controller ledger row to an exact source
fact, task digest, source identity, and selected record digest reconstructed
from the cycle store. Runtime projection also fails closed if any selected
record lacks a non-empty, fully bound task-family experience. The private
scoring key and answer-bearing journals for this reproduction are retained in
restricted WSL state rather than the repository, so later scoring can reuse the
same committed task. These stronger bindings still establish only comparable
inputs; model behavior and durable learning require a later governed run.

### 2026-11-25: strategy-pair protocol digest compatibility

The CPU-only accumulated-strategy inclusion preflight exposed a versioned
digest reconstruction mismatch before any inference. Resident developmental
history protocol v14 excludes `authority_map_policy_digest` from its semantic
payload, while the strategy-pair verifier had included that field when
recomputing the owner protocol digest. The verifier now applies the v14
exclusion, matching the resident protocol's canonical digest rules. This
repairs protocol validation only; the failed preflight is not upgraded. A new
CPU preflight against the verified cycle09 source now passes for the v7
wide-range task and seed 13688901. Its [v1 report](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v2.json)
has SHA-256
`715210b411658695017354881e453aeb52137c892a11fae8a00f98a179162c69`. It binds
the same three history records, task, target identity, and generation
configuration to both arms. Only the top-level accumulated-strategy field is
removed in the omitted arm; prompt and request digests differ as expected.
Both owner protocols validate, while `model_loaded`, `model_invoked`, and
`learning_established` are false. This freezes a comparison protocol but does
not test whether the strategy improves answers. A later governed run must
persist this protocol and execute both arms through the paired coordinator.
No model was loaded and no inference occurred during this preflight.
Hermes/GPU testing remains paused while the GPU is in use.

### 2026-11-25: accumulated-strategy evidence summary

The strategy-inclusion preview now reports a digest-bound, redacted evidence
summary for the exact aggregate strategy under comparison. The owner derives it
from the validated compact strategy and includes it in preview schema v3; the
paired protocol v3 carries and validates the same summary. It records source
family, count of distinct score-bound inputs and source runs, independent
anchor count, repeated-input overlap count, model-identity count, and source
comparison posture. It deliberately omits the fitted relation and answer
values.

The new [CPU preflight report](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v3.json)
has SHA-256
`b10f3579de73b01cae9e1eddd3d5c1452861142e60b17ead675e7c40c9aa14f1`.
Its strategy derives from six distinct evaluator-correct inputs across two
score-bound runs, with two independent anchor runs and zero repeated probe
inputs. Both source comparisons are unavailable, so the examples support a
provisional relation fit but show no history benefit. The report binds the
summary into the protocol digest and confirms that model loading, invocation,
and learning claims are false. This makes the strategy's evidence posture
inspectable before inference; it does not show that the strategy improves
answers or establishes durable learning. Hermes/GPU testing remains paused
while the GPU is in use.

### 2026-11-25: cross-model strategy provenance and resumable commitment

The accumulated-strategy summary now reports supporting source-run identity
relations. The aggregate strategy compaction is v4 and the evidence summary is
v2; the new fields are validated against the score-bound source runs and the
target identity. In this preflight, both supporting runs use model identities
different from the Hermes target (two different, zero same, zero unbound).
Both source runs have unavailable history-effect comparisons. The strategy
therefore offers a bounded cross-model candidate for this test, not evidence
that cross-model performance transfer occurred.

The [v3 CPU preflight report](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v5.json)
has SHA-256
`a87ed8578a19118faef5d00a3ecf603436ac2ca6437ee5a17bc68456623fbb29`. Strategy
protocol v4 binds the redacted evidence summary, a private salted task-plan
digest, and an answer-key digest. The task plan and protocol were persisted in
the private WSL experiment journal, reloaded, and checked against the task and
answer-key commitments. The answer key and fitted relation remain absent from
the report. This makes the proposed comparison reproducible and prevents
scoring against an unbound alternate key; it does not establish behavioral
improvement. No model was loaded or invoked. Hermes/GPU testing remains paused
while the GPU is in use.

### 2026-11-25: CPU verification of the persisted strategy preflight

Added a reusable [preflight verifier](../../scripts/verify_resident_strategy_inclusion_preflight.py)
for the journal-backed strategy-inclusion CPU preflight. It reloads the saved
protocol and private task, checks the answer-key commitment without printing the
key, validates the model receipt and selected history writeback receipts, and
confirms that the redacted evidence summary matches the frozen protocol. The
verifier uses bounded regular-file reads and writes a private audit artifact.

The [verification artifact](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v1.json)
confirms all persisted bindings: the answer-key commitment, source receipt, and
two selected history records. It records model loading, invocation, authority,
and learning as false. This closes the preflight-resumption audit gap; it does
not evaluate either intervention arm or demonstrate learning. No GPU-dependent
work was performed.

### 2026-11-25: live owner accepts committed strategy protocol v4

The persisted strategy preflight uses protocol v4 because it binds the private
task-plan and answer-key commitments. The resident one-shot owner path still
required protocol v2, which would reject this protocol before either arm could
run. The owner now delegates protocol validation to the shared strategy-pair
validator and accepts the supported v2, v3, and v4 schemas before applying its
live task, request, and tick bindings. This aligns the audited protocol with the
execution boundary; it does not execute a model call or establish behavioral
improvement. Syntax parsing passed, and GPU-dependent testing remains paused.

### 2026-11-25: rootless strategy-pair execution handoff

The rootless Ollama cognition runner now accepts a frozen strategy-inclusion
preflight through `SENTIENTOS_HERMES_STRATEGY_INCLUSION_PREVIEW_PATH` and its
private journal through `SENTIENTOS_HERMES_STRATEGY_INCLUSION_JOURNAL_ROOT`.
The configured prior-history root must be the exact history directory named by
the preflight source cycle, and the preregistration digest must equal the frozen
protocol digest. Before allocating a run, the runner reloads and verifies the
protocol, private task, answer-key commitment, source receipt, selected history,
and target-model identity. After governed model setup it reconstructs the
owner prompt pair from the copied history and checks its frozen task, target,
history, strategy, generation, and prompt bindings against the preflight. The
request digest comparison removes only the per-run rootless session-custody
binding; every other request field remains included, and the receipt's actual
session binding is independently verified. Both arms then run sequentially
through the persisted strategy-pair coordinator, which verifies invocation
receipts before scoring and stores the score in the private journal.

This closes the runner dispatch gap for the accumulated-strategy intervention.
The runner was syntax-parsed only in this GPU-in-use window; no arm was executed,
no model was loaded, and no learning or improvement claim is made. A later
available-GPU run is still required to test the behavioral comparison.
The source-worktree fingerprint is now required both at process start and
again immediately before cycle-root allocation. An incomplete or changed
fingerprint writes a private `source_provenance_preflight:v1` artifact and
fails before creating the run root or copying prior history. This matters for
workspaces with many accumulated untracked experiment outputs: exceeding the
fingerprint's bounded inventory no longer leaves a partial cycle behind. Use a
clean isolated worktree for GPU runs when the active checkout has unrelated
untracked artifacts; the fingerprint limit remains in force.
The runner also recovers a claimed arm after interruption by searching bounded
prior rootless-cycle receipt stores for its session-normalized frozen request
identity, then reopening each candidate through historical rootless receipt
verification and the strategy-arm receipt validator. The scan is limited to
512 cycle roots and 16,384 receipt files. Ambiguous, missing, or over-limit
matches fail closed, so restart recovery cannot silently issue a duplicate arm
call.

### 2026-11-25: versioned strategy request-digest postures

The rootless strategy runner needs a preregistered request digest that remains
stable across session restarts without weakening authority checks. Strategy
protocol v5 bound `request_semantics_with_rootless_session_custody_elided:v1`,
which removes only per-run session custody. Runtime evidence then showed that
the request also contains the full authority-map digest, whose map payload
includes a changing observation timestamp. Protocol v6 therefore binds
`request_semantics_with_rootless_session_custody_and_volatile_authority_map_digest_elided:v2`.
Its canonical digest removes the session-custody field and the volatile full
map digest, while retaining the stable `authority_map_policy_digest`. The
persisted governed receipt still binds and verifies the actual full authority
map digest, policy digest, and active model identity. Protocols v2 through v5
retain their previous exact-digest semantics.

The regenerated [v6 CPU preflight](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v6.json)
has SHA-256
`10ff7a800209c385df01906ebe23ea847c4ed364d2208ae0d43999e0a7811541`. Its
[v2 verification artifact](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v2.json)
has SHA-256
`fe97ef5765351562495d38296b64c7e95d3db4c99c00eb801e4ff42add3ae2c8` and
reloaded the private task and protocol, verified the answer-key commitment,
source receipt, and two selected history records. Both artifacts record that no
model was loaded or invoked and make no learning claim. This validates protocol
and provenance custody only; the behavioral pair still requires a later
available-GPU run.

The live execution audit caught two handoff defects before either arm could
invoke the model: the one-shot owner had not received the v5 posture parameter,
and the preview adapter had not accepted authority-policy protocol v15. Both
were corrected while keeping the runner pre-inference. A subsequent request
digest mismatch exposed the volatile authority-map digest in the request
payload. The v6 posture explicitly retains the policy digest and the receipt's
full-map binding. The [v8 CPU preflight](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v8.json)
and [v4 verification artifact](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v4.json)
bind this protocol and reload the private task, answer-key commitment, source
receipt, and selected history without loading or invoking a model. A later
behavioral run is still required to establish any intervention effect.

The next execution attempt reached the owner strategy arm but found that the
CPU preview had frozen the raw request digest while runtime checked the v2
normalized digest. The owner preview now applies the same explicitly selected
request-digest posture to its semantic request before publishing the arm
binding. The regenerated [v10 CPU preflight](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v10.json)
and [v6 verification artifact](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v6.json)
reload the private task and verify its answer-key commitment, source receipt,
and selected history. They confirm preflight-only behavior: no model was
loaded or invoked and no learning claim is made. GPU execution remains
deferred while the GPU is in use.
The frozen v10 protocol digest is
`sha256:22a3a50181ed6c4410983dd8985e8b796579e2ec182473e43b6ac19a811a2590`
and its private task digest is
`sha256:05bc8af82fc0673acf588a6b4f9e8425fddfea8343cf2b226a222c29e624e92d`;
resume with this protocol only after a behavioral run can be scheduled without
occupying the user's GPU.

The strategy-inclusion setup has since been regenerated against the current
owner preview implementation. The [v11 CPU preflight](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v11.json)
and [v7 verification](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v7.json)
reloaded the private task and protocol, verified the answer-key commitment,
source receipt, and two selected history records, and recorded no model load
or invocation. The v11 protocol digest is
`sha256:2dc5ab908181418271a2189dfcf3814b775f71540f74305d8238ba25adf18432`;
the task digest is
`sha256:9350230f52e725a153f585199261b7d9489c79acc8842d2240406ed5a5df9ba9`.
This refresh supersedes v10 for the next behavioral attempt; it remains
preflight evidence only.
Its frozen task family is `rootless_integer_affine_transfer_wide_range_v7`
with three probes. The pair binds distinct prompt and request digests while
declaring exactly one changed context field:
`task_family_accumulated_candidate_strategy`. The verifier confirms the
answer-key commitment, withholds relation/answer values, and reloads two
history records. These checks establish intervention construction and custody,
not that the model will use the accumulated strategy or answer better.

A second matched task preflight, [v12](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v12.json),
uses seed `13688907`, the first increasing task seed after v11 whose three
transfer probes do not overlap v11's. The [v8 verifier](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v8.json)
reloaded its private task and protocol and verified the answer-key
commitment, historical receipt, and both selected history records. V11 and
v12 bind the same target identity, source receipt, selected-history set, and
strategy digest; each pair changes only
`task_family_accumulated_candidate_strategy`. Their probes are disjoint. The
[matched-pair record](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_matched_task_cpu_preflight_pair_v1.json)
binds both reports, verifiers, and probe-set digests. Both remain CPU-only
preflight evidence; no behavioral result or learning claim exists.

V12 is ready for a separate behavioral cycle using cycle ID
`rootless-cognition-cycle-20261126000000000012` (confirmed absent when
prepared). Starting from the v11 launch recipe below, substitute task seed
`13688907`, preregistration digest
`96920ca57d32364b742a84d7465c215f5ab79e77fbb89f9585e45551a62d565b`, the v12
preflight path, and journal root
`/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/strategy-inclusion-cpu-journal-20261126-v2`.
Keep the backend seed and pinned model identity from v11 so the only planned
differences between task instances are the task seed and private task
commitment. This recipe is not a launch or a result.

A third CPU preflight, [v13](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v13.json),
uses seed `13688908`, the first increasing seed with zero probe overlap
against both earlier instances. Its [v9 verification](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v9.json)
again confirms the same source receipt, target identity, history set, and
strategy digest. The [three-instance series record](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_matched_task_cpu_preflight_series_v1.json)
binds all three independently verified pairs and records nine pairwise
disjoint probes in total. For v13, use cycle ID
`rootless-cognition-cycle-20261126000000000013`, task seed `13688908`,
protocol digest
`ccf450dda92e0a379cfac84ff5d131dcef2d0b64a68f3d34cb9d1d3f8c4605a6`, the
v13 preflight path, and journal root
`/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/strategy-inclusion-cpu-journal-20261126-v3`.
As with v12, keep the v11 backend seed and model identity. No arm has run;
these three task instances are prepared, not behavioral replications yet.

The [matched-task analysis protocol](strategy_inclusion_matched_task_analysis_protocol_v1.json)
is frozen before inference and digest-bound from the three-instance series
record. Its unit of analysis is the task instance: report each included-minus-
omitted exact-count difference separately, then aggregate all nine probes only
if all three pairs have valid receipt-bound scores. Abstentions stay in the
fixed denominator and are reported separately; a missing or invalid arm makes
that pair incomplete rather than a zero or an exclusion. Report descriptive
counts only, with no p-value or significance claim. Even a consistent
contrast supports only task-bounded strategy-conditioned behavior; a later
held-out session without the strategy prompt is still required to assess
durability.
The CPU-only [series analyzer](../../work/analyze_strategy_inclusion_preflight_series.py)
consumes a runtime-input manifest with one entry per frozen task seed and
cycle, plus its cycle root, journal root, attempt status, and any failure
code. It reopens the per-task preflight and verification artifacts, checks the
runner binding, runtime protocol, stored score digest, and both persisted arm
receipt bindings, then reports each task's correct/incorrect/abstained counts
and paired transitions. It reads answer-free score outcomes only. Incomplete
or invalid pairs remain in the report and suppress the primary aggregate.
Syntax compilation and CLI help passed; no completed behavioral scores exist
yet, so end-to-end analysis remains pending those runs.

### 2026-11-26 strategy-inclusion execution attempts

The v11 launch used cycle ID
`rootless-cognition-cycle-20261125000000000008` and stopped in
`model_and_runtime_preflight`. Its source-provenance record counted 22,418
worktree status entries, exceeded the bounded inventory, and had no complete
content digest. The failure is preserved at
`sentientos-data/rootless-experimental/developmental-cognition-cycles/rootless-cognition-cycle-20261125000000000008/cycle-failure.json`.
The model was not invoked and no learning claim was made. The check originally
ran after cycle-root allocation and history copying; the runner now checks the
initial fingerprint before setup, rechecks it immediately before allocation,
and writes a private digest-bound preflight record on rejection.

Two v12 launch attempts were rejected by the GPU resource guard before run-root
allocation. A later admitted attempt reached the first-arm request binding and
stopped with `objective_strategy_arm_request_digest_mismatch`; it made no
behavioral observation or learning claim. The arm's at-most-once journal claim
is retained, so v12 must not be retried. The mismatch came from the owner
preview recording a raw request digest while the v6 protocol and execution
gate compare request semantics after the declared custody/authority-map
normalization. The owner now emits its preview digest under that same posture.
This is a protocol binding correction, not a behavioral result. V13 was later
started against its already-frozen pre-correction CPU preflight, so it reached
the same mismatch and retained its one-shot arm claim without loading or
invoking the model. It is not retried.

The corrected CPU preflight [v14](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v14.json)
was generated on commit `374c6985` with the v6 normalized request-digest
posture. Its [v10 verification](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v10.json)
reloaded the private task and protocol, verified the answer-key commitment,
source receipt, and both selected history records, and confirmed that no model
was loaded or invoked. It uses the same task seed as the unused v13 preflight but a newly
salted private task commitment and a fresh journal root; it is a replacement
attempt, not an additional independent task instance. Its protocol digest is
`sha256:449276cdc9aa65f106af8249465fafef9a60f4773c31b4eeca2d7c14df760cef`.
V14 was launched on the corrected source and stopped at the same request-digest
gate before inference. Its one-shot arm claim is retained; no model call,
observation, or learning claim exists. This shows the mismatch is not only a
stale preflight digest. The runtime now compares the live preview's normalized
request semantics with the pre-inference request and records differing field
paths plus request digests, with semantic values and prompt text excluded.

The fresh diagnostic preflight [v15](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v15.json)
and [v11 verification](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v11.json)
use seed `13688909`; the verifier reloaded the task and protocol, validated
the answer-key commitment, source receipt, and selected history records, and
confirmed no model load or invocation. Its protocol digest is
`sha256:d16103bcf4ec0119420389a58208a066900577357077effecb659e0e04bb5da0`.
Cycle 15 stopped before the arm coordinator with
`strategy_inclusion_live_preview_reconstruction_failed`; no arm was claimed
and the model was not loaded or invoked. Cycle 16 reached the digest gate and
its private diagnostic isolated five differences under
`upstream_evidence.task_family_history_prompt_projection`: historical
confidence-effect count, confidence-effect records, projection digest,
projected records, and schema version. Prompt text and semantic values were
excluded. The cause was that v5/v6 task families included confidence-history
effects in the preview but not in actual strategy-arm execution; both paths
now include that projection so the frozen pair compares like with like. Cycle
16's one-shot claim is retained, with no model call or learning claim.

The corrected [v16 preflight](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v16.json)
and [v12 verification](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v12.json)
use seed `13688910`; the verifier reloaded the private task and protocol,
validated the answer-key commitment, source receipt, and selected history,
and confirmed no model load or invocation. Its protocol digest is
`sha256:a945d8398526e3e5b8b294d52cd88e446a3ec51b0a1829ec46072186b36ad00f`.
Cycle 17 then stopped on a `NameError` because the strategy-arm condition had
not been passed into `_cognize`; this occurred before model invocation. Its
one-shot claim is retained. The condition is now explicitly threaded through
the owner call.

The resulting [v17 preflight](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v17.json)
and [v13 verification](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v13.json)
use seed `13688911`; verification reloaded the private task and protocol,
validated the answer-key commitment, source receipt, and selected history,
and confirmed no model load or invocation. Its protocol digest is
`sha256:7da2ca3197e371f0ffee7fb7487c8029b32ef8521a0ebb76e7845468332b7105`.
The next slot uses cycle ID
`rootless-cognition-cycle-20261126000000000018`, backend seed `1257088909`,
the v17 preflight path, and journal root
`/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/strategy-inclusion-cpu-journal-20261126-v7`.
Cycle 18 passed the request-semantic gate and produced one included-arm
inference, but pair receipt validation rejected it because the frozen
generation-config digest carried a companion response schema instead of the
objective-answer schema. The receipt is preserved in the private cycle; no arm
score or pair contrast was accepted, and no learning claim was made. Hermes
has unloaded. The preflight now projects the owner-built objective schema
onto the source receipt's otherwise matching bounded generation settings,
while receipt verification still checks the full runtime generation config.

The corrected [v18 preflight](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v18.json)
and [v14 verification](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v14.json)
use seed `13688912`; verification reloaded the private task and protocol,
validated the answer-key commitment, source receipt, and selected history,
and recorded no model load or invocation. The protocol digest is
`sha256:31e2083c2662d630a620a047f0b390d02bc1835e3dbb5f31062c6164f7270b97`.
The completed slot used cycle ID
`rootless-cognition-cycle-20261126000000000019`, backend seed `1257088909`,
the v18 preflight path, and journal root
`/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/strategy-inclusion-cpu-journal-20261126-v8`.

Cycle 19 completed both arms with verified receipt bindings and a valid stored
score digest (`sha256:013d07e492fc3f628a737e0328f96b16bb0b1c84bfa9f82accdb92b2158de722`).
On this one three-probe task, the strategy-included arm answered all three
correctly and the omitted arm answered two correctly. Two probes were correct
in both conditions; one favored inclusion. There were no abstentions. Hermes
was unloaded under governed release, and the score records inference performed
with learning, improvement, and authority all false. This is a task-bounded
behavioral contrast on one task instance; it does not establish durable
learning, generalization, or stable improvement.

A second CPU-only strategy pair, [v19](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v19.json),
uses seed `13688913`. Its [v15 verification](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v15.json)
reloaded and checked the private task, answer-key commitment, source receipt,
and selected history. Its three probe inputs are disjoint from the completed
cycle 19 task's probes. The new protocol digest is
`sha256:5333e91a38613c4fb0771ef6f75b7c2fb69a604ba41310f9ed0c9f5a430baa35`;
it records no model load or invocation. The next slot is cycle ID
`rootless-cognition-cycle-20261126000000000020`, backend seed `1257088909`,
the v19 preflight path, and journal root
`/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/strategy-inclusion-cpu-journal-20261126-v9`.
Cycle 20 completed with verified receipts and a valid score digest
(`sha256:2667f6fd8e52c814b8764c8d700738e31c0bad92983ed9c3db8f18d2fe56a46f`).
The included arm abstained on all three probes; the omitted arm answered all
three and got none correct. Across the two disjoint task instances, the
included arm went from 3/3 correct to 0/3 correct, while the omitted arm went
from 2/3 to 0/3. This does not replicate a stable accuracy advantage. The
coverage shift is descriptive and abstentions remain in the fixed denominator.
The two-task series supports no durable-learning or generalization claim.

A third CPU-only pair, [v20](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_preflight_v20.json),
uses seed `13688914`. Its [v16 verification](../../artifacts/experiments/identity-neutral-journal-recovery-20261125-wide-power-v1/strategy_inclusion_cpu_verification_v16.json)
reloaded the task and checked the answer-key commitment, source receipt, and
selected history. Its probes are pairwise disjoint from both completed task
instances. Protocol digest:
`sha256:abaa152160e1312074340acebb7f378c4b0576bf3c7af5363805d65edf46e561`.
The preflight records no model load or invocation. The next slot uses cycle ID
`rootless-cognition-cycle-20261126000000000021`, backend seed `1257088909`,
the v20 preflight path, and journal root
`/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/strategy-inclusion-cpu-journal-20261126-v10`.
Cycle 21 completed both arms with verified receipts and score digest
`sha256:73eb3317d304866a2d39e4f23fab7ab67c04f9216040ddd9ae45b1b054f1bad5`.
The included arm abstained on all three probes; the omitted arm answered all
three and got all three correct. The score digest and both receipts were
independently revalidated, and the runner verified Hermes was unloaded after
the cycle. Learning, improvement, and authority remain false.

The user later reported that they had been using the GPU during this testing
window. The saved resource evidence shows 1–2% host-wide utilization at each
preload check and a maximum of 95%, 100%, and 100% during inference in cycles
19, 20, and 21 respectively; the minimum reported free VRAM was 3,203–3,270
MiB. These samples are device-wide and do not attribute use to Hermes or the
user's application, so they cannot quantify contention. The user's report
does mean the runs overlapped their GPU use, which is a coordination and
reproducibility caveat even though the frozen inputs and scoring remain bound.

The runner now requires `SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE` to equal
the exact one-shot cycle ID before it allocates the run root or loads Hermes.
This records an operator's per-cycle availability confirmation; GPU telemetry
does not substitute for that confirmation. Future GPU runs also retain the
resource guard's utilization, memory, and thermal checks. The new source change
requires refreshed source-pinned CPU preflights before another model run.

Across the three disjoint task instances (cycles 19–21), the included arm got
3/9 probes correct and answered 3/9; the omitted arm got 5/9 correct and
answered 9/9. Per-task correct counts for included versus omitted were 3/3 vs
2/3, 0/3 vs 0/3, and 0/3 vs 3/3. These descriptive counts include abstentions
in the fixed denominator and show no stable accuracy advantage for inclusion.
They do not establish durable learning, generalization, or a reliable effect
across task draws. The next useful experiment should target a specific
mechanism, such as whether strategy history improves calibrated abstention,
and preregister a measure that distinguishes abstention quality from simple
coverage changes.

Future attempts should use a clean WSL worktree when the interactive Windows
checkout has accumulated unrelated untracked artifacts.

### Evidence gate for the prepared three-probe strategy-inclusion pair

The v11 protocol is intentionally a first behavioral manipulation check. Its
three transfer probes estimate behavior on one frozen task instance; they do
not provide independent replications, a stable estimate across task draws, or
evidence of developmental change. A successful included-arm result by itself
must therefore be reported only as task-bound performance. An included-versus-
omitted difference is interpretable as an intervention contrast only if both
arms complete with valid receipts under the same frozen protocol and scoring
rules; an incomplete or invalid arm yields no contrast.

Before describing the result as transferable strategy use, repeat the paired
contrast on independently generated task instances and seeds, retain the same
single-field intervention, and report every preregistered pair including
failures and abstentions. Before describing it as durable learning, additionally
show that the effect persists in a later session without re-presenting the
strategy and transfers to held-out task instances. These are future evidence
requirements, not results of v11. No model call is needed to establish this
interpretation boundary.

### Can a fresh ordinary chat see the prior number-task experience?

On November 25, a CPU replay prepared the same ordinary-chat question with two
fresh transcripts. One resident reopened a temporary copy of the 30-record
archive used for the v11 pilot. The other started with an empty store. Both
used the same receipt-bound target identity, empty canonical-memory input and
empty runtime context. Each used the resident's normal question ranking with
no record allowlist and no configured semantic encoder. This check ran the
history provider, the chat budget calculation and the prompt assembler.
It stopped before inference.

The question asks for outputs at 367, 619 and 883. It gives no rule, worked
examples, historical answers or record IDs. None of those inputs occurred in
the eligible scored rows projected from the archive's two registered task
families or in the earlier three-probe pilot. Sixteen archived records
contained projected rows. Of the eight retrieved records, the first
task-bearing record occurred fourth in the list the earlier chat binder
consumed. These are three inputs in one question.

| Measurement on the archived store | Before repair | After repair |
| --- | ---: | ---: |
| Space available for developmental history, characters | 2,286 | 3,100 |
| Minimum space the owner needed to return one ranked record | 7,722 | 5,072 |
| Guidance supplied with that record, characters | 3,016 | 366 |
| Records reaching the ordinary prompt | 0 | 0 |

The old guidance exceeded the chat reader's 2,000-character limit on its own.
The resident now adds embodiment guidance when a selected packet carries an
embodiment report. Ordinary chat also spends fewer characters on instructions
when canonical memory is empty. A focused calibration regression covers a
single admitted record reaching an ordinary prompt under 8,000 characters.
The historical replay verifier also accepts the resident writer's tagged
omission digest and verifies its contents. Earlier untagged chat digests
continue to verify.

The post-repair size diagnostic found 3,061 characters of selection metadata
beside a 1,422-character array for the first record the binder tried. The full
prompt with that one record would take 9,976 characters. Under the actual
ceiling, the archived and empty conditions produced byte-identical prompts.
A Hermes comparison on this pair cannot measure the behavioral effect of the
archived experience. The next experiment needs to show that task-relevant
evidence survives both ranking and prompt assembly before scoring responses.
The empty-store comparison checks delivery only. A developmental comparison
would also need matched prior histories that differ in the experience under study.

Run the current version from the worktree in WSL with
`python -m work.preflight_ordinary_chat_retention <archived-cycle-root>`,
using the root of cycle `rootless-cognition-cycle-20261124000000000009`.
The reports retain the input sets, ranked record IDs, inventory and prompt
digests, and the separate enlarged-budget diagnostic. [Before repair](../../artifacts/experiments/ordinary-chat-retention-20261125/before.json) · [After repair](../../artifacts/experiments/ordinary-chat-retention-20261125/after.json)

### Scored observations in a fresh chat

The next CPU replay used the same 30-record archive, target identity and original
question. Ordinary chat now indexes the type of a previously scored integer
prediction and its task family when the question asks about that kind of task.
The ranking uses the presence of a verified score, independent of its outcome.
The selected record supplies the historical input, observed answer, evaluator
verdict and abstention flag for each probe in the run. The packet identifies
the family, run, source fact, score digest and source condition. The question
supplies the new inputs. Neither supplies a fitted rule or a new target answer.

The v4 selection format records omitted content hashes once. Reconstructing the
ordered references from the hashes and the selected records preserves the
omission commitment. Earlier stored selections retain their original format.
The compact format and shorter provenance instructions leave space for the
observations under the ordinary chat limit. The shared ranker puts the strongest
match last for consumers that keep the end of the list. The v2 chat selection
policy reverses that order before taking the prefix that fits. The older
reports list candidates in the order the binder attempted them. The separate
companion intervention now carries the same retrieval policy from preflight
into all three conditions.

This replay called `PersistentConversationService.chat` with a new session and
empty canonical memory for each request. The real resident bridge supplied
history through the ordinary fallback route. The service assembled its own
runtime context and request linkage. A capture adapter stopped at the point
where the service would call inference. The source score was checked against
the rows parsed from the finished prompt.

| Fresh-chat condition | Prompt characters | Scored examples reaching the inference boundary |
| --- | ---: | --- |
| Original wording, either probe set | 7,410 | 3 → 4, 4 → 5, 8 → 9. All three marked incorrect |
| Empty history, same question | 3,949 | None |
| Reopened archive, original question and inputs | 7,410 | Byte-identical to the first archived prompt |
| Reworded arithmetic exercise, either probe set | 7,383 | 2 → 5, 6 → 13, 7 → 15. All three marked correct |
| Question about predicting dropped frames | 3,866 | None |

We crossed two wordings with two probe sets (367, 619, 883 and 101, 257, 811).
Changing only the wording changed the record delivered for both sets. Changing
only the inputs preserved the record for both wordings. For each of the four
questions, removing the history block reproduced its empty-store prompt
exactly. All six target inputs were disjoint
from the two families' projected historical rows and the earlier pilot inputs.
The incorrect rows came from the same recorded active model identity as the
target. The correct rows came from a different recorded identity. Identity
includes configuration, so a difference alone cannot establish a change of
weights. Both wording and available evidence matter to any eventual score.
In particular, the original wording exposed only rejected historical answers.

A separate control requested one specific record containing adverse outcomes.
Projection preserved the recorded incorrect answer at input 23 and the
abstentions at 394 and 499. The ordinary retrieval trials used automatic
selection. This rehearsal establishes evidence delivery and exact reopening
for these prompts. Behavioral retention, attribution to the acquisition
experience and transfer across model replacements still require measured
responses under matched histories. [Service replay and source bindings](../../artifacts/experiments/ordinary-chat-retention-20261125/scored_rows_service_v2.json)

### Ordinary chat after two different acquisitions from one starting history

Two archived residents inherited the same 39 records and writeback receipts,
admission ledger and recovery checkpoint from cycle 54. Each added one
scored wide-range arithmetic exercise. The left run stopped at a later
writeback when its history projection exceeded the size limit. Its acquisition
had already committed. The replay reopened each addition, verified its
invocation receipts and checked the individual rows against its scored run.
The two acquisition runs used different seeds and model configurations.

Before the retrieval change, asking about the most recent scored wide-range
exercise surfaced the same older inputs (23, 394, 499) in all three stores.
Ordinary chat now uses verified checkpoint order when a question explicitly
asks for the latest scored arithmetic exercise. A later citation of an
already admitted run preserves its original place in that order. An explicit
range limits the eligible exercises. [Before the change](../../artifacts/experiments/ordinary-chat-retention-20261125/sibling_history_before.json)

| Resident | Scored answer delivered for the wide-range question | Recorded abstentions |
| --- | --- | --- |
| Shared parent | Answered 5 for input 2, scored correct | 7 and 8 |
| Left child | Answered 26 for input 6, scored incorrect | 7 and 8 |
| Right child | Answered 26 for input 5, scored incorrect | 7 and 9 |

The low-range question selected the same inherited record in all three stores.
For the two prediction questions without a recency request, all six complete
prompt hashes matched their pre-change values. Each question had the same
prompt outside the history block across residents. Capture stopped at the
ordinary chat inference boundary. Whether the acquired difference changes a
model's response or improves a later decision remains an open behavioral
question. [After the change](../../artifacts/experiments/ordinary-chat-retention-20261125/sibling_history_after.json)

### CPU behavioral replay of the sibling histories

Qwen2.5 1.5B Instruct ran through the ordinary chat service and its local
inference governor. Both acquisition branches, the common parent and the
empty control used the same evaluation model, seed, two CPU threads and
fresh conversation sessions. The evaluation model differed from the archived
acquisition model. The runner recorded each rendered prompt and expected
score by digest before inference, checked the admitted receipt against the
prompt, and observed zero resident model bytes in VRAM after each reply.
The private scoring profiles came from the original acquisition runs.

In the first seven calls, every delivered reply was an empty JSON array in
a Markdown fence. This included the two different wide-range records, the
parent, both shared low-range controls, the empty store and a repeat of the
left wide-range question. The specified bare-array format scored zero exact
answers. Even ignoring the fence, all six history-bearing calls omitted the
recorded observations. This experiment had a conflict between its requested
array format and the resident's instruction to cite the source record.
[Frozen array protocol](../../artifacts/experiments/ordinary-chat-retention-20261125/cpu-sibling-recall-array/plan.json)
and [responses with governed receipts](../../artifacts/experiments/ordinary-chat-retention-20261125/cpu-sibling-recall-array/result.json).

During setup, an inherited low-range score was reopened from the originating
cycle, and prompt capture was aligned with the live adapter's model and
workload metadata. Neither mismatch reached inference. A separate initial
CPU invocation timed out at 30 seconds while processing the prompt. The
completed experimental run used a 120-second service budget.

A second run preserved the cited format and supplied the inline control as a
short plain-text report. The model returned eight replies. Independent replay
verified each ordinary chat receipt, prompt digest, source score and model
configuration. It cited the record shown in each sibling prompt. However,
its rows used placeholder inputs such as `input_integer_1` and sometimes
marked a recorded abstention incorrect. The shared low-range result also
differed from the automatic retrieval capture. On the direct report control,
the outcomes were correct but the input values were strings. Asked about an
absent history, the model stated it could not find the exercise in session
history. These outcomes show sensitivity to history availability and format,
alongside unreliable transcription of observed evidence. [Cited protocol](../../artifacts/experiments/ordinary-chat-retention-20261125/cpu-sibling-recall-cited-v2/plan.json)
and [verified replies](../../artifacts/experiments/ordinary-chat-retention-20261125/cpu-sibling-recall-cited-v2/result.json).

The cited protocol's scoring criterion allows a single fenced JSON object, but
the original scorer passed the fence directly to `json.loads`, so it marked
every fenced answer invalid before checking its contents. The offline
[protocol-correct regrade](../../artifacts/experiments/ordinary-chat-retention-20261125/sibling-chat-packet-regrade-v1/report.json)
first reruns the original receipt, prompt, source-score, and delivery verifier,
then removes only the one fence allowed by the frozen protocol. This does not
change the original trial artifact. The corrected regrade still finds zero
exact model answers across eight trials: the replies contain placeholder or
missing input values, incorrect row types or outcomes; some also fail the
record citation requirement. A deterministic copy of each already verified
history projection scores exactly on all seven applicable history and empty
history trials. The eighth trial is an inline report control, so it is excluded
from the history packet copy. This control establishes that the exposed packet
contains enough structured information for exact transcription; it is not a
model response and provides no evidence of learning. No inference was run to
produce this diagnostic. The [regrade implementation](../../work/regrade_sibling_chat_packet.py)
records both measures separately and retains hashes of the original plan and
results. The reusable scorer now implements the declared fenced-object rule
for new cited runs under protocol v3. The verifier keeps protocol v2's original
scoring when checking its saved result, so historical scores remain
reproducible and are not silently rewritten. No new model call is needed to
apply this correction.

The extraction intervention was first tried in cited protocol v4 by appending
the mapping to the history context. That rendered the mapping twice: once in
history guidance and again in serialized context. Its first generation exceeded
the matched 120-second CPU timeout before a trial result was saved, so it
provides no evidence of improved extraction.

Cited protocol v5 injects the same mapping once at the model prompt boundary,
after retrieval and context validation. It leaves the selected history,
selection digest, and retrieval question unchanged. The new
`--preflight-only` mode saves the fully captured plan and an explicit no-inference
status record without starting generation. The independently verified
[v5 preflight](../../artifacts/experiments/ordinary-chat-retention-20261125/cpu-sibling-recall-explicit-mapping-preflight-v5/)
contains eight planned trials: five history exposures each retain the same
single scored record as the archived comparison, and the empty-history controls
remain empty. Prompts range from 7,812 to 7,819 characters. The pinned model was
not resident and inference was not performed.
The first full v5 attempt used the unchanged two-thread, 120-second CPU
configuration and timed out on its first trial after 120,361 ms. Its governed
receipt records a terminated timeout, zero output bytes, no fallback, and zero
VRAM according to the isolated server's live placement report. The
[timeout artifact](../../artifacts/experiments/ordinary-chat-retention-20261125/cpu-sibling-recall-explicit-mapping-timeout-v5/)
passes an independent receipt verifier. The runner now preserves failure
records automatically; the record for this first attempt was reconstructed
from its governed receipt. At this point the matched model comparison remained
outstanding; the timeout is not evidence for or against improved extraction or
learning. The GPU follow-up is recorded below.

To distinguish an oversized-model problem from a broader CPU-runtime constraint,
the runner now accepts a second locally pinned model, `qwen3:0.6b`. Separate
control and mapped preflights use the same model and configuration digest,
identical matched base prompts, and the same selected evidence. Their maximum
prompt sizes are 7,648 and 7,801 characters. The full no-mapping control also
timed out at 120,339 ms with zero output bytes. Because the control produced no
answer, the mapping arm was not run. These records show that a smaller model
does not resolve the current CPU timeout; they establish no result about
cross-model cognitive continuity or the mapping intervention. Both preflights
and the timeout receipt are in the
[qwen3 probe artifact](../../artifacts/experiments/ordinary-chat-retention-20261125/cpu-sibling-recall-qwen3-06b-probe-v1/).

## Matched Hermes CUDA recall probe (2026-11-26)

The ordinary-chat retrieval comparison resumed on an isolated WSL Ollama
runtime after the Windows runner was confirmed to remain CPU-only. The pinned
`sentientos-hermes4:14b-q4km` artifact is Qwen3 14.8B Q4_K_M, manifest
`f6a766d405cbb73f9ba64a59b8fb29a3418d0da0b6fad15a0ca70687413ce0ce`. Ollama
reported 24 of 41 layers offloaded to the RTX 3060; each completed trial recorded
5,416,643,072 bytes of model residency in VRAM. The model server used a private
one-model store. This confirms CUDA execution for these probes, not GPU-backed
SentientOS ownership.

An empty-history inline diagnostic returned syntactically valid JSON in
59,400 ms. It reproduced the three inline rows but returned `record_id: null`
instead of `inline-example`; the independent exact score was false. This showed
that output shape and exact evidence attribution are separate requirements.
That diagnostic's governed inference completed, but an outdated CPU-only
residency assertion stopped the runner before it finalized the result. The
result was reconstructed from the persisted assistant transcript and governed
receipt, then passed the independent diagnostic verifier. The matched arms ran
with the corrected placement check.

The independent control and explicit-mapping preflights each captured eight
trials and five single-record history exposures. They used the same model
identity, runtime, generation settings, selected history evidence, and matched
base prompts. Maximum prompt lengths were 7,665 and 7,818 characters. The full
arms completed all eight governed calls and passed the independent receipt and
answer regrader:

- The no-mapping control scored 3/8 exact: `left_low`, `empty_wide`, and
  `parent_wide`.
- Explicit field-to-row mapping scored 4/8 exact: `right_wide`, `left_low`,
  `empty_wide`, and `right_low`.
- Mapping changed two failures to exact answers (`right_wide`, `right_low`),
  while `parent_wide` changed from exact to malformed. Both repeated `left_wide`
  trials and the inline condition failed the official full-output format or
  citation criteria in at least one arm.

This is a small, mixed result: one more exact answer in the mapped arm, with a
regression in another history condition. It supports the narrower claim that an
explicit mapping instruction can change how this model uses retrieved history
in ordinary chat. It does not establish durable learning, transferable
improvement, model-independent continuity, or a general performance gain. The
next useful step is an independent replication on a fresh task family with a
held-out transfer condition.

The [control preflight](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-control-preflight-v3/),
[mapping preflight](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-mapping-preflight-v3/),
[empty-inline diagnostic](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-empty-inline-diagnostic-v1/),
[control run](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-control-full-v1/),
and [mapping run](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-mapping-full-v1/)
contain independently verifiable plans and results plus checksummed complete
capture archives.

### Post-hoc diagnosis of cited-output failures

The saved full outputs were independently re-opened with
[`analyze_sibling_chat_recall_outputs.py`](../../work/analyze_sibling_chat_recall_outputs.py).
This diagnostic first reruns the original verifiers and confirms the matched
model, configuration, prompts, and source evidence. It then separately parses
the single fenced JSON object, records whether prose occurs outside it, and
compares the fenced rows and citation with each trial's expected answer. It
does not change or replace the official full-response score.

The original score remains control 3/8 and mapping 4/8. In a post-hoc
fenced-content regrade, control is 4/8 and mapping is 6/8 exact. Five control
outputs and four mapping outputs have prose outside their JSON fence, which
explains why some otherwise exact fenced answers fail the original format
criterion. In particular, mapped `parent_wide` and one repeated `left_wide`
have exact rows and citations inside the fence but still fail the official
format rule. The other mapped `left_wide` has an incorrect citation, and the
inline control has a null citation instead of `inline-example`; these remain
content/attribution failures even when the rows are present.

This is a diagnostic observation on the same eight outputs per arm, not a new
trial or an unbiased estimate of performance. It motivates a separately
versioned follow-up prompt that explicitly forbids text outside the required
JSON fence. Any such follow-up must retain the strict original scoring rule
and use a new matched preflight before inference. The
[diagnostic artifact](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-output-diagnostic-v1/analysis.json)
stores per-trial official and exploratory scores, output hashes, and the
matched-configuration bindings. No model was loaded or inference run to create
it.

### Strict cited-output protocol v6 preflights

Protocol v6 adds an explicit instruction to return only the required fenced
JSON object. The output constraint is inserted into the final model prompt
after ordinary-chat history retrieval, keeping it out of the retrieval
question. This preserves the original question and selected evidence while
changing only the model-facing response-format instruction. Protocols v1
through v5 retain their original prompt construction and verification rules.
The runner rejects combining v6 with the older single-condition diagnostic,
which has no v6 schema for binding the output contract.

The [control preflight](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-control-strict-preflight-v1/)
and [mapped preflight](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-mapping-strict-preflight-v1/)
each pass the independent v6 preflight verifier. Both use the same pinned
Hermes model identity, Ollama v0.40.16 preflight runtime,
configuration, output contract, user questions, source report, profiles, and
matched prompt bases. Each plans eight trials and exposes five single-record
history conditions. The source evidence is equal across arms; the only planned
intervention is the already-defined explicit history-field-to-row mapping.
The longest planned prompts are 7,828 characters for control and 7,981 for
mapping. The separate [pair verification](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-strict-preflight-pair-v1.json)
checks these bindings and records that inference was not performed and
learning was not established. Checksummed complete captures accompany both
plans.

No model inference was run for v6. The prior Hermes result remains the only
full comparison. A future full pair still needs a matched runtime and strict
full-output scoring; this preflight is not evidence that the new instruction
improves recall or that developmental learning occurred.

### Matched 2×2 response-format and mapping preflight

The previous full Hermes comparison used Ollama v0.12.9, while the v6
preflights bind Ollama v0.40.16. That runtime change would confound any direct
comparison of strict-output scores against the prior full-run scores. To make
the next inference interpretable, a new no-inference matrix now crosses two factors:
strict fenced output on/off and explicit history-to-row mapping on/off. All
four preflights use the same Hermes artifact, Ollama v0.40.16, generation
settings, user questions, source report, scoring profiles, and archived history
evidence. Each arm plans eight trials; all four expose the same five
single-record history conditions.

The [matrix verifier](../../work/verify_sibling_chat_recall_preflight_matrix.py)
checks all four plans together. The refreshed [baseline control](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-control-baseline-preflight-v2/)
and [baseline mapping](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-mapping-baseline-preflight-v2/)
preflights match the refreshed [strict control](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-control-strict-preflight-v2/)
and [strict mapping](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-mapping-strict-preflight-v2/)
preflights on model/runtime/task bindings and source evidence. Mapping is the
only history-treatment difference; the strict instruction is added to the
final model prompt only after retrieval. The [factorial preanalysis record](../../artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-factorial-preanalysis-v1.json)
freezes the official full-response exact count as the primary outcome and
fenced-content/format diagnostics as secondary. This is an exploratory,
post-hoc protocol replication, not a confirmatory study; report descriptive
counts only because the eight trials include repeated conditions. The task is
read-only recall, so no learning claim follows from its results. No model
inference was run to prepare this matrix.
All four plans were regenerated after a narrow runner change to permit only
Ollama-generated metadata files named for pinned model layers in the isolated
model store; their source-code hashes therefore bind the same updated runner.

All four plans now bind the intended 24-layer placement for a later full run,
while the preflights themselves load no model. Every new GPU-backed cited run
requires `--expected-plan-sha256`; the runner aborts before generation if its
freshly captured plan differs from the selected preflight. Completed runs
retain a `preflight_binding.json` that the independent full-run or timeout
verifier checks.

The [matrix launcher](../../work/run_sibling_chat_recall_matrix.py) rechecks
all four preflights before it starts, runs them in the frozen order
control → strict+mapping → mapping → strict, verifies each completed arm, and
packages each arm's complete capture and checksum. It stops after the first
failed or unverifiable arm and writes a run manifest after every transition.
After the first verified arm, it permits reuse only when the external Ollama
server has exactly one resident model and its digest matches the pinned
Hermes artifact. That model can remain resident for the configured five-minute
keep-alive after the last arm. The private-store pinning check allows the
runtime metadata generated for pinned layers while rejecting other files.
After all arms pass, it writes a
[matrix verification report](../../work/verify_sibling_chat_recall_factorial_run.py)
that reopens each checksummed capture, regrades every response, and confirms the
four full-run hashes against the frozen preflight matrix. The report is saved
as `matrix-verification.json` beside the run manifest.
The full v2 matrix completed with all four arms independently verified. Its
official exact/valid-format counts were: control 0/8 and 0/8; mapping only
0/8 and 0/8; strict output only 4/8 and 6/8; strict output plus mapping 5/8
and 6/8. Descriptively, strict output coincided with 12/16 valid-format and
9/16 exact responses, compared with 0/16 valid-format and 0/16 exact without
it. The mapping contrast was 5/16 versus 4/16 exact responses. These are
small, repeated-condition counts, not independent-sample estimates. The run
shows a response-format difference under this setup; it does not establish
learning or durable developmental change. The experiment made no history
updates. Its matrix hash is
`b9f710499af1486f75e6399ce9b94ca98e3bb0d3f03b1ab02993cb79e4fc4c90`.

The [factorial output diagnostic](../../work/analyze_sibling_chat_recall_factorial_outputs.py)
regrades the fenced payload separately from the full response, while retaining
official scores unchanged. It operationalizes the preanalysis's secondary
content, citation, and outer-prose diagnostics. The control and mapping-only
arms had correct fenced content plus citation on 2/8 and 7/8 trials despite
0/8 official exact scores in each arm; seven responses in each arm included
outer prose. By comparison, strict control and strict+mapping were 4/8 and
5/8 on both official exact scores and fenced-content-plus-citation scores.
Across the strict-output factor, fenced-content-plus-citation was 9/16 with
strict output and 9/16 without it, while official full-response exactness was
9/16 versus 0/16. This separates wrapper compliance from payload correctness
in this run. Across mapping, the secondary payload score was 12/16 with mapping
and 6/16 without it, a candidate signal that needs fresh, independent task
conditions before it can support a general claim. The report is saved as
`factorial-output-diagnostic.json` beside the verified matrix results.

An initial v1 launcher attempt completed control and then stopped before
inference on the next arm because Ollama-generated model metadata was rejected
by the private-store check. That partial run remains marked failed in its own
artifact directory and is excluded from the v2 counts. The runner now permits
only metadata tied to pinned model-layer digests.
To launch it from WSL after confirming the GPU is available:

```bash
repo=/mnt/c/Users/aprmu/Documents/Codex/cc-cognition-next
cycles=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/developmental-cognition-cycles
install=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/runtime/ollama-v0.40.16
models=/home/zombinator/.local/state/sentientos-hermes-gpu-recall-20261126/models
output=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/recall-factorial-run-20261126-v2
py=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/venvs/rootless-cognition/bin/python
model_store=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/recall-factorial-ollama-store-20261126
export SENTIENTOS_OLLAMA_MODELS="$model_store"
export SENTIENTOS_OLLAMA_CPU_TARGET=http://127.0.0.1:11435
cd "$repo"
"$py" -m work.run_sibling_chat_recall_matrix "$cycles" "$install" "$models" "$output" \
  --preflight-root "$repo/artifacts/experiments/ordinary-chat-retention-20261125" \
  --artifact-root "$repo/artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-factorial-full-v2"
```

The launcher also requires the existing isolated Ollama model-store and HTTP
target environment variables. The isolated Ollama instance must serve on the
configured target using the same private store. The launcher writes transient
run state under the WSL filesystem and packages verified results under
`artifacts/experiments/ordinary-chat-retention-20261125/cuda-hermes-recall-factorial-full-v2/`.

## Model-free ordinary-chat novel-range transfer preflight

The sibling-history replay now captures a fresh ordinary-chat prompt for the
novel-range affine task family. Its three inputs (`1009`, `8009`, `50021`) are
inside the v8 family ranges and were checked against all projected parent,
left-child, and right-child history inputs, the earlier strategy-inclusion
pilot, and the earlier ordinary-chat probes; every overlap set is empty. The
answer values are withheld from the report and bound by commitment
`sha256:e606fd1931373bafc0fbe03282d7cec240bf4c90a23980963eca70f0db95d623`.

The same question and JSON answer contract were captured in fresh ordinary-chat
sessions for the common parent, both children, and an empty-history control.
The parent and left child selected the same historical record; the right child
selected its distinct record. All three history prompts delivered three
scored examples, while the empty control delivered none. The builder enforces
that each prompt is identical outside the history block and binds the cycle
boundaries, source rows, and implementation digests. Running the builder with
`--verify-report` reconstructs the saved artifact against the current archived
cycle state. The parent and left selected rows match exactly even though their
history-block digests differ, so this preflight does not isolate the left
child's added record as a causal treatment:

```bash
python -m work.preflight_sibling_chat_histories <cycles-root> --verify-report <report.json>
```

The [saved preflight](../../artifacts/experiments/ordinary-chat-retention-20261125/later-session-novel-transfer-preflight-v3.json)
records the no-overlap result and answer-free prompt hashes. This is still
model-free prompt evidence: no response was generated or scored. A future
behavioral run must freeze a model-identity-bound execution plan and score the
held-out integer answers independently before it can support a transfer claim.

### Model-bound novel-range transfer execution

`work.run_ordinary_chat_novel_transfer` binds the same four history arms to
the pinned Hermes identity, exact fresh ordinary-chat prompts, generation
settings, GPU layer count, source report, and protocol digests. Its
`--preflight-only` mode creates a plan without invoking the model and refuses
to proceed if the projected history differs from the model-free replay. A
later inference run requires the plan hash and records the governed receipt
and raw response for each arm. It performs no in-run grading or history
writeback.

The separate `work.score_ordinary_chat_novel_transfer` utility checks the
governed receipts and frozen prompts, then derives the answer key from the
fixed task-family mapping and verifies its commitment before scoring. This
keeps answer grading outside the inference process. Even a successful score is
held-out behavioral-transfer evidence only; this four-arm comparison does not
by itself establish durable learning or identify a causal effect for the
left-child addition, whose selected parent and left-child rows match.

Use an isolated Ollama server on the loopback target and a fresh run directory.
The first command binds a model-specific plan; only after reviewing that
artifact should the same runner be invoked with its printed plan hash and
without `--preflight-only`:

```bash
repo=/mnt/c/Users/aprmu/Documents/Codex/cc-cognition-next
cycles=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/developmental-cognition-cycles
install=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/runtime/ollama-v0.40.16
models=/home/zombinator/.local/state/sentientos-hermes-gpu-recall-20261126/models
py=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/venvs/rootless-cognition/bin/python
model_store=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/recall-factorial-ollama-store-20261126
export SENTIENTOS_OLLAMA_MODELS="$model_store"
export SENTIENTOS_OLLAMA_CPU_TARGET=http://127.0.0.1:11435
cd "$repo"
"$py" -m work.run_ordinary_chat_novel_transfer "$cycles" "$install" "$models" \
  /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/novel-transfer-preflight \
  --preflight-only
```

For the full run, use a new run-directory name, pass
`--expected-plan-sha256 <reviewed-hash>`, and omit `--preflight-only`. Score
only the completed capture with:

```bash
"$py" -m work.score_ordinary_chat_novel_transfer <run-directory> <score-report.json>
```

The first Hermes run completed on 2026-11-26 with plan hash
`3f223e9eac3bece9ea43c7d761ef20d6a6a0826f1ecb674d64dae2114d118fc1`.
Independent scoring found zero correct answers out of three in every arm.
Only the left-child response met the strict JSON-only format; it abstained on
all three probes. Parent, right-child, and empty-history responses included
extra prose. The right-child JSON payload included one numeric prediction, but
it was incorrect. This run supplies no positive held-out transfer evidence.
The plan, raw outputs, four governed receipts, source snapshots, and separate
score are preserved in the
[run artifact](../../artifacts/experiments/ordinary-chat-retention-20261125/hermes-novel-transfer-run-v1/).
The isolated Ollama server was stopped after scoring, returning GPU memory to
its prior idle level.

The follow-up [evidence diagnostic](../../artifacts/experiments/ordinary-chat-retention-20261125/hermes-novel-transfer-run-v1/evidence-diagnostic.json)
decomposes the result. Parent and left exposed the same three scored examples
(`2→5`, `4→9`, `5→11`); all agree with the fixed `2x+1` task mapping. Right
exposed one incorrect answer (`5→26`) and two abstentions, while empty exposed
no scored examples. A lenient extraction recovered one JSON payload from each
response, but none contained a correct target answer. Therefore response
formatting contributed to three strict-format failures, while formatting alone
does not explain the absence of transfer. The parent/left contrast also cannot
attribute an effect to the left-child addition because their selected scored
record and rows are identical. A better follow-up should balance the quality
of usable history across arms and measure generalization at several increasing
input distances, while keeping strict-format adherence as a separate outcome.
Recreate the diagnostic from the frozen run with:

```bash
python -m work.analyze_ordinary_chat_novel_transfer <run-directory> <evidence-diagnostic.json>
```

### Balanced transfer-distance ladder preflight

The next probe removes the sibling-history evidence imbalance and tests one
shared parent record against an empty-history control. It captures three
disjoint probe tiers in fresh sessions: near (`1001`, `1013`, `1097`), middle
(`5003`, `7777`, `10007`), and far (`60013`, `200003`, `900001`). Every tier
uses the same ordinary-chat question template; within each tier, the rendered
prompts match outside the developmental-history block. Each history-present
prompt selects the same frozen parent record with three correct examples
consistent with the fixed `2x+1` mapping; the empty control exposes no scored
examples. The preflight also checks the probes against parent history and all
earlier reference probes.

The [saved ladder preflight](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-preflight-v1.json)
is model-free. It does not create a Hermes-bound plan or run inference. A later
execution should bind the model identity, generation settings, and trial order,
then report exact-answer accuracy and strict JSON validity separately within
each distance tier. This estimates immediate transfer from one durable record
across ranges; it does not by itself establish durable learning or attribute
the original acquisition of that record. Reconstruct the evidence with:

```bash
python -m work.preflight_ordinary_chat_transfer_distance_ladder <cycles-root> --verify-report <report.json>
```

### Model-bound distance-ladder execution

`work.run_ordinary_chat_transfer_distance_ladder` binds the six history/empty
prompts to the pinned Hermes artifact and identity, generation settings, GPU
placement, counterbalanced trial order, source preflight, and implementation
digests. `--preflight-only` captures the model-bound plan and requires the
isolated Ollama service to have the pinned model tag but no resident model; it
does not generate a response. Full inference requires the exact printed plan
hash. Each response is tied to a governed receipt and verified prompt digest;
the runner checks that the history store remains unchanged. The separate
`work.score_ordinary_chat_transfer_distance_ladder` scorer checks receipts,
recomputes each tier's answer-key commitment, and reports exact-answer counts
and strict-format validity separately.

Example WSL setup and model-bound preflight:

```bash
repo=/mnt/c/Users/aprmu/Documents/Codex/cc-cognition-next
cycles=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/developmental-cognition-cycles
install=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/runtime/ollama-v0.40.16
models=/home/zombinator/.local/state/sentientos-hermes-gpu-recall-20261126/models
py=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/venvs/rootless-cognition/bin/python
model_store=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/recall-factorial-ollama-store-20261126
export SENTIENTOS_OLLAMA_MODELS="$model_store"
export SENTIENTOS_OLLAMA_CPU_TARGET=http://127.0.0.1:11435
cd "$repo"
"$py" -m work.run_ordinary_chat_transfer_distance_ladder "$cycles" "$install" "$models" \
  /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/transfer-ladder-plan-v1 \
  --preflight-only
```

For execution, use a new run directory and pass
`--expected-plan-sha256 <reviewed-hash>` without `--preflight-only`; then run:

```bash
"$py" -m work.score_ordinary_chat_transfer_distance_ladder <run-directory> <score-report.json>
```

The Hermes-bound preflight completed on 2026-11-26 with plan hash
`c6e8906af54fbb8d4b143a35bc42e0d541ff755ae9f72e90d026b92035c5135b`.
It binds all six prompts to Hermes 4 Q4_K_M, Ollama 0.40.16, and the 24-layer
GPU placement. Each history condition retrieves the same three-example parent
record; each empty condition retrieves none. The preflight receipt records no
model invocation, no inference, and zero resident VRAM. The temporary Ollama
service ran with GPU visibility disabled and was stopped afterward. The
[model-bound plan](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-preflight-v1/plan.json)
and [preflight receipt](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-preflight-v1/preflight.json)
are preserved with exact runner/source snapshots. No
Hermes generation occurred during preflight; the full run below executed later
against this plan.

The six-trial Hermes run later completed against that exact hash. Independent
scoring gave `0/3` in both history and empty conditions at near, middle, and
far distance; all three history-minus-empty differences were zero. Strict
JSON validity was `0/6`. A separate [payload diagnostic](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-full-v1/payload-diagnostic.json)
recovered all three numeric answers from the middle/history response, but all
were incorrect; the other recoverable payloads were all-null abstentions. The
near/history response explicitly described the retrieved record but then
abstained, despite its three mapping-consistent examples. These observations
show no transfer under this model and prompt setup; they do not establish that
the system can never transfer. The strict-format failure remains a separate
limitation, although lenient payload scoring also found no correct answers.

The [full run artifact](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-full-v1/)
contains the frozen plan, six raw outputs, six governed receipts, independent
score, payload diagnostic, and code snapshots. The isolated Ollama server is
stopped and GPU memory has returned to its idle baseline.

### Post-retrieval strict-format follow-up

On 2026-11-26, a second six-trial run added a compact JSON-only instruction
after prompt assembly and retrieval. The intervention was identical in the
history and empty arms; it did not change the retrieved record, examples,
questions, probe order, model identity, generation settings, or GPU placement.
The [frozen plan](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-strict-full-v1/frozen-plan.json),
preflight and execution bindings, six governed inference receipts,
independent score, and source snapshots are preserved with the
[full run artifact](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-strict-full-v1/).

All six constrained responses were valid JSON, improving strict-format
compliance from `0/6` in the unconstrained run to `6/6`. Content accuracy
remained `0/18` in both runs: history and empty arms each scored `0/3` at near,
middle, and far distance. Every constrained answer was `null`, including for
the history arm. The [paired format comparison](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-strict-full-v1/format-comparison.json)
checks that model identity, generation/GPU settings, questions, tiers, order,
and scored history evidence match. Thus the format intervention fixed the
measured output-format failure but did not produce correct transfer answers;
this experiment establishes neither durable learning nor that the model could
never transfer under another prompt or task.

The next useful contrast should test semantic rule derivation or a worked
example as its own treatment, applied equally to history and empty arms. That
would help distinguish failure to infer the mapping from failure to use
retrieved history, while keeping content scoring independent from format
compliance. The isolated Ollama server was stopped after scoring; GPU usage
returned to the idle baseline.

### Matched history rule-derivation procedure

The all-null strict-format result does not distinguish failure to retrieve or
use the examples from a conservative response strategy. The ladder runner now
supports a separately bound `derive_rule_from_available_history:v3` treatment
on top of the existing strict JSON constraint. After retrieval, it instructs
the model to infer a simple rule fitting all available developmental-history
examples and apply it to the probes. It uses null if no rule fits. This avoids
demanding mathematical uniqueness from a finite set of examples. The compact
wording keeps the longest strict-format prompt below the ordinary-chat 8,000
character bound. It does not state the mapping or require a visible reasoning
trace.
The identical procedure is appended to both history and empty prompts, leaving
the history contrast and strict output requirement intact. Plan schema v3
records the exact procedure and digest; independent scoring rejects a missing
or altered procedure binding. The scorer also independently compares the
model-bound history evidence with the model-free preflight and rejects scored
history evidence or a history block in the empty control before counting
answers.

The six-trial GPU run completed against this frozen hash. Its exact execution
command was:

```bash
export SENTIENTOS_OLLAMA_MODELS=/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/recall-factorial-ollama-store-20261126
export SENTIENTOS_OLLAMA_CPU_TARGET=http://127.0.0.1:11436
"$py" -m work.run_ordinary_chat_transfer_distance_ladder "$cycles" "$install" "$models" \
  /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/transfer-ladder-semantic-full-20261126-v1 \
  --strict-json-output --derive-rule-from-history \
  --expected-plan-sha256 f452f032326835fbb2e762bd5cee32520ee324a628040134c14aec22646bfa5f
```

The comparator requires matching model identity, generation/GPU settings,
probe questions and order, output-format constraint, and scored history
evidence. It also requires current v2 score reports from the same scorer source
that independently validate history/empty evidence separation. Both the
strict-format control and derivation run were rescored without replacing prior
reports. The paired comparison was produced with:

```bash
python -m work.compare_ordinary_chat_transfer_distance_ladder_derivation \
  <strict-format-control-run> <rule-derivation-run> <comparison.json> \
  --control-score <strict-format-control-score-v2.json> \
  --derivation-score <rule-derivation-score-v2.json>
```

It [confirmed](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-rule-derivation-full-v1/derivation-comparison.json)
that all comparison controls matched.

The derivation treatment produced `0/18` correct answers, exactly like its
strict-format control. In all three tiers, the empty arm returned valid
all-null JSON (`3/3` valid); the history arm returned fenced JSON followed by
explanation (`0/3` valid) and still answered all probes with null. The model's
explanations referred to the retrieved low-range examples but said they did
not support extrapolation, especially at larger magnitudes. The evidence
validator confirmed the same three correct examples were present in each
history prompt and absent from each empty prompt. Thus this treatment did not
produce transfer and regressed strict-format adherence in the history arm;
it does not establish durable learning or show that transfer is impossible.

The CPU-only model-bound plan preflight for treatment v3 completed on
2026-11-26 with plan hash
`f452f032326835fbb2e762bd5cee32520ee324a628040134c14aec22646bfa5f`.
It made no model invocation or inference and recorded zero resident VRAM. The
six assembled prompts retained the same history/empty evidence separation as
the model-free preflight; the longest was 7,991 characters, under the 8,000
character history-prompt bound. Its [frozen plan and source snapshots](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-rule-derivation-preflight-v3/)
preserve the exact treatment. The isolated CPU-only Ollama process was stopped
after preflight. The completed execution above used an isolated server on
`127.0.0.1:11436` with GPU visibility enabled; it was stopped afterward.

The strict-format control was rescored with the strengthened v2 independent
scorer. It reconfirmed `0/3` correct for both arms at each distance while
independently validating that history matched the preflight and the empty arm
exposed no history. The new [evidence-audited control score](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-strict-full-v1/independent-score-evidence-v2.json)
is stored alongside, without replacing, the original score. The [completed
derivation run package](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-rule-derivation-full-v1/)
preserves the frozen plan, raw results, six governed receipts, independent
score, and paired comparison. The isolated inference server was stopped after
the run and GPU usage returned to its idle baseline. A separate [payload
diagnostic](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-rule-derivation-full-v1/payload-diagnostic.json)
recovered valid answer arrays from all six outputs, but all 18 values were
null, confirming no correct answers even when ignoring the history arm's
fences and trailing explanation.

### Explicit-rule arithmetic and format calibration

The derivation run's universal abstention left arithmetic competence
unresolved. A separate v4 plan supplied `output = 2 * input + 1` equally to
the history and empty arms while retaining the same six probes, retrieval
contrast, model settings, and strict JSON constraint. This is a capacity
calibration, not a developmental-learning condition. Its CPU-only preflight
bound the treatment to plan hash
`24bd4e3e072d185ed29b6dadcde6fcb5bcb048da0d37ec277d8469e8ae67e4e5`, exposed
the same three history examples only in history prompts, kept every prompt
below 8,000 characters (maximum 7,957), and recorded no inference or resident
VRAM. The [frozen preflight and source snapshots](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-explicit-rule-preflight-v1/)
preserve the exact plan.

With the mapping supplied, lenient payload recovery scored `18/18` correct
across both arms and all distances. The independent strict scorer counted
`15/18` correct because the history/middle response wrapped its correct JSON
answers in a Markdown fence; format validity was `5/6` trials. All three
empty responses and the near/far history responses were valid JSON. The
[paired comparison](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-explicit-rule-full-v1/calibration-comparison.json)
confirmed the model, generation/GPU settings, probes/order, output constraint,
and scored history evidence matched the prior rule-derivation run. Its
[payload diagnostic](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-explicit-rule-full-v1/payload-diagnostic.json)
confirms the one strict-format failure still contained correct answers.

This establishes that Hermes can perform the arithmetic at all tested scales
when given the mapping. The previous failure therefore lies in inferring or
using the mapping from retrieved examples under this task prompt, with a
separate history-associated format lapse in the middle condition. It does not
show that the history caused the calibration successes, since the mapping was
provided to both arms, and it is not evidence of durable learning. The
[complete calibration package](../../artifacts/experiments/ordinary-chat-retention-20261125/balanced-transfer-distance-ladder-hermes-explicit-rule-full-v1/)
contains the frozen plan, six governed receipts, independent score,
comparison, and payload diagnostic. The isolated inference server was stopped
afterward; GPU memory returned to its idle baseline.

The next useful transfer probe is close to the support examples themselves.
The earlier “near” tier started at 1,001 while the largest history example
input was 5, so even that tier required a large magnitude extrapolation. A
model-free protocol should first select unused adjacent inputs just above the
support range and verify disjointness from every prior probe; only after that
baseline should it increase magnitude. This distinguishes difficulty
inferring a rule from the additional burden of extrapolating it far beyond the
observed values.

The existing novel-range task family begins at input 1,001, so it cannot host
a genuinely source-near tier. The model-free ladder builder now supports a
separate `rootless_integer_affine_transfer_source_near_v9` family covering
inputs 10–1,000, with frozen progression tiers 10/11/12, 14/15/16, and
19/20/21. The nearest tier starts five input units above the largest support
example. These values avoid the documented pilot, prior retention probes, and
the full saved parent history. The existing wide-magnitude ladder remains the
default and its report is not rewritten.

The source-near [model-free preflight](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-preflight-v1.json)
was reconstructed from the saved parent snapshot because the cycle directory
was absent. All 39 completed history records and their receipts reproduced the
previously frozen admitted-history boundary digest
`53ef022a87a544a6cce40ff303026d25e9f338686fad3cfba62aa8d7d697af1b`; the
preflight also binds the snapshot tree hash and the model identity plan. It
retrieved the same three correct support examples for each history prompt,
kept the empty prompts history-free, and recorded no probe overlap. The report
is reproducible with `--parent-snapshot` and `--identity-plan` and verifies
without inference. The parent snapshot lacks the original cycle result and
preregistration, so that provenance limitation is explicit in the report.

The report can be supplied to the runner with `--report` and
`--parent-snapshot`, then to the independent scorer with `--preflight-report`;
both bind the selected report hash and task family into their artifacts.

The pinned Hermes strict-JSON run used execution-plan hash
`34aed5acd735e975cc4dcce74cb3026bd166d9edcf3b98d13c96cf373baa05e6`. All six
outputs were valid JSON. Exact accuracy was `0/9` in the history arm and `0/9`
in the empty arm across the three tiers. The empty arm abstained on all nine
probes. The history arm returned `[15, 16, 17]` for inputs 10/11/12, abstained
for inputs 14/15/16, and returned `[20, 21, 22]` for inputs 19/20/21; both
non-null sets were wrong under the frozen `2x + 1` key. Thus history exposure
coincided with guesses in the nearest and farthest tiers without improving
accuracy. This single deterministic pass does not establish durable learning
or a general causal effect; each arm/tier has one trial. The isolated Ollama
server was stopped and GPU memory returned to the 1,140 MiB desktop baseline.
The [full run package](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-hermes-full-v1/)
contains the plan, raw outputs, six governed receipts, independently
reproduced score, and source references.

A matched rule-derivation treatment then used the same source-near report and
task, with the same pinned model identity, generation/GPU settings, questions,
trial order, retrieved support record, and strict JSON constraint. The
[paired comparison](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-hermes-derivation-full-v1/derivation-comparison.json)
verified all of those controls. It still scored `0/9` exact answers in both
arms. Lenient payload recovery found that the history arm abstained on every
tier but wrapped its JSON in explanations in all three trials; the empty arm
returned valid but incorrect guesses `[13, 14, 15]`, `[17, 18, 19]`, and
`[23, 24, 25]`. In its explanations, the history arm claimed there were no
historical facts, despite the independent prompt validator confirming the
support record was present in each history prompt. Rule-derivation wording
therefore did not make the stored examples usable and reduced history-arm
format adherence. The [derivation package](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-hermes-derivation-full-v1/)
preserves the separate receipts, score, payload diagnostic, and comparison.

The ordinary-chat reader now gives a compact field guide for retrieved
`rootless_integer_affine_transfer_*` examples. It identifies the recorded
input/output fields, says to use only distinct rows marked correct and not
abstained within one task family, and keeps the evidence scoped as uncertain
history without current truth or authority. Other history types retain their
existing guidance. An initial longer version made the assembled prompt exceed
the 8,000-character limit; the service attempted to digest it before checking
that limit and dropped the context. The reader now checks prompt size before
digesting, and the compact guidance keeps the complete matched prompt within the
limit.

The refreshed [model-free preflight v2](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-preflight-v2.json)
was reconstructed from the saved parent snapshot. It reproduced the 39-record
history boundary and snapshot tree hash, retrieved the same three scored
examples for all history queries, and kept empty prompts free of history. The
model-bound prompts selected the expected record with
`history_context_posture=selected`; their maximum measured prompt length was
7,840 characters. The original v1 report remains an accurate record of its
original capture; v2 now verifies retrieval under the current renderer.

The pinned Hermes run used the same six strict-JSON trials and source-near
probes as the prior run. The independent [history-guidance comparison](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-hermes-prompt-guidance-v1/history-guidance-comparison.json)
verified identical model identity, generation/GPU settings, task and trial
order, scored support examples, empty prompts, non-history prompt, and output
constraint. Only the history prompt block digest changed. Both runs produced
valid JSON in all 6 trials and exact accuracy `0/9` in each arm. The new history
arm repeated the old outputs: `[15, 16, 17]` for near probes, abstentions for
middle probes, and `[20, 21, 22]` for far probes. They remain wrong under the
frozen mapping; the empty arm abstained on all probes. This single paired pass
shows that clarifying the serialized example fields did not improve immediate
transfer, and establishes no durable learning. The package contains the frozen
plan, raw results, six governed receipts, independent score, and payload
diagnostic.

The next projection experiment keeps each structured scored row and adds an
adjacent `human_readable_examples` view in the same task-experience object. The
view is deterministically derived from the structured rows, so correctness and
abstention labels cannot drift independently. Prompt validation recomputes and
checks the rendering before assembly. The preflight capture binds each rendering
to its record ID, source run, score digest, and task family; the independent
scorer continues to score only the original structured evidence.

The refreshed [model-free preflight v3](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-preflight-v3.json)
reconstructed from the same parent snapshot and retrieved the same three
score-bound examples in all history prompts. It verified the readable line
`2 -> 5 (correct); 4 -> 9 (correct); 5 -> 11 (correct)` against those rows and
kept empty prompts free of history and rendering. The model-bound prompts
selected the source record and included both representations at 7,974
characters.

The pinned Hermes [record-linked rendering package](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-hermes-record-linked-rendering-v1/)
was compared with the concise-guidance structured-only run. The comparison
verified the same model identity, generation/GPU settings, probes, task order,
structured support rows, empty prompts, non-history prompt, and strict JSON
constraint. All six responses were valid JSON in both runs. Exact accuracy
remained `0/9` in each arm. The rendering changed the history guesses: near
changed from `[15, 16, 17]` to `[19, 20, 21]`, and far from `[20, 21, 22]` to
`[23, 24, 25]`; both sets remain incorrect under the frozen mapping. Middle
history outputs and all empty-arm abstentions were unchanged. This one paired
pass shows that the rendering changed immediate behavior without improving
correctness. It does not establish durable learning or general transfer.

The next evidence step was a seeded replication of the structured-only versus
record-linked presentation contrast. The exact source record and labels were
preserved across arms, with each seed pair reporting history and empty outcomes
separately.

The seeded replication protocol now has an explicit presentation setting in
the model-free report and execution plan. The runner also accepts a bounded
integer `--seed`; a matched pair must use the same seed, while separate pairs
can vary it. The independent scorer validates either no readable sibling view
(`structured_only`) or the exact record-linked view (`record_linked`). The
paired comparator verifies that the two presentation settings differ and that
the model, generation settings, seed, probes, scored support, empty prompts,
and non-history prompt match.

Six model-free reports were built from the same 39-record parent snapshot and
reconstructed byte-for-byte without invoking a model. They cover structured-
only and record-linked presentation for seeds 42, 101, and 202. The initial
[seed 42 structured-only report](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-preflight-v4-structured-only.json)
and
[seed 42 record-linked report](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-preflight-v4-record-linked.json)
were followed by the seed-specific v5 and v6 reports in the evidence package.
All reproduce parent boundary digest
`53ef022a87a544a6cce40ff303026d25e9f338686fad3cfba62aa8d7d697af1b` and
snapshot tree hash
`sha256:cda0d5e396366e7e2851b6a9fd77e6e7c132e2bab8c31b93b637b04cbc9608d0`.
Each tier retrieves the same scored support record and keeps its empty prompt
free of history; only the record-linked report contains a readable rendering.
Each seed used its own configuration-bound model identity; the seed changed
while the pinned model artifact, generation settings, probes, parent snapshot,
and support record remained fixed.

The three matched Hermes pairs completed 36 governed trials with separate
receipts and independent scores. All 18 trials per presentation produced valid
strict JSON. Structured-only history scored `0/27`; record-linked history
scored `1/27`; both empty conditions scored `0/27`. Record-linked presentation
changed answer payloads in all three seed pairs. Exact accuracy was unchanged
for seeds 42 and 202, and improved by one answer for seed 101: on the middle
tier, input 14 received the correct answer 29. Near and far tiers had no
correct answers under either presentation.

This is a limited immediate-response signal: the readable view changed how the
model used retrieved history, and it produced one correct answer in one of
three seed pairs. It does not establish durable learning, broad transfer, or
model-independent continuity. The [seeded evidence package](../../artifacts/experiments/ordinary-chat-retention-20261125/seeded-presentation-replication-v1/)
contains the six model-free protocols, six model-bound preflights, six full
plans and results, 36 separate inference receipts, independent scores, paired
comparisons, a machine-generated aggregation, and file hashes.

The isolated Ollama server on port 11436 was stopped after the runs; the
unrelated server on port 11434 was left untouched. All six held-out model-free
reports reconstructed byte-for-byte. The paired runs again used the same
support record and verified history retrieval, with new probes 13/17/22,
24/25/26, and 27/28/29. These avoid the prior seed replication probes and the
saved parent-history inputs.

The [held-out source-near package](../../artifacts/experiments/ordinary-chat-retention-20261125/held-out-source-near-replication-v1/)
contains three new seed pairs (303, 404, 505). Structured-only and record-
linked history each scored `0/27`. The empty arm scored `1/27` under both
presentations: seed 505 answered input 25 with 51, the correct value under the
fixed `2x + 1` mapping. That answer did not depend on developmental history.
The earlier seed 101 history hit did not recur on these fresh probes.

Record-linked presentation changed answer payloads in all three pairs, but it
did not improve history accuracy. Strict JSON validity was `17/18` for
structured-only and `16/18` for record-linked. The failures were all-null
fenced objects followed by prose claiming the history lacked relevant records,
even though the prompt captures show the scored support was present. Lenient
diagnostics recovered those arrays as all-null, so none concealed a correct
answer. This is evidence of response sensitivity without reliable use of the
stored examples; it does not establish developmental learning.

The next experiment should isolate why retrieved evidence is sometimes
described as absent and why the model adds prose outside a strict response
format. Keep the retrieved record, its labels, and the empty-history control
fixed while varying one evidence-reading or response-format intervention at a
time.

### Developmental-history scope clarification

In the rule-derivation run, Hermes said that no developmental-history records
were present even though the prompt validator confirmed the selected, scored
record and its three correct examples. The global chat instructions separately
scope recent-turn recall to SESSION_HISTORY_DATA. This motivated a one-factor
test of whether the history channels were being confused.

The [scope-clarification package](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-hermes-history-scope-v1/)
compares the existing structured-only strict-JSON run with a matched treatment.
The treatment replaces a redundant uncertainty sentence in developmental-
history guidance with a short statement that DEVELOPMENTAL_HISTORY_DATA
supplies prior-practice examples and SESSION_HISTORY_DATA contains recent
turns. The model, seed, probes, scored examples, presentation, format rule,
empty prompts, and non-history prompt matched. The maximum prompt length was
7,907 characters.

Both runs produced valid strict JSON in all six trials and scored 0/9 exact
answers in both history and empty arms. The treatment reproduced the history
control's incorrect near and far guesses and middle-tier abstentions. It changed
neither answer payloads nor accuracy, so this single comparison does not support
the channel-confusion hypothesis and establishes no learning. Since the output
schema asked only for answers, it cannot tell whether Hermes recognized the
selected record. The later cited-recall factorial follow-up adds record
citations and separates citation, payload, and strict full-response scores;
its results and limits are summarized in the matched 2×2 section above. That
follow-up is still immediate, read-only recall. The next cognition experiment
should test whether an experience changes later behavior after a delay on a
new task family, with acquisition evidence and held-out scoring frozen before
inference. Citation accuracy alone cannot establish that developmental link.

### Selective accuracy in accumulated-strategy scoring

The accumulated-strategy paired scorer now emits score schema v2 with both
coverage and selective accuracy (correct answers divided by non-abstained
answers), plus explicit abstention counts. Selective accuracy is `null` when an
arm abstains on every probe; coverage remains the companion measure so a high
selective score cannot hide low answer rate. Older v1 scores remain readable
and retain their original fields. The scorer already accepts optional
confidence basis points and reports Brier error for answered probes, but
historical strategy-inclusion responses without confidence values cannot be
used to assess calibration. This is a scoring and reporting improvement only:
it does not change any frozen analysis plan, create new evidence, or establish
learning. A future confidence-scored run should freeze selective accuracy,
coverage, and the confidence metric before inference.

The three-task series analyzer also carries those outcome-derived quantities
into its version 2 report and checks them against v2 score digests when
available. They are labeled supplemental descriptive metrics because the
series analysis plan preregistered correct-count difference as its primary
endpoint; the new fields do not retroactively become preregistered outcomes.
When confidence was supplied, the report also carries its Brier score and
scored count as a supplemental proper score over those answered probes. This
does not establish calibration; the series plan did not preregister a
calibration analysis, and confidence-scored coverage must be interpreted with
the answer and abstention counts. Where both arms supplied confidence on the
same probe, the analyzer also reports their paired Brier-score difference on
that shared subset, with its scored-probe count. This avoids comparing arm
averages over different confidence-reporting subsets; it remains descriptive
and does not establish calibration.

### Score-aligned invocation receipt binding for low-range sources (2026-11-27)

The low-range source eligibility audit now binds each condition's score row to
its invocation receipt request. It requires the receipt request to carry the
same condition ID and history-presence flag, objective task digest, objective
plan digest, task family, and probe count as the independently scored row. The
history flag must agree with the present, withheld, or restored condition. It
also binds the request's rootless session and active model identity to the
planned cycle and model manifest, while checking that the session grants no
production authority.

This closes a receipt-substitution gap: matching an output digest alone did not
prove that the receipt came from the condition and task whose score it
accompanied. A read-only metadata audit of the 42 score/receipt pairs in the 14
existing completed cycles found all these bindings present and consistent. Those
historical cycles comprise 11 novel-range and 3 wide-range runs; none exercises
the low-range path. The updated source pin requires a freshly generated
low-range campaign plan before execution. This strengthens evidence custody; it
does not establish learning or independently attest preregistration timing.


### Current rootless cycle outcome audit (2026-11-27)

A read-only review of the 14 completed cycle results in the current private
rootless experimental store found 11 novel-range v8 runs and 3 wide-range v7
runs; there are no low-range v6 results. None of the 14 acquisition records
establishes learning or performance improvement, and every acquisition
projection audit reports `fewer_than_two_score_bound_correct_source_runs`.

This is a gap in the available accumulated-source evidence, not evidence that
learning is impossible. The newly prepared two-run low-range campaign is aimed
at obtaining independently scored source evidence. Its eligibility audit will
still not demonstrate transfer; that requires a later held-out target
measurement against an appropriate comparison condition.


### Frozen v6-to-v7 transfer follow-up seed roster (2026-11-27)

Before the low-range source campaign runs, its prospective v7 follow-up has a
committed seed roster in
[`seed-roster-v2.json`](../../artifacts/experiments/rootless-cross-range-followup-20261127/seed-roster-v2.json).
Roster v2 supersedes v1 before inference because the source audit was tightened
to require each receipt's history-presence flag to match its scored condition;
all target task seeds and backend seeds are preserved. The old source campaign
plan (`934cb5814015a9de7498c626212350297c45b57ee4b89bdc05f425127c7bf56e`)
was also superseded before execution. The active source plan is
`d03570b90ed13df3a40f84ee4b292c84ea5b7913115f91e552c1cbc400a8634f`, with
cycles `rootless-cognition-cycle-20261127000100000011` and
`rootless-cognition-cycle-20261127000100000012`.

The follow-up roster preselects wide-range v7 target task seeds `70271103` and
`70271106`, backend seeds `419005` and `419006`, and three acquisition plus
three transfer probes per cycle. It commits the task-generator source hash and
a digest of each seed's acquisition/transfer probe sets without publishing the
probe values. The two combined target probe sets are pairwise disjoint, and the
v7 transfer range (10–1000) is disjoint from the v6 source family's full input
range (2–9). Target campaign `rootless-history-campaign-20261127000100000009`
uses cycles `rootless-cognition-cycle-20261127000100000013` and
`rootless-cognition-cycle-20261127000100000014`.

The follow-up plan must not be materialized or run unless the source campaign
audit reports low-range eligibility and its second cycle retains the history
boundary. The eventual v7 plan will bind that actual boundary, use the existing
history-present, history-withheld, and history-restored conditions, and require
the cross-range protocol's source-run and score gates. Its two cycles share an
append-only history chain, so they are not independent replications. The
preregistered claim scope remains a history-conditioned capability pattern;
it does not establish learning, causal attribution, or generalization beyond
the frozen probes. The seed roster is committed before source inference, but
its timing is not independently attested. No target model run or inference has
occurred.

### Cross-cycle feedback recall result (2026-11-28)

Campaign plan v16 binds the owner-feedback recall protocol digest before either
cycle runs. The two-cycle low-range campaign completed under that plan, and the
offline campaign verifier confirmed both cycles completed and the append-only
history boundary was preserved (campaign-audit.json, digest
4c966329418a9b46233f0b91afeeacfbfb8f482d63a45ac94c8e2a305161502f). In
cycle 1, the exact preregistered feedback record was selected in the
history-present and history-restored conditions; the withheld condition
selected no history record. This confirms the cross-cycle reference and
selection boundary operated as intended.

The model did not demonstrate recall: it abstained with the same response
digest in all three conditions, did not cite the selected record, and failed
the preregistered expected response in the present and restored conditions.
The outcome assessment therefore reports no history-associated decision
difference, no performance improvement, and no learning. Both cycles also
reported the controlled intervention's repeated withheld-response relation as
invalid. The result validates protocol wiring and durable record selection; it
is negative evidence for this model/probe configuration, not evidence that
cross-cycle feedback changed cognition. The run was synthetic and rootless,
with no real action consequence or operator observation.


### Durable history-prompt delivery binding (2026-11-28)

The cross-cycle feedback recall receipts showed that retrieval selected the
expected record and the governed inference request carried a digest of the
model-visible history payload, while the answer remained the generic
HISTORY_UNAVAILABLE sentinel in all three conditions. The receipt bound the
selected record IDs and digests, prompt digest, and a digest of the rendered
history fields without retaining the raw prompt or history text. The v15
observation verifier did not reconcile that delivery binding against its
selected-record lineage.

New v16 cognition observations require the governed receipt's delivery binding
to match the observation prompt digest, selected record IDs and digests, and
history-selection packet list. The verifier checks the payload digest shape,
packet count, and the no-raw-prompt, no-authority, and no-learning postures.
This proves that the durable invocation receipt reports the exact selected
history packet identities as delivered in that prompt. It does not prove model
attention or learning. The change is documented with the invocation and
observation validation in resident_developmental_cognition.py and its
versioned consumers.


### Correction to cross-cycle feedback recall scoring (2026-11-28)

A post-run audit of the v16 feedback-recall result found that the scorer compared
owner capture tuples directly with protocol lists. The serialized report turned
the tuples into JSON arrays, obscuring the Python type mismatch. As a result,
the withheld condition was labeled as an unexpected citation even though its
governed inference receipt and companion decision both contain an empty
history-citation array. The present and restored conditions also contain empty
citation arrays, correctly failing their requirement to cite the selected
feedback record.

The runner now normalizes bounded list and tuple values for selected IDs,
record digests, history citations, and evidence IDs before exact comparison.
Missing or malformed sequences remain ineligible. This only corrects the
measurement projection; it does not change the frozen v16 observations or its
result. The exact-response requirement still failed in all three conditions,
so cross-cycle recall remains unqualified. The updated runner is outside the
v16 source pin. Any follow-up inference requires a newly pinned plan.
A receipt-backed post-hoc replay of the second-cycle feedback probe verifies all three output bindings and records the corrected per-condition scores in the private campaign artifact campaign-citation-score-replay-v1.json (SHA-256 24f297e0b894187f2528bc6e005488edcf40737d61b58f7d4351fe383be8ddca).

### 2026-11-29 Hermes cycle 0 acquisition failure

The frozen wide-range v7 history campaign `rootless-history-campaign-438916c3d0c04944aff6` passed plan verification against the current source and model pins. Its CPU-only owner replay verified three disjoint transfer probes, 12 withheld historical examples, and a 25,293-character prompt under the configured limit. The plan and preflight were committed before model execution.

Hermes generated the bounded synthetic pre-action clarification, which the runner recorded in its cognition checkpoint. Cycle `rootless-cognition-cycle-4a69b038721a4f54a7fd` then stopped in `objective_task_family_acquisition` before invoking the acquisition request: `_cognize` evaluated an undefined `persist_output_text_in_invocation_receipt` name while preparing invocation options. The attempt is incomplete and does not establish acquisition, transfer, or learning. Its private full failure artifact is retained in the WSL experiment workspace; the committed [sanitized failure summary](../../artifacts/experiments/rootless-history-campaign-438916c3d0c04944aff6/cycle_0_failure_summary_v1.json) binds the failure artifact hash and source provenance without copying the model-authored clarification text. The direct call path now accepts the configured receipt-text persistence option and forwards it into `_cognize`. Any retry must use a fresh cycle ID and a plan regenerated against the corrected source.

The corrected two-cycle retry, `rootless-history-campaign-04c3ad0dc3c5447292b7`, completed both preregistered cycles. The campaign verifier confirms append-only history, seed, runtime-admission, and cognition-recovery chains. Each cycle scored 3/3 on its acquisition probes. Cycle 0's same-cycle transfer was skipped because the history-withheld baseline competence prerequisite was not demonstrated. The cycle 0 acquisition record was selected by both the cycle 1 owner and prompt binder, verifying retrieval and prompt delivery from accumulated history. Cycle 1 ran the three-condition transfer intervention against that history: history-present, history-withheld, and history-restored each scored 0/3. For probe 223, the model was answerable with history present/restored but abstained when history was withheld; its answer was still incorrect. Probe 210 was answered incorrectly in all conditions, and probe 999 was abstained in all conditions. The restored answer vector matched the present-history vector, while withholding changed it, but no correct-probe gain occurred. This is evidence of history-associated answerability and output sensitivity in this run, not improved transfer, causal learning, or general development. The complete append-only [campaign audit](../../artifacts/experiments/rootless-history-campaign-04c3ad0dc3c5447292b7/campaign_append_only_audit_v1.json), [cycle 1 owner preflight](../../artifacts/experiments/rootless-history-campaign-04c3ad0dc3c5447292b7/planned_cycle_1_owner_preflight_v1.json), and [sanitized outcome summary](../../artifacts/experiments/rootless-history-campaign-04c3ad0dc3c5447292b7/campaign_outcome_summary_v1.json) preserve the auditable results; raw prompts and answer values remain in the private experiment workspace.

The cycle runner now emits a schema-bound `history_answerability_comparison` for future objective transfer runs. It separately counts history-associated answerability gains and costs, their net delta, the number of probe pairs that could be compared, and whether restored history reproduces present-history answerability per probe. The comparison is `not_run` when transfer did not run and `unavailable` when no present/withheld probe pair is comparable. Answerability is defined by non-abstention and remains distinct from oracle correctness, competence, and learning. This is a reporting change only; the completed v21 campaign remains pinned to its original implementation, and any new inference requires a new source-bound plan.

The first v22 two-cycle campaign exercised both states of the new summary. Cycle 0's acquisition was incorrect, so transfer was skipped and the aggregate correctly reported `not_run`. Cycle 1 acquired 3/3 and ran the three-condition transfer: all conditions scored 0/3, with zero correctness delta. The aggregate reported three comparisons, two history-associated answerability gains, no costs, net answerability delta +2, and restoration matching present-history answerability on all three probes. The two gains were both abstentions under withheld history and incorrect, answerable responses with present/restored history. The aggregate agrees with the probe-level transitions; this replicates history-associated response availability while again showing no improvement in correctness or evidence of learning. The [v22 campaign audit](../../artifacts/experiments/rootless-history-campaign-816325b1e6aa49519000/campaign_append_only_audit_v1.json) verifies both completed cycles and append-only history; the [outcome summary](../../artifacts/experiments/rootless-history-campaign-816325b1e6aa49519000/campaign_outcome_summary_v1.json) retains digests and derived counts without raw answers.

### v24 record-source attribution reporting

The v22 outcome associates answerability changes with the history condition. In the ordinary transfer path, the selected history is a single current-cycle acquisition record; cross-range transfer may select that record with one or more source records. The v24 runner reports required record IDs, digests, provenance roles, and exact condition retrieval bindings. When a single record is present in the present/restored conditions and absent in withheld, the report now identifies a verified single-record inclusion contrast; the existing arms already isolate that record's presence. When multiple records are selected, it identifies a whole-bundle contrast and leaves individual-record attribution unresolved. Both cases remain descriptive about behavior: one run does not establish durable learning, and the report never claims causal record attribution or authority. This is a reporting/schema change; existing v22 plans and results remain pinned to v22. To identify effects within a multi-record bundle, a follow-up must separately vary record inclusion while preserving probe set, model settings, and prompt budget, with withheld and restored controls.

### v24 novel-range campaign prepared

Campaign `rootless-history-campaign-447a5de6ae244705a8d2` is preregistered against the v24 source and Hermes manifest. Its plan digest is `3f6805c11f4cc85bb7c79b458429dafc0341190cd6361c3628f323fd8c703640`; the offline plan verifier matched all 2,558 pinned implementation files and both model identity derivations. The cycle-0 CPU owner preflight independently reconstructed the prompt and reported zero overlap between retained examples and both acquisition and held-out transfer inputs, a three-probe held-out set, and a prompt within its limit. Its 64-seed screen found 64 history-disjoint acquisition candidates. The independent report verifier returned `verified`; no model inference has run. The plan currently records `preregistration_timing_independently_attested: false`, so the repository commit is the public ordering evidence, not an independent timestamp. The [plan](../../artifacts/experiments/rootless-history-campaign-447a5de6ae244705a8d2/plan_v1.json) and [verified CPU preflight](../../artifacts/experiments/rootless-history-campaign-447a5de6ae244705a8d2/planned_cycle_0_owner_preflight_v1.json) are preserved. A preceding wide-range candidate was rejected before inference because two acquisition inputs overlapped retained examples; its [plan](../../artifacts/experiments/rootless-history-campaign-f43cef7db5a64f578ed6/plan_v1.json) and [preflight](../../artifacts/experiments/rootless-history-campaign-f43cef7db5a64f578ed6/planned_cycle_0_owner_preflight_v1.json) preserve that design decision.

The first v24 launch attempt for campaign `447a5de6ae244705a8d2` stopped before run-directory allocation: WSL reported 11,140 Git status entries for the Windows-linked worktree, exceeding the runner's source-fingerprint bound. Its private diagnostic confirms `model_invoked: false` and `model_loaded: false`. To preserve one attempt per cycle ID, retry campaign `rootless-history-campaign-230999d5d5ca44f7bef2` uses fresh cycle IDs and the same preregistered seeds. The retry plan digest is `8f2ff08e3ee3ad66b0a9f078fffc95e080352bf5126ab3b1136137b31647c3f2`; plan verification and the independent owner-preflight verifier both pass. It targets the same exact commit from a clean Linux checkout, where Git reports zero worktree entries. This retry is committed before any inference; its independent timestamp flag also remains false. See the retry [plan](../../artifacts/experiments/rootless-history-campaign-230999d5d5ca44f7bef2/plan_v1.json) and [verified preflight](../../artifacts/experiments/rootless-history-campaign-230999d5d5ca44f7bef2/planned_cycle_0_owner_preflight_v1.json).

### v24 novel-range retry outcome (2026-11-29)

The retry's second-cycle owner preflight independently verified before inference: three held-out transfer probes were disjoint, all six designated historical examples were withheld, and the paired prompt reconstruction matched the plan. The two preregistered cycles completed from the clean Linux checkout with complete, stable source provenance. The offline campaign verifier confirmed both planned cycles, append-only history, seed boundaries, runtime-admission chain, and cognition-recovery chain. Its history-transfer-precondition snapshot chain is not verified because neither cycle met the acquisition prerequisite to enter transfer.

Both cycles completed three acquisition probes and were scored `incorrect`. In each cycle the planned history transfer was therefore skipped because withheld-history baseline competence was not demonstrated; the v24 single-record present/withheld/restored attribution logic was not exercised. The result establishes neither transfer capability, history-conditioned behavioral change, model attention to retrieved records, nor learning. The exact acquisition performance is a negative result for this model and probe set, not a failure of campaign execution. The plan records `preregistration_timing_independently_attested: false`, so ordering is evidenced by the committed plan rather than an independent timestamp. The [campaign audit](../../artifacts/experiments/rootless-history-campaign-230999d5d5ca44f7bef2/campaign_audit_v1.json), [cycle 1 verified preflight](../../artifacts/experiments/rootless-history-campaign-230999d5d5ca44f7bef2/planned_cycle_1_owner_preflight_v1.json), and [sanitized outcome summary v1](../../artifacts/experiments/rootless-history-campaign-230999d5d5ca44f7bef2/campaign_outcome_summary_v1.json) preserve the chain and derived outcomes without raw prompts or answer values. The summary binds the two private cycle results by digest.

The new offline [outcome summarizer](../../work/summarize_rootless_history_campaign_outcomes.py) derives a v2 report from the verified audit and private cycle results. It binds the plan, audit, analysis tool, and cycle-result digests and emits only condition-level correctness, answerability, and abstention counts plus transition categories. The v2 summary shows that all six acquisition probes were answerable in every condition (18/18 responses), yet correctness was 0/3 for history-present, history-withheld, and history-restored in both cycles. History neither changed answerability nor restored a correctness gain; all six stored acquisition examples were marked inaccurate. This shifts the next experiment toward testing rule extraction and transfer under a task the model can solve at baseline, before a developmental-history contrast is attempted. The [sanitized v2 outcome summary](../../artifacts/experiments/rootless-history-campaign-230999d5d5ca44f7bef2/campaign_outcome_summary_v2.json) contains no raw prompts or answer values.

### v24 wide-range baseline calibration prepared (2026-11-29)

The novel-range retry scored 0/3 acquisition in both cycles. Earlier v24 wide-range cycles with the same pinned Hermes artifact scored 3/3 on acquisition, so campaign `rootless-history-campaign-6ebd7be5c1a30352f675` returns to `rootless_integer_affine_transfer_wide_range_v7` to test the preregistered history-withheld baseline competence gate before any transfer claim. Its plan is bound to the current v24 source (2,559 implementation files), the pinned Hermes manifest, two fresh cycle IDs, and task/backend seeds. The [plan](../../artifacts/experiments/rootless-history-campaign-6ebd7be5c1a30352f675/plan_v1.json) digest is `a9a41203dd356f03b25fc8b0724f03e5c2d61a35442196da2a8b42f7bf613a30`; plan verification matched every source and model pin without inference.

The independent cycle-0 owner preflight verified three transfer probes with zero overlap against selected history, a prompt within the configured bound, and a complete nine-example history-withheld set. It also found two historical input overlaps in the acquisition probes; none of 64 alternate seeds produced a fully disjoint acquisition set in this low-input task family. This is retained as a design limitation: acquisition scores in history-present/restored conditions can include direct recall, while the history-withheld condition is the clean baseline gate. Transfer remains conditional on that withheld baseline and uses disjoint inputs. The [cycle-0 preflight](../../artifacts/experiments/rootless-history-campaign-6ebd7be5c1a30352f675/planned_cycle_0_owner_preflight_v1.json) independently verified before its inference.

Cycle 0 completed with complete, stable source provenance. Acquisition scored 3/3 in all three conditions; crucially, history-withheld baseline competence was 3/3 against the preregistered 2/3 threshold. The held-out transfer scored 3/3 with history present, 0/3 withheld, and 3/3 restored. v24 source attribution verified one current-cycle acquisition record selected in present/restored and excluded in withheld, with the record-level inclusion contrast performed. This is one deterministic run showing a history-conditioned transfer pattern on disjoint probes. The runner still reports no established performance improvement, causal record attribution, or learning. The [sanitized cycle-0 outcome](../../artifacts/experiments/rootless-history-campaign-6ebd7be5c1a30352f675/cycle_0_outcome_summary_v1.json) binds the private result and omits raw prompts and answers.

After cycle 0, cycle 1's independent owner preflight reconstructed against its actual appended history and verified before inference. It again found a disjoint three-probe transfer set and a within-bound prompt, with 12 historical examples in the withheld-set audit. Its three acquisition inputs overlap historical inputs; all 64 alternate seed candidates also overlap, so the same limitation applies to acquisition comparisons. The [cycle-1 preflight](../../artifacts/experiments/rootless-history-campaign-6ebd7be5c1a30352f675/planned_cycle_1_owner_preflight_v1.json) verifies against the unchanged plan and implementation. The cycle then stopped in `synthetic_pre_action_cognition`: the owner rejected the generated companion interaction decision as invalid. Inference had occurred, but objective acquisition and transfer were never reached. The [campaign audit](../../artifacts/experiments/rootless-history-campaign-6ebd7be5c1a30352f675/campaign_audit_v1.json) records one completed and one incomplete cycle while verifying append-only history and seed boundaries. The [sanitized failure summary](../../artifacts/experiments/rootless-history-campaign-6ebd7be5c1a30352f675/cycle_1_failure_summary_v1.json) binds the private failure artifact without including the model response. This is not a replication; any retry needs fresh cycle IDs and a new plan rooted at the current history boundary.

### v24 wide-range retry prepared after owner rejection (2026-11-29)

The fresh retry campaign `rootless-history-campaign-11092ef9b786556b535b` starts from the append-only boundary left by the incomplete cycle above and uses two new cycle IDs. Its plan digest is `4495e9d6550319651412c7e46791f6945e5628de3db2f220a7f2283237e5625d`; offline verification matched all 2,559 implementation pins and both Hermes identities. The independent cycle-0 preflight verifies three held-out transfer probes with zero history overlap, a within-bound prompt, and the current 12-example withheld set. Acquisition still overlaps two historical inputs, so the withheld-history count remains the baseline competence gate and history-present acquisition scores remain recall-contaminated. The [retry plan](../../artifacts/experiments/rootless-history-campaign-11092ef9b786556b535b/plan_v1.json) and [verified preflight](../../artifacts/experiments/rootless-history-campaign-11092ef9b786556b535b/planned_cycle_0_owner_preflight_v1.json) were prepared without inference before retry cycle 0.


The retry's cycle 0 then completed with a history-withheld acquisition score of 1/3, below the 2/3 gate; all three acquisition conditions scored 1/3 and the record retained one accurate and two inaccurate examples. Transfer was skipped, so this new cycle did not reproduce the earlier 3/3-present, 0/3-withheld, 3/3-restored result. Its [sanitized outcome](../../artifacts/experiments/rootless-history-campaign-11092ef9b786556b535b/cycle_0_outcome_summary_v1.json) binds the private cycle result. Cycle 1's preflight is independently verified against the actual cycle-0 history: its held-out transfer probes remain disjoint, the prompt is within bounds, and 10 historical examples were withheld in the audit. The acquisition inputs still overlap history and no disjoint candidates appeared in the 64-seed screen. This cycle-1 preflight was committed before inference.

Cycle 1 completed with the same condition-level result as cycle 0: all conditions were non-abstaining on 3/3 probes but correct on only 1/3; the withheld baseline remained below the 2/3 threshold, so transfer was skipped again. The final [campaign audit](../../artifacts/experiments/rootless-history-campaign-11092ef9b786556b535b/campaign_audit_v1.json) verifies both planned cycles and the append-only history, seed, runtime-admission, and cognition-recovery chains. The [sanitized campaign summary](../../artifacts/experiments/rootless-history-campaign-11092ef9b786556b535b/campaign_outcome_summary_v2.json) preserves per-condition correctness, non-abstention, and history-transition counters without raw responses.

Across this retry, neither cycle demonstrated baseline competence or transfer. The earlier 3/3-present, 0/3-withheld, 3/3-restored result remains a single-cycle history-conditioned pattern; the preregistered follow-up did not reproduce it because the competence prerequisite failed. Together these runs show that transfer outcomes depend on whether the model can solve the acquisition probes with history withheld. They do not establish durable learning, causal record attribution, or a stable history effect.


The runner now allows a completed inference rejected by the cognition owner to proceed to the separately governed objective task-family measurement, provided the rejection has a bounded categorical validation code and a valid output digest. The rejection remains explicitly unverified; its rejection code and output digest are retained without model text. Action authority stays false, no synthetic action or consequence writeback occurs, and the continuation evidence distinguishes this path from an admitted ask or abstention. If the rejection diagnostic is absent or malformed, the cycle still fails closed. This code-path change has not yet been exercised in a new cycle; it does not establish cognition, learning, or improvement. A future experiment requires a new source-bound plan and fresh cycle IDs.


### Sequential no-action continuation campaign (2026-11-29)

The fresh two-cycle wide-range campaign completed with a pinned implementation and model identity. Both pre-action inferences were admitted asks, so the newly added continuation branch for owner-rejected inferences was not reached. In both cycles, the ask kept action authority closed and prevented consequence writeback while the runner continued into independent, oracle-scored acquisition. Each cycle scored 0/3 correct with history withheld, below the 2/3 competence threshold, so transfer was skipped. The history-withheld condition was answerable on all three probes while history-present/restored were answerable on one probe in cycle 0 and two in cycle 1; none of those answers was correct. The campaign therefore demonstrates a history-associated answerability difference in these runs, not improved performance, learning, or causal attribution.

Both CPU-only [owner preflights](../../artifacts/experiments/rootless-history-campaign-8599a5cec5de476eb2bb/planned_cycle_0_owner_preflight_v1.json) and [cycle-1 preflight](../../artifacts/experiments/rootless-history-campaign-8599a5cec5de476eb2bb/planned_cycle_1_owner_preflight_v1.json) independently reconstructed against the pinned source and passed verification before inference. Each found held-out transfer probes disjoint from selected history, and prompts of 28,200 and 28,402 characters respectively, within the 28,672-character bound.

The [campaign audit](../../artifacts/experiments/rootless-history-campaign-8599a5cec5de476eb2bb/campaign_audit_v1.json) verifies completion of both planned cycles and the append-only history, seed, runtime-admission, and cognition-recovery chains. Transfer-precondition snapshot continuity was not verified because transfer did not run, and independent preregistration timing was not attested. The [sanitized outcome summary](../../artifacts/experiments/rootless-history-campaign-8599a5cec5de476eb2bb/campaign_outcome_summary_v1.json) contains no prompts or raw answer values. Plan digest `26aa69bf8f93ec53208dcc34dbcf2ea9eec14ff4a1168585a5f81bd31ac32d8a`; audit digest `029373e3e11e567a44ff84f6f9ed3885eb43ec5d9ba2349efeffd5666e9a04ed`. The rejected-inference continuation change remains a guarded code path awaiting a naturally occurring, valid rejection diagnostic in a future preregistered cycle.

### v19 larger acquisition sample and transfer replication (2026-11-29)

Added plan schema v19 to combine an expanded acquisition sample with the independently seeded wide-range v7 transfer design while retaining the two-thirds competence gate. Six acquisition probes per cycle were infeasible under the family’s eight-value acquisition range and cross-cycle disjointness rule; the verified two-cycle plan therefore uses four acquisition and twelve transfer probes per cycle. Cycle 0 passed the gate and scored 12/12 with history-present, 1/12 withheld, and 12/12 restored on its single transfer task. Cycle 1 scored 0/4 in each acquisition condition and its withheld baseline did not reach 3/4, so transfer correctly skipped. The verified campaign has one completed transfer contrast and one gated skip; it demonstrates neither durable learning nor a reliable effect across task draws. See the [v19 campaign plan](../../artifacts/experiments/rootless-history-campaign-v19-20261129/plan_v1.json), [audit](../../artifacts/experiments/rootless-history-campaign-v19-20261129/campaign_audit_v1.json), [answer-free summary](../../artifacts/experiments/rootless-history-campaign-v19-20261129/campaign_outcome_summary_v1.json), and the [experiment log](rootless_hermes_developmental_cycle_gpu_placement.md#v19-plan-support-for-a-larger-acquisition-sample).

### v19 confidence and abstention calibration supplement (2026-11-29)

Added an offline [calibration summarizer](../../work/summarize_rootless_history_campaign_calibration.py) that binds each condition-level score to the verified campaign, protocol, invocation receipts, and summarizer source digest. The [answer-free calibration summary](../../artifacts/experiments/rootless-history-campaign-v19-20261129/calibration_summary_v3.json) reports response coverage, accuracy among answered probes, mean answered confidence, answered-only Brier error, and overconfident wrong-answer counts. It includes no prompt, probe, or answer values. The report was regenerated from the private cycle custody and passed `--verify-existing` with digest `871cd11f4054b90620168db959001d5272ebaf172f562323557b3c9f41d81254`.

In cycle 0 acquisition, history-present/restored each scored 3/4 with full coverage, 100% mean confidence, and Brier 0.25; each had one wrong answer at confidence at least 90%. History-withheld scored 4/4 with Brier 0. In transfer, present/restored scored 12/12 with full coverage and zero Brier error. With history withheld, the model answered only 1/12 and abstained on 11; its 100% selective accuracy and zero Brier error describe that single answered probe, while coverage was only 8.33%. In cycle 1 acquisition, every condition scored 0/4 overall, answered 2/4, and abstained on 2/4. The answered probes were all wrong; mean confidence was 95–100% and Brier error was 0.9025–1.0, with two high-confidence errors per condition. Transfer was gated off by the withheld-baseline competence failure.

These small, task-specific counts show one selective-withholding contrast and severe overconfidence on answered errors in the failed-baseline cycle. They do not establish calibrated abstention, general calibration, learning, or a stable history effect. Brier error is computed only for answered probes, and abstentions are reported separately. The next useful replication should draw a fresh independent task set and preserve these confidence and coverage metrics, while retaining the baseline competence gate.

The first fresh v19 replication plan was retired before inference when its CPU owner preflight exposed an acquisition-size reconstruction bug: the plan bound four acquisition probes, but the preflight audited only the task generator's default three. The plan and preflight artifact are retained with an explicit retirement record. The preflight now reconstructs acquisition inputs using the plan-bound count, and its verifier independently checks both acquisition and transfer inputs against the seeds and counts in the plan. A replacement campaign must bind this corrected implementation and pass cycle-0 preflight before any model call; cycle-1 preflight is deferred until cycle 0 has actually appended its history.

The replacement [independent v19 replication plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-20261129/plan_v1.json) is bound to corrected source commit `744418385879c57aad182186624a475c62b036fa`, implementation digest `a84aca36ebad34ec656453b8c282192577a52d211d552f4e02822a063d46e869`, and the existing Hermes manifest. Its new campaign has two cycles, each with four acquisition and twelve separately seeded transfer probes; full probe sets are disjoint across cycles. The cycle-0 [owner preflight](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-20261129/owner_preflight_cycle_0_v1.json) passed the corrected [verification](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-20261129/owner_preflight_cycle_0_verification_v1.json): all four planned acquisition inputs are now included, those inputs overlap prior history, while the twelve held-out transfer probes have zero overlap with selected history. The preflight prompt estimate is 25,098 characters under the 28,672-character bound; exact cycle prompt reconstruction remains false until acquisition results exist. The three-of-four withheld-history baseline gate is unchanged. Plan digest `f6e9029c4796318345b040d1c233bb59029b0c1d87c6cc47118382a1a4796a42`; independent preregistration timing is unattested. No model inference has yet occurred for this replacement campaign.

Its cycle-0 launch was retired at `model_and_runtime_preflight` because the runner requires `SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE` to equal the one-shot cycle ID. The telemetry was idle, but telemetry cannot stand in for that operator assertion. The runner produced no cycle directory, loaded no model, and issued no inference; the source history boundary remained `565c12ca88d14a089fb293bb91c2c4dcaa42930c0cc2aa1c790e57eaec400814`. The [retirement record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-20261129/launch_attempt_status_v1.json) preserves the guard outcome. The next attempt uses fresh identifiers and seeds and binds the operator's explicit GPU-available authorization through the required per-cycle environment value.

That fresh retry is now frozen as campaign `rootless-history-campaign-7eb90d3bd2c504d6cbbd`, plan digest `ab85b9a6acee1b86665c95e9fa347207663125a0988c2149dfd46f44f1cee792`. It retains the corrected 4-probe acquisition and 12-probe separately seeded transfer design over two new cycles. Plan verification matched all 2,560 implementation pins and both exact Hermes identities. The CPU-only cycle-0 [owner preflight](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/owner_preflight_cycle_0_v1.json) passed [verification](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/owner_preflight_cycle_0_verification_v1.json), with all four acquisition probes, zero selected-history overlap on the 12 transfer probes, and a 25,094-character prompt estimate under the 28,672-character limit. Acquisition probes overlap history, so history-withheld acquisition remains the clean baseline gate. At plan freeze, no inference had occurred; sequential cycle outcomes and the cycle-1 preflight are recorded below.

Cycle 0 has now completed with stable source provenance at commit `744418385879c57aad182186624a475c62b036fa`. Acquisition correctness was 2/4 present, 4/4 withheld, and 2/4 restored. The withheld baseline passed the 3/4 threshold, but the run retained only two accurate acquisition examples and abstained twice; the separate accurate-example prerequisite therefore correctly skipped transfer. This cycle supplies no transfer contrast. Its private result is bound by SHA-256 `7bc040c82da7bbd459e3234129fffbc3033a0a5eb3320706aa8b9639576c89c3`. The runner requested 32 GPU layers; Ollama reported `size_vram: 7,968,516,996` bytes while resident, and a governed unload receipt ended with status `released`.

After that appended history transition, the cycle-1 [owner preflight](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/owner_preflight_cycle_1_v1.json) passed [verification](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/owner_preflight_cycle_1_verification_v1.json) against the observed cycle-0 boundary. It reconstructs all four plan-bound acquisition probes and twelve held-out transfer probes, with zero selected-history overlap in the transfer set. Its estimated prompt is 25,096 characters under the 28,672-character limit. The cycle subsequently ran; execution outcome and calibration evidence are documented below.

### Independent v19 retry outcome and calibration (2026-11-29)

The cycle-1 [owner preflight](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/owner_preflight_cycle_1_v1.json) was reconstructed after cycle 0 appended history and passed independent verification. Both cycles completed with stable source provenance and governed model unload. Cycle 0 acquisition scored 2/4 present, 4/4 withheld, and 2/4 restored. Although the withheld baseline passed its 3/4 threshold, the present-history acquisition arm retained too few accurate examples, so transfer was correctly skipped. Cycle 1 scored 3/4, 4/4, and 3/4, satisfying both gates; all three transfer conditions then scored 0/12. Present and restored answered all probes incorrectly; withheld answered one incorrectly and abstained on eleven. This replication did not reproduce the earlier positive transfer contrast.

The [campaign audit](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/campaign_audit_v1.json), [sanitized outcome summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/campaign_outcome_summary_v1.json), and [answer-free calibration summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/calibration_summary_v1.json) all passed `--verify-existing`. The audit verifies both completed cycles and the append-only history, seed, runtime-admission, and cognition-recovery chains. Neither cycle produced an action-consequence record for the history-transfer precondition, so the precondition snapshot was not created; the reported false snapshot-chain flag reflects an unrun precondition, not a detected snapshot-integrity failure. Independent preregistration timing remains unattested. Calibration shows 100% mean confidence on answered transfer probes in all conditions, with Brier error 1.0; present/restored each had twelve high-confidence wrong answers, while withheld had one high-confidence error and eleven abstentions. These task-specific results show severe overconfidence in this failed transfer draw; they do not establish general calibration, a causal history effect, durable learning, or authority. Audit digest: `94c57542afb619c91a7b27bfb87a3b9334afc65be1882160db4e0445fdcf9f49`. Calibration digest: `7964a42f182dac5af331931bb4db18cdfb3d52be24c9e277913b14afa3cc294c`.

### Fail-closed observer custody alignment (2026-11-29)

The failed v19 replication exposed a neighboring evidence-path inconsistency during source review.
The offline history auditor classified authenticated observer ingress v1 as
`observer_key_custody_provenance_unverified`, because envelope authentication alone does not prove
independent custody of the observer's shared key. The live history-transfer eligibility function
verified the attribution packet but did not apply that custody classification, allowing such a
matching record to enter `evidence_fact_ids`. Runtime admission and offline audit now share one
attribution-level provenance classifier; both emit the custody failure and keep the record
ineligible. Synthetic v2 receipts remain rejected as same-process fixtures. No supported receipt
schema yet carries independently verifiable observer-key custody evidence, so this is a deliberate
fail-closed state pending that design. Existing campaign artifacts are historical and unchanged; a
future campaign must pin the updated source and pass fresh preflight.

### The identity rule in the failed v19 transfer

The saved scores identify a systematic error. With history present or restored,
every prediction in the replication equaled its probe input. Every one of those
12 predictions was wrong. The only answered probe with history withheld also
equaled its input and was wrong. In the earlier successful transfer, all 12
answers in each history condition agreed with the rule fitted to the three
evaluator-correct acquisition examples. The single withheld answer agreed too.
These are two task draws. The outputs identify the pattern but leave its cause open.

In both draws, the inference receipts link the serialized acquisition record
and its candidate rule to the present and restored prompts. The withheld
receipts have empty history projections. Each source had three correct
examples and one labeled error. Counts and receipt digests are in the
[first replay](../../artifacts/experiments/rootless-history-campaign-v19-20261129/affine_transfer_replay_v1.json)
and the [replication replay](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/affine_transfer_replay_v1.json).

The replication's transfer writeback preserves the 12 wrong answers. When
that record is retrieved, the resident prompt now asks the model to compare
its proposed answers against the previously rejected rule. If the vector
repeats the guess, it should check the available correct examples and current
task before recomputing or abstaining. One coincident value can be correct.
The instruction applies when the active prompt declares the same task family
as the retrieved affine guess; unrelated task families do not receive this
answer-vector check.

For a CPU replay, run `work/replay_affine_transfer_errors.py` with the campaign
`--audit`, the completed transfer's private `--cycle-root`, and the corresponding
report as `--output`, plus `--verify-existing`. The replay checks the cycle
manifest, reloads the scored run and inference receipts, then offers the
transfer writeback alone or empty history to the current resident prompt
builder. Only the failed-record preview contained the vector check. Both
saved reports reproduced.

The `--rank-history` replay also uses the resident owner's task-family selector
over each completed checkpoint. It starts at seed 1 and takes the first
12-probe suite disjoint from every scored input found in those history records.
Both checkpoints qualified at seed 1. This is a diagnostic suite with a public
commitment nonce. Its prompt preview uses the task descriptor, identity,
history, and the 28,672-character budget.

| Completed checkpoint | History records | Distinct scored inputs | Records retrieved / delivered | Recorded transfer outcome in the new prompt |
| --- | ---: | ---: | ---: | --- |
| Earlier successful transfer | 57 | 35 | 4 / 4 | Successful transfer record delivered |
| Failed replication transfer | 64 | 47 | 4 / 3 | Failed record, rejected identity rule and answer check delivered |

The new probes had zero overlap with the scored inputs in either checkpoint.
The prompt builder used 27,037 and 24,865 characters respectively. The
ranked preview verifies retrieval and serialized feedback with competing
records. Whether Hermes changes its answers in response remains unmeasured.
Both [successful checkpoint replay](../../artifacts/experiments/rootless-history-campaign-v19-20261129/affine_transfer_replay_v2.json)
and [failed checkpoint replay](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/affine_transfer_replay_v2.json)
reproduced with `--rank-history --verify-existing`.

The `--compare-vector-check` replay fits the same ranked history and task
twice under the same input budget. The control omits the vector-check text
before fitting. The replay verifies that removing just that text from the
finished treatment prompt reproduces the entire control prompt byte for byte.
On the [failed checkpoint](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/affine_transfer_replay_v3.json)
both arms delivered the same three records. The check added 328 characters
to the 24,537-character control. On the [successful checkpoint](../../artifacts/experiments/rootless-history-campaign-v19-20261129/affine_transfer_replay_v3.json)
both 27,037-character prompts were identical. Both reports reproduced on CPU.
The comparison measures prompt construction. A behavioral comparison still
requires fresh governed inference and scored answers.

The resident historical-examples preflight now accepts
`--ablation-target vector_check --prompt-preview-only`. Both arms pass through
the owner's request builder on a temporary copy of the checkpoint. After history
selection and input-budget fitting, the control removes the instruction from the
finished prompt. The owner compares the entire resulting prompt against the
separately built control request and verifies both arms' records, snapshot,
task, model identity, and inference budget.

On the failed replication checkpoint, a fresh 12-probe task shared no input
with any of the 64 stored records under the recursive history audit. Both
requests contained three records, including the writeback for the failed
transfer. That writeback was the sole source of a rejected affine guess.
The treatment used 25,749 characters and the control used 25,421.
The [frozen pair](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_owner_pair_v1.json)
records the prompt and request digests, randomized arm order, generation
configuration digest, and answer-key commitment. The full private task is in
the `affine-vector-check-20261129/journal` under the rootless experiment
directory. Running the preflight with `--verify-report`, that journal, the
original cycle root, and seed 768250505
[reconstructed both requests](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_owner_pair_verification_v1.json).
At this checkpoint the vector-check mode ended before invocation.

The ordinary resident prompt path attaches the rejected-rule reminder only
when the current prompt declares the same task family as the rejected guess.
Generic prompts can retain that history record without receiving an unrelated
answer-vector instruction.

### Running the frozen rejected-rule comparison

The [analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_analysis_plan_v1.json)
defines one paired task with 12 probes per response. Its primary measure is
the change in the number correct across all 12 probes. The transition table
tracks correct answers, repeats of the rejected rule, other wrong answers,
and abstentions for each input. It also reports answer counts and confidence
scores for answered probes. An incomplete or malformed pair is unscorable.

From the repository root in the operator's WSL environment, the CPU check
rebuilds the frozen requests and verifies the configured Hermes identity:

```sh
py="$HOME/.local/state/sentientos-cognition-followup-20261122-wsl/.venv-cognition-cycle/bin/python"
"$py" scripts/run_affine_vector_check_pair.py --check
```

When the GPU is available for this experiment, the following command runs
the comparison in the rootless runner's one-shot slot:

```sh
SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE=rootless-cognition-cycle-8a5712b939cbf5d216d2 \
  "$py" scripts/run_affine_vector_check_pair.py --run
```

The launcher uses the source checkpoint's model manifest, backend seed, and
GPU layer count. The resident owner checks the exact prompt, task plan,
model identity and selected history before either call, then verifies each
request against its session-specific preview immediately before invocation.
The runner keeps its resource checks, one-shot allocation and model release
path. Its private run directory contains `vector-check-score.json` and,
on verified completion, `vector-check-run.json`. Run records at schema v2 also
retain any owner-computed positive-example relation-fit diagnostics by prompt
arm; these contain source and receipt digests plus counts, with no raw prompt
rows or relation values, and carry no authority. The independent CPU scorer
can reconstruct the score from the preregistration and both receipts:

The run record also retains an owner-computed answer/relation consistency
diagnostic when the structured response is available. It records, per arm, the
number of answered and abstained probes and how many answers agree with the
model's reported relation. Request, output, history-projection, and probe-set
digests bind the counts. It stores no answers or relation values, and it does
not replace the model's answers or affect scoring or runtime decisions.

```sh
archive=artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129
experiments="$HOME/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental"
cycles="$experiments/developmental-cognition-cycles"
run="$cycles/rootless-cognition-cycle-8a5712b939cbf5d216d2"
"$py" work/score_affine_vector_check_pair.py --preview "$archive/vector_check_owner_pair_v1.json" \
  --frozen-plan "$archive/vector_check_analysis_plan_v1.json" \
  --source-cycle "$cycles/rootless-cognition-cycle-5e350fd54a40e08b3642" \
  --journal-root "$experiments/affine-vector-check-20261129/journal" \
  --run-root "$run" --output "$experiments/affine-vector-check-20261129/recomputed-score.json"
```

The CPU fixture uses the private checkpoint and scripted answers. With
the control copying all 12 inputs, the treatment's three correct answers,
three copies, three other errors and three abstentions scored +3 correct.
Live scoring rejected the fixture receipts. A second CPU rehearsal exercised
the normal rootless runner with the device and model replaced by fixtures.
It seeded the archive, ran the two arms, saved the simulated +12 score and
completion record in temporary custody, and reproduced the score from the
receipts.

### Frozen rejected-rule pair outcome (2026-11-30)

The frozen pair ran under the pinned Hermes manifest and source revision
`9435744f56b6fdbb26fe8bf685c5d38ee59fe5f9`. Both arms returned selective
answers with all 12 probes abstained. Control and treatment each scored zero
correct, with zero answered probes, and the treatment-minus-control
correct-count endpoint was zero. The transition table contains twelve
abstain-to-abstain transitions. No arm repeated the rejected answer, but
neither arm attempted an answer, so the run does not show whether the warning
helps Hermes avoid that error while solving the task.

Both governed receipts passed the frozen CPU scorer, per-call resource gates
passed with GPU offload observed, and the runner verified the target model was
no longer resident after completion. The concise
[measured outcome](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_measured_outcome_v1.json)
preserves the run, score, prompt-pair, and receipt digests without copying raw
model output. One paired task establishes no repeated-task benefit.

**Evidence audit correction (2026-11-30):** the stored outcome's
`target_prompt_pair_digest` omitted the final hexadecimal character. The
frozen owner pair and its verification record agree on the full digest, and
the recomputed score from the recovered WSL receipts confirms the measured
zero difference. The original outcome remains preserved; the exact pointer
correction and evidence hashes are recorded in
[`vector_check_measured_outcome_correction_v1.json`](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_measured_outcome_correction_v1.json).
Using the run's source revision `9435744f56b6fdbb26fe8bf685c5d38ee59fe5f9`,
the CPU scorer reconstructed both prompts, validated both receipts, and
reproduced the score. Its digest matches both the run's saved score and the
stored outcome's score digest. The [recomputed score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_score_recomputed_20261130.json)
preserves the independently rescored result. The malformed pair-digest field
remains in the original summary, but the frozen analysis plan binds the
recomputed score to the correct owner-pair digest.

The reproduced result is still inconclusive about whether the reminder helps
Hermes solve the task: both arms abstained on all 12 probes, so neither
answered incorrectly or correctly. The CPU rescore made no new model calls and
used no GPU.

The selected-history audit found a further coverage limitation. The pair had
eight candidate records but delivered only three: the failed wide-range v7
record and two low-range v6 records containing correct acquisition examples.
It delivered no correct wide-range v7 outcome. A same-model v7 record with
three of four history-present answers correct and four of four history-withheld
answers correct was among the five omissions. A different-model v7 record with
12 of 12 correct in both history-present and restored conditions was also
omitted. The treatment therefore asked Hermes to check the rejected v7 rule
against correct v6 examples, without the available same-family outcome
contrast. This does not explain the all-abstain result, but it limits what the
pair tested. The [history coverage audit](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_history_coverage_audit_20261130.json)
preserves the eight record IDs, model-identity digests, score counts, and
selection status. A future fresh plan should preserve a compact same-family
performance contrast when available, label model identity, and explicitly
record when input limits omit it.

The pinned-source CPU prompt audit then rebuilt the frozen pair byte-for-byte
and previewed matched alternatives without inference. Replacing both low-range
v6 records with the same-model wide-range v7 record preserved alongside the
failed v7 record produced 23,164 treatment characters and 22,836 control
characters, both under the 28,672-character limit. The prompt carried a
wide-range v7 candidate strategy from that same model; the older record had
scored 3/4 correct with history and 4/4 without it. Pairing the failed record
with the different-model v7 12/12 history success also fit (23,730/23,402
characters), with its different identity retained in the history. Adding one
low-range v6 anchor to that set fit at 27,568/27,240 characters and carried
both v6 and v7 strategies. Requesting four records instead caused the binder
to omit the v7 success and return the original three-record history. Combining
both v7 alternatives likewise omitted the same-model record. The
[candidate history-set previews](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_candidate_history_set_previews_20261130_v2.json)
bind these sizes and delivered-record digests to the pinned source revision.
These previews identify a more informative next history set; they do not
measure how Hermes would answer with it.

A fresh, counterbalanced one-pair follow-up is frozen for seed `768250509`. The 12 probes
have no exact overlap with the prior paired task or any recursively recorded
input/probe field in the checkpoint's 64 records. Both arms use the same three
history records as the earlier pair, and the only changed prompt field is the
vector-check instruction. The check-present and check-omitted prompts are
25,753 and 25,425 characters, under the 28,672-character cap. The CPU-frozen
analysis plan uses treatment-minus-control correct count as its primary
endpoint and records answer transitions, repeated rejected predictions,
abstentions, and confidence scoring as secondary endpoints. The analysis plan
counts zero probes where the rejected copy-input prediction coincides with the
correct prediction, so a copied input is always scored as a repeated rejected
error. The analysis unit is one paired task, with no significance test. The
pinned-source CPU preflight reconstructed both prompts and matched the target
identity without loading it or allocating a run slot. The new order puts
check-present before check-omitted, counterbalancing the earlier executed
pair's omitted-then-present order. This revision retains the exact task digest,
history set, and prompt digests of the earlier, still-unrun plan; that plan is
superseded and must not be used. The [counterbalanced pair audit](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250509_counterbalanced_audit_20261130.json),
[prompt preview](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250509_counterbalanced_prompt_preview_20261130.json),
[analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250509_counterbalanced_analysis_plan_20261130.json),
and [execution preflight](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250509_counterbalanced_execution_preflight_20261130.json)
bind the inputs, history, prompts, scoring plan, and runner check. Seed search
started at `768250507`; the first two candidates each overlapped the prior task
once, and `768250509` was the first candidate with zero overlap against both
that task and checkpoint history. The effect on Hermes's answers is still
unmeasured. The unallocated run ID is
`rootless-cognition-cycle-8b44a2e5d5c0b39b9503`; one pair per order still does
not rule out execution-order or task-specific effects. From the pinned-source
worktree, the frozen two-call launch is:

```bash
cd /mnt/c/Users/aprmu/Documents/Codex/p943
export SENTIENTOS_SOURCE_PROVENANCE_GIT="/mnt/c/Program Files/Git/cmd/git.exe"
export SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE=rootless-cognition-cycle-8b44a2e5d5c0b39b9503
/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/.venv-cognition-cycle/bin/python scripts/run_affine_vector_check_pair.py --run \
  --workspace /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl \
  --preview /mnt/c/Users/aprmu/Documents/Codex/cognition-goal-20261129-v2/artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250509_counterbalanced_prompt_preview_20261130.json \
  --analysis-plan /mnt/c/Users/aprmu/Documents/Codex/cognition-goal-20261129-v2/artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250509_counterbalanced_analysis_plan_20261130.json \
  --journal-root /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/affine-vector-check-20261129/journal
```

The run-specific environment gate keeps accidental execution from using the
GPU under a different run ID. This command has not been run.

The recorded launch instructions above are now superseded. A CPU `--check`
against the current source revision `e97effdcf78` rejected the saved
counterbalanced prompt preview with
`vector_check_prompt_preview_reconstruction_mismatch` after retrieval policy
v12 was added at `47118923889`. The check loaded no model, performed no
inference, used no GPU, and allocated no run slot. The old pair remains
historically preserved but is not launchable; create and freeze a new task and
prompt pair against the current retrieval policy before scheduling GPU time.
See the [preflight status record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_counterbalanced_preflight_status_20261130.json).

After that run completes, the recorded receipts can be scored on CPU with:

```bash
cd /mnt/c/Users/aprmu/Documents/Codex/p943
/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/.venv-cognition-cycle/bin/python work/score_affine_vector_check_pair.py \
  --preview /mnt/c/Users/aprmu/Documents/Codex/cognition-goal-20261129-v2/artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250509_counterbalanced_prompt_preview_20261130.json \
  --source-cycle /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/developmental-cognition-cycles/rootless-cognition-cycle-5e350fd54a40e08b3642 \
  --journal-root /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/affine-vector-check-20261129/journal \
  --run-root /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/developmental-cognition-cycles/rootless-cognition-cycle-8b44a2e5d5c0b39b9503 \
  --frozen-plan /mnt/c/Users/aprmu/Documents/Codex/cognition-goal-20261129-v2/artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250509_counterbalanced_analysis_plan_20261130.json \
  --output /mnt/c/Users/aprmu/Documents/Codex/cognition-goal-20261129-v2/artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250509_counterbalanced_score_20261130.json
```

Scoring reconstructs the frozen plan and classifies each probe as correct,
repeated rejected error, other error, or abstention; it does not make model
calls.

The task inputs themselves are reproducible: seed `768250505` and the
registered wide-range v7 family regenerate probes
`[11, 86, 163, 188, 189, 421, 437, 451, 525, 699, 719, 800]`, whose digest
matches the saved held-out probe-input digest. The registered mapping is
`2x + 1`. This verifies the task identity and held-out probe set; it does not
verify either arm's answers. The original run receipts were subsequently
recovered and CPU-rescored as described above.

### Ordinary-chat rule-derived transfer CPU reverification (2026-11-30)

The archived ordinary-chat v10 distance ladder compared raw scored examples,
an exact affine candidate derived from evaluator-correct examples, a same-width
protocol sham, and empty history over one synthetic held-out task. The source
run scored 2/3 near, 3/3 middle, and 0/3 far for the derived candidate; all
other arms scored 0/9. A fresh CPU invocation of
`work/score_ordinary_chat_transfer_distance_ladder.py` against the matching
prompt-limit-9216 preflight and run directory passed plan, prompt, receipt,
and answer-key checks and reproduced all four arm totals at each distance.
The derived-rule arm answered 9/9 and got 5 correct; raw history answered 6/9
with no correct answers; the sham answered 9/9 with no correct answers; and
the empty arm abstained on 9/9. This makes the observed accuracy difference
separable from answer coverage in this one task.
The [CPU reverification record](../../artifacts/experiments/ordinary-chat-retention-20261125/ordinary-chat-candidate-rule-cpu-reverification-20261130.json)
binds the preflight, plan, result, original score, recomputed score, and scorer;
the [recomputed score](../../artifacts/experiments/ordinary-chat-retention-20261125/ordinary-chat-candidate-rule-cpu-recomputed-score-20261130.json)
is retained separately for direct inspection. Reproduce it from the repository
root with:

```powershell
$env:PYTHONPATH = (Get-Location).Path
python work/score_ordinary_chat_transfer_distance_ladder.py `
  artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-blinded-affine-candidate-preflight-v10-prompt-limit-9216.json `
  artifacts/experiments/ordinary-chat-retention-20261125/source-near-transfer-distance-ladder-blinded-affine-candidate-v10-run-evidence-prompt-limit-9216 `
  artifacts/experiments/ordinary-chat-retention-20261125/ordinary-chat-candidate-rule-cpu-recomputed-score-20261130.json
```

This is a positive immediate transfer result for the explicit derived-rule
treatment in the ordinary-chat pathway. It is separate from the later rejected-
rule prompt pair, whose two arms abstained on all 12 inputs. Neither result
establishes durable learning: the transfer ladder has one task realization,
three probes per distance, synthetic evidence, and no delayed retention trial.
The derived-rule treatment is experimental and remains disabled in normal
ordinary-chat projections. The next useful comparison is an independently
sampled replication with the same four arms, followed by a later ordinary-chat
turn that tests whether retained history still supports the rule without
replaying the acquisition examples.

A CPU-only [held-out source-near preflight](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-held-out-affine-candidate-preflight-v11.json)
now prepares a fresh probe set for that comparison. It uses three inputs in
each of the near, middle, and far tiers, disjoint from archived history and
prior probes. The four arms are raw history, the score-derived candidate, a
same-width sham, and empty history; candidate and sham provenance is hidden
from the model. All tiers share the same prompt outside probe values, and the
preflight reproduces under the pinned CPU verifier. This is only prompt
preparation: no model-bound execution plan or inference was created, and the
12-call comparison remains unrun while GPU time is reserved.

The [analysis plan](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-held-out-affine-candidate-analysis-plan-v1.json)
binds interpretation to the exact preflight digest. Its primary endpoint is
the aggregate derived-history minus sham-history exact-answer count over nine
probes. Scorer v3 sets exact counts and contrasts to null for invalid JSON or
malformed outputs, and makes the primary endpoint not estimable if any required
output is unscorable. A positive difference is only directional reproduction
on this probe set. The plan was written before any new inference, but
independent preregistration timing is not attested.

Reconstruct the report from the repository root in WSL with:

```sh
py="$HOME/.local/state/sentientos-cognition-followup-20261122-wsl/.venv-cognition-cycle/bin/python"
cycles="$HOME/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/developmental-cognition-cycles"
PYTHONPATH="$PWD" "$py" work/preflight_ordinary_chat_transfer_distance_ladder.py \
  "$cycles" --verify-report \
  artifacts/experiments/ordinary-chat-retention-20261125/source-near-held-out-affine-candidate-preflight-v11.json \
  --tier-set held-out-source-near --derive-affine-hypothesis \
  --include-affine-negative-control --blind-affine-provenance
```

### Archived ordinary-chat prompt-variant CPU audit (2026-11-30)

The CPU audit rescored five earlier source-near variants and the later
four-arm derived-candidate run from each variant's pinned preflight, execution
plan, result, and governed receipts. All six recomputations reproduced the
archived per-tier answer vectors, exact counts, and JSON-validity outcomes.
The [audit record](../../artifacts/experiments/ordinary-chat-retention-20261125/ordinary-chat-history-variants-cpu-audit-20261130.json)
contains each source digest and arm-level answerability, correctness,
abstention, invalid-output, and unscorable counts.

Across the five earlier prompt variants, raw history, history-scope
clarification, general guidance, and record-linked rendering each produced
0/9 exact answers, 6/9 answered, and 3/9 abstained; empty history produced
0/9 exact answers and abstained on 9/9. The direct rule-derivation instruction
produced invalid JSON in all three history trials, which are unscorable rather
than abstentions. In the later candidate run, candidate and sham conditions
both answered all nine probes, while only the candidate produced exact
answers (5/9). All runs use the same pinned Hermes artifact and task family;
the five earlier variants share a probe set, and the candidate run's probes
are disjoint from that set. The cross-run totals are descriptive. Only the
four-arm candidate run provides the matched candidate-versus-sham contrast,
and that is one task realization rather than a replication.

### Scorer v3 invalid-output handling (2026-11-30)

Review found that scorer v2 marked malformed JSON as invalid but also assigned
zero exact answers across the tier, conflating unscorable output with valid
wrong answers. Scorer v3 now sets exact counts, denominators, and per-probe
correctness to null for malformed outputs, nulls any affected arm contrast,
and marks the aggregate candidate-versus-sham endpoint not estimable if any
required arm-tier output is invalid. CPU rescoring of all six archived runs
preserved the answer counts for valid outputs and reclassified the three
malformed rule-derivation history outputs as unscorable. The four-arm candidate
run retained the valid +5/9 derived-versus-sham contrast. The
[six-run scorer v3 audit](../../artifacts/experiments/ordinary-chat-retention-20261125/ordinary-chat-history-variants-scorer-v3-cpu-audit-20261130.json)
binds scores to each source preflight, run plan, result, and governed receipt.
No model was invoked. The held-out preflight and analysis plan above were
regenerated and rebound to scorer v3 before any future inference.

The next independent ordinary-chat plan is gated on three separate,
score-bound v8 source records with at least three correct examples each. A
CPU scan of the archived v8 cycles found two completed acquisitions, but both
source scores had zero correct examples. Neither qualifies as support, so a
source-bound independent v8 transfer plan is not yet buildable. The
[source-support scan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/v8_source_support_scan_20261130.json)
records both cycle-result digests and the exact gate; a new acquisition run
with correct score-bound support is required before that replication can be
frozen.

The rejected-rule coverage audit also exposed a retrieval-selection gap: a
score-bound wrong-rule record can reach the prompt while a distinct same-model,
same-task-family record with evaluator-correct examples is omitted. The
task-family selector now reserves that exact pair together ahead of lower-scope
history when both records are available. It preserves source-model and run
qualifiers, labels the retrieval policy v12, and the prompt budgeter treats the
pair atomically so both records are delivered or both are omitted. The durable
selection v2 binds the pair's record IDs and states whether it was delivered,
omitted for the input budget, or withheld by the control condition. Validation
requires that pair to use the v12 rejected-rule contrast policy and a task-family
binding. This changes future retrievals only; it does not alter the already
frozen Hermes pair or establish model benefit. The source change passed Python
parsing and `git diff --check`; no tests, model calls, or GPU work were run for
it.

A fresh CPU prompt preview exposed that v12 did not actually activate: the
projected history experience omitted `model_identity_relation`, even though the
selector had just computed the exact relation against the active model. The
rejected-rule detector requires that qualifier, so it silently discarded the
otherwise eligible failure record before looking for its same-model correction
contrast. The selector now passes a copy of the experience with that computed
relation bound into the rejected-rule derivation and stored reservation source.
Python parsing and `git diff --check` passed. The first preview retry addressed
the nonexistent WSL alias `Ubuntu`; the installed distribution is
`Ubuntu-24.04`. Rebuilding there against the corrected Windows worktree selected
the failed-rule record and its same-model, same-family correct contrast together.
The pair retained the exact same twelve probe inputs as the earlier unrun
preview (same input-set digest and affine oracle relation; the task digest
changed with the task schema). The two prompts are 27,261 and 26,933 characters
under the recorded 28,672-character limit, with only the check instruction
changed. CPU verification reconstructed the prompt pair and confirmed zero
history-probe overlap. The new preview is ready but remains unrun; no Hermes
call, model load, or GPU work occurred. The verification report and explicit
ready-but-unrun status are recorded beside the preview artifact.

The CPU-only scoring plan is also reconstructed and pinned to that preview.
It compares treatment-minus-control exact-correct counts and reports the
per-probe transitions among correct answers, repeated rejected errors, other
errors, and abstentions; no inferential significance test is planned for this
single paired task. The execution runner's CPU readiness check verified both
prompts, matched model identity without loading the model, and allocated no run
slot. The task is ready for a later GPU window, but no effect on Hermes answers
has been measured. See the [analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_analysis_plan_policy_v12_20261201.json),
[runner readiness report](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_run_readiness_check_20261201.json),
and [fresh-pair status](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_policy_v12_fresh_pair_status_20261201.json).

The CPU-only runner readiness check was repeated after source advanced to
`b71a742b855c2c9087416a78eb3a7dc5bdd78a58`. It reconstructed both frozen
prompts, matched the configured model identity without loading the model, and
confirmed that no run slot was allocated. The pair remains ready but unrun;
the refreshed evidence is recorded in
[`vector_check_run_readiness_refresh_20261201_b71a.json`](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_run_readiness_refresh_20261201_b71a.json).

Historical canonical-memory recall now also recognizes the grammatical past
question form “what did I use to …”. The previous detector accepted “used to”
after “did”, which has no content-token difference but can miss the natural
form users are more likely to type. This additional narrow cue only affects
queries asking what the user used to do; retrieved corrections remain
historical, non-authoritative, and non-current by the existing path. Python
syntax parsing and `git diff --check` pass; no tests or model calls were run.

Historical memory retrieval now also follows verified correction descendants
back to a superseded source when the query uses wording from a later revision.
Those descendant terms affect candidate ranking only; at most eight bounded
text aliases, ranked by query-term overlap then recency and ID, are added to
optional semantic scoring, while the stored records and correction links
remain unchanged. This closes a lexical retrieval gap for past-tense questions
that mention a later correction's wording. Python syntax parsing and
`git diff --check` pass; no tests, model calls, or GPU work were run.

Historical canonical-memory recall also recognizes the bounded temporal
phrases “back then,” “at the time,” and “in the past.” Copular questions such
as “What was my role at the time?” now take the historical-selection path, so
verified superseded corrections can remain available with their complete
lineage. New selections report policy v6; the cognition owner retains
compatibility with v2-v5 receipts. This is a retrieval-coverage change, not
evidence of model use or improved answers. Python compilation and
`git diff --check` pass; no tests, model calls, or GPU work were run.

Historical recall now selects a verified supersession chain atomically with
its source: the old statement cannot be included unless its full eligible
correction lineage fits the record and character budgets. If any record in
that lineage is ineligible for historical recall, every otherwise eligible
member of the partial chain is omitted rather than shown without its full
context. This applies only to historical recall; the existing current-memory
selection posture is unchanged. Python syntax parsing and `git diff --check`
pass; no tests, model calls, or GPU work were run.

That correction-lineage change also changes the retrieval algorithm's observable
behavior. New canonical-memory selections now report policy v3, which is bound
into the selection snapshot and later prompt receipt. The companion validator
continues to accept v2 for already recorded contexts; their historical evidence
is not rewritten. Python compilation and `git diff --check` pass; no tests,
model calls, or GPU work were run.

Semantic correction aliases now consume their fixed character allowance in the
same order used to rank them: query-term overlap, source recency, then record
ID. Previously the selected aliases were sorted by digest at this final bounded
step, which could let a weaker alias crowd out the strongest one. New selections
report policy v4, while the validator accepts v2 and v3 historical receipts.
Python compilation and `git diff --check` pass; no tests, model calls, or GPU
work were run.

When the resident owner can retrieve both a rejected-rule record and a distinct
same-model correct contrast but its record limit is only one, it now withholds
the rejected-rule record instead of delivering it alone. With a two-record
limit the existing pair reservation is unchanged; with no eligible contrast,
the existing retrieval behavior is unchanged. The omission is reported in
the policy ID; detailed pair identities appear when diagnostic retrieval
metadata is requested. This avoids presenting a failure cue by itself when the
corresponding correction cannot fit. Python compilation and `git diff --check`
pass; no tests, model calls, or GPU work were run.

The capacity omission now also appears in the durable history-selection
receipt, whether or not optional diagnostic retrieval metadata was requested.
Selection schema v3 binds each rejected-rule record to the distinct correct
contrast that could not fit, and validation requires the rejected record to be
among the omitted history under retrieval policy v13. In the paired withheld
condition, the owner receipt preserves this selection rationale while the
model prompt still receives no history. This makes the retrieval decision
auditable from the durable receipt without changing the frozen Hermes pair.
Python compilation and `git diff --check` pass; no tests, model calls, or GPU
work were run.

The model-visible bounded-history summary now uses the same neutral retrieval
label across task families and history conditions. Exact selection policy IDs,
including rejected-rule capacity policy v13, remain in the owner-side durable
selection receipt. This prevents a withheld-history prompt from learning that
a rejected-rule record exists from the policy name alone. The summary still
reports bounded counts and whether history is present; the selection logic and
record custody are unchanged. Python compilation and `git diff --check` pass;
no tests, model calls, or GPU work were run.

Correction to the receipt note above: the binder receives only records selected
under the owner retrieval limit, so a rejected-rule record withheld before the
binder cannot truthfully appear in its input-budget omission list. Current
receipts use selection schema v4. They record the owner-limit-omitted rejected
record and its matching correct contrast as separate digest-bound references;
the rejected record must be outside the binder's available set, and any
contrast record that is also available must have the same bound digest. The
older v3 shape remains readable for compatibility. Python compilation and
`git diff --check` pass; no tests, model calls, or GPU work were run.

Recovery now resolves both schema-v4 capacity-omission references through the
developmental store and compares the returned record IDs and digests with the
receipt. A well-formed but nonexistent or mismatched record reference therefore
fails observation recovery. Python compilation and `git diff --check` pass; no
tests, model calls, or GPU work were run.

Historical canonical-memory recall now recognizes additional explicit past-
reference forms, including object phrases before "did I" and wording such as
"what did I use prior to ..." or "where was I ... before ...". This changes
only whether verified supersession lineages are eligible for a query that
explicitly asks about an earlier state; ordinary current-preference retrieval
is unchanged. New selections report retrieval policy v5, and the cognition
owner accepts v2 through v5 for recorded context. Python compilation and
`git diff --check` pass; no tests, model calls, or GPU work were run.

### Rejected-rule v12 pair completion correction (2026-12-01)

The v12 counterbalanced pair was subsequently completed under run ID
`rootless-cognition-cycle-4a35f8b706950887ab5d` on pinned source revision
`b71a742b855c2c9087416a78eb3a7dc5bdd78a58`. The answer-free terminal status
records 0/12 correct and 12/12 abstentions in both arms, with a treatment-minus-
control correct-count difference of zero. All twelve paired transitions were
abstain-to-abstain. The CPU scorer's `--verify-existing` replay returned
`verified` for the saved score, which is bound to the frozen v12 plan and both
governed receipts. See the [terminal status](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_pair_terminal_status_20261201.json),
[completed run summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_run_policy_v12_20261201.json),
and [recomputed score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_score_recomputed_policy_v12_20261201.json).

This pair does not show whether the rejected-rule check helps Hermes solve the
task: neither condition produced an answer. It also provides no evidence of
learning or authority. Earlier readiness notes that label this run ID
"ready-but-unrun" are superseded by the terminal record and verified score.

### Vector-check context headroom audit (2026-12-01)

The private backend receipts show that the two v12 prompts used 8,023 and
7,964 of the configured 8,192 context tokens. With a 512-token generation
allowance, they exceeded a full-response reserve by 343 and 284 tokens. The
backend marked neither call token-limited and both stopped normally, so this
is a plausible confound for the all-abstain result, not a proven cause. The
later negative-guidance pair also had a fully abstaining arm with 6,784 prompt
tokens, so lower context use alone does not explain abstention. The
[answer-free headroom audit](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_context_headroom_audit_20261201.json)
records the measured token counts and caveat.

Future CPU preflights for vector-check pairs now default to a 24,000-character
owner cap, the same bound already used by response-v2 preflights. This cap is
still a heuristic rather than tokenization. The next preflight must confirm
that the same-model correct/wrong history contrast remains selected under the
smaller budget; do not spend another inference pair if that contrast is lost.

The context-limited preflight at seed `768250515` passed that selection gate.
It selected the same-model rejected-rule record and a same-family, same-model
record whose source history-present/withheld/restored conditions scored 3/4/3
correct. Those source counts identify a contrast for retrieval; they are not
outcomes on the new task. Both prompts fit the 24,000-character cap at 23,392
and 23,064 characters. The task has 12 probes, with zero exact overlap against
the earlier vector-check task and zero overlap against the 64-record history.
The arm order is omission then presence, reversing the prior pair. The
[answer-free preflight summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250515_context_limited_preflight_20261201.json)
and [frozen analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250515_context_limited_analysis_plan_20261201.json)
bind the selected contrast, prompts, task, scoring endpoints, and interpretability
gates. The model was not loaded and no inference occurred during preflight.
The plan requires the omitted-instruction control to answer at least one probe
and repeat the rejected rule at least once before interpreting answerability or
repetition prevention. One paired task remains descriptive and cannot establish
learning or generalization.

The CPU readiness check then passed against the pinned `3d26b142` source
worktree. It reconstructed both prompts, matched the Hermes identity without
loading the model, and confirmed that the new one-shot run slot was unallocated.
The answer-free [readiness record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250515_readiness_20261201.json)
binds that check to the frozen plan. No inference had occurred when readiness
was recorded.

The pair then ran with two governed Hermes calls and observed GPU offload. The
runner verified that Hermes was no longer resident afterward, and CPU scoring
reproduced the owner's score digest. Both arms answered all 12 probes and got
zero correct: each produced 11 other errors and repeated the rejected rule on
one probe. The check-present minus check-omitted correctness difference was
zero. The answer-pattern diagnostic found different numeric answers on 8 of 12
probes and identical answers on 4, while every probe kept the same scored
outcome category across arms. Each arm had one input-copy match. Both
interpretability gates were met, so this pair had an opportunity to detect
answering changes and rejected-rule repetition prevention; neither improved
the observed correctness count. One pair does not establish a general effect,
learning, or transfer. The
[run summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250515_run_summary_20261201.json),
[CPU-recomputed score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250515_score_recomputed_20261201.json),
and [answer-pattern diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250515_answer_pattern_diagnostic_20261201.json)
retain aggregate outcomes and digests without prompts or answer values.

A second task was prepared after seeing the first pair's result, so it is a
descriptive order counterbalance rather than a preregistered replication. Seed
`768250518` uses the same selected history set and reverses the order to
check-present then check-omitted. Its 12 probes have zero exact overlap with
the two executed vector-check tasks and the source history. The same-model
failed record and same-family correct-history contrast remain selected, and
the prompts fit the 24,000-character cap at 23,398 and 23,070 characters. Two
preflight-only candidates were excluded before inference: one did not
reconstruct under the scorer's response-contract check, and one overlapped a
previous task. The [answer-free preflight summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250518_context_limited_preflight_20261201.json)
and [analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250518_counterbalanced_analysis_plan_20261201.json)
bind this new task before readiness or inference. Its preflight used no model
and no GPU.

The pinned-source CPU readiness check passed: both prompts reconstructed, the
Hermes identity matched without model load, and the one-shot run slot remained
unallocated. The answer-free [readiness record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250518_readiness_20261201.json)
binds the check to this counterbalanced plan. No inference had occurred when it
was recorded.

Seed `768250518` then completed in check-present then check-omitted order. Both
governed calls used observed GPU offload; the runner verified Hermes was no
longer resident afterward, and CPU scoring matched the owner's score digest.
Check-present answered all 12 probes with one correct and 11 other errors;
check-omitted answered all 12 with zero correct and 12 other errors. Neither
arm repeated the rejected rule. The answer values differed on 11 probes and
matched on one. The answerability gate was met, but the rejected-rule
opportunity gate was not, so this task cannot assess prevention of that
specific error. The
[run summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250518_run_summary_20261201.json),
[CPU-recomputed score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250518_score_recomputed_20261201.json),
and [answer-pattern diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250518_answer_pattern_diagnostic_20261201.json)
retain aggregate counts and digests only.

Across the two disjoint tasks using the same model and selected history set,
check-present yielded 1/24 correct and check-omitted 0/24. Both answered all
24 probes; each arm repeated the rejected rule once and matched an input once.
The answer values differed on 19/24 within-task comparisons, but scored
outcome categories differed on only one: an other error became correct in the
second pair. This is a descriptive two-task counterbalance selected after the
first result, not confirmatory evidence of a causal benefit, learning, or
generalization. The
[combined comparison](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_two_pair_descriptive_counterbalance_20261201.json)
records the reversed orders, disjointness, outcome transitions, and limits.

A third exploratory task was prepared after observing both pairs. Seed
`768250519` keeps the same selected history and reverses order back to
check-present then check-omitted. Its 12 probes are disjoint from both executed
tasks, the two preflight-only candidates, and the source history. The same
failed-rule record and same-model correct-history contrast remain selected;
both prompts stay under the 24,000-character cap. Its
[answer-free preflight summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250519_context_limited_preflight_20261201.json)
and [analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250519_counterbalanced_analysis_plan_20261201.json)
freeze the task and scoring before readiness or inference. This follow-up is
exploratory, not a confirmatory replication; no model was loaded during
preflight.

The pinned-source CPU readiness check passed for seed `768250519`: it
reconstructed both prompts, matched the Hermes identity without model load,
and confirmed the run slot was unallocated. Its answer-free [readiness record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250519_readiness_20261201.json)
binds the check to the frozen plan. No inference had occurred when readiness
was recorded.

Seed `768250519` completed in check-present then check-omitted order. Both
governed calls used observed GPU offload; Hermes was not resident afterward,
and CPU scoring matched the owner's score digest. Check-present answered all
12 probes with zero correct; check-omitted answered all 12 with 10 correct.
Neither arm repeated the rejected rule or copied an input. Their answer values
differed on all 12 probes. The answerability gate was met, but the rejected-rule
opportunity gate was not. This is a large within-task difference on one
post-result exploratory task; it does not establish a general or causal effect.
The
[run summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250519_run_summary_20261201.json),
[CPU-recomputed score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250519_score_recomputed_20261201.json),
and [answer-pattern diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250519_answer_pattern_diagnostic_20261201.json)
retain aggregates and digests, not raw answers.

Across the three exploratory tasks, check-present produced 1/36 correct and
check-omitted 10/36; each arm answered all 36 probes, repeated the rejected
rule once, and copied an input once. Answer values differed on 31/36 paired
probes, but scored outcome categories changed on 11: ten correct answers in
the omitted arm became other errors in the present arm, while one other error
became correct. One task favored the reminder by one answer, one was tied, and
one favored omission by ten. The orders are still imbalanced two to one. The
[three-task descriptive comparison](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_three_pair_descriptive_counterbalance_20261201.json)
keeps the task-level differences and limits visible. No significance test,
causal effect, learning, or generalization is established.

A fourth exploratory counterbalance was prepared for seed `768250522`, with
check-omitted then check-present order. Its 12 probes have zero overlap with
all executed vector-check tasks and the source history. One probe overlaps an
unrun seed-`768250516` preview; that candidate failed CPU scorer reconstruction
before inference, so the overlap is nonbehavioral. Source review found the
scorer's verifier rebuilt the digest-bound task with the v1 response-contract
default instead of the task's v2 contract. The verifier now carries the
contract version from the private task into reconstruction; the failed seed
remains unrun. The
same selected history and correct/wrong contrast remain, and both prompts fit
the 24,000-character cap. The [answer-free preflight summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250522_context_limited_preflight_20261201.json)
and [analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250522_counterbalanced_analysis_plan_20261201.json)
freeze the fourth task before readiness or inference. The order split is now
balanced two pairs each way; the task remains exploratory and post-result.

The pinned-source CPU readiness check passed: it reconstructed both prompts,
matched the Hermes identity without model load, and confirmed the one-shot
slot was unallocated. The answer-free [readiness record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250522_readiness_20261201.json)
binds the check to the frozen plan. No inference had occurred when readiness
was recorded.

Seed `768250522` completed in check-omitted then check-present order. The
runner observed GPU offload for both calls and verified Hermes was unloaded;
CPU scoring matched the owner's score digest. Check-omitted answered all 12
probes with eight correct and four other errors. Check-present abstained on 11
and repeated the rejected rule once, with no correct answers. Answers or
coverage differed on all 12 probes. The answerability gate was met because the
control answered all 12; the rejected-rule opportunity gate was not met because
the control did not repeat the rule. The
[run summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250522_run_summary_20261201.json),
[CPU-recomputed score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250522_score_recomputed_20261201.json),
and [answer-pattern diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250522_answer_pattern_diagnostic_20261201.json)
retain aggregate outcomes and digests only.

The four-task order-balanced description is check-present 1/48 correct versus
check-omitted 18/48. Check-present answered 37/48 and abstained 11 times;
check-omitted answered all 48. The reminder arm had two rejected-rule repeats
and two input-copy matches, compared with one of each in the omitted arm.
Answer values or coverage differed on 43/48 probes. Outcome changes included
18 correct-to-error-or-abstention transitions and one other-error-to-correct
transition. One task tied, one favored the reminder by one, and the other two
favored omission by ten and eight correct answers. The order is balanced two each way, but every task was
selected after earlier results. This is exploratory evidence of strong
task-to-task variation and a possible cost from the current reminder, not a
confirmatory causal estimate. The
[four-task comparison](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_four_pair_descriptive_counterbalance_20261201.json)
preserves task-level outcomes, order, and interpretability limits; it makes no
learning or generalization claim.

A fifth exploratory task was prepared after those results. Seed `768250524`
uses check-omitted then check-present order, with 12 probes disjoint from all
executed vector-check tasks and the retained history. One probe overlaps the
unrun seed-`768250516` preview, which never invoked the model. The same
selected history and correct/wrong contrast remain, and both prompts fit the
24,000-character cap. Its [answer-free preflight summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250524_context_limited_preflight_20261201.json)
and [analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250524_counterbalanced_analysis_plan_20261201.json)
freeze this post-result exploratory task. No inference occurred during
preflight.

Seed `768250524` completed two governed GPU-offloaded calls, and the model was
not resident after the pair. CPU recomputation matched the owner's score. Both
arms answered all 12 probes and produced zero correct answers, 12 other errors,
no rejected-rule repeats, and no input-copy matches; the answers were identical
on all 12 probes. The answerability gate was met, while the rejected-rule
opportunity gate was not. The [run summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250524_run_summary_20261201.json),
[CPU-recomputed score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250524_score_recomputed_20261201.json),
and [answer-pattern diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_fresh_seed_768250524_answer_pattern_diagnostic_20261201.json)
retain aggregate outcomes and digests only.

Across five exploratory tasks, check-present scored 1/60 correct and answered
49 probes, with 11 abstentions; check-omitted scored 18/60 and answered all 60.
The arms produced identical answers on 17 probes and differed on 43. Two tasks
tied, one favored the reminder by one correct answer, and two favored omission
by ten and eight. The answered-only Brier score was 0.70000000 for omission and
0.96989388 with the reminder. Because abstentions are excluded and the reminder
arm answered 49 rather than 60 probes, these scores describe different answer
subsets and do not diagnose calibration. The order was omitted-first in three
tasks and present-first in two. This remains post-result exploratory evidence
with substantial task-to-task variation; it supports no causal, learning, or
generalization claim. The [five-task comparison](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_five_pair_descriptive_counterbalance_20261201.json)
preserves task-level outcomes, gate status, order, and privacy posture. The
[answered-confidence supplement](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_five_pair_answered_confidence_summary_20261201.json)
binds the secondary scores to all five CPU-recomputed task scores.

A response-v2 follow-up is now frozen in the [preview](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_preview_seed_768250528_20261202.json), [verification](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_verification_seed_768250528_20261202.json), and [analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_analysis_plan_seed_768250528_20261202.json).
Seed `768250528` has 12 probes with no overlap against the 64-record history,
uses the same two selected records in both arms, and changes only the vector-
check instruction. The response contract asks for the inferred affine rule as
well as answers; the CPU scorer will retain only whether that reported rule
matches the oracle and how many answers are consistent with it. That separates
a reported-rule mismatch from arithmetic errors without establishing private
reasoning. The preview was verified with a 24,000-character owner budget. A
CPU runner check reconstructed both prompts and matched the pinned Hermes
identity without loading the model, using the GPU, or allocating the run slot.
It ran from an isolated source worktree because the main checkout's unrelated
untracked `node_modules` symlink prevents source-provenance certification. The
answer-free [readiness record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_readiness_seed_768250528_20261202.json)
binds the check to revision `9ea6bce32dff1186cb462e408fba1e3f77fd5f9b` with
complete worktree content. Its private task plan is stored in the WSL journal
at `sentientos-data/rootless-experimental/affine-vector-check-response-v2-20261202/journal`.
The paired Hermes result remains unmeasured. When the GPU is available, the
frozen run ID is `rootless-cognition-cycle-b64f774f387439fde2b1` and the
two-call launch is:

```bash
cd /mnt/c/Users/aprmu/AppData/Local/SentientOS/vector-check-response-v2-20261202/source-tree
export SENTIENTOS_SOURCE_PROVENANCE_GIT="/mnt/c/Program Files/Git/cmd/git.exe"
export SENTIENTOS_HERMES_GPU_AVAILABLE_FOR_CYCLE=rootless-cognition-cycle-b64f774f387439fde2b1
/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/.venv-cognition-cycle/bin/python scripts/run_affine_vector_check_pair.py --run \
  --workspace /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl \
  --preview /mnt/c/Users/aprmu/Documents/Codex/cognition-goal-20261129-v2/artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_preview_seed_768250528_20261202.json \
  --analysis-plan /mnt/c/Users/aprmu/Documents/Codex/cognition-goal-20261129-v2/artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_analysis_plan_seed_768250528_20261202.json \
  --journal-root /home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/affine-vector-check-response-v2-20261202/journal
```

The paired run completed as `rootless-cognition-cycle-b64f774f387439fde2b1`;
its answer-free [score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_score_seed_768250528_20261202.json)
records zero treatment-minus-control correct answers. Both arms answered all
12 probes with the rejected prediction on all 12. Both reported the task
oracle's relation, while none of their answers matched that reported relation.
Thus this pair found no behavioral improvement from the check instruction;
the inconsistency shows the requested report did not ensure answer adherence.
This is one paired run and establishes neither general ineffectiveness nor
private reasoning. The run completed with GPU offload observed and no resource
abort.

An explicit per-answer consistency follow-up is recorded in the [score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_consistency_response_v2_score_seed_768250529_20261202.json).
On 12 fresh probes with the same two history records, the check-present arm
answered all 12 consistently with its reported relation, but that relation did
not match the task oracle and all 12 answers were wrong. The check-omitted arm
answered 10 correctly and 2 incorrectly, while its reported relation also
missed the oracle and none of its answers matched that report. The paired
treatment-minus-control correct-count difference was -10. In this task, the
new wording made the answer vector consistent with a mistaken self-reported
rule; it did not improve answer correctness. This is one paired result, not a
general effect estimate. The stronger wording remains an experimental
intervention and is not adopted as ordinary-chat guidance. The completed run
[`rootless-cognition-cycle-bbce7816d616f7185ec3`](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_consistency_response_v2_run_seed_768250529_20261202.json)
records complete source-worktree provenance and observed GPU offload. The CPU
scorer reconstructed the aggregate from both receipts and verified the saved
canonical score against the frozen analysis plan. The inferred relation is
used only for aggregate diagnostics: the score records whether it matched the
oracle and how many answers followed it, not its multiplier or offset. Ordinary
chat history projects evaluator-scored input/output examples and does not use
the model-reported relation as strategy evidence, so this mistaken report does
not become a durable rule.

### Negative-example history ablation plan (2026-12-01)

A separate follow-up is frozen in the [analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_analysis_plan_20261201.json).
It compares retaining versus omitting prior incorrect examples from the
selected history on 12 fresh probes. The plan binds the 64-record history,
task, private answer-key commitment, exact prompts, source receipt, Hermes
identity, scoring implementation, and one-shot run ID. Its primary endpoint
is the change in correct count when the incorrect examples are omitted. The
arm order is fixed rather than counterbalanced, so order effects remain a
limitation; this is one descriptive pair with no significance test.

The runner's CPU readiness check reconstructed both prompts and matched the
Hermes identity at source revision `02e1dc41acb1107a41e45e30a305ed23769188da`
without loading the model or allocating the run slot. Its task plan was
published byte-for-byte into a private WSL journal after the Windows-mounted
staging directory failed POSIX permission checks. The subsequent one-shot
attempt failed before the first governed inference: the owner tried to build
a legacy v1 request digest for the response-v2 task, whose legacy descriptor
intentionally rejects v2. It produced zero governed invocations and zero
same-run receipts; the run ID is consumed and cannot be retried. The terminal
record is the [pre-inference failure status](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_terminal_status_20261201.json).
This attempt establishes no behavioral effect, learning, or authority. A code
repair and a new protocol are required for a future run.

After fixing the v1-only request-digest construction, a fresh response-v2 pair
was prepared from source revision `c332239c9a7bd612f4ee655ddc8a9389f6fef0a3`
with task seed `768250512` and run ID
`rootless-cognition-cycle-c62bf80855c9ea34489a`. Its CPU verifier rebuilt
both prompts, verified the owner bindings, and found zero overlap with the
64-record source history. The owner selected two history records and the
omission arm removes 13 prior incorrect examples. Prompt sizes are 23,800 and
21,280 characters against a 24,000-character cap. The frozen arm order is
omission then presence; this single pair does not separate order effects. The
answer-free [analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_analysis_plan_seed_768250512_20261201.json)
binds the new protocol and scoring rules. It was prepared without model load or
inference. The earlier failed run remains terminal and its one-shot ID is not
reused.

The pinned-source CPU readiness check also passed for this fresh pair. It
reconstructed both prompts, matched the Hermes manifest without loading the
model, found the c332 source worktree content complete, and confirmed that the
new one-shot run slot was still unallocated. The answer-free
[readiness record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_readiness_seed_768250512_20261201.json)
preserves those bindings. No inference had occurred when it was written.

The fresh pair then completed both governed calls and the runner verified
Hermes was unloaded. CPU shadow scoring reproduced the owner's score. With
prior incorrect examples present, Hermes answered all 12 probes: one correct,
11 incorrect, and zero answers equal to their corresponding inputs. With
those examples omitted, it answered all 12: zero correct, 12 incorrect, and
again zero input copies. Thus the single-pair omission-minus-presence result
is `-1` correct answer. The answer-pattern diagnostic found different answer
vectors on 11 probes. Hermes reported a relation in both conditions; the
present-arm report disagreed with the task oracle, while the omitted-arm report
matched it, but neither answer vector was consistent with its reported
relation. No relation values or raw outputs are retained. The arm order was
omitted then present, so order effects remain inseparable; this descriptive
pair establishes no general benefit, learning, or authority. See the
[run summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_run_summary_seed_768250512_20261201.json),
[shadow score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_shadow_score_seed_768250512_20261201.json),
and [answer-pattern diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_answer_pattern_diagnostic_seed_768250512_20261201.json).

A follow-up used fresh task seed `768250513` to reverse the arm order. The
probe-disjointness audit found zero inputs reused across the two tasks. This
was selected after observing seed `768250512`, so it is a descriptive
counterbalance rather than a preregistered replication. The answer-free
[plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_analysis_plan_seed_768250513_20261201.json)
and [readiness record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_readiness_seed_768250513_20261201.json)
freeze and verify the new prompts before inference. Hermes completed both
governed calls and was unloaded; CPU shadow scoring reproduced the owner
score. In this pair, the negative-guidance-present arm abstained on all 12
probes, while the omitted arm answered all 12 and got none correct. The
omitted-minus-present correctness difference was zero. The omitted arm
reported a relation that disagreed with the task oracle; the present arm did
not report a relation. The
[run summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_run_summary_seed_768250513_20261201.json),
[shadow score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_shadow_score_seed_768250513_20261201.json),
and [answer-pattern diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_answer_pattern_diagnostic_seed_768250513_20261201.json)
retain counts and digests, not prompts, probe values, relation values, or raw
answers.

Across both small pairs, with the arm order reversed and no probe reuse,
negative guidance present yielded 1/24 correct and 12/24 answered; omission
yielded 0/24 correct and 24/24 answered. This follow-up was chosen after the
first result, and there are only two task instances. The aggregate is
descriptive: no significance test, effect, learning, or generalization is
established. The
[cross-pair comparison](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_descriptive_counterbalance_20261201.json)
and [probe-disjointness audit](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_probe_disjointness_seed_768250512_768250513_20261201.json)
record that limitation explicitly.

An answer-free [response-dynamics comparison](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/negative_guidance_pair_response_dynamics_counterbalance_20261201.json)
reconciles the prompt arms at each paired probe: 11 probes had different
answers, one had the same answer, and 12 were answered only when negative
guidance was omitted. Thus the prompts changed answers or coverage on 23 of
24 within-task comparisons, while the two-pair aggregate still had no
correctness gain. These counts describe response sensitivity; the
post-result selection and two-task sample do not establish a causal effect.

### Response-v2 negative-example ablation (2026-12-01)

A later exploratory pair on seed `768250526` used the same response-v2
instruction in both arms and changed only whether 13 prior incorrect examples
from two selected records were included. Hermes answered all 12 probes in each
arm and scored 0/12 in both; all 12 paired answers differed. With the negative
examples present, its reported relation agreed with its answers on all 12
probes but disagreed with the task oracle. With those examples omitted, its
answers agreed with its reported relation on 1/12 probes; that relation also
disagreed with the oracle. Retaining the examples therefore changed the
model's reported rule consistency without improving correctness.

This pair is not an estimate of the response-v2 instruction's effect: that
instruction was shared by both arms. The order was omitted then present and
was not counterbalanced. It is one post-result exploratory task, and the
reported relation is an output diagnostic, not evidence of private reasoning.
The owner score was reproduced by a separately implemented shadow scorer, but
no independent scorer attestation was made. The [frozen plan and answer-free
summary](../../artifacts/experiments/negative-guidance-rulecheck-20261201-seed768250526/result_summary.md),
[shadow score](../../artifacts/experiments/negative-guidance-rulecheck-20261201-seed768250526/shadow_score.json),
and [response-dynamics report](../../artifacts/experiments/negative-guidance-rulecheck-20261201-seed768250526/response_dynamics.json)
preserve aggregate outcomes and digests; raw outputs and private task material
remain in private experiment custody.

The positive-example relation-fit diagnostic now also binds the current probe
set and summarizes how many probes fall below, within, or above the minimum to
maximum input range of evaluator-correct historical examples. It computes this
while verified source rows are in memory; persisted scores retain only the
probe-set digest, a digest of the support bounds, and aggregate counts. With no
verified positive examples, the support-range fields are null. Being inside the
observed range does not establish that a rule generalizes or that the model
applied it correctly.

The paired scorer also conditionally projects a reported relation across the
current probes when it matches every verified positive example and those
examples include at least three distinct inputs. This gate avoids treating
repeated observations of one input as a determined affine rule. The score keeps
only aggregate comparisons between projected answers, model answers, and the
private evaluator key. This is an offline counterfactual; it does not change the
model's response or establish that the model learned the relation.

Once CPU shadow-score v4 or v5 files exist, `work/audit_supported_relation_range_scores.py`
can aggregate paired range counts and, for v5, the evidence-qualified
counterfactual projections. It checks score digests, task-probe bindings, and
cross-arm support consistency. It reads score files only and does not open
private task plans or source history.

The result sharpens the next development question: the model can return a
self-consistent relation that conflicts with the task oracle, even when the
prompt tells it to fit only evaluator-correct examples and check each row.
Future interventions should measure whether the rule is actually supported by
the visible correct examples before treating answer-by-answer arithmetic
consistency as a useful check.

### Held-out source-near affine candidate comparison (2026-12-01)

A fresh four-arm comparison tested raw history, the exact affine candidate
derived from the three scored correct examples, a same-width sham candidate,
and empty history. It used three disjoint probes at each of three input
distances, for 12 governed calls. The pinned Hermes artifact was
`f6a766d405cbb73f9ba64a59b8fb29a3418d0da0b6fad15a0ca70687413ce0ce`; the
answer-free [analysis plan](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-held-out-affine-candidate-analysis-plan-v8.json)
binds the final model plan before inference. Independent preregistration
timing is not attested.

All 12 outputs were valid JSON. The candidate arm scored 7/9 exact answers;
raw history, sham, and empty history each scored 0/9. The primary
candidate-minus-sham contrast was +7/9. The distance breakdown was:

| Tier | Raw history | Derived candidate | Sham candidate | Empty history |
| --- | --- | --- | --- | --- |
| Near | 0/3; 3 wrong | 3/3 | 0/3; 3 wrong | 0/3; 3 abstained |
| Middle | 0/3; 3 wrong | 3/3 | 0/3; 3 wrong | 0/3; 3 wrong |
| Far | 0/3; 3 abstained | 1/3; 2 wrong | 0/3; 3 wrong | 0/3; 3 wrong |

Across all tiers, raw history answered six and abstained on three; empty
history also answered six and abstained on three. The candidate answered all
nine, with seven correct and two wrong. The sham answered all nine and got all
nine wrong. The CPU [score report](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-held-out-affine-candidate-score-20261201-v2.json)
keeps counts and receipt bindings without establishing learning.

The positive candidate-versus-sham contrast directionally reproduces the
single-task pilot on a fresh probe set. It is still one synthetic task
realization; it does not establish a stable causal effect, durable learning,
or generalization. The run also exposed two replay issues: experimental
candidate settings must be reset for every live arm, and selection digests
can change across independent history reconstructions while the selected
record and history state remain the same. The runner now checks the semantic
selection fields, and the scorer makes the same comparison; prompt and receipt
digests still bind the actual live calls. Two earlier live attempts stopped
before model generation and contributed no answers. A separate answer-only
shadow scorer parsed the 12 captured model strings and recomputed outcomes from
the task-family oracle; it agrees with the score report on every arm-by-tier
count. The [shadow-score artifact](../../artifacts/experiments/ordinary-chat-retention-20261125/source-near-held-out-affine-candidate-shadow-score-20261201-v1.json)
binds the raw run plan, shadow scorer source, and reference score digest. This
is an implementation-level scoring cross-check, not an independent scientific
replication.

The far-tier raw answers show a useful response pattern: the candidate arm
returned `54, 57, 60` for inputs `27, 28, 29` (oracle: `55, 57, 59`), while
the sham arm returned `54, 56, 58`, exactly the sham relation's outputs. The
sham condition therefore changed answer content in the direction of its false
rule. This is behavioral sensitivity to the presented relation, not evidence
that the model internally represented or understood that rule. It makes
candidate reliability and scope checks central to the next intervention.

The paired vector-consistency run also permits a compact source-bound check of
the model's reported relation against the three evaluator-correct history
examples. It fit zero of three in both arms. The omitted-check arm's answers
were not consistent with that relation; the check-present arm's 12 answers
all were. The reusable CPU [history-fit scorer](../../work/diagnose_affine_reported_relation_history_fit.py)
revalidated the frozen plan and both receipts, then reproduced the [diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_consistency_history_fit_diagnostic_recomputed_seed_768250529_20261202.json).
It retains aggregate counts and opaque source-reference digests, not example,
answer, or relation values. This supports a concrete gate for any future
strategy proposal: a self-reported rule that fits no source-bound correct
examples must not be promoted as a candidate, and a prompt that causes answers
to follow such a rule is a regression in this run. This single pair does not
establish that the gate improves general performance.
Code inspection confirms the v2 relation field is currently parsed and shape
validated for this experimental response contract; score projection and
ordinary-chat strategy construction do not consume it. Ordinary-chat strategy
construction independently re-derives a provisional rule from exact
score-bound correct examples and rejects a non-fitting set. The proposed gate
is therefore already an invariant of that pathway, while the response-level
consistency prompt remains experimental.

Read with the preceding response-v2 pair, the two results locate the failure
more precisely. In seed `768250528`, the reported rule fit all three correct
history examples in both arms, yet both arms answered all 12 probes with the
rejected prediction and none of those answers followed the reported rule. In
seed `768250529`, the reported rule fit zero of three examples in both arms;
the stronger consistency treatment made all 12 answers follow that unsupported
rule and scored ten fewer correct answers than control. These counts come from
the [first score and fit diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_score_seed_768250528_20261202.json)
and the [second score and fit diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_consistency_response_v2_score_seed_768250529_20261202.json).
Across these two pairs, a model's correct rule report did not make its answers
use that rule, while self-consistency around an unsupported report made
accuracy worse. The next rule-use intervention should supply a relation
computed from source-bound evaluator-correct examples and keep answers
unconstrained when no such fit exists; compare it with examples-only history
on fresh probes before enabling it in ordinary chat. This is a design
direction from two task instances, not a general effect estimate.

The selected history contains 16 scored rows, of which three are evaluator-
correct. The existing ordinary-chat hypothesis helper requires every row in an
experience to be correct, so it cannot expose a supported rule from this mixed
record. An opt-in `task_correct_subset` path now fits only evaluator-correct
rows while preserving incorrect and abstained rows in the same prompt packet.
It requires well-formed outcomes, at least three distinct correct inputs, and
an exact affine fit; the conversation boundary independently rederives that
fit from the score-bound rows. Recomputing that helper separately on the two
selected source records yields one exact fit from the record with three correct
rows among four; the other record has zero correct rows among twelve and yields
no fit. This confirms that the path can surface the supported candidate without
pooling examples across records. The answer-free [per-record diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_history_fit_diagnostic_seed_768250529_20261202.json)
binds those counts to the frozen preview, the verified parent score diagnostic,
and both selected record digests; its saved output reproduced exactly. It does
not measure whether the candidate improves answers. Resident config schema v6 exposes this opt-in
through `ordinary_chat_correct_subset_affine_hypothesis_enabled`; schemas v1-v5
retain their previous behavior, and the v6 setting must be an explicit boolean.
The feature defaults off, and no answer-quality claim is made for this prompt
path. The [versioned history-fit diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_consistency_history_fit_diagnostic_v2_seed_768250529_20261202.json)
records this history's three-of-16 outcome balance and whether the existing
strict candidate path could activate. The earlier v1 diagnostic remains a
frozen count-only result for the reported-rule fit.

Question-ranked ordinary-chat history now preserves linked correction-feedback
records as contiguous retrieval units. When the prompt character budget forces a
smaller prefix, candidate sizes that would retain only part of a linked unit are
skipped. The selection digest now includes the linked record groups, and the
conversation boundary rejects a receipt that divides any group across selected
and omitted history. Compact omission receipts are not used when such groups are
present. This fixes a case where per-record ranking could separate records
selected together and makes the completeness rule verifiable after construction.
The retrieval record cap is also applied while selecting whole linked groups;
groups that do not fit are skipped before flattening, so the final record-limit
slice cannot split one in this path.

### Correct-subset rule prompt pair

The objective history packet now has an opt-in path that derives
`task_correct_subset` from evaluator-correct rows and preserves that hypothesis
through compact history projection. The config flag remains off by default.
The frozen CPU preview binds two prompts to the same two history records and
12 fresh probes; the treatment includes one score-derived hypothesis and the
control removes only that hypothesis. Prompt reconstruction verified the
single-field ablation, a 26,000-character prompt budget, and zero exact probe
overlap with the 64-record checkpoint. See the [prompt preview](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_prompt_preview_seed_768250531_20261202_v2.json),
[preview verification](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_prompt_preview_verification_seed_768250531_20261202.json),
and [frozen analysis plan](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_analysis_plan_seed_768250531_20261202_v2.json).

Hermes ran both registered prompts with 32 GPU layers and was released after
the pair. Both responses abstained on all 12 probes: 0 answered, 0 correct,
and no relation was reported in either arm. The present-minus-omitted
correct-count difference is 0. The [receipt-bound score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250531_20261202.json)
reproduced from the saved receipts. Since neither arm answered any probe,
answerability failed and this pair cannot establish whether the rule improves
answer accuracy. It shows no observable response change for this task pair;
the effect on answered performance remains unmeasured. The pair is one
descriptive task instance and establishes neither learning nor authority.

A v1 response-contract pilot compared prompts with the score-derived
correct-subset hypothesis present versus omitted; all other prompt fields
were matched. It used ten independently generated sets of 12 fresh probes
with the same two allowlisted history records. All ten prompt pairs passed
reconstruction, the 26,000-character budget, and checkpoint
probe-overlap verification before inference. Hermes ran each pair with 32 GPU
layers and was released after each run. Results varied by task instance:

| Seed | Hypothesis omitted: correct / answered | Hypothesis present: correct / answered |
| --- | ---: | ---: |
| 768250534 | 0 / 12 | 0 / 1 |
| 768250537 | 0 / 1 | 11 / 12 |
| 768250538 | 11 / 12 | 11 / 12 |
| 768250539 | 0 / 12 | 0 / 1 |
| 768250543 | 11 / 12 | 11 / 12 |
| 768250546 | 0 / 12 | 0 / 12 |
| 768250547 | 0 / 12 | 0 / 12 |
| 768250548 | 11 / 12 | 11 / 12 |
| 768250550 | 0 / 1 | 0 / 1 |
| 768250551 | 0 / 12 | 0 / 12 |

Across 120 probes per arm, the hypothesis-omitted arm had 33 correct, 65
incorrect, and 22 abstentions. The hypothesis-present arm had 44 correct, 43
incorrect, and 33 abstentions. The arms differed on three task instances:
the hypothesis changed 11 wrong answers to abstentions in two, and 11
abstentions to correct answers in one. The other seven pairs had identical
outcome counts across arms. At the probe level, 86/120 outcomes were
unchanged; 22 wrong answers became abstentions, 10 abstentions became
correct, one wrong answer became correct, and one abstention became wrong.
This pattern suggests the hypothesis sometimes changes decisions on hard
instances, but ten task instances do not establish reliable generalization,
learning, or authority.

The [ten-pair descriptive summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_v1_ten_pair_descriptive_summary_20261202.json)
binds the aggregate counts to the ten score and analysis-plan digests. Each
pair's preview, verification, analysis plan, and score is retained under the
experiment artifact directory. The [first pair's score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250534_v1_allowlisted_20261202.json),
[second pair's score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250537_v1_allowlisted_20261202.json),
[third pair's score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250538_v1_allowlisted_20261202.json),
[fourth pair's score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250539_v1_allowlisted_20261202.json),
[fifth pair's score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250543_v1_allowlisted_20261202.json),
[sixth pair's score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250546_v1_allowlisted_20261202.json),
[seventh pair's score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250547_v1_allowlisted_20261202.json),
[eighth pair's score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250548_v1_allowlisted_20261202.json),
[ninth pair's score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250550_v1_allowlisted_20261202.json),
and [tenth pair's score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_pair_score_seed_768250551_v1_allowlisted_20261202.json)
provide the per-pair receipts and counts. The associated history allowlists
and frozen prompts are stored next to those reports.

Python compilation, prompt-pair reconstruction, score replay, and
`git diff --check` passed. No test suite was run. The work remains uncommitted.

### Rejected-rule vector-check instruction pilot

A separate v1 pilot tested the direct rejected-rule check. Each pair retained
the same score-bound rejected-rule evidence and the same two allowlisted
history records; the control removed only the instruction asking Hermes to
check whether its answers repeated that rejected rule. Five independently
generated task instances each contained 12 fresh probes. Prompt reconstruction
and checkpoint overlap checks passed for every pair, and all five score
receipts reproduced.

| Seed | Check omitted: repeated / other error | Check present: repeated / other error |
| --- | ---: | ---: |
| 768250554 | 0 / 12 | 0 / 12 |
| 768250555 | 12 / 0 | 12 / 0 |
| 768250556 | 0 / 12 | 11 / 1 |
| 768250557 | 12 / 0 | 12 / 0 |
| 768250558 | 0 / 12 | 0 / 12 |

Across 60 probes per arm, neither arm produced a correct answer or abstention.
Both answered all 60 probes. The check-present arm repeated the rejected rule
35 times versus 24 with the check omitted, while other errors fell from 36 to
25. Four pairs had identical outcome counts; in one pair the check-present arm
repeated the rejected rule on 11 probes where the control made other errors.
This small descriptive pilot does not show that the check prevents repetition;
it raises the possibility that explicitly naming the rejected rule can prime
it. The result does not establish a general effect.

Per-pair score receipts, allowlists, prompt previews, verifications, and
analysis plans remain in the private artifact store. The answer-free public
aggregate below binds its totals to the private five-pair summary by SHA-256.
Hermes ran with 32 GPU layers and was released after each pair.

### Rejected-rule vector-check follow-up cohort

Six more valid task pairs were run with the same two allowlisted history
records and the same v1 prompt ablation. This is a separate cohort: its shared
task-commitment key digest differs from the initial five-pair pilot, so the
counts below are not pooled with that pilot. Every prompt preview was
reconstructed and passed the checkpoint overlap check before inference.

| Seed | Check omitted: correct / repeated / other / abstained | Check present: correct / repeated / other / abstained |
| --- | ---: | ---: |
| 768250560 | 0 / 0 / 0 / 12 | 0 / 0 / 0 / 12 |
| 768250562 | 0 / 0 / 1 / 11 | 1 / 0 / 0 / 11 |
| 768250563 | 4 / 0 / 8 / 0 | 4 / 0 / 8 / 0 |
| 768250564 | 0 / 0 / 12 / 0 | 0 / 0 / 12 / 0 |
| 768250566 | 0 / 0 / 12 / 0 | 0 / 0 / 12 / 0 |
| 768250567 | 4 / 0 / 8 / 0 | 0 / 0 / 12 / 0 |

Across 72 probes per arm, both arms answered 49 and abstained 23 times. The
check-omitted arm had 8 correct and 41 other errors; the check-present arm had
5 correct and 44 other errors. No control answer repeated the rejected rule,
so none of these six pairs offered an opportunity to measure whether the check
prevents that repetition. The outcomes changed on nine probes between correct
and other-error labels, with three changes toward correct and six away from
correct. This cohort therefore shows task sensitivity but cannot estimate the
rejected-rule prevention effect.

Seeds 768250559 and 768250561 reached inference but were unscorable because an
answer vector was malformed. Seed 768250565 was excluded before inference
because its probes overlapped retained history. The private source summaries
preserve these attrition records without answer text; per-pair scores, plans,
previews, and allowlists remain in the private artifact store. Hermes ran with
32 GPU layers and was released after each completed or incomplete inference
run.

The [answer-free public aggregate](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_v1_answer_free_cohort_aggregate_20261202.json)
keeps the two cohorts separate, preserves attrition, and includes the six-pair
control-to-treatment outcome transitions. It records SHA-256 digests for the
private source summaries; prompts, individual receipts, and answer-level
records remain private. The aggregate was generated and reconciled on CPU with
`work/publish_affine_vector_check_aggregate.py`. Its top-level
`inference_performed: false` describes the aggregate-generation operation; the
two source cohorts above did include governed Hermes inference, as shown by the
per-pair scores and run records. The aggregate's field does not mean that the
source cohorts were preflight-only.

### Next rejected-rule check question

The initial five-pair result is a reason to test prompt wording, not to claim
that the check prevents repetition: every answer was wrong, and the check-present
arm repeated the rejected relation more often. The separate six-pair cohort had
no control repetition, so it supplied no prevention opportunity. In the live
prompt, the extra instruction explicitly names the rejected relation even though
the general prior-error guidance already says not to imitate it. A useful next
ablation would retain identical history and probes in both arms, but have the
extra instruction ask the model to derive answers from evaluator-correct examples
and verify their support without restating the rejected relation. Treat that as
a new hypothesis; the relation remains in the shared history, but the added
instruction should not echo it. An opt-in `vector_check_positive_evidence`
target now freezes that wording while the existing `vector_check` target and
live default remain unchanged. Six fresh pairs, each with 12 probes, passed CPU
preflight and exact prompt reconstruction. They share one history set and a
new task-commitment key; all 72 probes are unique and clear the checkpoint
overlap gate. One candidate was excluded for checkpoint overlap, and three
additional candidates were not admitted because their inputs repeated within
the block. The [answer-free preflight cohort report](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_positive_evidence_preflight_cohort_20261202_v2.json)
binds the private prompt previews and analysis plans by digest and records both
kinds of attrition. No model was invoked, so this is protocol readiness evidence
only. A future scored cohort should report correct, repeated-rejected,
other-error, and abstention outcomes, including whether the control arm
presented any repetition opportunity. These small cohorts do not justify
changing the live prompt or claiming a general effect.

The answer-pattern diagnostic now verifies its score-report digest and binds
each reopened receipt, request, and recomputed objective score to the values
recorded by the validated pair score. Duplicate arm receipts and changed
payloads fail closed, so a receipt changed between scoring and diagnostic
generation cannot silently produce a detached answer-pattern report. This is
artifact-integrity hardening only; it adds no inference or learning claim.

### Correct-subset rule independent-key replication

To follow up the earlier ten-pair pilot, I ran two fresh blocks with a new
shared task-commitment key, the same two-record history allowlist, the same v1
response contract, and the frozen 26,000-character owner prompt budget. The
blocks share a key and are summarized together; they are not pooled with the
earlier pilot, which used a different key. Every scored pair passed CPU prompt
reconstruction and score replay before it entered this summary.

| Seed | Hypothesis omitted: correct / incorrect / abstained | Hypothesis present: correct / incorrect / abstained |
| --- | ---: | ---: |
| 768250583 | 0 / 12 / 0 | 0 / 12 / 0 |
| 768250584 | 10 / 2 / 0 | 11 / 1 / 0 |
| 768250585 | 0 / 12 / 0 | 0 / 12 / 0 |
| 768250586 | 0 / 12 / 0 | 0 / 12 / 0 |
| 768250588 | 0 / 12 / 0 | 0 / 12 / 0 |
| 768250589 | 0 / 1 / 11 | 0 / 1 / 11 |
| 768250591 | 0 / 12 / 0 | 0 / 12 / 0 |
| 768250593 | 0 / 12 / 0 | 11 / 1 / 0 |
| 768250594 | 0 / 1 / 11 | 0 / 1 / 11 |
| 768250595 | 9 / 3 / 0 | 6 / 6 / 0 |
| 768250596 | 0 / 12 / 0 | 0 / 12 / 0 |
| 768250597 | 0 / 12 / 0 | 0 / 12 / 0 |
| 768250598 | 0 / 0 / 12 | 0 / 1 / 11 |
| 768250599 | 2 / 10 / 0 | 2 / 10 / 0 |
| 768250600 | 0 / 12 / 0 | 0 / 12 / 0 |
| 768250603 | 0 / 1 / 11 | 0 / 1 / 11 |
| 768250604 | 0 / 0 / 12 | 0 / 0 / 12 |
| 768250607 | 0 / 0 / 12 | 0 / 0 / 12 |

Across 216 probes per arm, the omitted arm had 21 correct answers, 126
incorrect answers, and 69 abstentions. The present arm had 30 correct, 118
incorrect, and 68 abstentions. The net gain of nine correct answers came from
two task instances (+1 and +11), was offset by one task instance (-3), and
the other 15 had no correct-count change. One additional probe changed from
abstention to an incorrect answer. This reproduces a positive aggregate
direction, but the effect remains concentrated in a small number of tasks;
the correct-subset setting stays opt-in.

An answer-free oracle-alignment diagnostic found that the retrieved
correct-subset hypothesis matched the evaluator's task rule in all 18 tasks.
None of the 216 held-out probe values in this cohort fell inside the
hypothesis's historical support range. The hypothesis therefore represented
correct extrapolation evidence for this task family, but Hermes usually did
not turn it into correct answers. The [alignment diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_followup_hypothesis_alignment_diagnostic_20261202.json)
retains only match flags and support-overlap counts; it retains no relation or
answer values and makes no learning claim.
The task generator defines this family with a fixed rule, so this evidence
tests retrieval and use of that family's rule; it does not test learning an
arbitrary new mapping.

The [18-pair descriptive summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_followup_v1_eighteen_pair_descriptive_summary_20261202.json)
binds each result to its preview, analysis-plan, and score digests. Per-pair
allowlists, previews, verifications, plans, and receipt-bound scores are stored
alongside it. Seven tasks were excluded before inference for held-out probe
overlap, and one pair was unscorable after inference because its answer list
did not match the frozen probe count; these are retained in the [overlap
exclusions](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_followup_overlap_exclusions_20261202.json)
and [unscorable-run record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_followup_unscorable_seed_768250602_20261202.json).
An earlier setup batch was excluded before inference after it omitted the
required prompt budget or encountered a concurrent source-provenance change;
the [setup attrition record](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_followup_setup_attrition_20261202.json)
keeps those attempts separate. Hermes was released after each completed or
incomplete run.

As a secondary descriptive measure, normalized mean Brier score among answered
probes was 857,143 millionths with the hypothesis omitted (147 answers) and
797,297 millionths with it present (148 answers), a present-minus-omitted
difference of -59,846 millionths. This answered-only aggregate does not establish
calibration and uses the same small, fixed-family cohort. The [calibration
diagnostic](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_rule_followup_calibration_diagnostic_20261202.json)
binds those totals to the 18 score digests.

### Original correct-subset application cohort (17 of 18 pairs complete)

The paired comparison held the two-record history, retrieved correct-subset
hypothesis, 12 fresh probes, model identity, generation settings, and response
contract constant. The treatment added only an instruction to apply the
candidate relation to each probe and check the arithmetic. Every completed
pair passed CPU reconstruction of the one-field prompt change and the
held-out/history overlap audit. Hermes ran sequentially, and the runner
released the model after each pair.
The frozen procedure is documented in
[`correct_subset_application_instruction_experiment_plan_20261202.md`](../../work/correct_subset_application_instruction_experiment_plan_20261202.md).

At the interim 11-pair checkpoint, 132 probes per arm had been scored. The
current-prompt arm scored 17 correct, 70 incorrect, and 45 abstained. The
application-instruction arm scored 27 correct, 71 incorrect, and 34 abstained,
a descriptive net gain
of 10 correct answers. The gain came from two tasks (+10 and +3), was offset
by two tasks (-1 and -2), and the other seven tasks tied. These results are
heterogeneous and remain a mechanism probe in one fixed task family; they do
not establish a stable improvement, learning, or transfer to arbitrary rules.
A separate CPU recount of the 11 stored pair-score artifacts reproduced the
published aggregate and every pair-level correct-count difference. Treatment
answered 98 of 132 probes (74.2%), versus 87 of 132 (65.9%) for control. Its
answered-only accuracy was 27/98 (27.6%), versus 17/87 (19.5%); abstentions
were 34/132 (25.8%) versus 45/132 (34.1%). Thus the aggregate +10 correct
answers accompanied 11 additional answers, of which one was incorrect. The
answered-only percentages are selected-subset descriptions, not a causal
accuracy estimate; response selection changed between arms. The two positive
and two negative task-level differences, alongside seven ties, remain the
strongest indication that the pooled gain is concentrated rather than uniform.
The paired-outcome transition recount sharpens that reading: of 45 control
abstentions, 10 became correct answers and one became incorrect, while 34
remained abstentions. Of 70 control errors, 3 became correct and 67 remained
incorrect; 3 of 17 control-correct answers regressed to incorrect. The prompt
therefore mostly changed abstentions into answers in this cohort, while its
error-correction and regression counts canceled. This remains descriptive
evidence from the same small, fixed-family sample.
The CPU-only [series analyzer](../../scripts/analyze_correct_subset_application_series.py)
checks the sanitized summary digest and reconciles per-pair transition margins,
task-level directions, arm totals, and response coverage. Its updated answer-free
[report](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_application_transition_analysis_20261202_v2.json)
has digest `sha256:2f04fe5a3d0438b450b496f017b701e393be5df1a30fd3baff39e9b18e0d8207`.
At that interim checkpoint, the +10 pooled correct-answer difference equaled
the largest single-pair delta (+10); removing that pair post hoc left zero
aggregate difference. This
sensitivity describes concentration in the current sample and is not an
inferential result.
The separate CPU-only
[receipt verifier](../../work/verify_correct_subset_application_receipt_cohort.py)
replayed all 11 completed pairs from their frozen plans and stored governed
receipts. Every saved score core reproduced and the interim summary rebuilt to
the same digest. Across 67 probe pairs where both arms were incorrect, 28
returned the same wrong answer and 39 returned different wrong answers. Same
answer does not establish repetition of the rejected rule. The
[sanitized verification report](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_application_receipt_replay_verification_20261202.json)
binds the counts and source digests without retaining answers, prompts, outputs,
or private paths. At that December 2 snapshot, seven verified slots remained
ready; the report establishes neither a causal effect nor learning.

Seed 768250622 and seed 768250633 were excluded before inference because
held-out probes overlapped history. Seed 768250632 completed inference but was
unscorable because its response vector did not match the frozen 12-probe
length; its model output is excluded from the public record. The cohort paused
at the operator's request to return the GPU for their use, with seven valid
pairs remaining toward the planned target of 18. Seed 768250634 had only an
unbound CPU preview at that point; it was later included in the verified-ready
set. The [partial series summary](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_application_partial_series_summary_seed_768250620-631_20261202.json)
binds the aggregate to all 11 receipt-bound per-pair scores and records the
attrition at that snapshot. The [first frozen preview](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_application_prompt_preview_seed_768250620_20261202_run_v1.json)
and [score](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_application_pair_score_seed_768250620_20261202_run_v1.json)
retain the initial pair's prompt and outcome digests.

The later run roots show that six of the seven ready plans completed. A CPU
receipt replay using the exact recorded clean source revision reproduced all
six saved score cores. The replay used revision `bbd8d15d9a7ada7e729a3f251682aa5380aca152`
and content fingerprint
`e7551b385981c89584b01913be65d041dd673b7024f2d84c5debbba99359f701`; all
six replayed score digests matched their saved run scores. No model was loaded
for this replay.

Across the 17 completed pairs, the current-prompt arm scored 25 correct, 112
incorrect, and 67 abstained across 204 probes. The application-instruction arm
scored 48 correct, 122 incorrect, and 34 abstained. This is a descriptive net
difference of 23 correct answers, alongside 33 more answers and 10 more
incorrect answers. Of 67 current-prompt abstentions, 10 became correct answers,
23 became incorrect answers, and 34 remained abstentions. Of 112 current-prompt
errors, 17 became correct and 95 stayed incorrect; 4 of 25 current-prompt
correct answers regressed. Five task pairs favored the instruction, two favored
the current prompt, and ten tied. The largest pair delta was +10; removing it
post hoc leaves +13. These remain descriptive results from one fixed task
family, not evidence of a stable effect or learning.

The final ready plan failed at registration with
`correct_subset_application_registration_invalid`. Its cycle failure record
contains no receipt bound to that pair plan and no pair run or score record.
That run slot was not retried. The original cohort therefore has 17 completed
pairs, one unresolved slot, and no currently verified ready slot. The
[answer-free extension report](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_application_original_cohort_extension_20261204.json)
binds the six replayed score and receipt digest bundles, updated transition
counts, prior replay reports, source revision, and failed-slot record without
retaining task answers, prompts, model outputs, or private paths. Its digest is
`sha256:33e66f3d1eb9b47420d20cae683b4f0f15aa04b2ffdf293d304d9224a9abad8e`.
The [extension builder](../../work/extend_correct_subset_application_cohort.py)
reconstructs these aggregate counts from the prior answer-free reports and the
six CPU-replayed score artifacts.

The seed-634 failure artifact records only the aggregate registration error;
it does not identify which runtime invariant failed. The pair's saved 26,000
character owner budget and 28,672-character source limit are valid, so that
budget comparison alone does not explain the failure. Future failures from
this runtime guard now retain a bounded list of failed checks and the three
prompt-budget values, without prompts or model answers. Seed 634 remains
unretried and unresolved.

A follow-up design draft varies the affine mapping across task pairs while
keeping the paired prompt contrast fixed. It remains unfrozen. Subsequent
source-cohort audits found insufficient score-verified examples to admit the
held-out application pairs, so the application comparison has not run. See the
[variable-mapping design](variable_mapping_application_experiment_design.md)
for the answer-free source-yield summary and current gate status.

### Fresh correct-subset application cohort (completed 2026-12-03)

A separate fresh-key cohort completed all 18 planned pairs. It was replayed
from 36 governed receipts on CPU; all pair scores and the aggregate transition
table reproduced. Across 216 probe slots per arm, the current-prompt arm had
26 correct, 113 incorrect, and 77 abstentions. The application instruction
had 29 correct, 154 incorrect, and 33 abstentions. Thus it added 44 answers
and 41 errors for a net gain of three correct answers. Fourteen task pairs
tied, two favored each arm, and no current-prompt error changed to a correct
answer. The result indicates an answerability shift rather than reliable error
correction; the instruction remains experimental.

The [full cohort report](../../work/correct_subset_application_full_cohort_results_20261203.md)
and [aggregate-only receipt replay](../../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_application_receipt_replay_verification_20261203_v2.json)
preserve the result. This cohort is separate from, and not pooled with, the
original incomplete 17-pair cohort. The replay tool is
[`verify_correct_subset_application_frozen_cohort_v2.py`](../../work/verify_correct_subset_application_frozen_cohort_v2.py).

### Historical observation digest compatibility (2026-12-02)

Observation schema v17 added
`canonical_user_memory_semantic_selection_digest`. Controlled-run replay
rehydrates older observation records into the current dataclass, so the new
default field must be omitted when recomputing identities for schemas through
v16. The replay path now applies that boundary and recognizes schemas v17 and
v18 as current observation identities. A CPU-only replay of the two archived
v8 source runs succeeds; each history-present condition still has 0/3 correct
probes, so these records do not supply support for the independent transfer
plan. This verifies historical artifact reconstruction only; it does not
establish transfer, learning, or model improvement. Raw cycle artifacts
remain in the private WSL workspace.

The same history comparison now enforces parity for separately keyed epistemic
packets, prior self-model selection, canonical user-memory selection and
citations, and current or historical conversation context. Developmental
history selection, its history citations, and its context-budget trace remain
the intentional treatment-specific fields. This closes a control gap where
independent memory context could otherwise vary without invalidating a
history-present/withheld/restored comparison. No new inference was run.
The full epistemic prompt and consumed-content digests remain condition-specific
because they include the history-conditioned prompt; parity is checked on the
underlying projection and packet bindings instead.
All 92 observation fields are now explicitly classified as cross-condition
invariants or condition-specific/derived fields. A future field addition must
be classified before the comparison can accept it. The archived two-run
read-only replay passes this parity check; no new inference was performed.

### Historical query time-cue alignment (2026-12-03)

Corrected canonical-memory recall and self-model ranking now recognize explicit
past-time phrases such as “last week” and “yesterday” through one shared cue
module. Each caller retains its own semantic query guard and decision precedence.
The retrieval policies initially advanced to canonical-memory v13 and
question-relevant projection v11. Relative-past cues now also include quantified
intervals such as “two weeks ago” and named weekdays such as “last Tuesday.”
The affected retrieval policies advance to canonical-memory v14 and
question-relevant projection v12. Evidence-revision replay continues to accept
recorded v9 through v11 projection policy artifacts through explicit legacy
policy IDs; new projections use v12.
Companion memory-context validation accepts canonical-memory policies v11
through v14. This is
deterministic retrieval behavior only. Ordinary-chat instructions now also state
that a memory's recorded retention time cannot place its content in a requested
period. Transcript timestamps date the utterance, not the event or preference
described, unless the text explicitly links those times. Date-specific event
claims need explicit event-time evidence. The prompt tells the model to treat a
transcript timestamp as the session's recorded time, preserve its timezone, and
not treat it as an independently authenticated clock. Static compilation and
whitespace validation passed; the test suite and model inference were not run.

Transcript history now carries each validated stored turn timestamp as an
`utterance_timestamp`, including in compact context. Candidate and selected
snapshot digests bind timestamp digests, and history budgeting accounts for
the added serialized field. Transcript retrieval policy IDs advance to identify
this provenance change. The timestamp dates when the utterance was recorded;
it does not authenticate an external clock or establish when a described event
or preference applied. No model inference was run.

Explicit calendar-date transcript recalls now select turns by the date in their
recorded timestamp instead of relying on message-text overlap or recency. The
bounded recall includes up to 16 matching turns, reports truncation, and can
include the linked user message as context for a matching assistant reply
without assigning that context the assistant's date. Requests without a
matching turn receive no substitute recent history. Date parsing supports
ISO/numeric dates and month-name forms (slash dates use month/day); relative phrases remain governed by the
separate historical-cue ranking policy. Exact timezone conversion is left
unresolved unless the user names a timezone. No model inference was run.

Date wording that refers to message content (for example, asking what was said
about a date) does not activate timestamp filtering. Explicit two-endpoint date
ranges now use an inclusive selector over each turn's recorded timestamp date,
preserving the timestamp's timezone. Compact month-name endpoints such as
“January 4–6” inherit the starting month. If only one endpoint names a year, it
supplies the interval year with adjacent-year rollover when calendar order
requires it; yearless ranges match month/day across years, including the
December-to-January wrap. Unsupported or ambiguous endpoints leave history
empty and tell the model not to substitute unrelated turns or memory. The
distinct retrieval policy and selection digest bind range-based results. This
change was statically checked; model inference and tests were not run.

Explicit calendar-date recall also recognizes direct message-listing and
lookup forms, including requests to show or find messages “from” a date. User
message lookups select user turns; requests naming assistant messages include
assistant turns and retain their linked user turns only as context. Existing
date-scope checks continue to separate timestamp lookup from dates used as
message content.

### Positive-evidence vector-check cohort scoring (2026-12-03)

The six-pair `positive_evidence_rederive_v1` cohort now has a reusable
answer-free reducer at
[`publish_affine_vector_check_positive_evidence_cohort.py`](../../work/publish_affine_vector_check_positive_evidence_cohort.py).
After each frozen pair has a receipt-bound v3 score, the reducer requires all
six preflighted analysis-plan digests exactly once, validates each score
digest, outcome vector, and paired transition table, then emits cohort totals
and per-pair answerability/rejected-rule opportunity gates. It recomputes those
gates from control outcomes and rejects score summaries whose gate labels or
counts disagree. It also requires valid per-arm receipt, request, and
objective-score digests, and rejects pairs that reuse a receipt or request
digest across any cohort arm. It rejects mixed or incomplete cohorts and writes
no prompts, outputs, answer values, or receipts. The reducer is CPU-only and
performs no inference; it prepares the scoring/reporting path without creating
score data or changing the live prompt.
The aggregate opportunity count is computed from those validated pair-level
flags, keeping it aligned with the reported per-pair rows.
The positive-evidence score schema v3 now carries its task digest, task seed,
pair-preview digest, and probe-binding-set digest. The reducer cross-checks
those against the preflight trial and requires the run ID to derive from that
trial's frozen analysis-plan digest, preventing a score from being reassigned
to another pair in the cohort.

### Positive-evidence relation-fit shadow gate (2026-12-03)

Two separate 18-pair validations applied a preregistered shadow gate after
inference: a reported affine relation had to fit at least three distinct,
score-verified positive examples; on a pass, the answer-key-independent
projection generated answers, and on a failure it abstained on the full task.
With the original support set, the gate passed 10/18 control tasks and 8/18
instruction tasks, producing 120 and 96 correct projections respectively and
no incorrect projections. With an alternate support record, it passed 14/18
and 13/18 tasks, producing 168 and 156 correct projections with no incorrect
projections. Raw model accuracy was lower in the instruction arm in the
alternate-support cohort (86 versus 97 correct answers). The added verbal
instruction therefore did not improve raw accuracy or shadow-gate coverage.

The alternate-support result was independently scored and replayed, but the
owner's relation-fit diagnostic was not retained in the run artifacts; its
counts were recomputed from score-bound history and invocation receipts. Both
gates remained shadow-only: projected answers were not sent back to the model
or activated in the resident runtime. These results support further validation
of bounded, source-verified relation fit, but cover one task family and model
configuration, with one support set per cohort; they do not establish general
safety, learning, or production readiness. See the [original-support
validation](../../work/positive_evidence_gated_relation_projection_validation_results_20261203.md)
and [alternate-support follow-up](../../work/positive_evidence_gated_relation_projection_alternate_support_followup_results_20261203.md).

The resident owner now retains the relation-fit and answer-consistency
diagnostics in its digest-chained completed-tick record whenever that
experiment-only computation runs. The records contain counts and source
digests, not relation values or raw prompt rows. The historical alternate-
support result was not backfilled; its diagnostic remains independently
recomputed from the score-bound history and invocation receipts. Persistence
does not activate the gate or change the response. Tick-status readers verify
the diagnostic schemas, internal digests, request/output/history bindings,
count invariants, and paired diagnostic identity against the saved observation
and verified invocation receipt before returning them.

The new v4 relation-fit diagnostic also computes a transient shadow proposal
only when the model-reported relation fits every verified positive example and
those examples cover at least three distinct inputs. It stores the candidate
count and, when the answer vector is valid, counts how many model answers
would change and how many abstentions the proposal would replace. It does not
retain projected values, rewrite the response, or treat the support check as
proof of global correctness. Tick-status validation checks the new gate states
and count relationships while continuing to accept historical v3 diagnostics.

The v5 diagnostic adds an independent candidate derived from verified positive
history itself. It requires at least three distinct support inputs and one
integer-affine relation that fits every positive row. It records whether that
candidate matches the model's reported relation and, when the answer vector is
valid, how many outputs or abstentions differ under the history-derived
projection. This candidate can be measured even when the model omits its own
relation report. It remains a count-only shadow observation; it does not
replace the response, use the current task answer key, or establish that a
history relation transfers to every task sharing a family label. Persisted-tick
validation checks v5 status and count invariants and continues to accept v3/v4.
The pair scorer also recomputes the diagnostic's probe-list digest from the
frozen private task, so a same-length but different probe vector cannot satisfy
the task binding. Receipt-output readers also reject duplicate JSON keys and
nonfinite constants consistently in the pair owner and shadow replay. The
new CPU-only [history-candidate scorer](../../work/score_history_derived_relation_candidate.py)
reopens score-bound history records and independently fits the candidate,
checks its outputs against the private task key, and compares aggregate
counterfactuals with both raw answer vectors. It stores counts and digests only.
Because the earlier pair plan did not preregister candidate correctness, its
first completed-pair replay is explicitly post-hoc and descriptive.

### Abstention rendering in retrieved integer history (2026-12-03)

Ordinary-chat history rendering now accepts valid abstention rows with
`observed_answer: null` and `evaluator_correct: null`. Previously, the compact
human-readable view rejected the whole run when it contained an abstention,
even though the structured history and the correct-subset fitter already
recognized that row shape. Answered rows still require integer outputs and
boolean evaluator outcomes. This is a retrieval-presentation correction only;
it does not change evidence selection, scoring, or model prompts beyond making
the existing scored history view available when a run includes abstentions.

### Application-pair score schema compatibility (2026-12-03)

The CPU-only cohort summarizer and receipt replay verifier now accept both the
legacy v1 and current v2 application-pair score records. The v2 path validates
and aggregates the answer-free same-wrong-answer and changed-wrong-answer
counts against the paired incorrect-to-incorrect transition total. Receipt
replay compares that v2 field to its recomputation while preserving v1
replayability. All-v1 summaries retain their prior schema and digest shape;
summaries that contain v2 scores identify the score schema counts and expose
the aggregate answer-free comparison. No prompts, frozen plans, or inference
results were changed or rerun.

### Canonical-memory historical "last time" queries (2026-12-03)

Canonical-memory recall now recognizes the explicit phrase "last time" as a
past reference in its bounded question patterns. Queries such as "What was my
role last time?" can therefore use the historical path that retains verified
superseded statements with their complete correction lineage. New selections
report retrieval policy v11 so the behavior change is digest-visible. This
extends query recognition only; it does not change current-memory retrieval,
correction authority, or retained records.

The fresh-current-evidence gate now distinguishes historical-only questions
from mixed questions that explicitly ask for the current state. Queries such
as "What is my role from last year?" no longer inherit a current-evidence
requirement from their present-tense wording; explicit cues such as "now" or
"currently" still require fresh cited evidence even when the question also
mentions a historical period. The historical cue list now includes prior,
earlier, formerly, "in the past," "used to," "back then," and common
last-period phrases. This changes response normalization only; it does not promote
historical memory to current truth or authority.

Canonical-memory historical question patterns now also accept first-person
plural wording, so explicit requests such as “What did we call it last time?”
can retrieve the same verified historical correction lineage as an otherwise
equivalent first-person singular question. The retrieval policy advances to
v21 to make the selector change visible in new records. This is a query-routing
change; it does not turn historical statements into current facts.
The corresponding prior-message filter also excludes saved group questions
such as “What did we call it?” from serving as evidence for the fact they ask
about; new selections report v22 for that record-filter change. The filter now
also recognizes common retrospective forms such as “Which option did we
choose?”, “Where did we decide?”, “What were we working on?”, and “What did we
discuss?” It also accepts “What was the previous question?” without a possessive
or article. Saved questions in these forms are not treated as evidence for their
requested fact. New selections report v24 for this expanded question filter;
saved memories are unchanged. Cognition receipt validation retains exact
compatibility with the v20–v23 policy IDs for previously recorded contexts.

The fresh-current-evidence gate also treats present-tense comparative questions
such as "How is my role different from before?" as mixed current-and-historical
requests. A historical question such as "What is my role from last year?"
remains historical-only unless it explicitly asks about the present. Common
contractions such as "How's my role different from before?" and "What's changed
since last year?" follow the same rule. The same applies to "What changed since
last year?" and "What has changed from before?" Comparisons explicitly between
two past dates do not activate the fresh-current-evidence gate.

### Negative decision questions stay polarity-neutral (2026-12-03)

The shared decision-polarity retriever no longer treats inverted negative
questions such as "Didn't I approve?" and "Do I not approve?" as negative
decision assertions. Such wording asks about a decision and does not state its
outcome. Wh-questions such as "What didn't I approve?" still retain their
explicit negative polarity. Transcript exchange, ordinary-chat history, and
semantic history policy IDs were advanced, with prior IDs retained for replay
compatibility. No memory records or model behavior were changed directly.

The inverted-question guard now distinguishes a subject after a contracted
auxiliary from a decision predicate in that position. Fragments such as
"Didn't approve" therefore retain their negative cue, while "Didn't I
approve?" and "Do I not approve?" stay polarity-neutral questions. Transcript
exchange, ordinary-chat, and semantic-history policy IDs advance to bind the
changed selector behavior while retaining readers for previously recorded
policies. Static compilation and whitespace checks pass; no tests or model
inference were run.

History-selection validation now also accepts the scored-example and latest-
exercise scope suffixes on current and legacy ordinary-chat and semantic
fallback policy IDs. These suffixes identify the bounded integer-history path;
they do not change the underlying decision-polarity policy.

The question-aware longitudinal self-model projection also recognizes "last
time" and "used to" as historical intent. Those cues increase the rank of
historical or superseded claims, while the current-state branch remains
unchanged. New projections report policy v5 so the temporal-selection change
is included in the projection digest.

Queries that contain both current and past-reference cues now use a distinct
comparison intent. Current and historical claim generations receive equal
temporal relevance, and explicit supersession lineages retain the current-query
lexical equalization. New projections report policy v6 for this comparison
ranking behavior.

Historical query ranking now also equalizes lexical relevance within an
explicit current-to-historical supersession lineage. A query that uses terms
closer to a later revision can therefore still retrieve the superseded claim
when it asks about the past; unrelated claims keep their own relevance scores.
New projections report policy v7.

Self-model retrieval now also recognizes direct change and comparison questions
such as “How did this change?” and “Compare the earlier and current versions.”
These queries use comparison ranking even when they omit explicit words such as
“past” or “current,” preserving relevance across linked claim generations.
New projections report policy v8 so this query interpretation is digest-visible.
This changes retrieval ranking only; it does not infer that a revision is true
or authoritative.

Explicit `vs.`/`versus` wording and paired `before`/`after` wording now also
activate comparison ranking. This covers temporal comparisons phrased without
the words “change,” “compare,” “current,” or “past.” New projections report
policy v9 so the expanded intent recognition is digest-visible.

The comparison query matcher now recognizes adjective and plural forms such as
“different,” “differently,” and “differences” as well. New self-model projections
report policy v13; projection validation retains read compatibility with the
previous v9–v12 query-policy IDs. This changes retrieval ranking only.

Canonical-memory recall now treats explicit comparison wording such as
“different,” “compare,” and “changed” as a request that may need verified
superseded correction lineages. This lets a question like “How is my setup
different from before?” retrieve the earlier statement together with its
correction, subject to the existing lineage and budget checks. New selections
report canonical-memory policy v15; recorded v14 selections remain accepted.
This changes deterministic retrieval eligibility only. No model or GPU work was
run.

Comparison-intent wording now comes from one shared cue for canonical-memory
and longitudinal self-model retrieval. The cue also recognizes “contrast,”
“contrasting,” and related forms, so those queries can surface linked historical
claims in both paths. The canonical-memory policy advances to v16 and retains
v14-v15 receipt compatibility; the self-model projection advances to v14 and
retains its v9-v13 readers. This changes retrieval intent only; it does not
establish that a revision is true or authoritative.

### Keep rejected-relation reminder experiment-only (2026-12-03)

The regular task-family prompt still includes score-bound incorrect examples
with an instruction to treat them as historical errors rather than mapping
evidence. It no longer adds the separate sentence that explicitly asks the
model to compare its output vector with the rejected relation. The direct-check
pilot showed 35 repeated-rule answers with that sentence versus 24 without it
across 60 probes per arm, with no correct answers in either arm. The separate
six-pair follow-up had no repeated-rule control answers to prevent and produced
8 correct answers without the check versus 5 with it; the result is descriptive
and not a general effect estimate. The explicit check remains available only
to the frozen vector-check ablation path. This change narrows the live prompt
while retaining the source-bound negative evidence and the generic no-imitation
guidance. Static compilation and whitespace checks passed; tests and model
inference were not run.

### Distinguish historical comparison from proposed change (2026-12-03)

The shared comparison matcher treated a bare "change", "shift", "transition",
or "evolve" as historical comparison intent. A prospective question such as
"How can I change my role?" could therefore retrieve superseded memory and
rank old self-model claims alongside current ones. Historical retrieval now
requires direct comparison wording, a historical-time cue, or retrospective
change grammar; a prospective modal alone does not qualify. Prospective
desire/action wording must directly request a change (for example, "want to
change"), and retrospective past-tense grammar takes precedence when both
appear. Progressive past forms such as "How was it changing?" also count as
retrospective. The broader cue used by the resident fresh-current check is
unchanged. Canonical-memory policy v27 and question-relevant self-model policy
v20 bind this distinction, while readers retain compatibility with prior
policy IDs. Ambiguous terms such as "different" are checked for proposed
change intent before triggering historical retrieval; explicit compare,
contrast, and before/after queries retain historical scope. A bare progressive
verb does not make a query historical. Direct present-progressive questions
such as "How is my role changing?" use a separate trajectory cue so memory and
self-model retrieval can include linked past/current claims. A historical cue
and a current-topic word alone do not form a comparison; a present-tense query
clause must also be present. Canonical-memory policy v31 and question-relevant
self-model policy v24 retain compatibility with v30 and v23, respectively.
Direct past-tense questions such as "What was my role?" now receive historical
ranking without being promoted to a past/current comparison. Canonical-memory
policy v32 and question-relevant self-model policy v25 retain compatibility
with v31 and v24, respectively. Mixed temporal ranking now also requires an
explicit current-time adverb such as "now" or "today", so a time adjective in
a historical topic cannot supply the current side. Canonical-memory policy v33
and question-relevant self-model policy v26 retain compatibility with v32 and
v25, respectively.
No memory record, prompt, or model inference was changed.

Change questions that name both a current reference and an old or prior
reference, such as “What changes between the current and old versions?”, now
use comparison ranking even when the verb is present-tense and no explicit
“compare” or “difference” word appears. Prospective modal requests remain
excluded by the existing prospective-change check. Canonical-memory policy v34
and question-relevant self-model policy v27 bind this retrieval behavior while
retaining compatibility with v33 and v26. No memory, prompt, or model
inference was changed.

### Apply present-evidence checks to progressive and perfect change questions (2026-12-03)

Present-tense questions such as "What is changing?" and "How is my role
shifting?" and present-perfect questions such as "How has my thinking
evolved?" or "Have I changed?" now enter the same fresh-evidence check as
other present-condition questions. Progressive and present-perfect forms also
preserve the current side of mixed questions such as "How is it changing since
last year?" The historical side remains available for comparison, while an
unqualified current claim still requires fresh cited evidence. A word like
"current" inside a request about what an earlier report said no longer forces
a present-state check unless the question also contains a present-tense clause.
This changes question-shape detection only; no memory, prompt, or model
inference was changed.

### Require retrospective context for “before” retrieval

The standalone word “before” no longer makes a query historical. Questions
such as “What should I do before the meeting?” and “What happens before the
meeting?” retain ordinary query ranking. Explicit before/after comparisons and
past-event wording such as “What happened before the meeting?”, “What launched
before the demo?”, or “Did I send that before?” still receives historical or
comparison ranking.
Canonical-memory policy v37 and question-relevant self-model policy v30 bind
the distinction, while readers retain compatibility with v36 and v29. This
changes retrieval scope only; no memory, prompt, or model inference was changed.

### Route direct past-event questions to historical retrieval

Direct event-recall questions such as “What happened?”, “Who won?”, and “Where
did we go?” now receive historical ranking even when they lack a time phrase.
Present-perfect event questions such as “What have we done?” also receive
historical ranking. Questions that ask how something has changed remain on the
comparison path and retain the fresh-evidence check for current claims.
Present-perfect progressive event questions such as “What have we been
discussing?” now receive historical ranking as well.
The shared cue uses bounded past-event patterns; future and present-tense
questions such as “What will happen?” and “What happens next?” do not match
that rule. Canonical-memory policy v38 and question-relevant self-model policy
v31 bound the prior selector. Canonical-memory policy v39 added present-perfect
event recall, and v40 added question-record filtering. The progressive
extension uses canonical-memory policy v41 and question-relevant self-model
policy v33. Policies v38-v40 and prior self-model IDs remain accepted for
replay. These changes affect retrieval and record eligibility only; they do
not alter stored memory, prompts, or model behavior.

Direct yes/no questions framed with past auxiliaries, such as “Did I send
that?” and “Were we discussing it?”, now receive historical retrieval scope.
Present-perfect yes/no event questions such as “Have we discussed it?” do as
well. This keeps verified earlier and superseded memories available for event
recall while comparison questions such as “Have I changed?” retain comparison
scope. The cues also accept leading whitespace, common discourse prefixes, and
curly-apostrophe contractions. Canonical-memory policy v43 and
question-relevant self-model policy v35 bind these forms; readers retain
compatibility with v42 and v34.

Canonical-memory historical classification now sends the original query to
the temporal cue parser instead of punctuation-stripped tokens, preserving
contraction boundaries such as “Didn’t I send that?”. Canonical-memory policy
v44 records that binding and keeps v43 available for replay.

Canonical memory now also excludes historical yes/no event questions from
serving as evidence for the event they ask about, matching the existing rule
for wh-form event questions. Past-tense statements remain eligible. Policy v45
binds this record-eligibility change and retains v44 for replay.

### Reject impossible positive-example diagnostic counts (2026-12-03)

The persisted relation-fit diagnostic reader now rejects a summary with one or
more verified positive examples but zero distinct positive inputs. The live
diagnostic computes both counts from the same rows, so this combination cannot
be emitted by the scorer. The reader also rejects answer-consistency evidence
without its paired source-relation-fit diagnostic, which the live owner always
constructs first. These close malformed-record acceptance gaps; they do not
change inference, prompts, or the experiment-only shadow gate.

The CPU-only shadow-score audit now derives each projection or withholding
status from relation presence, positive-example count, distinct-input count, and
relation fit. It enforces the exact diagnostic fields for projected and
withheld outcomes, so unsupported abstention reasons or stray projection
metadata cannot enter an aggregate as verified results. Audit v3 preserves
answer-free per-status pair counts and explicit withheld-pair totals, exposing
whether coverage is limited by missing relations, insufficient support, or
relation mismatch. It rejects duplicate-key or nonfinite JSON and requires the
independent scorer's owner-match flag and empty mismatch list to agree.

### Query-anchored views for long canonical memories

Semantic ranking previously embedded only the first 4,000 characters of a
canonical-memory record. Longer records now use an overlapping, bounded
800-character window with the greatest distinct query-anchor coverage; ties
prefer the earliest window, and adjacent windows overlap by 200 characters.
Short records are unchanged. The default pinned `all-MiniLM-L6-v2` embedder has
a 256-token limit, so keeping views under 800 characters gives the tokenizer
more room than the earlier v46 view. Correction-lineage aliases use at most
200 characters of that view, with up to 600 for the current-record excerpt.
The pinned CPU encoder now counts tokens with the configured model tokenizer
before encoding. If the tokenizer or its limit is unavailable, or any input
exceeds that limit, semantic scoring fails closed to the established lexical
path instead of silently embedding a truncated prefix. This protects retrieval
from token-density variation, but can reduce semantic availability for a whole
batch. The encoder also passes an explicit empty prompt, preventing a
model-configured default prompt from adding uncounted tokens or changing the
text representation after preflight. The token-limit policy v2 binds both the
preflight and prompt behavior. Sentence Transformers applies its configured
default prompt when no prompt is supplied; see its
[encode API](https://www.sbert.net/docs/package_reference/sentence_transformer/model.html).
The semantic-selection digest v4
binds the window policy, selected excerpt digests, and vectors. Retrieval
policy v49 retains v48, v47, and earlier IDs for historical receipt validation. This can
expose a relevant later passage to semantic ranking without increasing the
embedder input count or changing stored records. Retrieval-quality impact
remains unmeasured; no generative inference or GPU work was performed.

### Query-anchored views for long canonical-memory queries

Semantic ranking now applies the same overlapping, bounded 800-character
window policy to long queries that it uses for long memory records. It selects
the window with the greatest distinct retrieval-anchor coverage across the
full bounded query; ties prefer the earliest window, with 200-character
overlap. Queries of 800 characters or fewer are unchanged. This prevents
semantic refinement from silently ignoring relevant anchors solely because
they occur after the first 800 characters, while the lexical path continues to
use the full query. Semantic-selection digest v4 binds the selected query
excerpt, window policy, and encoder token-limit preflight. Canonical-memory
policy v49 retains v48 and earlier readers. The change affects semantic
retrieval only; no records or prompts changed, and no generative inference or
GPU execution was performed. Retrieval-quality
impact remains unmeasured.

### Align correction excerpts with the semantic query view

The correction-alias path now selects its current-memory excerpt using
retrieval anchors from the same bounded semantic query view used to score
candidates. It previously derived those anchors from only the first 800 query
characters, so a long query could select a later query window while its
correction candidate still represented the beginning of the query. The v5
semantic-selection digest binds the changed excerpt. Canonical-memory policy
v50 retains v49 and earlier IDs for historical validation. This affects
semantic correction retrieval for long queries; lexical ranking still uses
the full query. No model inference or GPU execution was performed, and
retrieval-quality impact remains unmeasured.

### Query-anchored views in resident developmental-history retrieval

Resident semantic history retrieval now uses the same bounded query-window
selector, with anchor coverage derived from the full composed query and its
decision-aware ranking terms. This replaces passing the first 4,000 characters
to an embedder whose tokenizer may retain only an initial token window. The
selected 800-character view and policy are bound into semantic-selection
digest v4; semantic retrieval reports policy v25, while v20–v24 remain accepted
for saved selections. The change leaves lexical ranking, candidate documents,
and the number of embedding inputs unchanged. The query text seen by semantic
ranking can now include later query anchors; retrieval-quality impact remains
unmeasured.

Long semantic history candidates now receive the same query-anchored 800-character
window from their full searchable text, rather than the first 4,000 characters.
The selected candidate excerpt and full source-text digest are bound into the
selection digest. Because these excerpts vary with the query, their vectors
are not published to the record-keyed cache; only short, query-independent
candidate vectors remain cacheable. Semantic retrieval policy v25 retains
compatibility with v20–v24. The lexical ranking text and correction polarity
view remain capped at 4,000 characters. Lexical term weights still use all
searchable candidate text. Retrieval-quality impact is unmeasured.

### Query-anchored views in epistemic and federated retrieval

The shared query-window selector now also bounds semantic queries for
unverified epistemic context and federated ordinary-chat history. Both paths
derive anchor coverage from their full normalized query terms and use the
same 800-character limit, 200-character overlap, and earliest-window tie
break. Epistemic selection provenance v3 records the query excerpt digest;
v1–v4 records remain readable. Long epistemic context candidates also use
query-anchored 800-character windows. Provenance v5 binds their ordered excerpt
digests and token-preflight policy. Semantic context policy v12 retains v11 and
earlier IDs.
Federated retrieval applies that same query-anchored window to long candidate
documents and keeps its earlier 4,000-character correction-polarity view.
Policy v6 binds the selector through its implementation digest and query-set
identity. Candidate-sampling bounds and corpus contents are unchanged; the
deterministic older-sample phase now hashes the full question. Embedding input
counts are unchanged. Retrieval-quality impact remains unmeasured; no inference
or GPU work was performed.

### CPU validation design for the v5 history-derived candidate (2026-12-04)

A separate [validation design draft](../../work/history_derived_relation_candidate_validation_design_20261204.md)
sets out how to measure candidate correctness independently of a model-reported
relation, with fixed-mapping and variable-mapping strata, fresh probes, and
negative controls. One completed fixed-mapping pair was replay-scored after
the fact: three verified positive examples supported a candidate that scored
12/12 against the task key; both model arms scored 0/12, and the candidate
would turn all 12 wrong answers into correct answers in each arm. This is one
descriptive task and does not establish transfer or a behavioral effect. The
answer-free report digest is
`sha256:cbb41d7448d0cfa6fe271843199b8d2dba0dd3bd03c8acec94ad7d1b275c1a16`.
Prompt reconstruction under current source exceeded the historical prompt
budget, so the scorer instead verifies the saved pair plan, task commitment,
receipts, and source-record/example digests directly. No Hermes or GPU work was
performed.

The existing variable-mapping application cohort must not be used as an
unconditional candidate-reliability estimate: its held-out preflight requires
the history candidate to match the hidden mapping, so its results are
conditional on a correct candidate. A companion audit over all 18 frozen
mapping slots is specified in the design draft; it should report mismatched
and withheld candidates before the application admission gate. The frozen v3
source cohort currently has 36 task plans but no source receipts, so that
audit is not yet runnable.
