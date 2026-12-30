# Native cumulative pair cycle v4 audit

## Result

This three-generation CPU cohort compared cumulative history, static history, and a signed empty-history control on one fixed four-pair library and one target profile. Each generation had four matched tasks per arm. The signed score receipts use the same task IDs and task digests across arms.

Every arm qualified all four tasks and scored all 16 held-out items correctly in every generation. The cumulative arm therefore showed no accuracy advantage in this small cohort. It also showed no measured negative transfer here; the result does not establish that negative transfer is absent in broader tasks.

Cumulative outcomes did change the pre-enumeration target choice. In generations 1 and 2, cumulative history selected the target pair on all four matched tasks; static history selected it on none. The cumulative arm's ordered-pair search count fell to 16 in each later generation, compared with 52 for static history and 36 for history withheld. This is evidence that retained outcomes changed selection and search behavior, not evidence of better target-task competence.

## Per-generation results and accounted lifecycle costs

The CPU and wall figures below are the signed summary's measured lifecycle accounting, including its explicit equal-third allocation of shared costs. They are not complete lifetime acquisition costs; the missing upstream costs are listed below.

| Generation | Arm | Qualified | Held-out | Ordered-pair evaluations | History records scanned | Lifecycle CPU (s) | Lifecycle wall (s) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | Cumulative history | 4/4 | 16/16 | 52 | 32 | 2.007743 | 1.774777 |
| 0 | Static history | 4/4 | 16/16 | 52 | 32 | 2.117210 | 1.869340 |
| 0 | History withheld | 4/4 | 16/16 | 36 | 0 | 2.046060 | 1.797319 |
| 1 | Cumulative history | 4/4 | 16/16 | 16 | 96 | 1.733771 | 1.519118 |
| 1 | Static history | 4/4 | 16/16 | 52 | 32 | 1.991045 | 1.739790 |
| 1 | History withheld | 4/4 | 16/16 | 36 | 0 | 1.824450 | 1.589740 |
| 2 | Cumulative history | 4/4 | 16/16 | 16 | 112 | 1.745729 | 1.526953 |
| 2 | Static history | 4/4 | 16/16 | 52 | 32 | 1.945209 | 1.690606 |
| 2 | History withheld | 4/4 | 16/16 | 36 | 0 | 1.871412 | 1.627753 |

Selection work units were 48, 112, and 128 for cumulative history; 48 per generation for static history; and zero for history withheld. The cumulative generation-zero arm also used fallback searches on all four tasks, so it did not reduce ordered-pair evaluations in that generation. Candidate example evaluations were 128 per arm in generation 0. In generations 1 and 2, cumulative history used 32 per arm while static history and history withheld each used 128.

## Audit and limits

I verified the signed protocol, freeze, roster, three generation score/cost/launch receipts, append-only cumulative-history bundles, source-bank receipts, selector preflight, and public cycle summary. Their canonical digests and signatures verified. All 33 frozen implementation-file pins matched the pinned implementation commit. The public summary's score fields reconcile with the signed generation receipts, and all arms use matched task digests.

This is a receipt and binding audit; it did not rerun the scorer or experiment. The frozen cohort uses target profile `sha256:c20afcc7beaec2dba74a0bac5129e969596fb4d5ffa93f3d5880b9e448172d19`, two behavior classes, one fixed four-pair library, and four tasks per generation. It is distinct from the e888 selector preflight documented in PR #4193.

The trial measured per-generation lifecycle costs, but its full-lifetime cost claim is explicitly false. Historical source-task generation, source-bank scoring, key setup, source archive authoring, and primitive authoring costs were unavailable. Archive growth was held fixed during the three generations; cumulative strategy-history growth was append-only. These results do not establish model learning, broad transfer, or recursive improvement.

## Evidence bindings

- Protocol: `sha256:2c6ea8008441a86b3959f2dc524e3e9ae1aeef60662f42aff3090409b3f3cd84`
- Freeze: `sha256:4e86c66261c2920725b28650abfe57a48f7fd4f8ff8fa33a03f05a7c7a361519`
- Roster: `sha256:f0e84597f17d7111796048ed70ed3d17549962955604970900b19362bceae79c`
- Signed public cycle summary: `sha256:f05978c438250292b00033c2a705f63f9967b12ede111abf57091519c325f4c1`
- Source-bank score receipt: `sha256:e1385f19a3938af9ee651d41e8b38fc8611f4b7c6f12bcdec0d55ae92d2636f7`
- Pinned implementation commit: `fc75318c6840d9f8d4081653ba6c652782bea055`

Private keys, task inputs, answer keys, runner responses, raw receipts, and machine-specific paths remain outside Git. No GPU, CUDA, or model inference was used.
