# Resident history v7-v8 same-probe screen: aggregate results

Study: `resident-history-novel-v8-v7-v8-same-probe-screen-12x12-20261213`

## Design and verification

The screen compared the v7 and v8 included-history conditions on 12 tasks, with 12 fresh probes per task (144 probes total). Each pair used the same task seed, frozen history snapshot, and omitted-history control. The public report contains task-level outcome counts only; it excludes task seeds, probe text or identifiers, raw model answers, and private score receipts.

All 24 persisted independent-score receipts matched their result summaries, and independent recomputation passed. The duplicated omitted controls matched by task.

- Frozen precommit digest: `sha256:a5a20f3afdb854c8d3e1b6ac45b03e315cb387b4ad4084a1202de7dab48ebad1`
- Private aggregate Markdown SHA-256: `b265c06119577349955a9ecd9e7c0273caee7a72c7ec714f5f13144676bec503`
- Private aggregate JSON SHA-256: `32f3cb772f57437a5fceee7959f35625c70a293d7be629c706b28928efbe91c4`

The JSON remains private because it contains task seeds and per-task digests. The hashes bind those records without publishing their contents.

## Results

| Condition | Correct | Incorrect | Abstained | Answer coverage | Accuracy among answered |
|---|---:|---:|---:|---:|---:|
| v7 included | 24 | 0 | 120 | 24/144 (16.7%) | 100.0% |
| v8 included | 93 | 3 | 48 | 96/144 (66.7%) | 96.9% |
| Omitted control (both versions) | 82 | 62 | 0 | 144/144 | 56.9% |

Relative to v7, v8 produced 69 more correct answers, 3 more incorrect answers, and 72 fewer abstentions. By task-level correct count, v8 improved on 6 tasks, tied on 6, and was worse on none.

| Task | v7 correct / incorrect / abstained | v8 correct / incorrect / abstained | Omitted correct / incorrect |
|---:|---:|---:|---:|
| 1 | 0 / 0 / 12 | 0 / 0 / 12 | 0 / 12 |
| 2 | 0 / 0 / 12 | 0 / 0 / 12 | 12 / 0 |
| 3 | 0 / 0 / 12 | 12 / 0 / 0 | 0 / 12 |
| 4 | 12 / 0 / 0 | 12 / 0 / 0 | 12 / 0 |
| 5 | 12 / 0 / 0 | 12 / 0 / 0 | 1 / 11 |
| 6 | 0 / 0 / 12 | 12 / 0 / 0 | 0 / 12 |
| 7 | 0 / 0 / 12 | 11 / 1 / 0 | 0 / 12 |
| 8 | 0 / 0 / 12 | 12 / 0 / 0 | 12 / 0 |
| 9 | 0 / 0 / 12 | 0 / 0 / 12 | 12 / 0 |
| 10 | 0 / 0 / 12 | 12 / 0 / 0 | 12 / 0 |
| 11 | 0 / 0 / 12 | 0 / 0 / 12 | 12 / 0 |
| 12 | 0 / 0 / 12 | 10 / 2 / 0 | 9 / 3 |

## Interpretation and limits

This is evidence that the v8 included-history condition changed behavior on these probes while increasing both answer coverage and total correct answers, with a small increase in wrong answers. The omitted control also shows these probes were not uniformly easy or impossible.

The screen covers one model, one task family, and 12 tasks. It compares versioned prompt/policy bundles; it does not isolate every v7-to-v8 difference as a single causal mechanism. It does not establish durable or cumulative learning, broad cross-family transfer, or permission to write this result back into resident history. No held-out prompts, answer keys, or raw outputs are published here.
