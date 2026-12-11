# Affine Rule Use With Independent Support (2026-12-07)

## Why this experiment was needed

An audit of the preceding modular and affine cohorts found that each positive target reused the exact four support examples from which its source candidate had been induced. The target probes were held out, but the source and target evidence was not independent. Those comparisons therefore measured the effect of showing a concise rule summary alongside the same visible examples; they did not test whether the rule remained applicable when independently observed evidence supported it.

This experiment corrected that issue. For each positive mapping, the source candidate was induced from four examples and the target task had four separately sampled examples of the same mapping. Source and target support inputs were disjoint, and neither support set overlapped either task's probe set. Target probes were fresh. The pinned model, bounded verifier, prompt structure, token parity, and scoring method were retained.

## Results

| Cohort | Positive control | Positive selected rule | Positive task W/T/L | Negative control |
| --- | ---: | ---: | ---: | ---: |
| Independent-support cohort 1 | 0/36 | 1/36 | 1/2/0 | 0/72 |
| Independent-support cohort 2 | 0/36 | 0/36 | 0/3/0 | 0/72 |
| Combined | 0/72 | 1/72 (1.4%) | 1/5/0 | 0/144 |

Across the positive tasks, selected-rule prompts produced one correct answer, one copied input, 34 other wrong answers, and 36 abstentions. Controls produced 36 wrong answers and 36 abstentions. The single correct answer appeared in cohort 1 and did not repeat; cohort 2 tied at 0/36 versus 0/36. The negative contexts scored 0/144, and their selected-rule results reused controls because the verifier selected no rule.

The model's absolute accuracy remained near zero. These data do not support a reliable benefit from independently supported affine-rule guidance. They do show the verifier can distinguish matching and nonmatching support under this bounded synthetic family while keeping the target keys sealed through inference and receipt validation.

## Integrity and scope

Both cohorts froze nine contexts each: three positive targets and six negative contexts. Each had 12 planned model calls. The certificate audits reverified all nine decisions; the prompt builder verified task-by-task token parity; the scorer opened target keys only after validating all 12 receipts. A public-input overlap audit found, in every positive pair, zero shared source/target support inputs, zero support/probe overlap across roles, and zero source/target probe overlap.

The two cohorts reused the same three affine mapping constants. The independently sampled support points and probe inputs were fresh, but the mapping identities were not. This is therefore a small disjoint-evidence replication within three fixed rules, not broad rule-family coverage or open-ended transfer. No resident behavior changed and no candidate gained execution or adoption authority.

## Provenance

### Independent-support cohort 1

- Context manifest: `sha256:132b65dbbd93743b7939ac3a4fe7b6b1deeac5c331c62d186ad8003eeebe86c5`
- Public-input overlap audit: `sha256:f5bcd963b16abdcf35d948d3993a40b53d3d11dd588d6b355e2773caac8550e7`
- Source bank: `sha256:474cf59769f05e94fe9ff01b97add993049b88fc57d361aeb3331c99a974e688`
- Applicability reference: `sha256:e2e6851331999b6e91945d7d3e413bba002cd99e5453e08e9a730ec76a02445c`
- Certificate audit: `sha256:adb74fdc56b5658fb632f822b0ca3364a9dfcde87d39e4058229d3b9cc9d3dd7`
- Answer prompts: `sha256:a6847b70aab2d967cb9f3024a17e54dd3fc486963c1f25e2e9a1e128e5998613`
- Answer run: `befe3e28b08e8b95f360469759560043b6f34c9c601ea2577570c53c1d116dc1`
- Receipt set: `sha256:15f9db0bb6dbdd1a8a4fb3751bb2679b2b5c55518bcf2ddf4de21a0be7beb21f`
- Score: `73822ea2fc4898e8e5a1e07edaacd90335ca707cacc9e07317f083473e8ade66`

### Independent-support cohort 2

- Context manifest: `sha256:6e3329239ca11dcee644a70f95254146d10c5a7e5459c58294bcd7ccd129590d`
- Public-input overlap audit: `sha256:8d3c41a3e1435f3f607a0f3b48f4635224f784f14e497f5a2d727c32ed7277b9`
- Source bank: `sha256:0f1d4376070e924466ccd553113b1b45dfd34ed6b80db686b0535a84b299b559`
- Applicability reference: `sha256:a9f7a0c4ae642749411e55b2a0fd6629961f51985a1d1c2b71b8eb173b3140c4`
- Certificate audit: `sha256:93c188140aaa07fbdd5947276c85931c9d922ad8c65bdf791a71c91a47239e6e`
- Answer prompts: `sha256:b1a048a79d288e90bc5a0e7c0bc6f5fcca63f6fcaa02950979483fa258e919f6`
- Answer run: `ee3f84c1c31a8b84547a1627142fa97595f58f14073e20742a8c881820dc4c00`
- Receipt set: `sha256:37f05e1dfca0b8d9de6f4da3f2ab67b119d4da6e8b76bcf1803014c5c8128b27`
- Score: `712de0ca1510938580083ebc458f28785454f0af5f91641c2bc195dd26b35583`

Raw prompts, completions, vectors, and keys remain in the private WSL experiment store. Inference used Hermes 4 14B Q4_K_M with 40 GPU layers; tokenization was CPU-only.
