# Cumulative acquisition v5 evidence audit

**Status:** preserved local CPU evidence reviewed; the cohort was not rerun.
This note records aggregate findings only. Private task material, answer keys,
raw receipts, and machine-specific paths remain in private custody.

## Evidence identity and integrity

The local audit identifies the experiment as `cumulative-acquisition-v5` and
uses a separately enumerated flat-hypothesis reference plus a reference
executor. The frozen protocol digest is
`sha256:34daa2df5d6d701a197433b2748e53be85c72395a0ebddf880d40f578d5a132d`.
The freeze digest is
`sha256:1f44bd603ff29e9b7656086679c10b328f8d8e1b757cf315f67393f8bb355cb2`.
The run-results digest agrees between the independent audit and the matched
search-cost report:
`sha256:6100e062bfe0412acfe0112476927ffe0f8301a78971584c3d2b34d57c1ca48b`.

The saved integrity recheck reports all listed checks passing, zero source
probe overlap, no CUDA use, and no answer-key access by the recheck. The
acquisition-cost audit records that it read no held-out values and did not
open the answer key. The independent scoring audit records answer-key access
only after its receipt gate.

## Recorded outcomes

Each arm contains 20 trials. On the 120 held-out items per arm:

| Arm | Selected | Abstained | False unique selections | Held-out correct |
| --- | ---: | ---: | ---: | ---: |
| Context withheld | 0/20 | 20/20 | 0 | 0/120 |
| Finite grammar, no history | 20/20 | 0/20 | 0 | 120/120 |
| Prior qualified archive composition | 20/20 | 0/20 | 0 | 120/120 |

The audit reverified 20 selected context-transfer bindings. Saved feedback
labels differed from the no-history comparison in zero cases, so these results
do not show that earlier outcome labels changed subsequent selection.

## Acquisition work measured

The matched cost report measures candidate filtering: replay each surviving
candidate once per revealed support row, then carry survivors forward. It
reports:

| Arm | Candidate program pool | Distinct function pool | Candidate replays | Mean replays per target |
| --- | ---: | ---: | ---: | ---: |
| Finite grammar, no history | 208,494 | 208,494 | 4,172,116 | 208,605.8 |
| Prior qualified archive composition | 400 | 39 | 9,780 | 489.0 |

The archive-composition arm used 99.7656% fewer candidate replays, about
426.6 times fewer, at the same recorded selection and held-out accuracy. The
archive materialization record contains 20 stage-two qualified skills and a
40-skill combined archive; it records 240 held-out validation rows replayed
after fresh-process restoration.

## Limits and next implication

This is evidence of reuse and extension of qualified procedures in a finite
synthetic DSL. The second-stage rotation operator bank was specified by the
experimenter. The matched replay metric excludes composition construction,
archive verification, hashing, and pre-acquisition costs, so it is not a full
lifecycle cost comparison. The archive materialization record also says
ordinary memory writeback was false and production eligibility was false.
These artifacts do not demonstrate autonomous operator discovery, outcome-
guided selection, resident-memory learning, or model learning.

The next useful comparison should preserve the matched competence result while
measuring full lifecycle costs and varying the acquired library on fresh
tasks. It should separately measure whether prior feedback changes selection;
the current result supports a candidate-space reduction claim, not a claim
that historical feedback improved the acquisition policy.
