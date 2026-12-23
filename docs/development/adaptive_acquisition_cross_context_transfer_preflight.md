# Cross-context transfer preflight

## Purpose and status

The CPU-only preflight builder creates an answer-free, digest-bound record for
one previously qualified procedure and a fresh target task. It checks whether
a candidate can be considered by a later, explicitly authorized experiment.
It does not qualify the procedure for the target, select it at runtime, or
establish transfer or learning.

The builder and verifier are implemented in
[`adaptive_acquisition_cross_context_transfer_preflight.py`](../../sentientos/adaptive_acquisition_cross_context_transfer_preflight.py).
Focused fixture tests cover its binding and rejection rules. No resident
retrieval path consumes the artifact, and the preflight does not freeze or run
a cohort.

## Required bindings

A preflight record binds:

- The source record and task digests, task family, stable recurrence context,
  and qualification receipt references.
- The fresh target task digest, family, and stable recurrence context, with an
  explicit verified assertion that the contexts differ.
- The active model identity digest and the source lesson's qualification
  references.
- For a different task family, independently verified, answer-key-sealed
  source-to-target transfer evidence bound to the same source and target scope.
  Source acquisition alone is not enough to qualify cross-family reuse.
- The target probe commitment and an independently verified inventory of prior
  probe exposure, with disjoint input sets.
- The exact prompt projection and the implementation revision digests used to
  render the candidate.
- An explicit candidate-only posture: the record has no authority, is not
  current truth, and does not qualify transfer.

Construction is read-only over source evidence. The record excludes target
answer values and must not copy source answers into a target prompt.

## Rejection conditions

The verifier rejects missing, unstable, or identical recurrence contexts;
changed source or qualification digests; absent or unverified transfer
references where scope changes; model-identity drift; target-input overlap;
changed prompt projection; and any preflight containing target answer values.

The tests exercise these fail-closed cases, including answer-field exclusion,
probe overlap, missing evidence, identity drift, and prompt-projection drift.
They use fixture verifiers and do not establish private custodian receipt
custody or empirical applicability.

## Runtime boundary

The preflight artifact is not a runtime permission. If a separately reviewed
experimental exposure path is added later, it must render the bound source as
a distinct transfer-candidate packet that preserves provenance and source
context, and it must record the preflight, source, target, and model digests in
the invocation receipt. The control arm receives no candidate packet. Ordinary
owner retrieval and its context filter remain unchanged, and a candidate packet
must not be written into retained memory.

The preflight module now provides a packet builder for preparing that
experiment input. It first revalidates the complete preflight, then requires a
separate projection receipt bound to the exact source record, source context,
target task, target context, model identity, and projection digest. It rejects
common answer and held-out-result fields in the projection. The resulting
packet is only a data artifact: this function does not place it in a resident
prompt, invoke a model, qualify transfer, or write memory. A future runner must
still be separately reviewed and must preserve the control-arm and custody
rules above.

## Evidence and claim limits

The artifact verifies only that the source and target bindings, receipt
references, disjointness evidence, and prompt projection satisfy the preflight
checks. For a new recurrence context within the same task family, it records a
candidate for a later transfer experiment; it does not qualify the procedure
for that context. A different task family additionally requires prior
independent transfer evidence. Neither case shows that a model used the source
or that acquisition became cheaper. Those claims require a separately frozen
experiment, independent scoring, complete cost accounting, custody checks, and
fresh held-out evaluation after restart.

Keep source acquisition cost separate from target-stage cost. Report the
source cost in any lifecycle comparison; a lower marginal target cost alone
does not establish lower total acquisition cost or recursive improvement.

The packet builder's fixture tests verify digest and receipt binding, projection
drift rejection, and answer-field rejection. They do not establish that a model
receives or uses the packet, that a procedure transfers, or that acquisition
cost falls.

## Implementation references

- [Preflight builder and verifier](../../sentientos/adaptive_acquisition_cross_context_transfer_preflight.py)
- [Focused CPU tests](../../tests/test_adaptive_acquisition_cross_context_transfer_preflight.py)
- [Lifecycle cost ledger](../../sentientos/durable_learning_cost_ledger.py)
