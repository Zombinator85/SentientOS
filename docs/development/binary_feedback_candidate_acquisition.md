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
cache avoided; these are implementation-cost counts, not model-call or
evaluator-feedback counts.

The implementation caps candidate, probe, and program-evaluation counts. It
does not qualify candidate procedures, read target-output values, persist
procedures, write resident memory, or grant execution authority. Candidate
eligibility and any transfer permission remain the caller's responsibility.

## Evidence boundary

The focused CPU tests use synthetic procedures and fixture evidence verifiers.
They check bounded query selection, candidate partitioning, tamper rejection,
and evidence-bound sequence replay. They do not establish that binary feedback
is sufficient for useful acquisition, reduces acquisition cost, or transfers
across task contexts. Those claims require a separately frozen, independently
scored comparison with sealed evaluation and held-out answers, measuring the
feedback and search costs of each arm.
