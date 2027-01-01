# Failure-conflict no-op cache preflight

## Result

A disposable, deterministic 42-task CPU preflight found that memoizing exact
no-op suffix checks can reduce repeated interpretation work in the existing
failure-conflict search. The cache is local to one search call and keyed by
the exact intermediate text and canonical suffix digest. A bounded cache
falls back to the exact interpreter check when full.

Across five repeats, the integrated implementation's median acquisition-only
CPU time was 2.94 seconds and median wall time was 2.95 seconds. The saved
uncached baseline was 3.66 seconds CPU and 3.66 seconds wall, corresponding
to 19.7% and 19.4% lower medians in this preflight. Both paths processed the
same 15,162 candidate evaluations and pruned the same 39,242 distinct
compositions. The cached path recorded 130,200 cache hits and 5,152 misses,
with no capacity bypasses. First-fit candidate digests matched across
repeats.

This is an acquisition-only timing result on a deterministic synthetic set.
It did not run qualification, held-out scoring, independent scoring, or a
matched lifecycle comparison. It does not establish a net experiment-level
saving or a developmental learning effect. The saved preflight is outside
the repository; no private task or answer material is included here.

## Implementation and next gate

The opt-in native failure-conflict search now memoizes exact
`(intermediate text, suffix digest)` no-op checks within one proposal call,
with a 65,536-entry cap and exact-check fallback. Runner receipts and public
generation summaries account for entries, hits, misses, and capacity
bypasses. The existing frozen pilot and its receipts are unchanged.

Before claiming a useful cost reduction, run a fresh matched CPU lifecycle
comparison with the cache implementation pinned. Keep the primitive/native
control and failure-conflict arm otherwise identical, include the full
process-cost receipts, and independently score qualification and held-out
outputs. Report null or adverse results. This preflight alone is not a
reason to revise the frozen cohort or to claim transfer.

## Query-cohort boundary

The separate frozen 84-target query cohort remains unscored. Existing
custodian metadata review did not identify a cohort-bound target inventory
and signed feedback-replay chain. Consequently, grammar representability,
bounded candidate-pool inclusion, survival after released feedback, and
remaining ambiguity are unknown. The original frozen cohort must remain
unchanged. A new query comparison requires the custodian's aggregate,
answer-free diagnosis first; absent targets must be classified by grammar,
enumeration completion, search budget, or pool cutoff rather than conflated.

No GPU, CUDA, or model inference was used.
