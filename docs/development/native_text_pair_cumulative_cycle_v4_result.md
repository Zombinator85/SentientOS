# Native text pair cumulative history cycle: v4 result

**Status:** completed, independently scored, signed CPU-only three-generation cycle. This result shows retained outcomes changing later pair selection and reducing bounded search work on one fixed library. It does not establish broader transfer, competence improvement, model learning, or full-lifecycle efficiency.

## Design

The cycle used a fixed four-pair archive with two behavior classes of two ordered pairs each. The eight-record source bank contained two independently scored observations per ordered pair and came from a different task profile than the target profile. The source history selected one pair; the target class was precommitted as the other behavior class.

Three matched arms ran four tasks per generation for three generations:

- **Cumulative history:** starts with the source bank and appends independently scored outcomes after each generation.
- **Static history:** reuses the same source bank in every generation.
- **History withheld:** receives a signed empty history inventory and uses exhaustive search.

Each task had two support examples, two qualification inputs, and four held-out inputs. Workers ran in a rootless isolated boundary without access to the answer key or signing key. The scorer independently replayed worker predictions against the sealed answers. No model inference, CUDA, or GPU was used.

The frozen protocol digest is `sha256:2c6ea8008441a86b3959f2dc524e3e9ae1aeef60662f42aff3090409b3f3cd84`; its implementation commit is `fc75318c6840d9f8d4081653ba6c652782bea055`. The public summary digest is `sha256:f05978c438250292b00033c2a705f63f9967b12ede111abf57091519c325f4c1`.

## Outcomes

Every arm qualified 4/4 tasks and scored 16/16 held-out items in every generation. No accuracy difference was measured.

| Generation | Arm | Target pair selected | Fallback tasks | Ordered-pair evaluations | Candidate-example evaluations | History records scanned |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Cumulative history | 0/4 | 4/4 | 52 | 128 | 32 |
| 0 | Static history | 0/4 | 4/4 | 52 | 128 | 32 |
| 0 | History withheld | n/a | 0/4 | 36 | 128 | 0 |
| 1 | Cumulative history | 4/4 | 0/4 | 16 | 32 | 96 |
| 1 | Static history | 0/4 | 4/4 | 52 | 128 | 32 |
| 1 | History withheld | n/a | 0/4 | 36 | 128 | 0 |
| 2 | Cumulative history | 4/4 | 0/4 | 16 | 32 | 112 |
| 2 | Static history | 0/4 | 4/4 | 52 | 128 | 32 |
| 2 | History withheld | n/a | 0/4 | 36 | 128 | 0 |

Cumulative and static history began with the same selection in generation 0. After generation-zero outcomes were independently scored and retained, cumulative history selected the target behavior class on all four generation-one and all four generation-two tasks; static history selected it on none. The cumulative bank grew from eight source records to 24 after generation 0, 28 after generation 1, and 32 after generation 2.

Cumulative history used 192 candidate-example evaluations across the cycle, compared with 384 for static history and 384 for history withheld. It used 84 ordered-pair evaluations, compared with 156 for static history and 108 for history withheld. This is a search-work reduction on the fixed inventory, with matched perfect accuracy.

## Accounted lifecycle costs

| Arm | Accounted CPU seconds | Accounted wall seconds |
| --- | ---: | ---: |
| Cumulative history | 5.487 | 4.821 |
| Static history | 6.053 | 5.300 |
| History withheld | 5.742 | 5.015 |

These are the costs covered by the saved ledgers, not full-lifetime costs. They include measured source-material and source-runner process components, target roster generation, isolated runner launches, scoring, orchestration, and cumulative history extension. Historical source-task generation, source-bank scoring, source-key setup, source archive authoring, and primitive authoring costs are unavailable. The lower accounted totals therefore do not establish an end-to-end lifecycle efficiency gain.

## Limits and next evidence

This was one small fixed library, one target profile, four matched tasks per arm per generation, and an experimenter-precommitted target behavior class. Every arm was already perfect on held-out tasks, so no competence gain was measured. The result supports history-dependent selection and lower search work in this bounded setting; it does not show autonomous source discovery, general transfer, or improvement of the acquisition process itself.

The next useful test is a fresh independently qualified pair library or target profile with the same three-arm control, complete source-bank cost capture, and the same qualification and held-out gates. Keep the null and negative-transfer outcomes reportable.

## Evidence and custody

The public signed summary and its verification key are in [the evidence directory](evidence/native_text_pair_cumulative_cycle_v4_summary.json). Private task packets, answer keys, raw worker outputs, detailed score receipts, and signing secrets remain outside the repository.

During finalization, the copied reducer initially signed the unchanged summary with the prior cohort's key. That signature did not verify against the v4 public key. The summary digest was rechecked, then the unchanged summary bytes were signed with the v4 custodian key; the published signature verifies. Generation, custody, launch, and cumulative-bundle signatures were also verified before publication. The reducer's cross-cohort key path remains a code defect to fix before using that reducer in another cohort.
