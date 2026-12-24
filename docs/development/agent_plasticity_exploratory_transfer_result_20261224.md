# Exploratory cross-family acquisition-method result

## Scope

This is a small CPU-only exploratory pilot of transfer in SentientOS's binary
query-policy selector. The source/target policy-rank contrast had been inspected
during design, so this is not confirmatory evidence. The source family is a
literal-lookup control; the target contains sequence-reversal tasks. They use
distinct candidate archives and recurrence profiles. No model inference,
CUDA, or GPU execution was used.

Protocol digest: `sha256:f004780afb55ab923bb33ab9bb4bf2a78877419a221cb22a130f7196c5464507`

Frozen cohort digest: `sha256:e0d6cfb81c2a1c0a1d08875fa1f19b8de1c8d8b58b0239bb83de87b0af64cc9a`

## Result

Four source tasks were acquired with each of two fixed query policies and
independently scored. Both policies qualified all four procedures. The
first-discriminating-split policy used 12 feedback labels across the source
tasks; maximum entropy used 16.

The frozen target roster had 16 paired tasks across two excluded profiles. The
no-history arm used maximum entropy as its fixed policy. The relevant-history
arm supplied the verified source outcomes to the existing selector, which
chose first-discriminating-split on all 16 tasks.

| Target arm | Qualified held-out tasks | Feedback labels | Candidate-example evaluations |
| --- | ---: | ---: | ---: |
| No history, maximum entropy | 16/16 | 60 | 1,616 |
| Relevant source history, first split selected | 16/16 | 82 | 2,552 |

At equal observed held-out success, the history-selected policy used 22 more
feedback labels (36.7%) and 936 more candidate-example evaluations (57.9%).
The source-favored policy ranking reversed on the target family. This is an
exploratory negative transfer result for acquisition cost; it is not an
accuracy loss. The shared source-acquisition cost was 28 labels and 1,284
candidate-example evaluations and is reported separately from target-arm cost.

Strategy-history selection wall time was not measured. The resource comparison
above is limited to the recorded feedback and candidate-evaluation counts.

## Evidence checks and limits

The frozen roster and implementation pins were rechecked. The audit replayed
all 170 binary feedback receipts, verified all 40 source and target custody
files, rechecked the eight source score receipts, replayed all 16 target
history selections, and verified all 32 saved target score receipts. It
verified the 384 persisted signed cost observations and rebuilt the lifecycle
ledger with the same digest.

Scoring ran in a separate process with the bounded reference interpreter.
Custody ran in a separate local process under the same OS account and operator;
there was no independent operator. The arm contrast lacks unrelated-history
and consolidated-history controls. The study has one source generation, does
not test retention across later generations, and is not a confirmatory cohort.
It therefore does not demonstrate cumulative learning, general plasticity, or
durable improvement of SentientOS's acquisition process.

The private task rosters, keys, feedback receipts, task-level scores, and
custody records remain outside Git.

Public-safe evidence bindings:

- Sanitized aggregate summary file SHA-256: `08347b3ccb50ab341aabf3894ce4681e4337d667c4b82ed74ebb3d5c6e364ada`
- Independent post-run audit summary file SHA-256: `7b6119a88735f64e68ae2ad6bb19f24eac13d13c1458e31a7c041d5ab5ba848c`
- Reconstructed lifecycle cost ledger: `sha256:47e0b64fdc7c21e796ab8e81ffe4499fde3126f805fde9d5c68d8f8b04220097`
