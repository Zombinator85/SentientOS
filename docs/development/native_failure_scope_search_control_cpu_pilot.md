# Native failure-scope search-control CPU pilot

## Result

The independently scored 12-task pilot found no search or held-out benefit
from either failure-scope treatment on its sampled task distribution. All
three matched arms qualified 12/12 candidates and scored 48/96 held-out
outputs correctly. The two scope arms derived no scopes and pruned no
candidates. This is a null result for this cohort, not evidence that a useful
failure explanation cannot exist.

The arms used the same current-main Boolean-procedure grammar, complete
candidate pools, order, acquisition and qualification examples, candidate
equivalence normalization, and held-out scorer:

- **Native:** ordinary search with fail-fast support checks.
- **Fixed scope:** the same search plus a hand-authored short-prefix scope
  rule.
- **Trace scope:** the same search plus exhaustive suffix checks derived from
  observed failed prefixes.

Each arm returned 12 candidates that passed acquisition and qualification.
Each scored 48 correct and 48 incorrect held-out outputs. No arm improved or
regressed qualification or held-out results relative to another.

## Search work and cost

| Measure | Native | Fixed scope | Trace scope |
| --- | ---: | ---: | ---: |
| Candidates generated | 584,016 | 584,016 | 584,016 |
| Candidate programs evaluated | 44,424 | 44,424 | 44,424 |
| Candidate/example executions | 63,096 | 63,096 | 63,096 |
| Candidate operator applications | 176,472 | 176,472 | 176,472 |
| Equivalence-cache hits / misses | 0 / 63,096 | 0 / 63,096 | 0 / 63,096 |
| Scope applicability checks | 0 | 36,636 | 36,636 |
| Scopes derived / candidates pruned | 0 / 0 | 0 / 0 | 0 / 0 |
| Suffix evaluations | 0 | 0 | 3,590,328 |
| Runner process CPU | 20.45 s | 20.56 s | 31.61 s |
| Runner process wall | 21.59 s | 19.49 s | 29.88 s |

The shared custodian generation process used 78.97 CPU seconds and 78.39 wall
seconds. The scorer used 0.11 CPU seconds and 0.24 wall seconds. These shared
process costs are reported separately from each arm's runner process time.
Candidate generation, equivalence-cache construction, search, and scoring
timers are also preserved in the signed aggregate. The fixed arm's lower wall
time is not a saving: its CPU time was slightly higher than native and it
pruned nothing. Trace verification added over 3.5 million suffix operations
without pruning a candidate.

The treatments did not activate on any of the 12 tasks, so this cohort did not
test a positive scope case. The result is a useful negative control for the
declared task distribution and a warning against counting hypothetical prunes
as a computational benefit.

## Applicable-case preflight

A later, disposable one-task preflight intentionally constructed a case where
the fixed and trace rules activated. Both derived three scopes and skipped
160 candidates, reducing candidate/example executions from 40,140 to 39,980.
The fixed rule required 18,731 applicability checks; the trace rule also made
1,835,638 suffix evaluations. On that one run, search time was 0.425 s native,
0.437 s fixed, and 3.943 s trace. This was not an independently scored
cohort and produced no qualification or held-out result.

A separate five-repeat memoization preflight reduced fixed-scope applicability
computations from 18,731 to 171, with 18,560 cache hits and the same 160
prunes. Median total per-task CPU remained slightly above native: 2.056 s
native versus 2.075 s fixed and 2.063 s memoized fixed. This is a
near-breakeven cost diagnostic, not a net saving or evidence of transfer.

## Evidence and limits

The public-safe score report, cost receipt, and minimum-depth audit have
verified Ed25519 signatures and canonical digests:

- Score report: `sha256:7d48035d01b284fe4f6189eda070dbfbfe19693569bff3f118c43b98cb5c6538`
- Cost receipt: `sha256:a18accccc701d79385c979df169ef615b8c3248d083d613ccd8955bda1ed92a2`
- Complexity audit: `sha256:18c769acd0c736a459c17e8aa9663006da596eae08c30f1a3fa89a43fd9a1ece`

The 12-task run used OS-separated custodian, runner, and oracle identities.
The runner could read the acquisition release but not either private cohort
copy. The oracle could read its sealed cohort copy but not the custodian's
private file. No answer values or private task material are included here.

This study did not test active queries or signed one-bit feedback, cross-task
transfer of explanation methods, or cumulative improvement of explanation
acquisition. The separate frozen 84-target query cohort still lacks an
available signed, cohort-bound aggregate diagnosis of grammar
representability, bounded-pool inclusion, and target survival after each
released feedback bit. Do not infer those counts from this pilot.

The result supports no claim of durable learning or recursive improvement.
The next useful comparison needs to beat ordinary fail-fast search on
complete costs, retain qualification and held-out performance, include
inapplicable and compensable failures, and derive its candidate scope from
released evidence. Keep any new cohort disjoint from the frozen 84-target
cohort.

No GPU, CUDA, or model inference was used.
