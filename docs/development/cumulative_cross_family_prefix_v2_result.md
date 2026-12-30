# Cumulative cross-family prefix v2 acquisition result

## Scope

This is a public-safe report of a saved CPU-only finite-DSL composition cohort and its answer-free postrun audit. The saved audit opened the sealed answer key after the run receipt gate; this follow-up did not open the key or parse the raw results payload. The private cohort and source archives were not modified or rerun.

The frozen schedule covered 400 targets: the full Cartesian product of 20 third-generation acquired procedures and 20 retained prefix procedures. The acquisition arm used a retained composition archive, compared with a finite no-history grammar and matched-sham and context-withheld controls. All task-level answers, target inputs, raw results, and private keys remain outside Git.

## Saved independently audited results

| Arm | Exact targets | Exact held-out items | Target feedback labels | Target candidate-example executions | False unique selections | Abstentions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Prior acquired procedure composition | 400/400 | 2,400/2,400 | 800 | 324,160 | 0 | 0 |
| Finite no-history grammar | 400/400 | 2,400/2,400 | 1,200 | 1,329,920 | 0 | 0 |
| Matched sham archive | 0/400 | 0/2,400 | 800 | Not reported in the verified ledger | 120 | 280 |
| Context withheld | 0/400 | 0/2,400 | 0 | 0 | 0 | 400 |

For the two arms with complete target-stage cost cells, retained procedure composition used 1,005,760 fewer candidate-example executions, about 75.6% fewer, and 400 fewer feedback labels, one third fewer, than the finite no-history grammar. Both arms selected all targets and exactly executed every held-out item. The sham archive produced 120 false unique selections and no exact target; the context-withheld arm abstained on every target.

## Retention and cost limits

The saved materialization receipt describes a 540-procedure archive and a fresh-process replay of 3,240 stored validation rows. A separate current-main CPU recheck verified the archive and replayed all 3,240 stored qualification-validation rows with zero mismatches. These are retained qualification examples, not a new held-out evaluation.

The cost ledger passes the current-main ledger integrity verifier. It marks target-stage feedback and candidate-example costs complete for the two compared arms, while source feedback is only a partial aggregate. Source qualification, source search compute, and archive write/restore costs are missing, so the treatment lifecycle totals are incomplete and no net lifecycle saving is established. A separate reconciliation records 129 known source and qualification feedback labels. Subtracting that count from the 400 target-stage label difference is arithmetic only; it does not price the earlier base archive, qualification information, compute, engineering, or source-stage no-history baselines.

The treatment and no-history arms also use different candidate libraries: retained executable procedures versus a larger generated grammar. This is evidence of bounded procedural reuse and composition in the tested DSL, not an isolated effect of prior outcome records. The protocol is experimenter-defined and does not bind a complete repository code revision. Cross-cohort overlap with other 400-target studies has not been established, so this result is not presented as an independent replication.

No model inference, CUDA, GPU use, ordinary resident-memory writeback, or production promotion occurred. The result does not establish that the model learned or that SentientOS improved its acquisition process generally.

## Evidence bindings

The following answer-free artifacts remain in private custody. Their canonical digests and the saved result-byte binding were rechecked without opening task answers or the raw result payload:

- Protocol: sha256:ec0b987eec9d2b392f73b2ea3650606b2044e151dda910a841d330140375d0a2
- Freeze: sha256:7f85fe89f8f0769161706056bc054f5e2249319878d159db9a8e721e994d7df7
- Run receipt: sha256:af3291d5490ab5c2c6b0797150463996bd80e285856d095acbc4236a67f9ce50
- Run-results file SHA-256: sha256:49ef5770b378dd73f9e9b821d17d45ddbc6f1a3872eee7fe500f1c282d31f244
- Independent audit: sha256:7da82670de51a536f6de36a1b92456edd2ce9c6625fb7bae9c21e043c6f7d735
- Source-cost reconciliation: sha256:70d94150a299eb46192c2d7da23dceb1b678f2d283b7026c0076964e816cf31e
- Materialization and restart receipt: sha256:7096c129ce63e0c07fabb1d4d4cfb02a8bef7f859b18137f0cff90f3d261a30b
- Lifecycle cost bundle: sha256:c524d7a96505bfb5ee1cf7435aa4a822af0a561066b9b0af1f3ea13127a429f5
