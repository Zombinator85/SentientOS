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
qualification retries or worker restarts. The mode is currently available at
the search API and v5 signed treatment-binding, runner, pending-state, and
single-candidate qualification-scoring boundaries. Binding relabeling is
rejected, and the scorer still withholds held-out scoring during qualification.
The three-arm generation-close schema, frozen-cohort protocol, and lifecycle
supervisor are not yet versioned for this arm. The full candidate-search test
file, focused cache tests, v5 binding/runner tests, and single-candidate
scorer test passed; changed Python files compile. The fresh matched lifecycle
comparison remains the next gate.
