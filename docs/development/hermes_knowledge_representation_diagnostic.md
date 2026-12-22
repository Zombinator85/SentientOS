# Hermes knowledge-representation diagnostic

## Scope

This report summarizes saved evidence from a 20-task synthetic representation
comparison using Hermes 4 14B Q4_K_M. The completed study compared examples,
a prose lesson, and a typed lesson under the same model family, chat template,
context budget, and generation ceiling. A later CPU-only audit revalidated the
saved aggregate and its independent audit binding. No model inference or
cohort execution was performed for this report.

## Main comparison

| Supplied knowledge | Calls | Correct held-out items | Exact executable candidates | Valid JSON outputs |
| --- | ---: | ---: | ---: | ---: |
| Examples only | 20 | 0/120 | 0/20 | 20/20 |
| Prose lesson | 20 | 0/120 | 0/20 | 19/20 |
| Typed lesson | 20 | 0/120 | 13/20 | 20/20 |

The typed-lesson arm produced 13 outputs that exactly matched an acquired
executable candidate, but those candidates still failed every held-out task
answer in the original comparison. Exact program output and task competence
are separate outcomes. Because the arms received different forms of supplied
knowledge, this comparison does not isolate representation as the only cause
of the difference.

## Exploratory candidate replay

After the primary comparison, a CPU-only replay applied the 13 exact typed
candidates to 39 newly generated inputs. All 39 outputs matched. This analysis
was not preregistered as a primary outcome, did not use model inference, and
did not qualify candidates or modify the source archive. It shows narrow
deterministic utility for those candidate programs; it is not evidence that
Hermes solved the held-out tasks or that SentientOS acquired durable
knowledge.

## Limits

The comparison covers one synthetic task family and one local model artifact
and runtime configuration. It does not establish general reasoning ability,
transfer to a new family, autonomous source discovery, model-weight learning,
resident-memory learning, or cumulative acquisition improvement. The
exploratory replay must remain separate from the primary model scores.

## Saved evidence bindings

- Aggregate re-audit: `sha256:dce0fd7e6f781ba362f54a484f8a44de1b81f84ae9e5ad346a0c77e48f2fbbdb`
- Representation protocol: `sha256:14997d1a2888089068c523dd2e473fcd5c7acf6172a2a59ed438f179f2cab20d`
- Representation independent audit: `sha256:5d5935a379a14f7daec41d60552920d973332071e67d3725b8175991197755d4`
- Saved run-receipt digest: `sha256:0919df3aa5e3ca3498e349d2aed5da5742c623e034fe16930de106e3ce4e4d5c`
- Post-run candidate-replay analysis: `sha256:319aa9edff08fe6374093b69a0caef8b8e99839941c4f15a9e6372531f67b3c9`

The re-audit emitted no prompt, completion, or answer-key values. Private
receipts, keys, frozen cohort files, and machine-specific paths remain outside
the repository. The integrity checks validate saved evidence bindings; they
are not an independent reproduction of the model experiment.
