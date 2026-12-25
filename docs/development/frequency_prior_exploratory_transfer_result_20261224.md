# Frequency prior transfer: exploratory result

## Result

A frozen CPU-only cohort tested whether independently scored source outcomes could guide binary-query policy selection on tasks in distinct recurrence contexts. The code and nine-procedure archive were held fixed across all target arms. The target tasks were paired across a uniform no-history arm, a frequency prior from relevant source tasks, and a frequency prior from a distribution-control source.

All eight target tasks qualified, and all 24 held-out examples were correct in each arm (8 tasks × 3 examples). The uniform arm used 26 feedback labels and 740 candidate-example evaluations. Relevant history used 24 labels and 744 candidate-example evaluations. The distribution-control arm used 26 labels and 740 candidate-example evaluations.

Relevant history changed the selected policy on 2 of 8 target tasks. It used two fewer labels on one task and the same label count on the other; per-task candidate-example evaluation changes were −32 and +36. The net difference was therefore two fewer feedback labels alongside four more candidate-example evaluations. The selector also incurred source-history scanning, prior construction, and answer-free estimation costs. These outcomes do not establish a net acquisition-cost improvement.

The 24 source acquisitions all qualified on held-out examples: 16 relevant-source tasks used 54 labels and 1,496 candidate-example evaluations; 8 distribution-control tasks used 25 labels and 724 evaluations. Source and target recurrence contexts were distinct, but all tasks shared the same procedure archive and transformation family.

## Evidence checks and limits

The saved roster and implementation pins were checked against the freeze. All 48 signed score receipts were verified and each aggregate score was recomputed from the sealed task key with the bounded reference scorer. All 48 custody files and 155 feedback records were checked; each answer-blind acquisition replay matched its saved attempt. Source-derived priors and target estimates were recomputed from the verified score records. Evidence and keys remain in the local private state directory.

Public-safe evidence bindings:

- Protocol: `sha256:b213b565246a6d23bf9d86587cc5b4de1a5875c1600ed437da1e52eca7e9170b`
- Freeze: `sha256:6241b10fce4e55179a4dc7f93084f6dc8d7727f02df8490d5d00d0dc9e76e120`
- Aggregate summary: `sha256:cbf62b0576f918927a4dee3053de03643eacc885d2445b935780b545ddb1efaf`
- Independent saved-evidence audit: `sha256:0000a41c1cf543e54ddd96c7360751c191146ba159552721603e4c6c403ee863`
- Audit summary file SHA-256: `4c08bc4a156293c4e16941f6313be4c29d8a854d785c86764c284b06aba63bd7`

Custody and scoring used separate processes and role keys controlled by one local operator and OS account. This is not independent-operator custody. The cohort is exploratory, not confirmatory: policy behavior and task-family structure were examined in earlier design fixtures. It does not test a new procedure family, model learning, or durable improvement of SentientOS’s acquisition process. It offers a narrow cross-context signal that retained source outcomes can change a fixed selector’s choice, with mixed resource effects.

No GPU, CUDA, or model inference was used. The earlier inline-launch attempt failed before acquisition because Windows multiprocessing could not reload a `<stdin>` main module; its zero-event freeze and abort note were preserved separately.
