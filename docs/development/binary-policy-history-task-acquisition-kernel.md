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

Tests of this kernel establish only its deterministic packet and validation
behavior. They do not establish acquisition efficacy, independent custody,
history-guided improvement, retention, or transfer on an experimental cohort.
An isolated runner and separately scored, frozen cohort are still required
for those claims.
