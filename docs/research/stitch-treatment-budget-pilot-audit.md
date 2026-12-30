# Stitch treatment budget pilots: audited results

## Scope and audit method

Two completed CPU-only cohorts compared Stitch-derived procedure abstractions with primitive and retained-procedure controls across three grammar depths. Each depth had two matched tasks. This note records the corrected 4,096-per-search-call result and its fresh 120,000-per-call follow-up. The cohorts and their raw evidence remain in private custody.

I independently replayed the saved receipt and score audits. For each cohort, all 12 lifecycle stages were complete; six main/treatment close wrappers and signatures verified; every inner score attestation verified; all close packets kept answers hidden and authority false; and all 1,526 process-cost references matched exactly one receipt with no missing, extra, duplicate, or mismatched bindings. The checkpoint digests and aggregate CPU, child-wall, and peak-memory totals reconciled. A separate read-only product audit calculated exact search-space sizes from the saved authorized acquisition releases and pinned templates; it did not rerun Stitch search or access qualification or held-out answers.

### Follow-up implementation-pin recheck

A later read-only recheck in the available integration workspace reconfirmed the signed score and process-cost receipts, but could not independently reconstruct the complete frozen implementation snapshot. The currently available checkout matched 30 of 36 pinned file digests for the 4,096-cap cohort and 29 of 36 for the 120,000-cap cohort; the remaining pinned file versions were not found in the local source worktrees searched. The archived-snapshot verification recorded in earlier audit work is not contradicted, but it was not independently reproduced from this workspace. The outcome and cost attestations remain verified; full source-snapshot reproducibility remains an explicit audit limitation.

## Corrected 4,096-cap cohort

Protocol digest: `sha256:6a7df736f4d68a718fac3e902f74e6b50ee2ac626726b260b4249a2641753a69`. Checkpoint digest: `sha256:e93dde1846cf5eebfc810229d6e89a970a2c39d3d3b6d58a3d12472c25dc0937`.

| Grammar depth | Exact candidate space per task | Stitch search evaluations | Stitch qualification | Stitch held-out | Primitive held-out | Retained-procedure held-out |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 15,625 | 8,192 total; budget exceeded on both tasks | 0/2 | Not scored | 16/16 | 16/16 |
| 2 | 4,096 | 24 total | 2/2 | 6/16 | 8/16 | 8/16 |
| 3 | 117,649 | 8,192 total; budget exceeded on both tasks | 0/2 | Not scored | 12/16 | 12/16 |

This corrects the preliminary post-run note: depth 1 did not qualify. Both depth 1 and depth 3 ended with `search_budget_exceeded` at the 4,096 per-call cap. Depth 2 qualified but scored below both controls.

All six generation-close signatures and all 74 task-score attestations verified. The 1,526 receipt records reconciled to 303.260 CPU seconds, 348.849924468 seconds of child wall time, and 37,797,888 peak bytes.

## Fresh 120,000-cap cohort

Protocol digest: `sha256:6b210ce668aaddc61cd7b858f75848a375b9a7404bb9c77861f91a9f1169a068`. Checkpoint digest: `sha256:c42ea6f2004e38b02efb558346cfaf5c61ec639d0a638ba8669818fde0963790`.

| Grammar depth | Exact candidate space per task | Stitch search evaluations | Stitch qualification | Stitch held-out | Primitive held-out | Retained-procedure held-out |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 15,625 | 31,250 total; full space exhausted | 0/2 | Not scored | 16/16 | 16/16 |
| 2 | 4,096 | 24 total | 2/2 | 6/16 | 8/16 | 8/16 |
| 3 | 117,649 | 25,558 total | 2/2 | 10/16 | 12/16 | 12/16 |

The larger cap removed budget censoring for these tasks: depth 1 exhausted its entire finite grammar space without an acquisition-fit candidate, while depth 3 found qualifying candidates but scored below both controls. Depth 2 repeated its earlier below-control score. The depth-1 result is limited to the declared grammar and acquisition labels; it is not a system-wide capability limit.

All six generation-close signatures and all 76 task-score attestations verified. The 1,526 receipt records reconciled to 313.920 CPU seconds, 408.518356363 seconds of child wall time, and 37,527,552 peak bytes.

## Matched history result and interpretation

Across both cohorts, the seven main arms scored identically by generation: 16/16, 8/16, and 12/16. Cumulative and static history selected the same strategies on every matched task. At depth 3, both history arms selected `double_conditional_rewrite`, while no-history and ordinary exposure selected `text_literal_predicate`; all scored 12/16. The cumulative outcomes therefore did not improve selection or held-out accuracy over the static seed in either cohort.

The 120,000-cap Stitch treatment does not show positive abstraction transfer in these tasks. At depth 1 it exhausted the finite declared space without qualifying, at depth 2 it scored 6/16 versus 8/16 for both controls, and at depth 3 it scored 10/16 versus 12/16 for both controls. Stitch treatment CPU was 3.29 seconds in the 4,096 cohort and 4.70 seconds in the 120,000 cohort; neither includes amortized source-abstraction discovery. The larger search cap therefore did not demonstrate a useful abstraction or a cost-effective learning gain.

These are small matched pilots with two tasks per depth. Preserve the null/negative results, stop increasing Stitch's search budget without a new diagnosis, and prioritize the existing native typed-composition and history-selection path.

## Evidence digests

- 4,096-cap answer-free audit summary SHA-256: `0245cf4a484843608564e57d8908b32644a1b2d70ee8f1be6cc8937959bca31e`
- 120,000-cap answer-free audit summary SHA-256: `bf006c5b33171ed58edd7b3d5d2c41295a4e000cfc687f5cc0d4634ae88f4460`
- 120,000-cap search-cardinality audit SHA-256: `f15dfac1a03a7b94d04c359ad79e46b9cd1b16b706e9f660c9b6e13c6b8d1005`
