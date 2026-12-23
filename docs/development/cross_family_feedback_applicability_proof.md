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
the registry mapping digest, and explicit non-authority limits. It omits raw
source answers. Verification reconstructs the proof from the supplied
owner-resolved packets before execution. The deterministic executor also
checks target probe ranges and returns no result for an invalid proof or
out-of-range probe.

## Integration boundary

The generic-family exclusion remains the default. The proof helper does not
change task schemas or ordinary prompt construction. A future experiment
preflight must bind the proof to its frozen target task and arm protocol, use
only the proof's answer-free projection in the target prompt, and keep the
source records available to the owner for re-verification. The helper alone
does not establish that such a prompt was constructed or delivered.

The focused CPU tests use synthetic owner-packet fixtures to check exact
binding, registry mismatch rejection, recurrence-context rejection, proof
tampering rejection, and bounded deterministic execution. They do not score a
cohort, establish transfer performance, or demonstrate durable learning.
