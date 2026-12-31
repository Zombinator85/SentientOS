# Binary-feedback candidate acquisition

## Mechanism

The experimental workbench ranks a bounded pool of candidate procedures by
how evenly a supplied probe partitions their predicted outputs. The selected
query exposes a probe and a digest of one candidate prediction, not the target
output. An evaluator can answer with one boolean label: whether the target
output matches that prediction. The update path receives only that label and
returns candidates from the matching or nonmatching partition. A verified
feedback sequence binds each query, response, and distinct evidence receipt
before replaying the sequence.

Verified sequence replay computes one output digest per distinct candidate
program and probe, then reuses that in-memory index for later query and
feedback checks. The index is bound to the probe-pool digest, is not included
in the returned receipt, and is discarded when replay returns. The receipt
reports the initial program/probe executions and the repeated executions this
cache avoided. Its uncached counterfactual charges each query's full
distinct-program by probe-pool search and, for feedback verification, one
prediction per distinct current program. The feedback verifier reuses the
representative's prediction from that pass instead of executing it twice.
These are implementation-cost counts, not model-call or
evaluator-feedback counts.

The implementation caps candidate, probe, and program-evaluation counts. It
does not qualify candidate procedures, read target-output values, persist
procedures, write resident memory, or grant execution authority. Candidate
eligibility and any transfer permission remain the caller's responsibility.

## Matched feedback budgets

The WSL runner and lifecycle adapter accept an optional `max_feedback_labels`
on a begin request. This sets the same upper bound for matched query-policy
arms while preserving the existing default of querying until the candidate is
unique or no discriminating probe remains. If the cap is reached with multiple
programs still alive, the runner abstains and returns the bounded query and
feedback costs; it does not choose an arbitrary survivor. Reports should show
the configured cap and actual labels separately, since a policy can terminate
early after identifying a unique program.

## Evidence boundary

The focused CPU tests use synthetic procedures and fixture evidence verifiers.
They check bounded query selection, candidate partitioning, tamper rejection,
evidence-bound sequence replay, and runner enforcement of the optional feedback
ceiling. They do not establish that binary feedback
is sufficient for useful acquisition, reduces acquisition cost, or transfers
across task contexts. Those claims require a separately frozen, independently
scored comparison with sealed evaluation and held-out answers, measuring the
feedback and search costs of each arm.
