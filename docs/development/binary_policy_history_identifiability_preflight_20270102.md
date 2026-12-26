# Binary policy history: target identifiability preflight

**Status:** CPU-only implementation and focused tests; no cohort has been
frozen or run under this protocol. This is a new baseline design and does not
revise the archived #4023 results or any prior scored cohort.

## Motivation

An answer-free audit of the preserved #4023 pilot found that every target
survivor agreed with the reference on all remaining acquisition,
qualification, and held-out probes. Thus minimum-depth certificates alone
did not show that the acquisition inputs distinguished the target from other
candidate programs. This explains why the earlier pilot cannot establish a
useful acquisition-cost comparison, even though its scored results remain
valid for the frozen roster and implementation.

The updated preflight addresses this specific limitation before any future
freeze. It has two explicit constraints:

1. Target programs use a versioned canonical normal form that excludes known
   redundant encodings from the finite search archive.
2. The custodian checks that the target's output signature on acquisition
   examples is unique among all candidates in that archive. If needed, it
   searches a bounded input domain for a distinguishing replacement while
   retaining the existing finite minimum-depth certificate.

The resulting archive has 85 candidates across target and source families;
each target-family archive has 25 candidates. Acquisition retains eight
examples per target. The check is finite and archive-relative: it establishes
uniqueness on the frozen acquisition examples, not semantic uniqueness over
all possible strings or outside the declared grammar.

## Interpretation and gates

The implementation tests exercise cohort generation and archive-relative
identifiability only. They are not model evaluations, acquisition outcomes,
or evidence of durable learning. Before a confirmatory run, the updated
protocol and implementation must be pinned, and the automated custody
isolation preflight, matched controls, independent scorer, and complete
lifecycle accounting must pass. The historical cohort and its receipts must
remain immutable.
