# Cross-family feedback applicability proof

## Scope

The owner can derive provisional affine candidates from source-family
evaluator feedback, while fixed-family history selection deliberately rejects
generic `integer_affine_prediction` records. This CPU-side proof helper
provides a separate applicability check. It does not relabel source records,
change ordinary retrieval, or authorize a candidate by itself.

The builder must receive canonical owner-resolved history packets and a
protocol-bound target task descriptor. It reconstructs the candidate from the
source feedback in those packets, requires an exact source-record binding for
every supporting source, and checks that the derived mapping exactly equals
the target family's registered mapping. Each source binding includes the
record, fact, run, task, score, and feedback digests, feedback count, and
stable recurrence-context identity. Missing, extra, duplicate, changed, or
incomplete bindings fail closed.

The returned proof contains source references, digests, counts, the relation,
the registry mapping digest, deterministic candidate-selection work counts,
and explicit non-authority limits. It omits raw source answers. Verification
reconstructs the proof from the supplied owner-resolved packets before
execution. The deterministic executor also checks target probe ranges and
returns no result for an invalid proof or out-of-range probe.

The target mapping is already present in the fixed-family registry. The
candidate is derived from retained source feedback and accepted only when it
matches that registered mapping. This tests applicability to a registered,
matching target under a controlled contrast; it does not test autonomous
selection among a procedure library or discovery of an unknown target rule.

## Integration boundary

The generic-family exclusion remains the default. The proof helper does not
change task schemas or ordinary prompt construction. An opt-in prompt
projection now re-verifies the proof against the owner-resolved source packets
and target descriptor, then returns only the relation, target binding, proof
digest, aggregate counts, and non-authority limits. It omits source record IDs
and raw answers. A separate CPU preflight builder binds the projection and
owner source proof to a target probe set, a distinct stable target recurrence
context, protocol digest, and implementation revision, then serializes matched
prompts whose only difference is whether the candidate projection is present.
It rejects source task/context/probe overlap and verifies the pair by
rebuilding it. This remains an explicit preflight
primitive; a caller must pin the protocol and source artifacts and record
actual delivery. It does not perform inference or scoring, and it does not
establish transfer performance or learning. The v2 preflight binds bounded
deterministic work counts: history packets and task experiences scanned,
feedback observations used in fitting, relation-fit attempts, distinct
example checks, and candidate-to-target mapping checks. These counts describe
the selection path, not wall-clock time or full lifecycle cost. They exclude
upstream history acquisition, source feedback generation, persistence,
prompt delivery, inference, scoring, and any broader search over alternative
procedure candidates.

The focused CPU tests use synthetic owner-packet fixtures to check exact
binding, registry mismatch rejection, recurrence-context rejection, proof
tampering rejection, the answer-free projection, matched present/withheld
preflight prompts, source task/context/probe overlap rejection, and bounded deterministic
execution. They do not score a cohort, establish transfer performance, or
demonstrate durable learning. The preflight does not measure candidate
selection cost; that remains a measurement requirement for a future
confirmatory experiment.

`work/score_cross_family_feedback_transfer.py` provides a separate
standard-library-only scorer for a future result bundle. It verifies the
preflight digest, exact matched prompt bindings, output digests, and a separately
custodied target key, and reports counts without publishing individual answers.
It does not authenticate invocation receipts, independently reverify the source
proof, or establish causal transfer. Its synthetic fixtures verify scoring
behavior only; they are not experiment results.
