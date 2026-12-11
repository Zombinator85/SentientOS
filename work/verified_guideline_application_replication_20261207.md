# Verifier-Gated Guideline Application Replication (2026-12-07)

## Question and scope

The first fresh cohort showed that Hermes answered more probes correctly when given one bounded rule selected by a separate support verifier, while the earlier natural-language selector abstained and broad-bank inclusion hurt. This report records one preregistered-method replication on a second fresh random cohort.

The verifier, not Hermes, chose whether a rule applied. Both cohorts use only synthetic integer modular-residue tasks and the same three-rule bank shape. These results do not measure general semantic applicability or justify resident integration.

After the answer scores were frozen, a separate CPU audit reverified all 18 context decisions against source candidate records and public target support. The certificate implementation reconstructs the admitted guideline wording from the candidate DSL rule and requires an exact text match; it selected all three positive rules and withheld all six negative rules in each cohort. This was a retrospective provenance audit, not part of the original inference protocol. Rebuilding cohort 1 with the certificate-based preparation path reproduced all 12 model prompt bytes exactly.

## Frozen procedure

Each cohort had nine contexts: three high-magnitude targets whose unique bounded support rule matched one of the source guidelines, and six low/high targets whose rule matched none. The support verifier read public task support only; it did not read target keys. It selected one rule on each positive context and none on each negative context.

A later provenance audit found that each positive target reused the exact four support examples from which its source candidate had been induced. The target probes were held out, but source and target support evidence was not independent. Interpret the model comparison as a test of adding a concise rule summary alongside the same visible examples, not as independent-support rule transfer.

For every task, Hermes received a no-guideline prompt. On the three positive tasks, a second prompt carried only the single verifier-selected guideline. On the six negative tasks, selected-guidelines was identical to no-guidelines, so the control output was reused rather than generating a duplicate call. Positive treatment and control prompts were token-matched task by task. Each cohort used 12 governed model calls. All receipts and prompt bindings were verified before answer keys were opened.

## Replication results

| Cohort | Positive, no guideline | Positive, selected rule | Negative, no guideline | Negative, selected rule (aliased) |
| --- | ---: | ---: | ---: | ---: |
| Fresh cohort 1 | 4/36 | 12/36 | 3/72 | 3/72 |
| Fresh cohort 2 | 1/36 | 11/36 | 4/72 | 4/72 |
| Combined | 5/72 (6.9%) | 23/72 (31.9%) | 7/144 (4.9%) | 7/144 (4.9%) |

Across both cohorts, selective-rule prompts improved by 18 correct answers on the 72 positive probes. There were 20 wrong-to-correct changes and 2 correct-to-wrong regressions. The other 44 positive answers changed from one wrong answer to a different wrong answer; 6 stayed identical. No incorrect input copies occurred in either arm. Positive-context task outcomes were 4 wins, 1 tie, and 1 loss. Negative selected-rule scores equal the control by construction, because the verifier selected no rule there; they are not an independently invoked treatment result.

Combined across all 216 probe positions, no-guideline controls scored 12/216 correct and the verifier-selected condition scored 30/216. Absolute performance remains poor: the selected condition still missed 186/216 probes. The benefit is confined to positive contexts in this bounded modular setting.

## Interpretation

The selective-guidance improvement replicated on a second fresh random cohort under the same frozen prompt and verifier method, but both cohorts reused the source support examples at the positive target. This supports testing whether a concise explicit rule helps Hermes use visible examples on held-out probes. It does not establish independent-support rule transfer, and it does not show that Hermes can select applicable knowledge from natural-language conditions: both baseline and checklist selectors returned empty selections on all positive contexts. It also does not show broad transfer beyond a rule that the bounded DSL can uniquely identify from support examples.

Keep the mechanism experimental. The receipt-bound applicability certificate is now implemented and audited, but it does not remove the shared-support limitation in these already-scored cohorts. Future evaluation should use independently sampled source and target support, broader rule identities, and false-application tests before any resident change.

## Provenance

### Fresh cohort 1

- Context manifest: `sha256:08fe2e47bdddf4661ea28c177e1d8387a7f6ce3fedf70a3dd52b55ffc6c8aea8`
- Source bank: `sha256:5770b433061101f8eb3fe842c26eea601181bd63187587fd76f89027042fb670`
- Applicability reference: `sha256:4022603d89b9320fc8861e3e15173d99c90c3cec8ad4fa077f1d8e76907bbf4a`
- Answer run: `9be32f6fa2ba6c6c4744a9ec424158d2ec12505e1de989b858b9f747b3c8df98`
- Receipt audit: `sha256:786fe127f8ae3b16d427ac38ade46b5dd5143a13add8c2de2e66a328423c82a3`
- Score: `fdd892030a3e7abe9a050ca75802640be4ec072b17c3a37be9ae8d6a59d61154`
- Retrospective certificate audit: `sha256:82876d83ee69577ef0e5ffd290d6598dea616b8928a5988301905007f412836b`

### Fresh cohort 2

- Context manifest: `sha256:96ca6ff6b770cd289d3f74639b3fad7d0161112a658de2946af35087c4573580`
- Source bank: `sha256:a987d2d242a044d82a9bcde0b4032e7b3584cab6f07bd18663569184338a6eea`
- Applicability reference: `sha256:57b41b8d6e4e396452634482e97523c410293266873f0a98a7e448609e1f1d7e`
- Answer run: `4d549d11efe9a886dcbce7b34c9ec3f925f38c76c8e12fee37f0624139c03166`
- Receipt audit: `sha256:ae77afe3dc2339e640c9b1ea13548c0af494c2a264345e86a9a36d75e0aadb2d`
- Score: `204a97fd7e11fa11168f737ebab90893b5238003b8ebeedc24f14d95b327c7cf`
- Retrospective certificate audit: `sha256:8b358506cc534683c506fa021dc242b0a73c11b429a75638e1bf8a10dc49c489`

Raw prompts, completions, answer vectors, and keys remain in the private WSL experiment store. Inference used the governed local model path with Hermes 4 14B Q4_K_M and 40 GPU layers; tokenization was CPU-only. No resident behavior changed, and no candidate gained execution or adoption authority.
