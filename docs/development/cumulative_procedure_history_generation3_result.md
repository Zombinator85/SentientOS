# Cumulative procedure history: generation-three result

**Status:** Completed CPU-only paired cohort, independently scored. This is a
bounded result in a synthetic procedure-composition family. It does not
establish durable learning or general cognition.

## Frozen design and evidence

The cohort used the same 38-procedure archive and selector in both arms. It
covered 20 experimenter-defined target behaviors. Each behavior had two
history tasks and two fresh-context evaluation tasks. The history-enabled arm
could use independently scored outcomes from the history tasks; the control
used the same selector with history withheld. Both arms used the same current
support and qualification examples, candidate library, and held-out inputs.

Saved source-transfer scoring reports 3,040 independently replayed transfer
rows, all passing. The history phase reports 1,480 candidate-outcome records
and 40 qualified records from 120 feedback labels. Evaluation used another
120 feedback labels across 40 paired tasks; each task's labels were shared by
the history-enabled and history-withheld arms. Held-out labels were opened
only after the complete evaluation run.

A read-only integration audit recomputed the protocol and freeze digests,
verified all 13 implementation pins and saved private-key custody digests and
modes, recomputed all six saved run and score digests, and checked their
cross-bindings and aggregate results. It did not rerun source attempts, the
cohort, or the independent scorer. No private key contents or raw receipts
are included here.

Recorded evidence digests:

- Protocol: `sha256:bd04a074f4c75daedd683c6782cbb391ce685792fade2a4c85866920d1d99ac5`
- Freeze: `sha256:2b279f5d3b7d2f6bd0767db838fa953a0ab8dedcd03edae13461598810029b47`
- Source-transfer score: `sha256:ad4809e0c7c1946dcfd999b9315fc44a85833e186e71148ff26f16d780ad3998`
- History score: `sha256:fab7278aa1c70f79957b4db14e395ec330e6b9d06c7b3517a25a7fcb67710e25`
- Evaluation run: `sha256:858dee69ed212ba5779366c754d6fc5bcd40e9d9cd2817bc55fd45a00ed4c471`
- Evaluation score: `sha256:b3882866c6e2f54822e52b20eb068dbb265bb8d926061ce246abbf202be7cbc9`

## Paired evaluation

| Measure | History withheld | History enabled |
| --- | ---: | ---: |
| Evaluation tasks qualified | 1/40 | 40/40 |
| Qualification predictions correct | 2/80 | 80/80 |
| Held-out predictions correct | 12/480 | 480/480 |
| Candidate-example evaluations | 80 | 80 |
| History records scanned | 0 | 2,960 |
| Selector work units | 0 | 4,440 |

The history-enabled selector used earlier acquisition outcomes to select
procedures that qualified and executed correctly on fresh recurrence
contexts. The paired scores therefore support improved procedure selection in
this fixed task family.

## Cost and limits

History acquisition used 120 feedback labels, and evaluation used another
120 labels shared across paired arms. The result does not show that experience
reduced evaluator information or total lifecycle cost. The evaluator defined
the target profiles and procedure family; the selector reused history for the
same profiles. The
saved scores do not provide a full wall-clock or memory comparison, and the
paired result does not establish autonomous task discovery, model-weight
learning, transfer beyond the tested family, persistent resident writeback,
durable learning, or general developmental cognition. No Hermes inference,
CUDA, or GPU use was part of the cohort.
