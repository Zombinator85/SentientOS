# Alternate-support cohort freeze — pre-inference amendment

This amendment records the final pre-inference candidate selection for the
alternate positive-support validation. The preregistered protocol requires
full probe vectors to be unique and disjoint from prior plans in the same task
family.

The first 18 candidates that passed owner reconstruction included two full
probe-vector overlaps with prior task-family plans. They were excluded before
inference. Candidate selection continued in the already committed roster
order, applying the same owner preflight and vector-overlap rule, until 18
eligible pairs were available. No model output or score was observed during
selection.

- Candidate outcomes at freeze: 20 passed owner preflight, two of those were
  excluded for prior-vector overlap, 14 were excluded before inference, and 14
  later roster entries were not evaluated after the cohort was filled.
- Frozen cohort: 18 pairs, with 12 probes per arm.
- Full vectors: unique within the cohort and disjoint from all 179 previously
  observed unique vectors among 197 scanned same-family task plans.
- CPU execution checks: all 18 passed; inference had not started.
- Private cohort commitment: `sha256:0c81410f59752627aed53fc9ac1436e7afbbabfb15b149c317d218eb570baaa0`.
- Private deterministic-selection commitment:
  `sha256:c2c44b979d59ba2462a90d0643f93d43e71a463ac1629f650105703d0d450035`.
- Private execution-check commitment:
  `sha256:b1202f0ddb86cc9736bca17c668ba789d531c9f130eead9bbf45c9e90703ca97`.

The selected seeds, probe vectors, history identifiers, prompts, and raw
preflight artifacts remain private. This amendment records only sanitized
counts and commitments. The frozen gate and scoring plan are unchanged.
Inference remains one-shot, shadow-only, and non-authoritative.
