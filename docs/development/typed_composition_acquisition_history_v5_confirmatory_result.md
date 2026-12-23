# Typed-composition acquisition history: fresh CPU replication

## Status and scope

This is a completed, independently scored CPU-only synthetic experiment. It
tests whether access to independently scored acquisition-history records helps
SentientOS select and qualify a procedure on fresh inputs when the procedure
archive, candidate search, task inputs, permissions, and qualification gate are
held fixed.

The result is evidence for history-conditioned procedure selection within one
finite text-rewrite task family. It is not evidence of autonomous source
discovery, lower full-lifecycle cost, sequential archive growth, production
resident writeback, model-weight learning, or general cognition.

## Frozen comparison

The two arms used the same frozen source library and exact candidate inventory,
task roster, source-transfer permissions, search code and budget, support and
qualification examples, and qualification gate. The only intervention was
whether the evaluation selector could inspect previously scored seed outcome
records.

- **History present:** the selector received the sealed, independently scored
  seed outcome bundle. It scanned the matching records and selected an
  eligible strategy using the frozen rule.
- **History withheld:** the selector received no outcome records and used the
  preregistered default strategy.

Both evaluation arms completed before the independent scorer opened the
evaluation key. Target-selection metadata was absent from the shared protocol.
The task roster was freshly generated and its input digests were disjoint from
the earlier typed-composition cohorts inspected for overlap.

The separate source-transfer gate passed all 48 source-by-context rows (192
input executions). Seed acquisition produced 72 strategy outcomes across two
seed tasks; two strategies qualified. Seed construction used 128 ordered-pair
search evaluations, 432 candidate-example executions, and four support labels.

## Results

| Condition | Fresh targets qualified | Held-out exact outputs | History records scanned | Selector work units |
| --- | ---: | ---: | ---: | ---: |
| History present | 4/4 | 32/32 | 64 | 96 |
| History withheld | 0/4 | 0/32 | 0 | 0 |

The history-present arm selected a strategy that passed every qualification
gate and produced every held-out output exactly. The no-history arm used the
same candidate search and qualification code but selected the default, which
failed all four qualification gates and all 32 held-out outputs.

Both arms performed 256 ordered-pair evaluations, 288 support-candidate
executions, 16 qualification-candidate executions, and 32 held-out-candidate
executions. The observed accuracy difference therefore came with additional
history scans and selection work. Seed acquisition cost is also substantial.
This comparison does not establish lower acquisition cost over the full
lifecycle.

## Interpretation limits

The result supports a narrow causal claim: in this frozen synthetic task
family, retained and independently scored acquisition outcomes changed
strategy selection and improved qualification and held-out performance on
fresh target inputs.

The experiment reused an experimenter-supplied procedure archive and a fixed
task family. It did not test whether the system can discover source procedures
autonomously, retain newly acquired procedures across generations, correct
obsolete knowledge, or transfer to another family. It did not use Hermes or
any other model, CUDA, GPU inference, or resident writeback. The result does
not establish durable learning or complete the broader cognition objective.

## Evidence and source bindings

The private freeze retains the full task and key custody. This report contains
aggregate results and digests only. Protocol, freeze, scorer, and independent
audit bindings were rechecked after both arms completed. All seven frozen
implementation pins matched the isolated source snapshot; the runner also
rechecked the frozen source-transfer, seed, and evaluation task-file digests
before each phase. The independent audit used a separate interpreter and
records its own code digest.

| Artifact | SHA-256 digest |
| --- | --- |
| Protocol | `sha256:49d7f2c5dbd8631dc163b3a56a003bb082914d2f8b7a07ba3283ee84d3a3e535` |
| Freeze | `sha256:83069eb957b1a5f839645be776d2a7c8c9a97ae3128d2162ba38a9cb77309963` |
| Source-transfer score | `sha256:7254174e7dcd5d19c8068a662f2ba684c683fb253f00e9e62f5928b7595ecf58` |
| Seed score | `sha256:7bb6811ef069380475f1ab7bbaabddca392d59293ba6e2328dc84073a02a77ec` |
| Evaluation score | `sha256:1766dcc174ca0b8e693a487e3859f24ef58b6bac6cbb7b7e9ae902b1a9f3c396` |
| Independent audit | `sha256:151573195235cd5646b2cd79efdbfb72d3d31b7d4f1670dc6c80ccb696320a29` |
| Independent audit runner | `sha256:574339ebcc9ca0040579064570ea0c125526a566127b99fd015c9df5b98adbfd` |

The experiment implementation remains a local research source snapshot and is
not part of this documentation change. Its seven relative source paths and
digests are recorded in the frozen protocol. The report is limited to the
saved aggregate evidence and does not imply that the experimental harness has
been integrated into `main`.
