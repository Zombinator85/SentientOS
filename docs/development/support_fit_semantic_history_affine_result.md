# Support-fit semantic history result

## Question

With the archive, task packets, search code, selector, and qualification gate held fixed, do independently scored outcomes from earlier acquisitions help the system select a procedure that qualifies in fresh recurrence contexts?

This CPU-only comparison tests history-conditioned selection in a narrow synthetic affine family. It does not test broad cognition or lower end-to-end acquisition cost.

## Frozen comparison

The source archive held ten independently qualified primitive candidates: two components whose composition implements `6x + 5`, plus eight one-point decoys. Both component orders implement `6x + 5` for these particular components. Every history and evaluation task supplied one support example, leaving the same two semantic fits: the target composition and one task-specific decoy.

The history bank contained four qualified target outcomes and four failed decoy outcomes from four history contexts. Evaluation used four different recurrence contexts. Both arms used the same source archive, support examples, search, selector, 12 disjoint qualification probes per task, and qualification gate. Ten held-out probes per task were scored only after all eight evaluation runs completed.

## Results

| Evaluation arm | Fresh targets qualified | Qualification predictions | Held-out predictions |
| --- | ---: | ---: | ---: |
| History withheld | 0/4 | 0/48 | 0/40 |
| History enabled | 4/4 | 48/48 | 40/40 |

The history-enabled selector chose the target semantic procedure on all four fresh contexts. The history-withheld selector chose each task's decoy. Independent scoring replayed search and selection, then checked qualification and held-out predictions with a separate affine interpreter. The saved final score reports zero independent-interpreter mismatches.

## Cost accounting

| Work | Count |
| --- | ---: |
| History construction: candidate attempts | 8 |
| History construction: feedback labels | 52 |
| History construction: candidate-pair evaluations | 880 |
| History construction: candidate-example evaluations | 872 |
| Shared source preparation: acquisition labels | 20 |
| Shared source preparation: qualification labels | 120 |
| Shared source preparation: source-to-context transfer labels | 960 |
| Evaluation pair evaluations, each arm | 440 |
| Evaluation candidate-example evaluations, each arm | 436 |
| History-enabled selection: records scanned / work units | 32 / 36 |
| History-withheld selection: records scanned / work units | 0 / 0 |

The history-enabled arm uses additional history scans and selection work. Because building that history also required eight candidate attempts and 52 labels, these results do not establish a total-cost advantage over acquiring competence from scratch or using another disambiguation strategy.

## Evidence bindings and limits

The saved protocol, freeze, scored-history, evaluation-run, and final-score digests are:

- Protocol: `sha256:b040ff90dcb5c96fcedb1ec57e37ab2b59a33c10ce56d95ad5709d5294fa7c62`
- Freeze: `sha256:380ca55e33dc4b3c296d4d4b0f2257a1fbfdc757bdeabe7d6acd46131640af39`
- Scored history: `sha256:2286a07da1e66ade85e7d28444528b2247d847c4ed39baa6e0fa9ca0feeaabc6`
- Evaluation run: `sha256:149ba8e51da8a1cf511fa302b9df91a20115fb734078ec1c3d882466d3221500`
- Final independent score: `sha256:09d3a651092fc7dd8d5bb87a2692e828bc2bbc3a00ba1dce64efc763ff89ef37`

The saved self-digests, public file bindings, and frozen implementation pins matched during integration review. No model inference, CUDA, or GPU use occurred. The held-out answers remained inaccessible to the run and history scorer; the final scorer accessed them after the full paired run. Private keys, frozen cohort files, raw receipts, and machine-specific paths remain outside the repository.

This supports a narrow claim: retained, independently scored outcomes improved later procedure selection and qualification within this controlled repeated-family setting. The source archive and target family were hand-constructed, the successful composition components were already available, and all tasks shared the same underlying target relation. This is not evidence of autonomous source discovery, general transfer, resident durable learning, or recursive self-improvement.
