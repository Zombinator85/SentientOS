# Advisory review: strategy and history bundle utility

## Evidence reviewed

This is a read-only manual review of the existing ReMe-style bundle summary
held under private custody:

- Summary file SHA-256: `faaad2791e05288e2394678c443e7ecf7714e6e28170a3a8926d6846239ad0c5`
- Summary digest: `sha256:83acf3aca20fc512470a01bcb95f56a6f2e4cd4a90e96bf8bdbb370beb7005b9`
- Manifest file SHA-256: `8f814a8d71693c4ed15706d10d2ed0400519cb4c5ddc4869723377e57eb77c6c`
- Manifest digest: `sha256:9e96b4c3c6227884d2c31486968aec7e909a96044f3ce4284d06c128053bbfd6`

The summary and manifest self-digests recompute, the summary binds the exact
manifest bytes, and both contain three pair entries. Its stated scope is
`rootless_integer_affine_transfer_wide_range_v7`, one exact model identity, one
exact history-set digest, one strategy digest, and two co-exposed history
records. It covers three distinct task digests and nine probes. The summary
contains no answer values or vectors and explicitly leaves learning,
memory-utility, individual-record attribution, and retention/refinement
authority false.

## Reported paired outcomes

| Outcome | Strategy included | Strategy omitted |
| --- | ---: | ---: |
| Correct | 3 | 5 |
| Incorrect | 0 | 4 |
| Abstained | 6 | 0 |

The paired transitions were: three included-arm abstentions where omission was
correct; three included-arm abstentions where omission was incorrect; two
correct answers in both arms; and one included-arm correct answer where
omission was incorrect. Wrong input-copy counts were zero in both arms.

For this exact bundle and scope, inclusion eliminated four incorrect answers
but also reduced correct answers by two and increased abstentions by six. This
is a clear safety/coverage tradeoff in three tasks, not an overall answer
accuracy gain and not evidence that either co-exposed record individually
helped. With only nine probes, it cannot establish a stable utility estimate.

## Provenance limit and disposition

The summary records independent scorer source SHA-256
`6f35c49f3c08dbda53ed805ee776c07448f9c548938cb88a92980ccd2af7f10e`. The
byte-identical source snapshot is archived as
[`score_strategy_inclusion_pair_independent.py`](score_strategy_inclusion_pair_independent.py),
and its SHA-256 matches. The source snapshot was modified relative to its
original worktree HEAD `fb0ac5afcd99e6647a141645c6e7b952aba01222`; archiving
preserves the scorer bytes but does not reproduce its original checkout or
runtime dependencies. The summary's digest and owner-score-agreement fields
remain intact. The recorded revalidation ran the existing summarizer against
the original manifest. Its mode-0600 output was byte-for-byte identical to the
saved summary, with SHA-256
`faaad2791e05288e2394678c443e7ecf7714e6e28170a3a8926d6846239ad0c5`.

**Disposition: inconclusive for memory refinement.** Retain no automatic
deletion, promotion, or rewriting authority from this report. A future utility
series needs more disjoint tasks and should preserve the same model, history,
and strategy scope within each reported bundle. Individual-record attribution
requires an intervention that isolates one record.

The revalidation read the private manifest, protocol, task-plan, and independent
score artifacts needed for digest, owner-agreement, and probe-disjointness
checks. It wrote only the aggregate report; it did not open a separate answer
key or raw invocation-answer file, and the output includes no answer values or
vectors. No model, tokenizer, GPU, or CUDA was used; no canonical memory was
changed.
