# Cumulative procedure history: generation-two v2 result

**Status:** Completed CPU-only paired cohort, independently scored. This is a
bounded result in a synthetic text-rewrite family. It does not establish
general cognition, autonomous task discovery, or durable learning.

## Frozen design and evidence binding

The generation-two cohort used a fixed archive of 24 qualified source
procedures: eight primitive procedures, two two-operation seed procedures,
and 14 three-operation procedures acquired in the preceding generation. The
archive and search were held constant across 15 target profiles and 60 fresh
recurrence contexts. Each profile had two history tasks and two evaluation
tasks. The treatment could use independently scored outcomes from the history
tasks; the control used the same selector with history withheld. Context-bound
source-transfer receipts remained tied to their target contexts.

Independent scoring replayed all 1,440 source-to-context transfer rows, which
covered 5,280 source-procedure input executions. The scorer opened held-out
labels only after the complete paired evaluation run. A read-only integration
check recomputed the protocol, freeze, and saved score digests, verified all
13 implementation pins in the freeze, and confirmed the evaluation score's
bindings to the history and transfer scores. The check used saved score
artifacts; it did not rerun source attempts, open private keys, or inspect raw
run receipts.

Recorded evidence digests:

- Protocol: `sha256:6e085ef5cfbda82c31bdca36a77ff11271a215b1a32c264e9ff822df290cbe56`
- Freeze: `sha256:41ca073cf5898296ec8c982ea636ae4be2ff306de6b43deef5f9e68d85e7557e`
- Independent evaluation score: `sha256:385d8294ec80823c394d3d44da26a2c5560982c64a1b0c145a23b7c9cfe57160`

## Paired evaluation

| Measure | History withheld | History enabled |
| --- | ---: | ---: |
| Fresh tasks qualified | 3/30 | 30/30 |
| Qualification predictions correct | 6/60 | 60/60 |
| Held-out predictions correct | 36/360 | 360/360 |
| Candidate-example evaluations | 60 | 60 |
| History records scanned | 0 | 1,080 |
| Selector work units | 0 | 1,620 |

The history phase independently qualified 30/30 four-operation procedures and
created 540 candidate-outcome records from 90 feedback labels. The 30
evaluation tasks used 90 feedback labels. The treatment selected the target
semantic procedure on all 30 evaluation tasks. The control selected the
stable default; it qualified three tasks and reached 50% held-out accuracy in
three profiles, with zero held-out accuracy in the other 12.

## Cost and interpretation

The full search performed 34,560 ordered-pair evaluations. The treatment also
scanned 1,080 history records and used 1,620 selector work units. These costs
are reported separately; no wall-clock or total lifecycle-cost advantage is
claimed. The paired evaluation shows that access to independently scored
generation-two acquisition outcomes improved selection and qualification
within this fixed task family.

The archive already contained procedures from the preceding generation in
both arms. This cohort isolates access to generation-two history records; it
does not isolate the causal contribution of the preceding generation's
acquisition process. The evaluator supplied the task family and feedback.
The result does not establish autonomous task discovery, transfer beyond the
tested rewrite family, resident writeback, model-weight updates, or general
developmental cognition. No model inference, CUDA, or GPU use was part of the
cohort. Private keys, frozen cohorts, raw receipts, and machine-specific
paths remain outside this report.
