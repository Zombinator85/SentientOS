# History-rule response comparison: synthetic retrospective cohort

## Question and design

This cohort compared the same seven synthetic tasks and 84 probes under three
prompt conditions: no guideline, all guidelines, and verifier-selected
guidelines. The selected condition reused the all-guidelines prompt for its
single positive context and reused the no-guidelines prompt for six negative
contexts, so it introduced no additional calls. The 14 unique calls used the
same probe inputs and task evidence within each paired comparison.

The source candidate was the bounded affine rule `y=2x+1`, derived from
retained history. The one positive target was chosen after inspecting that
candidate; it is a plumbing fixture, not a blind transfer sample. Target task
text already explained the affine derivation and supplied enough examples to
calculate the rule. The guideline added no answer information.

## Results

| Condition | Correct | Incorrect | Abstained | Input copies |
| --- | ---: | ---: | ---: | ---: |
| No guidelines | 0/84 | 36 | 48 | 0 |
| All guidelines | 0/84 | 35 | 49 | 0 |
| Verifier-selected guidelines | 0/84 | 36 | 48 | 0 |

For all-guidelines versus no-guidelines, 47 probes changed from one wrong
answer to a different wrong answer; 37 outputs stayed the same. No answer was
fixed, and none that was correct was broken. The verifier-selected condition
matched the no-guidelines answers on all 84 probes by construction, including
all 12 abstentions on the positive context.

## Interpretation

This cohort provides no evidence that the retrieved rule improved answers.
The model answered none of the 84 probes correctly. Adding every guideline
changed many wrong answers and increased abstention by one; selecting the
verifier's rule did not change behavior. Because the matching target was
selected after the source rule was inspected, and the target itself disclosed
how to derive the rule, this is not independent-transfer evidence or a blind
estimate of memory utility. Keep it as a negative, narrowly scoped synthetic
result; it grants no candidate authority or resident integration.

## Provenance and revalidation

The original run used Hermes 4 14B Q4_K_M through the governed local path,
temperature 0, seed 42, with 40 GPU layers configured. All 14 calls completed
in that historical run. The saved receipt-audit record reports that all 14
receipts were verified before answer-key access. Raw prompts, completions,
answer vectors, and keys remain under private custody.

A CPU-only recomputation with the archived summary utility reproduced the
saved aggregate summary digest `c626f20e3ec7e219610a9904a80f99ce938e02869c33e868f4156b1648198813`
and the receipt-audit digest
`sha256:767dd2fccd498b4cda361db5ac63b187459679c1b5caa2e347d15d1de8446de9`.
The saved summary file SHA-256 is
`05f74f1a77f427434098cab04fbc2e88a7d72f5e20d70575cf42fae1a3690620`.
That recomputation checked the bindings among the preregistration, run
receipt, stored score, and stored receipt-audit record; it did not inspect the
raw receipts or answer calls, reopen answer keys, or invoke a model. It
reproduced the recorded aggregate; it was not an independent raw-answer
rescore.

Key digests: prompt freeze
`sha256:b68a2c496575f5a49eed1270a304e8ed472ece5e8b887c4c90427077e601b16c`,
answer preregistration `sha256:20927d7232e66fe4671049a435054b74d188d74fe33c6ef2f6911112dabab1a7`,
run `sha256:d0681e680fc887ad49f2d890445eee3d83e7eeb8985f8baf40b8a9265a8ccd8d`,
and score `ea82d69ce1d93545c2c112746f55a7d7585f60b7934e038290da11b1001ab003`.

No model, tokenizer, GPU, or CUDA was used for this revalidation. No resident
behavior or canonical memory was changed.