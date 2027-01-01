# Native cycle confirmatory preparation timeout

## Observed failure

The 402-target, three-generation CPU lifecycle stopped during custodian
confirmatory preparation. Its validated process-failure receipt records the
fixed 900-second timeout; the supervisor terminated the child before a
complete confirmatory roster summary was returned. No target generation was
independently scored, so this attempt is an operational failure rather than a
null or negative cognition result.

The partial run remains in private custody. It is not reusable as a completed
cohort, and its evidence must not be modified to make a retry appear
continuous.

## Bounded execution adjustment

The confirmatory-preparation action now has a 1,800-second wall-time bound,
with the same maximum CPU limit for its isolated child. Other custodian
actions retain their 900-second bound. This is an execution allowance only;
it does not change task generation, acquisition, qualification, scoring, or
the scientific protocol, and it does not establish that a fresh preparation
will complete within the new bound.

A further attempt must use a distinct run namespace and be audited from its
own frozen protocol and receipts. GPU, CUDA, and model inference remain
disabled.
