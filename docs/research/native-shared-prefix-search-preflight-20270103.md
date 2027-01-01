# Native shared-prefix search preflight

## Scope

This is a synthetic CPU-only preflight of a proposed shared-prefix executor
against the local fail-fast search implementation. It is not a matched
cohort, an independently scored result, or a lifecycle-cost result. No
private, qualification, or held-out answers, private cohort material, GPU,
CUDA, or model inference were used. Both arms used the fixtures' released
support labels.

The source snapshot was `f8cb4dbcc7b271cdcae3fc6e176f1e9d242efe37`.
Three fixed tasks came from the repository's deterministic search fixtures.
The comparison used the same candidate enumeration and support examples. The
shared-prefix arm memoized the value after each exact ordered operator prefix
for each released support input. Cache keys included the input digest and the
ordered operator digests. Candidate digests and candidate order were
unchanged. Both arms stopped evaluating a candidate at its first failing
support example.

## Search work

| Fixture generation | Candidate evaluations | Support rows executed | Fail-fast operator applications | Shared-prefix operator applications | Applications avoided | Prefix hits |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 12 | 19 | 19 | 19 | 0 | 0 |
| 1 | 172 | 314 | 352 | 325 | 27 | 27 |
| 2 | 3,702 | 5,258 | 14,706 | 6,754 | 7,952 | 4,862 |

Each arm returned the same first candidate digest for all three fixtures.
The deepest fixture avoided 54.1% of the operator applications measured by
this prototype. The smallest fixture had no reusable prefix.

For the deepest fixture, three direct search runs produced these wall times:

| Arm | Wall seconds | CPU seconds |
| --- | --- | --- |
| Fail-fast | 0.1053, 0.1155, 0.1105 | 0.0938, 0.1250, 0.1094 |
| Shared-prefix prototype | 0.0923, 0.0896, 0.0871 | 0.0938, 0.0781, 0.0781 |

The three-run medians were 0.1105 s versus 0.0896 s wall time and 0.1094 s
versus 0.0781 s CPU time. These timings are too small and too few to establish
a reliable speedup. They include candidate generation, digest construction,
cache lookup, and support evaluation, but exclude task preparation and any
qualification, held-out scoring, process startup, or shared lifecycle work.

## Interpretation and next gate

This preflight shows that the declared grammar has repeated exact ordered
prefixes and that caching them can preserve the first proposal while reducing
operator applications on a deeper fixture. It also shows that the benefit
depends on search depth and candidate coverage. It does not establish that an
integrated cache is faster or that it reduces complete acquisition cost.

The next gate is an integrated, bounded implementation compared with the
existing fail-fast arm on fresh matched tasks. It must account for prefix
digests, cache lookups, memory/capacity handling, operator applications,
qualification, held-out results, and complete process cost. Candidate
identity, deterministic order, fallback behavior, and independent scoring
must remain unchanged. No cumulative-learning claim follows from this
preflight.

## Search-core implementation check

After this preflight, the model-free search function gained an opt-in
shared-prefix mode with an 8,192-entry, task-local cache and explicit
counters for entries, hits, misses, capacity bypasses, operator applications,
and applications avoided. It requires fail-fast support checking and rejects
combining this mode with failure-conflict pruning. A direct run on fixture 2
returned the same first candidate as fail-fast search and reproduced 3,702
candidate evaluations, 5,258 support rows, 6,754 actual operator applications,
7,952 avoided applications, and zero capacity bypasses.

The cache resets for each proposal call. It does not share states across
qualification retries or worker restarts. The mode is available at the search
API and through the v5 signed treatment-binding, isolated runner identity,
pending-state, single-candidate qualification scorer, three-arm generation
close, frozen-cohort protocol, and lifecycle-supervisor paths. The new cohort
freezes primitive, fail-fast, and shared-prefix arms on matched tasks, with the
same support gate and a bounded 8,192-entry cache. The custodian retains its
normal answer-key boundary. Binding relabeling is rejected, and qualification
does not evaluate held-out rows.

The fail-fast and shared-prefix protocol/freeze checks passed. Focused CPU
tests cover the signed binding and runner, acquisition retry accounting,
three-arm independent close, lifecycle summary, and custodian response
contract. The disposable WSL preflight passed with the shared-prefix runner
identity in a new run namespace. No GPU or model inference was used.

## Fresh matched three-generation pilot

The v5 protocol froze 12 fresh tasks, four per generation, with primitive,
fail-fast, and shared-prefix arms matched on each task. Qualification used the
same signed feedback and held-out scoring gate in all arms. The independent
scorer closed all three generations; a saved-receipt replay reproduced the
same public summary.

| Aggregate across 3 generations | Primitive | Fail-fast | Shared-prefix |
| --- | ---: | ---: | ---: |
| Tasks | 12 | 12 | 12 |
| Qualified | 6 | 6 | 6 |
| Search budget exhausted | 6 | 6 | 6 |
| Candidate evaluations | 6,552 | 6,552 | 6,552 |
| Candidate-example evaluations | 19,656 | 9,327 | 9,327 |
| Held-out correct | 36 / 48 | 36 / 48 | 36 / 48 |
| Runner/scorer CPU time | 12.25 s | 12.00 s | 11.82 s |
| Runner/scorer wall time | 23.35 s | 22.99 s | 22.49 s |

Each arm qualified two of four tasks per generation; the same two depth-three
tasks exhausted the search budget in every generation. Held-out accuracy was
12/16 on qualified tasks per generation for every arm. Failed acquisitions
were not included in the held-out denominator.

Fail-fast reduced candidate-example evaluations by 52.55% versus primitive
full-row checking. Shared-prefix made the same number of candidate and support
example checks as fail-fast, while its cache avoided 2,733 of 6,563 operator
applications per generation (41.64%), with 2,023 hits, 1,086 misses, and no
capacity bypasses. This is direct evidence of less operator work. It did not
produce a clear end-to-end CPU gain: shared-prefix saved about 0.18 CPU seconds
(1.5%) versus fail-fast across all three generations. The timing difference
is too small for this cohort to establish a reliable speedup or lifecycle-cost
benefit.

The complete process ledger counted 149 measured processes, 159.89 CPU seconds,
and 193.76 wall seconds. One-time setup and custodian cohort generation used
122.06 CPU seconds; that cost is reported separately from the arm totals above.
This comparison did not transfer history or acquire reusable procedures, so it
does not demonstrate cumulative or developmental learning.

Earlier fresh protocol attempts exposed adapter and accounting defects before
the final run. Their private frozen records were retained separately and are
excluded from these results. The completed cohort and scorer evidence remain
in the isolated WSL custody area; no private keys, raw receipts, or
machine-specific paths are included here.
