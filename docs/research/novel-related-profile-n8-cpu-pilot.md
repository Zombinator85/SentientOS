# Novel related-profile n=8 CPU lifecycle pilot

## Scope and evidence boundary

This is a public-safe record of the answer-free lifecycle reducer output for a three-generation CPU pilot. It is a bounded exploratory result, not a confirmatory replication or an independent re-score. The reducer reported that answers remained hidden, GPU use was false, and model inference was false. No cohort files, answers, raw receipts, private locations, or keys are included here.

The run used eight tasks per condition per generation. The declared profile schedule was `conditional-modulo3` at depth 2 in generation 0, followed by `double-conditional-modulo3` at depth 3 in generations 1 and 2. The standard arms included library cumulative-history, library static-history, library no-history, the corresponding three no-library arms, and ordinary exposure. A separate procedure-history treatment compared primitive, retained-static, and retained-cumulative inventories.

## Standard-arm results

Every standard arm qualified 8/8 tasks and scored 32/64 held-out probes (50%) in each generation. The generation-stage process costs below include each arm's recorded per-task policy costs where present. They exclude shared lifecycle setup and close costs, so they are not full lifecycle costs.

| Arm | G0 candidate-example evaluations | G1 | G2 | G0–G2 process CPU seconds | G0–G2 summed process wall seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Library cumulative history | 4,176 | 88,992 | 73,440 | 204.92 | 370.463 |
| Library static history | 4,176 | 88,992 | 88,992 | 203.92 | 369.126 |
| Library no history | 4,176 | 88,992 | 88,992 | 208.97 | 379.566 |
| No-library cumulative history | 4,176 | 88,992 | 73,440 | 15.86 | 28.214 |
| No-library static history | 4,176 | 88,992 | 88,992 | 15.32 | 27.078 |
| No-library no history | 4,176 | 88,992 | 88,992 | 20.43 | 36.028 |
| Ordinary exposure | 4,176 | 88,992 | 88,992 | 20.59 | 36.592 |

Cumulative history changed the reported candidate-example work in generation 2, lowering it by about 17.5% against the matched static and no-history arms. It did not lower the summed generation-stage CPU or wall cost against static history. It was modestly lower than no-history in the library setting, but held-out accuracy did not change. The candidate-count reduction therefore does not establish an acquisition-efficiency gain.

## Procedure-history treatment

| Generation | Primitive candidate-example evaluations | Retained-static | Retained-cumulative | Held-out result in each treatment |
| --- | ---: | ---: | ---: | ---: |
| 0 | 4,176 | 4,608 | 4,608 | 32/64 |
| 1 | 88,992 | 89,424 | 89,616 | 32/64 |
| 2 | 88,992 | 89,424 | 89,808 | 32/64 |

All three treatments qualified 8/8 tasks in every generation. The cumulative inventory advanced, and its search work differed from the static and primitive arms. This shows that retained procedure history affected the search path in this run; it did not improve qualification or held-out accuracy and required more candidate-example evaluations than the primitive arm.

## Cost and integrity limits

The reducer reported 5,128 process-cost receipts bound to its checkpoint, with matching aggregate totals and no missing, extra, or record-mismatched bindings. The aggregate was 984.81 process CPU seconds and 1,616.147 seconds of summed process wall time, with a peak per-process memory measurement of about 46.4 MB (44.2 MiB). The receipt audit explicitly set `complete_process_costs_validated` to false. These totals must not be presented as fully validated lifecycle costs or allocated across arms.

The answer-free summary binds protocol digest `sha256:ed479c6d45d2348705c8ec50d0e6ba9e2f533f9ad038b00c18f2a8e2c74e7f1c` and reducer checkpoint digest `sha256:89d58ffee92d19d1f80c25fbed7600f4bea180bf433905baedc53299bc80a0b1`. The process-cost receipt audit digest is `sha256:b5caa32f095fe12395a41d92be16efe829d8de1251a7a9a249c3dd27a3998bf1`; its referenced checkpoint digest is `sha256:f0f5ea2a99fb52b8116a8ab16df188df81db10661ffd99cb6b5f1beeb406548a`. The answer-free summary did not include an implementation revision, and this report does not infer one.

## Interpretation

This pilot is a null for transferable held-out improvement: every arm remained at 50% held-out accuracy across the three generations. The reduced cumulative candidate count in generation 2 did not yield lower process cost than static history. This pilot does not establish exact eligible ordered source-pair history coverage for the pre-enumeration native composition selector. Current `main` records exact-profile source-pair coverage for one frozen two-pair inventory, but a later semantic audit found both pair candidates equivalent to existing qualified Boolean components. That bank validates selector mechanics; it is not evidence of acquiring a new executable behavior. A separate text-to-text preflight found a nonprimitive cross-pair candidate, but its context is not covered by an existing transfer protocol or exact-profile scored bank. A novelty-focused trial therefore needs a small frozen roster containing the novel pair, a matching task profile/context, and a new independently scored bank covering every eligible ordered pair. Keep the inventory and task schedule matched across history-on and history-withheld arms, use fresh disjoint task inputs, and account for bank, selector/fallback, candidate, and lifecycle costs. Diagnose the persistent 50% result before making an efficiency claim.

Separately, the completed [native pair history-guided cycle v3](native-pair-history-guided-cycle-v3-audit.md) binds a four-pair inventory to an eight-record source bank, with two records per exact pair revision, and executes a three-generation matched comparison. That closes the coverage prerequisite for that cycle's fixed inventory. Its inventory and protocol do not establish that the distinct nonprimitive cross-pair candidate described above is included or context-eligible, so they do not replace the novel-pair bank requirement. Do not repeat the v3 inventory trial as a substitute for that missing binding.
