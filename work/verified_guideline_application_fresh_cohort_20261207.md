# Verified Guideline Application on a Fresh Cohort (2026-12-07)

## Purpose and status

This developmental follow-up tests whether a single guideline selected by a separate bounded support-rule verifier is more useful than no guideline. It follows the earlier selector pilot, where Hermes abstained on all nine contexts and the full three-rule bank slightly reduced answer accuracy. This is an adapted development result, not a confirmatory held-out evaluation or qualification for resident use.

## Frozen method

- Generated nine new modular-residue contexts with fresh random support rows and probe vectors: three contexts whose uniquely induced target rule matched one of the three source-bank guidelines, and six contexts whose rule matched none.
- The deterministic verifier used the frozen bounded modular-rule induction procedure on observed target support, without reading target keys. It supplied one guideline for each of the three positive contexts and none for the six negative contexts. Hermes did not make the applicability decision.
- Ran the same no-guideline control on all nine tasks. For the three positive tasks, ran a second prompt containing only the one verifier-selected guideline. For the six negative tasks, selected-guidelines was byte-identical to no-guidelines and was aliased rather than redundantly invoked.
- Token counts matched within each positive task. The two prompt arms used the same support examples, probes, answer contract, and pinned local Hermes build. Inference made 12 governed calls total: nine controls and three selected-rule treatments.
- All 12 persisted invocation receipts and frozen prompt bindings were verified before any answer key was opened.

A later provenance audit found that each positive target reused the exact four support examples used to induce its source candidate. The probes were held out, but source and target support evidence was identical. Interpret this as a rule-summary prompt comparison on held-out probes, not as independent-support transfer.

## Results

| Context group | No guideline | One verified guideline | Change |
| --- | ---: | ---: | ---: |
| Positive contexts (3 tasks, 36 probes) | 4/36 correct (11.1%) | 12/36 correct (33.3%) | +8 |
| Negative contexts (6 tasks, 72 probes) | 3/72 correct (4.2%) | 3/72 (4.2%, aliased control) | 0 |
| All contexts (9 tasks, 108 probes) | 7/108 correct (6.5%) | 15/108 correct (13.9%) | +8 |

Across the 36 positive probes, the selected-rule prompt fixed 9 control errors and broke 1 correct answer; 26 remained wrong with the same answer or a changed wrong answer. Across all 108 probes, 76 answers were identical, 9 wrong answers became correct, 1 correct answer became wrong, and 22 wrong answers changed to other wrong answers. No incorrect input-copy responses occurred in either arm. The treatment arm still answered 93/108 probes incorrectly.

The six negative contexts do not constitute an independently invoked treatment arm: the verified selector returned no applicable guideline, so its prompt exactly matched the control and reused the same output. The answer improvement is therefore localized to the three positive contexts.

## Interpretation

Selective, support-verified guidance helped more than either no guidance or indiscriminate full-bank inclusion in these fresh contexts. Because the target reused the source examples, this shows that a concise explicit rule can improve answers on held-out probes when the same examples remain visible; it does not establish transfer from independent evidence. The result remains narrow: one synthetic task family, one bounded rule type, three treated tasks, and low absolute accuracy. The verifier performed the applicability decision; this study does not repair Hermes's demonstrated natural-language selector false negatives or establish transfer to real retained-history records.

## Provenance

- Fresh context manifest: `sha256:08fe2e47bdddf4661ea28c177e1d8387a7f6ce3fedf70a3dd52b55ffc6c8aea8`
- Source guideline bank: `sha256:5770b433061101f8eb3fe842c26eea601181bd63187587fd76f89027042fb670`
- Frozen applicability reference: `sha256:4022603d89b9320fc8861e3e15173d99c90c3cec8ad4fa077f1d8e76907bbf4a`
- Answer prompt preregistration: `sha256:d8b4ad56fcf9c78089203e6d7c33b86b90e0a2aecab414a4c44187b88e5978ae`
- Governed answer run: `9be32f6fa2ba6c6c4744a9ec424158d2ec12505e1de989b858b9f747b3c8df98`
- Receipt audit: `sha256:786fe127f8ae3b16d427ac38ade46b5dd5143a13add8c2de2e66a328423c82a3`
- Scored evidence: `fdd892030a3e7abe9a050ca75802640be4ec072b17c3a37be9ae8d6a59d61154`

Raw prompts, model outputs, answer vectors, and keys remain in the private WSL experiment store. Inference used the governed local path with the pinned Hermes 4 14B Q4_K_M build and 40 GPU layers; tokenization was CPU-only. No resident behavior changed, and the verifier candidate received no execution or adoption authority.

## Follow-up

The fixed method was repeated on a second fresh random cohort with the same source/target support reuse. See [Verifier-Gated Guideline Application Replication](verified_guideline_application_replication_20261207.md) for the combined results and provenance correction. Independent-support affine tests are summarized in [Expanded Affine Guideline Prompt Study](expanded_affine_guideline_prompt_study_20261207.md); neither result qualifies natural-language guidance for resident use.
