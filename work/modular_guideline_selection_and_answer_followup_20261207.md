# Modular Guideline Selection and Answer Follow-up (2026-12-07)

## Question

Can a model select context-applicable guidelines from a small bank, and does supplying the full bank change answers on otherwise identical modular-residue tasks?

This is a synthetic development study in one task family. It does not qualify reuse across task families, and it is not evidence for resident integration.

## Frozen cohort and procedure

- Three source guidelines were derived from bounded modular candidates on three low-magnitude source tasks. The bank covered moduli 5, 7, and 11.
- Nine fresh target contexts used the same family: three high-magnitude sibling contexts with one applicable bank rule, plus low- and high-magnitude contexts for three other moduli with no applicable bank rule.
- Applicability labels came from a separately induced bounded rule and were frozen before selector inference. No target answer keys were read during preparation, selection, prompt construction, or inference.
- Hermes received nine answer-free selector prompts through the governed local invocation path. Each call had a persisted receipt. All receipts were verified before selection scoring.
- A second, preregistered inference pass compared no-guideline and full-bank answer prompts for all nine contexts. The prompts shared the same task, support examples, probes, answer contract, and token count within each task. There were 18 answer calls, 108 probes per arm. The selector's selected-guideline prompt was identical to no-guideline because it abstained on every context, so that duplicate arm was not rerun.
- All answer receipts and prompt bindings were verified before answer keys were opened.

## Results

| Measure | No guidelines | All three guidelines |
| --- | ---: | ---: |
| Correct | 5/108 (4.63%) | 4/108 (3.70%) |
| Incorrect input copies | 0 | 24 |
| Other incorrect in-range residues | 82 | 71 |
| Incorrect out-of-range values | 21 | 33 |
| Abstentions | 0 | 0 |

The full-bank prompt reduced accuracy by one answer. It changed 102 of 108 outputs: 4 wrong answers became correct, 5 correct answers became wrong, and 93 wrong answers changed to a different wrong answer. By task, the full-bank arm won 2, tied 4, and lost 3.

The three positive contexts had 2/36 correct answers in each arm. The six negative contexts fell from 3/72 correct without guidelines to 2/72 with the full bank. The input-copy errors appeared only under full-bank prompts, all in negative contexts (24/72). Selected-guidelines is equivalent to no-guidelines for this cohort because the selector returned an empty set every time.

Selector applicability scoring:

- Exact set match: 6/9 (66.7%), entirely from the six correct empty selections on negative contexts.
- Applicable positives selected: 0/3; recall 0.
- False selections: 0; specificity 1.0. Precision is undefined because the selector selected nothing.

A paired prompt ablation then added a literal applicability checklist (task-family match, support-rule match, and invalidation checks) on the same nine contexts. This was a development ablation, not an independent held-out result. It again selected nothing: 6/9 exact set match, 0/3 positive recall, and zero false positives. A wording-only checklist did not resolve the selector's false-negative pattern.

The selector was cautious enough to withhold all guidelines on negative examples, but it also failed to recognize any of the three positive contexts. Broadly injecting the bank was slightly worse overall and changed the error profile, including inducing input-copy behavior. These data do not show a behavioral benefit from this selector or guideline bank.

## Provenance

- Context cohort manifest: `sha256:d32a398d497cb0346273c4256c516ddd7cd2f0ed5d755c072c4e1ff3d996108c`
- Source bank: `sha256:2e8d4c8491d3864f440b64d15e96bed0f2d64dc4a440e8f14adb74e89ca3ab89`
- Selector run: `13d7b5fa9712a6b721e0ec08f987e91f443095f21b6fa262f0802b53712b57f7`
- Selector receipt audit: `sha256:461dd62bd63dc72bf0364991fed8933c72d6a498c40d68b78eed9ecc82dc759d`
- Selector score: `sha256:810b9d9db32b688405ef3443bf8c9e0db905da13507fc378569fb1e8b7219077`
- Answer preregistration: `sha256:4b117c7dc9254d199790ae4c2b0d678719b3ee5b8688dc93225dfebca1c113be`
- Answer run: `3d4d4340abf3ab204e206eda3ef97bb2698ff385cfef7c7dfbcb435332f3ead1`
- Answer receipt audit: `sha256:5116266d4cfee28183126e42279ae276ef4e6a23c2533bffd8e832474fdd3914`
- Answer score: `c5ebf93b2eebdd80d7cb54235f36753edea5037a55806d14c17656e99d029e89`

Raw prompts, model outputs, exact answer vectors, and scoring keys remain in the private WSL experiment store. The only model used was the pinned local Hermes 4 14B Q4_K_M build. Inference used the governed local path with 40 GPU layers; the tokenizer server remained CPU-only. No resident behavior was changed, and no candidate received execution or adoption authority.

## Next development step

Test a fresh cohort where a separate verifier chooses only the guideline whose bounded rule is uniquely supported by the target support examples, or chooses none. Compare model answers with that one verified rule against no guidelines. This isolates whether selective, rule-verified guidance can help when natural-language selection abstains and full-bank inclusion adds noise. Keep the result separate from selector competence: the verifier, not Hermes, makes the applicability decision. Reserve a later fresh held-out cohort for any qualification claim.

The checklist-ablation selector run was `0200b2dd959e1bbb40b94738de026aba286bf5f8534f5aaa65c047271df9296f`; its receipt audit is `sha256:40b4bd4102f5feb7e633e4c62a5f38219e8f1db5bd3018eea4996dbd0edb3a83`, and its score is `sha256:e0dab64e7b326f799ba50cca20e629f1dc043366e01ec2021c64eb5aa92a6080`.
