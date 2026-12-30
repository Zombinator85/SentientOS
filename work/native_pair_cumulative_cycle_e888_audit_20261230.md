# Native cumulative pair cycle on the e888 profile

## Result

This completed three-generation CPU cohort compared cumulative history, static history, and a signed empty-history control on a fixed four-pair library. Its target task profile was e888; its initial strategy-history bank was from the distinct a507 profile. The initial bank covered all four exact ordered-pair revisions, with two scored observations per revision. Each generation had four matched tasks per arm, and the signed scorer receipts bind identical task digests across arms.

Every arm qualified all four tasks and scored all 16 held-out items correctly in every generation. The cumulative arm showed no accuracy advantage, and the cohort showed no measured negative transfer. With the held-out score at ceiling in every arm, this does not establish that negative transfer is absent or that cumulative experience improves task competence.

Cumulative history did change selection on fresh e888 tasks. In generations 1 and 2, it selected the target pair on all four matched tasks; static history selected it on none. The cumulative arm's ordered-pair evaluations dropped to 16 in both later generations, compared with 52 for static history and 36 for history withheld. These results show that retained outcomes changed selection and search under a fixed library. They do not show that the different choices improved accuracy.

## Per-generation results and accounted lifecycle costs

Lifecycle figures are the signed summary's measured costs with shared costs allocated equally across arms. The complete lifetime cost remains unavailable because some source-bank costs were never measured.

| Generation | Arm | Qualified | Held-out | Ordered-pair evaluations | History records scanned | Lifecycle CPU (s) | Lifecycle wall (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | Cumulative history | 4/4 | 16/16 | 52 | 32 | 1.840119 | 1.593811 |
| 0 | Static history | 4/4 | 16/16 | 52 | 32 | 1.845871 | 1.588514 |
| 0 | History withheld | 4/4 | 16/16 | 36 | 0 | 1.813220 | 1.560529 |
| 1 | Cumulative history | 4/4 | 16/16 | 16 | 96 | 1.590618 | 1.359097 |
| 1 | Static history | 4/4 | 16/16 | 52 | 32 | 1.663278 | 1.411937 |
| 1 | History withheld | 4/4 | 16/16 | 36 | 0 | 1.639479 | 1.390255 |
| 2 | Cumulative history | 4/4 | 16/16 | 16 | 112 | 1.604849 | 1.364808 |
| 2 | Static history | 4/4 | 16/16 | 52 | 32 | 1.669144 | 1.412571 |
| 2 | History withheld | 4/4 | 16/16 | 36 | 0 | 1.652802 | 1.397383 |

Selection work units were 48, 112, and 128 for cumulative history; 48 per generation for static history; and zero for history withheld. Candidate example evaluations were 128 per arm in generation 0. In generations 1 and 2, cumulative history used 32 per arm while static history and history withheld each used 128. The cumulative arm used fallback search on all four tasks in generation 0; it did not reduce ordered-pair evaluations at that stage.

The source archive and eligible pair inventory stayed fixed. Static history reused the initial bank; cumulative history appended only independently scored outcomes; the history-withheld arm used the signed empty inventory. The 96 generated task inputs were checked for uniqueness against 2,291 prior public inputs before task generation.

## Audit and limits

The rootless isolation canary passed before the real roster was generated. The answer key and signing key were outside the learner boundary; the canary verified the private paths, home directory, and GPU device paths were absent. The frozen roster was generated once and reused across all arms and generations.

I verified signatures and canonical digests for the protocol, freeze, roster, isolation receipt, source-bank evidence, selector evidence, generation score/cost/launch receipts, cumulative bundles, and public cycle summary. All 34 implementation pins matched the pinned main commit. The summary's score fields reconcile with signed per-generation receipts; task digests match across arms, and retained histories are append-only. This is a receipt and binding audit, not an independent rerun of the scorer.

This is one fixed library, one target profile, two behavior classes, and four tasks per generation. The full-lifetime cost claim is false: historical source-task generation, source-bank scoring, key setup, archive authoring, and primitive authoring costs remain unavailable. These results do not establish model learning, broad transfer, or recursive improvement.

## Evidence bindings

- Protocol: `sha256:5fe7b39f3c214d10d86eb4b48af06ed5868007d4d6ef7c6fda06e23eb1a16dc1`
- Freeze: `sha256:12d5f1e0fefd59479be86d65a7839686c20479bd687c388b1648e7cf2e419117`
- Roster: `sha256:8a30f63362a38696f279d9bbc84a4e537e0550bf98c36b02e122274e3e546fe4`
- Isolation preflight: `sha256:e00847b8c780f528626f087d3284874db4f5c8c082a0d58b1a62683813abcc47`
- Public cycle summary: `sha256:43b72e7785d50047dd213a74d158b36d40be736d70b7548b5465e870bec6cf28`
- Source history bundle: `sha256:92e7879e8e6227955a5f83c1d9144ea94c15e343ad194cd968b712e547b6de74`
- Target selector preflight: `sha256:c6f17d8a2e86fc6c2f044f6005f4cd41522ca72eebe4d271d4aa2e9efbe9645c`
- Target inventory adapter: `sha256:60fcde9ff65181947f9ef93e9736caca565cbb2fd7f9a9c3aa59545a12fe531f`
- Frozen implementation commit: `d12beb14e76510a8b009b87880fedb67c2317557`

Private keys, raw receipts, task values, answer keys, and runner responses remain in local experiment custody. No private material or machine-specific path is included here. No GPU, CUDA, or model inference was used.
