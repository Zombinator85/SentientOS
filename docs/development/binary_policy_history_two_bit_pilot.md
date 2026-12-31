# Binary policy history with a two-label ceiling

## Scope and custody

This CPU-only pilot compared two existing query policies under a fixed maximum
of two signed binary feedback labels per task. It used the existing candidate
archive, history arms, isolated runner, and independent scorer. The frozen
cohort and answer material remain in private custody. This report contains
aggregate summaries only.

The frozen protocol is v7 with a two-label ceiling. The freeze digest is
`sha256:70a12bce89e38c34adacacaa5b2f369f25707fa8f27ed6596181b55ad25a55fd`.
The independent complete-process-cost audit digest is
`sha256:2c725481e4751357adacacaa5b2f369f25707fa8f27ed6596181b55ad25a55fd`.
The audit validated 502 process receipts (230 oracle and 272 runner), including
complete child-process cost accounting. Summed process wall time was 174.498
seconds and summed process CPU time was 92.110 seconds. These are sums across
processes, not end-to-end elapsed time.

## Results

The source phase contained 14 tasks. Both query policies independently
qualified 10/14, each using 14 binary labels, 2,168 query predictions, and 264
feedback-filter executions.

The target phase used four matched history conditions with six tasks in each
generation:

| Generation | Cumulative history | No history | Static history | Irrelevant history | Selected policy |
| --- | ---: | ---: | ---: | ---: | --- |
| 0 | 0/6 qualified | 0/6 | 0/6 | 0/6 | Maximum entropy in every arm |
| 1 | 5/6 | 1/6 | 1/6 | 1/6 | First split in cumulative; maximum entropy in controls |
| 2 | 4/6 | 0/6 | 0/6 | 0/6 | First split in cumulative; maximum entropy in controls |

Each target arm received 12 binary labels per generation. Held-out scoring was
available only for qualified tasks: cumulative history scored 15/15 in
generation 1 and 12/12 in generation 2; each other arm scored 3/3 in
generation 1. Generation 0 had no qualified task and therefore no held-out
denominator. These small denominators and the qualification ceiling limit the
strength of the result.

The cumulative-history arm switched its selected query policy after generation
0 and then qualified more tasks than the matched controls in generations 1 and
2. This is evidence that historical outcomes changed strategy selection and
helped this cohort under a two-label limit. It is not evidence of model-weight
learning, and the pilot alone does not establish broad transfer or durable
developmental improvement.

## Cost boundary and next comparison

The runner's query work was counted: each target arm performed 2,664, 2,856,
and 3,048 query predictions in generations 0, 1, and 2 respectively, with
336, 360, and 384 feedback-filter executions. Selection and feedback therefore
have material computational cost. The independent audit validates complete
process receipts, but this public summary does not break all selection-oracle
process time down by arm and generation. The per-arm task cost figures from the
runner alone omit those selection subprocesses and must not be presented as
complete lifecycle totals.

This pilot did not include a matched native-search arm on the frozen target
tasks. A separate disposable preflight found that native archive search could
recover targets on its own task set, but that result is not a cost comparison
for this cohort. Accordingly, the pilot does not show that querying is cheaper
than continuing native search. A fresh, matched comparison must include query
selection, prediction-cache reuse, signed feedback replay, filtering, native
candidate execution, and all coordination and scoring costs before making
that claim.

The frozen cohort was not modified or rerun for this report. No GPU, CUDA, or
model inference was used.
