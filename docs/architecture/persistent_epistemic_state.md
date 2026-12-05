# Persistent epistemic state

The bounded resident lifecycle is specified in
[`resident_epistemic_development.md`](resident_epistemic_development.md): explicit
World-State rules drive separately admitted evidence and CAS state stages, and
resulting positions become cognitive context only on a later tick.

SentientOS now distinguishes five longitudinal substrates: World-State is current sourced evidence; the self-model is an evidence-bound representation of system condition; developmental history is retained interpretation; canonical memory is retained experience/user/context under memory law; and epistemic state is a persistent system-owned position over an explicit proposition. Authority remains permission to decide or act. None substitutes for another.

## Invariant and custody

**No epistemic-state delta without an attributable epistemic update event.** `PersistentEpistemicStateOwner` uses an explicit custody root, immutable content-addressed proposition and evidence records, immutable state generations, and a paired append-only event chain. Reconstruction checks every digest, predecessor, and paired event. Advancement is compare-and-swap; stale proposals fail rather than rebasing. There is no ambient discovery or legacy import.

Direct proposition lookup verifies the stored bytes against canonical JSON before
recomputing content identity. This matches collection reconstruction and rejects
duplicate-key or otherwise noncanonical encodings even when they parse to the
same proposition values.

On Windows, a missing store root may be created as one child beneath an
existing private-ACL parent; missing ancestors and broadly accessible parents
are rejected. The owner verifies the inherited ACL and parent identity before
creating its private child collections. Immutable records use the native
handle-bound no-replace publisher;
identity separators are encoded in portable file names. A root-identity-bound
mutex serializes compare-and-swap, and recovery completes storage-only
transaction pairs while leaving admission-bound incomplete pairs untouched for
separate admission-aware recovery; the storage owner does not recreate them from
state alone. The runtime test demonstrates interrupted
publication recovery, later contradiction revision, restart reconstruction, and
the resulting contested evidence packet. This establishes custody and context
composition with controlled records; it does not establish truth or beneficial
real-model adaptation.

The separately admitted mutation controller also writes Windows operation
intents and mutation receipts through the native publisher when its receipt root
and child collections already exist with private ACLs. Recovery can derive a
missing receipt only from the exact verified intent, admission, and committed
state; it never replays an interrupted evidence append or state transition.
When epistemic development is explicitly enabled, companion startup creates
those folders beneath the existing private cognition state root and verifies
each inherited ACL. Controller construction remains non-mutating; a missing or
broad parent prevents initialization.

A proposition identity hashes a bounded semantic key: schema, namespace, subject, predicate, bounded object, polarity, qualifiers, temporal scope, context scope, and class. Display text is excluded. Meaning changes create a new proposition connected by `refines`, `narrows`, `broadens`, `supersedes`, `contradicts`, or `related_to`; old evidence stays on its original proposition.

Evidence bindings retain exact source identity and digest, schema/class, observation time, relation, freshness, reliability posture, withdrawal, and one of `same_source_derivation`, `shared_upstream_evidence`, `repeated_observation`, `independently_sourced_observation`, `duplicate_alias`, or `unknown_dependency`. Mechanical posture reports absence, support, contradiction, mixed evidence, staleness, withdrawal, and dependency limitations. It is not a vote or truth oracle.

Corroboration counts active, current directional bindings. When an independently
sourced binding has no explicit dependency group, its source class, schema, and
artifact ID identify its fallback group. Repeated bindings from the same source
remain one source even if they carry different group labels. Explicit dependency
groups and exact upstream-binding links join dependent sources transitively.
The upstream graph can pass through retained inactive bindings; those records
identify shared provenance without contributing evidence to the current posture.

An evidence binding's optional `superseded_by` pointer must resolve to another
stored binding for the same proposition. The owner rejects dangling or
cross-proposition pointers on append and during full-store verification; a
supersession marker therefore cannot silently suppress context without a
custodied successor.

The pointer alone does not remove evidence from an epistemic position or alter
its support/contradiction posture. Active membership changes only through an
attributable update event. A superseded, unintegrated context binding is omitted
from the pending-context projection, where its pointer must resolve to the
custodied successor.

The evidence relation determines whether a binding supports or contradicts a proposition. `reliability_posture` supplies that direction only for `predictive_outcome`; for relations such as `contextualizes`, `undercuts`, or `reliability_evidence`, it cannot turn the binding into proposition support or contradiction.

