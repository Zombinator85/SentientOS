# Binary policy-history task acquisition kernel

This CPU-only workbench kernel connects the existing history-selected binary
query policy to one task's finite candidate set and acquisition probes. It
returns the existing independent scorer's program-response packet and a
non-authoritative receipt with the query, feedback, and candidate-filter
work counts.

The caller must verify the selected policy receipt, task-family restriction,
candidate archive binding, and evidence callbacks before using the result.
The callback protocol accepts only a one-bit prediction-match result and a
reference to independently verifiable evidence. It rejects extra feedback
fields, including a target output value. The kernel itself does not qualify
the candidate, score held-out inputs, persist procedures, or provide process
isolation.

The kernel also exposes a restartable session API. The caller can create a
JSON-safe session, request one oracle feedback bit, persist and reload the
session, then apply the one-bit evidence with a verifier created inside the
runner process. The caller's verifier must enforce the feedback contract,
including any signature checks required by its custody protocol. The state
binds the selected policy, candidate archive, task,
remaining probes, prior feedback references, and work counts. This lets a
future supervisor separate runner and oracle invocations without serializing
Python callbacks or passing target outputs to the runner. The session digest
is a structural integrity check; it is not an authentication or scoring
receipt.

The baseline scorer now has a complementary oracle operation that replays the
history-selection receipt and selected query against JSON-safe inputs before
signing one binary match bit. Its history-evidence verifier and signing key
are supplied by the trusted oracle process; callback objects are not included
in the serialized selection inputs. The returned packet omits the raw target
output and binds the feedback to the task, task family, policy receipt,
candidate archive, probe pool, query, and sequence index. This API does not
launch isolated processes or establish that caller-provided files are
inaccessible to the acquisition runner.

The trusted cycle-oracle command also accepts a
`binary_history_feedback` request. It loads the sealed baseline bundle from
the custodian-only private directory, verifies its freeze, implementation
pins, candidate archive, task, selection, and query, then publishes the signed
one-bit response through the existing oracle result path. The request contains
the selected query and its bindings; the private task roster, reference
program, signing key, and target output stay in the oracle process. This
provides the feedback endpoint for the baseline runner, not a complete
multi-generation experiment or an independent score by itself.

The WSL process adapter routes each baseline arm to a dedicated runner
identity and fixed step entrypoint. The entrypoint accepts `begin` and
`advance` packets, checks custodian-owned inbox permissions, verifies the
oracle signature before applying feedback, and publishes only a digest-bound
answer-free response. The lifecycle supervisor can validate and account for
these runner steps.

The trusted cycle-oracle command also accepts a `binary_generation_close`
request with a complete arm/task-to-response-name roster. It checks the
current freeze and implementation pins, verifies each final runner packet and
acquisition receipt digest, then delegates the all-arm qualification barrier
and held-out scoring to the baseline scorer. Its signed result includes the
runner and acquisition receipt digests. This endpoint does not validate the
selector-history ledger or complete lifecycle process-cost receipts, so it is
a generation-scoring adapter, not a complete cumulative acquisition cycle.
End-to-end source acquisition, history selection across generations, and the
complete cost ledger remain prerequisites to running the full baseline.

The baseline generation close now also signs each arm/task's acquisition
receipt digest, query-policy selection receipt digest, and selected query-policy
ID. This preserves the runner-to-acquisition-to-selector binding inside the
close attestation so a later oracle request can derive target outcome records
without trusting an unauthenticated sidecar. It still does not replay those
selections against their historical inputs; `selector_history_validated`
remains false until that replay and cross-generation inventory are implemented.

The source-close scorer can derive replayable acquisition-strategy outcome
records from its signed paired-policy receipt. The trusted oracle now has a
`binary_history_policy_selection` action for the static-relevant and
irrelevant-history baseline conditions. It re-verifies the signed source close,
reconstructs the source outcome records, and binds the selection receipt to the
source-close digest. Static-relevant selection explicitly admits the source
candidate archives; irrelevant-history scans the same records while allowing
only the disjoint target archive. The matching count is checked before a
receipt is returned. This is a protocol adapter, not evidence that a cohort
used the action or that history improved acquisition.

The corresponding `binary_history_feedback` request can replay the same
history-conditioned selection before signing one query feedback bit. The
request includes the history condition and sealed source-close result name, so
the oracle checks the same selected policy and receipt digest as the selection
action. Cumulative-history selection remains unavailable: generation-close
results do not yet emit the validated, replayable selector-history ledger
needed to bind prior target generations. Complete process-cost accounting also
remains unvalidated.

History records are scoped by both task profile and candidate procedure
archive. A task-family transition can change the archive while keeping the
same query profile. In that case the selector ignores records for the other
archive unless the caller supplies the explicit set of compatible historical
archive digests. That scope is included in the selection receipt and must be
replayed by the caller; supplying it does not itself establish that the
procedures are semantically transferable.

The binary adapter also permits the generic selector's default profile scope:
when `history_task_profile_digests` is `None`, verified history with the
current query profile can be considered. This supports source and target
families that share the declared profile while retaining separate task IDs
and an explicit archive compatibility allowlist. Callers that pass an
explicit historical profile list continue to use the selector's existing
scope checks.

The custodian can now generate and seal the answer-bearing baseline target
cohort and source roster, their shared candidate archive, and an implementation
freeze beneath the existing WSL private directory. Only digest and count
summaries leave the custodian process. This prepares immutable inputs for a
later run; it does not itself provide runner releases, oracle feedback routing,
source acquisition, generation history, or a complete pilot lifecycle.

Tests of this kernel establish only its deterministic packet and validation
behavior. They do not establish acquisition efficacy, independent custody,
history-guided improvement, retention, or transfer on an experimental cohort.
An OS-isolated runner, an integrated lifecycle that invokes the history
selection action, complete lifecycle cost bindings, cumulative generation
history, and a separately scored frozen cohort are still required for those
claims.
