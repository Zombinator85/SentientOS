# Cumulative procedure history: generation 3 result

**Status:** Completed CPU-only paired experiment, independently scored from
the recorded run. This report summarizes a bounded synthetic procedure task
family; it does not establish general cognition or model learning.

## Frozen design and evidence binding

The cohort used one 38-procedure archive and one fixed selector across both
arms. It covered 20 target behaviors, with two history tasks and two
evaluation tasks per behavior. Each evaluation task used two qualification
probes and 12 held-out inputs. The independent scorer reports that all 3,040
source-to-context transfer rows passed exact replay.

Recorded receipt digests:

- Protocol: `sha256:bd04a074f4c75daedd683c6782cbb391ce685792fade2a4c85866920d1d99ac5`
- Freeze: `sha256:2b279f5d3b7d2f6bd0767db838fa953a0ab8dedcd03edae13461598810029b47`
- Source-transfer score: `sha256:ad4809e0c7c1946dcfd999b9315fc44a85833e186e71148ff26f16d780ad3998`
- History score: `sha256:fab7278aa1c70f79957b4db14e395ec330e6b9d06c7b3517a25a7fcb67710e25`
- Evaluation run: `sha256:858dee69ed212ba5779366c754d6fc5bcd40e9d9cd2817bc55fd45a00ed4c471`
- Evaluation score: `sha256:b3882866c6e2f54822e52b20eb068dbb265bb8d926061ce246abbf202be7cbc9`

A read-only integration audit recomputed the protocol, freeze, and score
digests; checked the nine public artifact file bindings; and matched all 13
implementation pins against the captured source snapshot. It did not rerun
the cohort, reproduce the score, or read private answer keys. The independent
scorer's recorded procedure replay and this later integrity check are distinct
forms of evidence.

## Paired results

| Measure | History withheld | History enabled |
| --- | ---: | ---: |
| Evaluation tasks qualified | 1/40 | 40/40 |
| Qualification predictions correct | 2/80 | 80/80 |
| Held-out predictions correct | 12/480 | 480/480 |
| History records scanned | 0 | 2,960 |
| Selector work units | 0 | 4,440 |
| Evaluation candidate-example executions | 80 | 80 |

The history bank consumed 120 feedback labels. Evaluation consumed another
120 labels in each arm. The result therefore shows a qualification and
held-out execution advantage from scored history in this fixed task family,
with visible selector work and history-construction cost. It does not show a
reduction in the labels needed for a successful evaluation task or a measured
whole-lifecycle efficiency gain.

## Scope

The result supports history-conditioned selection among procedures for the
same experimenter-defined target profile. It does not test whether retained
experience helps acquire a new profile, reduce the cost of later acquisition,
transfer to arbitrary tasks, or improve the underlying language model. No
resident memory writeback, CUDA, or model inference was part of this cohort.

The cohort's private keys and raw receipts remain in private custody and are
not included in this repository change.