The v2 state schema introduced evidence-relation-based membership. New v3
positions also derive aggregate freshness only from directional evidence.
Existing v1 and v2 state digests remain verifiable under their original stored
membership and freshness rules, while model-facing support and contradiction
summaries are re-derived from the exact evidence relations.

For v3 positions, aggregate freshness is derived only from active bindings
that support or contradict the proposition. A current contextual note cannot
refresh a position whose directional evidence is stale or unknown.

Positions use `unknown`, `suspended`, `provisionally_supported`, `supported`, `contested`, `provisionally_contradicted`, `contradicted`, or `superseded`. Confidence is absent by default. A numeric representation is permitted only as an explicitly structured value bound to its update rule, assumptions, dependence model, prior, and result; the owner supplies no universal weights.

Update reasons include initialization, new evidence, withdrawal, contradiction, duplicate correction, dependency correction, reliability revision, proposition refinement, update-rule correction, calibration outcome, and operator/error correction. This permits a correction without new external evidence and permits an attributable no-op. Model candidates remain proposals checked against exact predecessor and evidence custody; the deterministic owner commits.

Operator assertions entering through World-State `operator_input` sources are
adapted as `contextualizes` evidence with unknown dependency and the
`operator_assertion_unverified_context_only` reliability posture. Even a
configured rule that requests support or contradiction cannot turn a reported
correction directly into a directional position update. A later update needs a
separate source adapter that establishes the applicable evidence relation and
provenance; the assertion alone remains useful context for cognition.

The bounded mutation controller implements two independent transactions. An explicit source proof must exactly match an evidence binding before an exact evidence-stage admission can append it and produce an immutable receipt. A canonical candidate then binds the proposition, nullable predecessor (including a genuine `None` initialization predecessor), exact evidence set, stance, reason, rationale, uncertainty, model identity, schema, and all-false authority. A different exact state-stage admission permits deterministic validation and owner-level CAS. Neither stage accepts the full capability envelope or the other stage's effect set.

## Composition and boundaries

Resident cognition receives four separately typed channels: current World-State evidence, prior self-model, prior epistemic state, and developmental history. The epistemic projection binds proposition/state identities, generations, and evidence-set digests. Before inference, the owner verifies custody and captures the exact immutable update/state inventory as an epistemic epoch; only paired states in that capture are eligible. The predecessor chain orders generations; each integer tick marks its logical eligibility boundary, and bounded processing may append multiple generations at one tick. The daemon's string tick is never parsed, hashed, or treated as epistemic chronology. A second inventory comparison fails closed on concurrent advancement. Current evidence outranks a stale prior for current-condition reasoning while both remain visible.

Plan-only allocation marks a positive position as `verified_positive_current`
only when its active evidence is support-only, dependency-resolved, and has at
least two independent groups with current support evidence. Context-only,
stale, and unknown bindings do not satisfy that corroboration threshold. A
positive stance with insufficient current corroboration remains available for
review but cannot silently qualify a tagged goal.

Corroboration grouping follows upstream binding links from active evidence
through the retained dependency catalog. Unrelated historical records do not
enter the grouping graph; withdrawn records remain relevant when active
evidence names them as ancestors. Missing ancestors still share their exact
binding identity, conservatively preventing duplicate descendants from being
counted as independent.

Version 8 semantic projections also carry verified, digest-bound proposition
relations when both endpoints have eligible prior positions and at least one
endpoint is selected. The relation is repeated in each selected endpoint's
packet and remains a recorded historical link, not truth or authority. Context
assembly keeps `contradicts` and `supersedes` endpoint packets together when
both are in the projection. When a bounded projection has room beyond its
priority-ranked positions, it selects the connected contradiction/supersession
component before unrelated history, in deterministic breadth-first order. A
one-position cap retains the prioritized position and carries connected peers'
canonical meanings for its incident relations with the omission summary. If
the state cap otherwise omits one endpoint of an incident relation, its
canonical proposition meaning accompanies that relation and its state remains
summarized as omitted; the projection validator rechecks that proposition
identity. If
the input budget cannot carry a projected pair, it omits the pair and records
the relation digest. Prompt instructions explicitly forbid treating an omitted
relation or endpoint as absent or resolved. Older projection versions retain
their existing identity formats. Deterministic fixtures establish projection
and budget behavior; real-model use remains unverified.

