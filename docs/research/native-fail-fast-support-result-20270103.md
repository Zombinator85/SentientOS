# Native fail-fast support-search result

## Frozen run and custody

The matched CPU pilot compared primitive full-support evaluation with
fail-fast support evaluation on one frozen, three-generation cohort. Each
generation contained four distinct targets at recursive depths 1, 2, 3, and
3. Both arms used the same task roster, candidate budget, qualification gate,
and held-out scoring procedure. No archive or strategy history transferred
between tasks or generations.

The protocol digest is
`sha256:54152e741d4c2edf549ad154a38bd7d3365b1031d1108a17e1502c6512705969`;
the cohort digest is
`sha256:14d7df138a865de26789d78781abd025b1d5c3b6914b40c6b7580050ba191ffa`.
All three independent oracle close signatures verified against the frozen
protocol and cohort. Qualification completed before held-out scoring, and no
answer values were revealed. The answer-free process ledger reconciled all
101 receipts with the lifecycle checkpoint: zero missing receipts, zero
unbound extras, and matching totals. GPU, CUDA, and model inference were not
used. The frozen cohort and raw receipts remain in the private run store.

The three independently verified close digests are:

- Generation 0: `sha256:ee8a90441032cfbacd0e954f7df6acdf80975016baab2e430db664f8d350e61f`
- Generation 1: `sha256:7b08db89779101971ac6d59242f728025b90b2cfe27e8f7c8ee04350583f3572`
- Generation 2: `sha256:851efb0068dd2b1ded93d9ad9ca543b75ac7579404c10da8dda09bcaecae7bdf`

## Matched results

| Generation | Qualified, each arm | Held-out, each arm | Candidate evaluations, each arm | Candidate-example evaluations, primitive / fail-fast | Runner CPU, primitive / fail-fast | Runner wall, primitive / fail-fast | Shared close CPU / wall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2/4 | 12/16 | 2,184 | 6,552 / 3,109 | 1.20 s / 1.15 s | 2.786 s / 2.734 s | 0.49 s / 1.318 s |
| 1 | 2/4 | 12/16 | 2,184 | 6,552 / 3,109 | 1.17 s / 1.22 s | 2.688 s / 2.786 s | 0.56 s / 1.420 s |
| 2 | 2/4 | 12/16 | 2,184 | 6,552 / 3,109 | 1.23 s / 1.12 s | 2.937 s / 2.736 s | 0.50 s / 1.268 s |

Across all three generations, each arm qualified 6 of 12 tasks and scored
36/48 held-out answers correctly. There was no observed qualification or
held-out performance difference. Both arms exhausted the candidate budget on
the same two depth-three tasks per generation.

Fail-fast evaluated 9,327 candidate-example rows versus 19,656 for primitive
search, a reduction of 10,329 rows (52.5%). Candidate evaluations were
unchanged at 6,552 per arm. Thus, this pilot demonstrates fewer support-row
executions while preserving the observed result on this cohort; it does not
show that fail-fast discovers more candidates or improves task competence.

Treatment-runner CPU totaled 3.60 seconds for primitive and 3.49 seconds for
fail-fast. Runner wall time totaled 8.410 and 8.256 seconds, respectively.
The 0.11-second CPU difference is small and varied by generation: fail-fast
was faster in generations 0 and 2, and slower in generation 1.

The complete checkpointed lifecycle ledger totaled 139.52 CPU seconds and
162.336 wall seconds across 101 measured processes. Shared cohort-freeze
setup accounted for 113.76 CPU seconds and 112.620 wall seconds; shared
generation closes accounted for 1.55 CPU seconds and 4.006 wall seconds.
These shared costs dominate the small treatment-runner difference. The
matched two-arm run is not a direct measurement of a one-arm deployment's
end-to-end savings.

## Interpretation and next step

This is a positive search-work result and a nearly null runner-time result.
It supports fail-fast rejection as a strong native control for later search
experiments, while showing that candidate-example counts alone overstate
system-level savings. The current protocol measures no cumulative learning:
there is no retained history and no acquisition behavior transfers across
generations. It does not demonstrate durable developmental improvement.

Keep the fail-fast arm as the matched baseline when investigating shared
prefix execution or failure-derived search control. Any later comparison
should retain identical frozen tasks and qualification gates, report actual
support-row and runner-process costs, and account separately for shared
lifecycle overhead.
