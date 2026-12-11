# Expanded Affine Guideline Prompt Study (2026-12-07)

## Question and design

Does a verifier-selected affine-rule sentence help Hermes answer fresh probes when the source and target support are independently sampled?

Two fresh cohorts used six distinct positive affine mappings and six distinct negative mappings, represented by twelve low/high negative contexts. In each positive pair, four source examples induced the source candidate and four disjoint target examples independently supported the same mapping. Source support, target support, and both probe sets had zero overlap. The six-rule bank and target applicability decisions were frozen before inference. Each cohort had six positive tasks and twelve negative contexts, with 24 planned calls; negative treatment outputs were aliases because no rule was selected.

## Results

| Cohort | Positive control | Positive selected rule | Selected treatment abstentions | Input copies | Positive task W/T/L |
| --- | ---: | ---: | ---: | ---: | ---: |
| Expanded cohort 1 | 0/72 | 0/72 | 48/72 | 0 | 0/6/0 |
| Expanded cohort 2 | 0/72 | 0/72 | 36/72 | 12 | 0/6/0 |
| Combined | 0/144 | 0/144 | 84/144 | 12 | 0/12/0 |

Controls abstained on 60/144 positive probes and gave 84 wrong answers. Selected-rule prompts abstained on 84/144, copied an input on 12/144, and gave 48 other wrong answers. The intervention added no correct answers and increased abstention by 24 probes; twelve selected-rule outputs copied a probe input. Negative contexts scored 0/288, with treatment results reusing controls because the verifier withheld every rule.

All 18 context certificates per cohort matched the frozen labels. The source/target separation audits found no support or probe overlap. Hermes's receipts were complete and validated before target keys were opened. These results argue against continuing to tune this simple natural-language affine rule prompt as a route to reliable arithmetic behavior.

## Limits

This remains a bounded synthetic benchmark using six fixed positive mappings, not a representative natural task distribution. It measures the language model's response to a correct rule summary plus visible independently sampled examples. It does not test model-selected applicability, resident behavior, or open-ended transfer. The deterministic candidate path is evaluated separately in [Certificate-gated affine candidate application](certified_affine_candidate_transfer_20261207.md).

## Provenance

### Expanded cohort 1

- Context manifest: `sha256:feb518b42c66a6a5d8d1defd57fbb58c95f12819cf592c1ad3df7161f4a52e6a`
- Source bank: `sha256:651371eabdd02852ed867cc976ecbe45e98a5316edd8e9f2663fd40f31ba6ba0`
- Applicability reference: `sha256:5b6723a3444e5ede8d92dbdd1948ca7fbefdadc6137f683005436d1e007c5524`
- Input-separation audit: `sha256:712aec4ba2622eccd007a3be96c683ebad45df043bc265a511361de9985adf3a`
- Certificate audit: `sha256:cecaac113bec772c5776b3b94e962c25cb8eeea69d108a645700fc2126d3119e`
- Answer run: `29bec7d0f66353a75280ca81e1a4c311b2d653dc88ba6aa0ee3e11e752cc50a0`
- Receipt set: `sha256:4fb48e527eb5fff1176a20192d483ace197491eebca8fd1e919556319234c5c5`
- Score: `c3551a0430153cc381f673d26ae78738435254c228af3a0f946056933ddc674e`

### Expanded cohort 2

- Context manifest: `sha256:e3f000b019d7f39f352db487055a79e58b4b7f5942f9b9bc6a7c8bd6e5d2a9b1`
- Source bank: `sha256:b4595f55b9acaa73c1b7adf0dd824d2927a30c0af82d592ee073610fadf2e0aa`
- Applicability reference: `sha256:c7b1babf88e3f6da18bef8cafacfd0a728c427f1b491cd2421d06135cadb342e`
- Input-separation audit: `sha256:12b01e2bce075cf47f5bdbbfe12dd2665477bc45a9412247366f06838f0fc3e2`
- Certificate audit: `sha256:9404d30cb2306c96db8e86fcd4fdf9e4fea1f25f07762a29e22799eb5b6fef25`
- Answer run: `6875bc7b2ed6a253662f8a7ac9300892ab6dd9c7ccfb70809fb8362aa3ccd26f`
- Receipt set: `sha256:39f85835642c6e66d93d4a1540c20d2ef68375ca5b3fb4b6fc80074856607773`
- Score: `16d143eb35af1a65d9b509e70dbf15b813c5fa123bc0aa19e275cc1cf4e0e8c7`

Raw prompts, completions, vectors, and keys remain in the private WSL experiment store. Hermes 4 14B Q4_K_M used 40 GPU layers; tokenization was CPU-only. No resident behavior changed.
