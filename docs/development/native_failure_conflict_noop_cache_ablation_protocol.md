# Native failure-conflict no-op cache ablation protocol

## Status

Protocol and implementation work only. No cohort has been frozen or run under this V6 protocol, and there are no scored results. This is a bounded CPU-only search-cost experiment. It does not test cumulative learning or knowledge transfer.

## Question

Does the exact no-op applicability-result cache in the native failure-conflict filter reduce complete per-arm compute cost, after accounting for its own checks and lifecycle overhead, while preserving candidate selection, qualification, and held-out performance?

## Matched arms

The protocol binds three isolated arms to the same fresh three-generation roster, empty procedure archive, task inputs, support/qualification/held-out gates, and search budgets:

- primitive: native search without failure-conflict pruning.
- failure_conflict_cached: the existing failure-conflict filter with exact no-op applicability caching enabled.
- failure_conflict_uncached: the same filter and exact checks with only the no-op cache disabled.

The two failure-conflict arms use distinct worker identities and state. Their signed treatment bindings pin the cache mode. The uncached arm must report zero cache capacity, entries, hits, misses, and capacity bypasses. Existing V3 bindings and close packets keep their prior schemas and meaning.

## Accounting

Report these separately for each arm and generation:

1. Search work: candidate and candidate-example evaluations; explanation derivations; applicability checks; pruned candidates; partial-operator applications; cache hits, misses, entries, and capacity bypasses.
2. Process cost: worker and scorer CPU and wall time from the existing process receipts, plus process counts and measured peak memory.
3. End-to-end lifecycle cost: setup, acquisition, qualification, scoring, signing, and close costs as measured by the lifecycle ledger.

No process or filesystem overhead may be subtracted from the end-to-end result. Missing components remain marked unavailable. Compare candidate work and process cost alongside the complete ledger; a lower search count alone is not a cost saving.

## Evidence and limits

The fixed search unit test checks that cached and uncached exact checks return the same first candidate and candidate evaluation counts on its fixture. That is a correctness check for the ablation switch, not experimental evidence of a runtime or lifecycle saving. The confirmatory cohort must be frozen after the protocol, implementation, scorer, and orchestration digests are pinned. It must be independently scored through the V6 generation-close path.

The experiment uses no model inference, CUDA, or GPU. A null or negative lifecycle result is a valid result. Even a positive cost result would establish only the value of this local exact cache under this task family; it would not show that experience improves SentientOS's ability to acquire new procedures.