Ordinary companion responses now return `epistemic_state_ids` for stored
positions whose complete semantic packets reached the prompt and materially
influenced an answer. The parser checks each ID against those delivered packets,
and the durable cognition
observation records those citations beside the projection's state IDs and
digests. This makes claimed use observable across the response lineage; it does
not prove that the model reasoned correctly or make the cited position evidence,
truth, or authority. A deterministic matched A/B/A integration fixture verifies
that citations appear with the state, disappear when withheld, and return when
restored, while keeping answer text fixed.

Embodied prediction and maintenance post-adoption comparisons can be adapted
only through explicit evidence adapters. The current embodied lineage adapter
records a validated prediction chain as context; it does not turn a match into
support or a mismatch into contradiction. Any directional relation requires an
adapter that establishes its source and observer conditions. Renderer/model
self-report cannot masquerade as independent corroboration. Calibration custody
resolves the exact forecast state, requires that it belongs to the same
proposition and predates resolution, and requires proposition-owned source
bindings. A foreign proposition's state or binding cannot be smuggled into
calibration merely because it exists in custody.

Calibration records enter a meaning-bearing cognitive projection only after
their exact calibration ID and digest are linked to a `calibration_outcome`
update event. Unreviewed records contribute only to a bounded omitted-identity
count; their label and outcome text remain unavailable to later reasoning. The
proposed calibration-review definition is not registered in the canonical
authority catalog yet, so the runtime review path currently fails closed unless
an explicitly injected review authority is available. See the
[calibration runtime authority proposal](../development/resident_epistemic_calibration_runtime_authority_proposal.md).

Runtime construction is inert unless `SENTIENTOS_EPISTEMIC_STATE_CONFIG` names an explicit custody root, namespace allowlist, projection bound, and cognition-consumption switch. Read-only queries are available through owner methods (`proposition`, `bindings`, `current_state`, and `verify`); mutation remains controller-only.

## Existing surfaces

| Surface | Classification | Relationship |
|---|---|---|
| World-State board/sources | current reusable primitive | current sourced evidence, never overwritten by belief |
| longitudinal self-model | current reusable primitive | distinct prior system representation |
| developmental cognition/writeback | current reusable primitive | consumes the fourth substrate; history remains interpretation |
| embodied consequence | current reusable primitive | first explicit modern evidence adapter |
| canonical/selective memory | current reusable primitive | retention law, not epistemic state |
| Phase-56 claim/evidence ledgers | compatibility/supporting, conversation-only | explicit provenance adapters may nominate material; never auto-promoted |
| `EpistemicLedger` | legacy, uncomposed, UI-facing heuristic | process-local list and numeric vocabulary are not custody |
| `BeliefVerifier` | legacy heuristic/diagnostic | its fixed weighting is not a canonical update rule |
| epistemic status/stance/preflight/research gates | compatibility/supporting or conversation-only | bounded vocabulary/gating, not persistent ownership |
| provisional assertion/evidence diagnostic | diagnostic | evidence inspection, not committed position |
| discernment calibration | compatibility/supporting | no automatic import; explicit source adapter required |

`legacy confidence heuristic != canonical epistemic update`.

The embodied prediction adapter verifies the content identities and cross-links
among the expectation, handoff, renderer report when present, comparison,
attribution, and independent observation before it can create a contextual
evidence binding. Its source is a virtual, content-addressed lineage artifact:
the binding digest commits to each component ID and digest, so changing a
comparison or attribution changes the binding even when the observation stays
the same. The observation remains the underlying event, and the binding leaves
its relation, currentness, and observer independence unresolved; a valid chain
is provenance, not proof that the observation is true or caused by the predicted
action.

Projection v10 can carry a bounded, source-reported classification and count
summary from this embodied lineage as unverified context beside an existing
prior position. The summary is explicitly marked as not independently
recomputed. It is not support, contradiction, truth, or authority, and it does
not create a position where no prior state exists.

Evidence is not belief. Belief is not truth. Belief is not authority. Belief is not policy, goal, permission, effect admission, adoption, memory-retention authority, or World-State replacement. Model proposes; system records. Persistent epistemic state belongs to the longitudinal causal system, not the currently loaded cognitive worker.

The strongest supported claim is structural and repository-bounded: persistent
positions are model-independent, reconstructable, attributable,
provenance-preserving, separately admitted for mutation, and explicitly
composed into later cognition without authority. This does not establish
objective truth, Bayesian optimality, beneficial learning, or real
model-replacement performance. The next frontier is qualifying production
observation adapters, operating them with real evidence, and repeated
longitudinal measurement—not more repository-only composition or confidence
arithmetic.
