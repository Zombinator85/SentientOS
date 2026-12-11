# Certificate-Gated Affine Candidate Application (2026-12-07)

## Question

Can a bounded affine rule, first induced from source examples, be reidentified from independently sampled target support and used by a task-local deterministic candidate more reliably than Hermes can use the same rule as prompt text?

## Method

The fresh cohort had six positive affine mappings and twelve negative contexts. Each positive mapping had four source examples and four independently sampled target examples. Across all six positive pairs, source and target support inputs were disjoint, neither support set overlapped either probe set, and source and target probe sets were disjoint. Six source candidates were induced from public source support. The applicability verifier re-induced each target rule from target support and selected a source guideline only on exact family and mechanism match. It selected all six positive rules and withheld all twelve negative contexts.

Hermes received matched no-guideline and selected-guideline prompts on the six positives; the negative selected condition reused controls because no rule was selected. The 24 planned model calls completed and their receipts were verified. Before any answer key was opened, a separate CPU-only harness reverified each certificate, re-induced a target-local candidate from the independent target support, required its mechanism to exactly match the selected source candidate, and ran it only under the target candidate's exact task and probe-set gates. It recorded vectors for the six positives and withheld execution on all twelve negatives. This is target-local reinduction after a cross-support match; the source candidate object itself was not moved to another task digest.

## Results

| Method | Positive probes | Negative probes |
| --- | ---: | ---: |
| Hermes, no guideline | 0/72 | 0/144 |
| Hermes, verifier-selected rule text | 1/72 | 0/144 (same outputs reused) |
| Certificate-gated, target-local DSL candidate | 72/72 | 144/144 withheld |

Hermes's selected-rule condition produced 44 abstentions, one correct answer, and 27 wrong answers on the positive probes; the control produced 36 abstentions and 36 wrong answers. Only one of the six positive tasks improved in correct-answer count; seventeen task rows tied overall when the twelve negative control aliases are included. The positive result was one probe, or 1.4% accuracy.

The deterministic candidate returned all 72 expected positive outputs and withheld all 144 negative-context outputs. The verifier did not misapply a rule in this cohort. This demonstrates a narrow, deterministic path from an independently supported source rule to target-local computation under a certificate. It does not show that Hermes learned the rule, that the model can select it, or that the candidate should receive resident authority.

## Interpretation and limits

The strongest result here is the contrast between natural-language prompting and executable knowledge: Hermes remained near zero accuracy despite receiving the matching rule, while a bounded target-local candidate computed every positive answer. The rule family and integer mappings were synthetic and explicitly inside the admitted DSL. The verifier's exact-match decision was deterministic and support-based; no open-ended semantic judgment was involved. This result qualifies the mechanism only for this controlled affine setting.

Keep the execution path experimental and non-authoritative. Next qualify ambiguity, contradictory/noisy support, out-of-range rules, and candidate retirement under the same independent-support design. A separate authority review remains necessary before any resident integration.

## Provenance

- Context manifest: `sha256:91c9e22db03b56fda82dfedb6d3b363860439990688d3b56c5e513fe8ab3feda`
- Source bank: `sha256:a694cc544b05f05932acc00d008213c097faf9b81201b2ef368d0652b581d155`
- Applicability reference: `sha256:c336ed94ba12c17fb59fbbc2dcb9a20ae5405bc9d3b76e2cee4d01bc765231a5`
- Source/target input separation audit: `sha256:84896e4f453f8cf912251a944f3e082aad8dfb7962f3408e5ed5fca72bb41051`
- Certificate audit: `sha256:d8b59b5fb55eda38155cc38125612d7d76d8d5d14a3646f5d77d0693f5dcc0f7`
- Answer prompts: `sha256:4ddb3cae2d8f8f347749e7b3f6be3413a2e7b5613c8a969651f52bd8d5e17cbc`
- Hermes run: `29f182599ea17d371e35f74c666a77bbc8281b7d63e4e126796fb511204dd9d5`
- Hermes receipt set: `sha256:a741a305dd126d675965a6f12c7d17139b70f699918718d2ae19ea22dcc3a502`
- Hermes score: `add3f30bc337cc91dbbeaca6c7d310e98a3a714d3853ca4418469a4f5dcaece7`
- Frozen candidate execution: `sha256:08eb99feeda155daa79c335572243a937ae3905c07ef39abb4850c70ab3bd066`
- Candidate score: `sha256:fe16235f7a2329c29aeb7c416c964c2ece40bbc3254d0064009ef1fec3a74cfb`

Raw prompts, completions, vectors, and keys remain in the private WSL experiment store. Hermes 4 14B Q4_K_M used 40 GPU layers. Tokenization was CPU-only. No resident behavior or authority changed.
