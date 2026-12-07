# Visible Quotient Output Study (2026-12-07)

## Question

The answer-level self-check improved modular-residue accuracy, but many answers remained wrong. This study asked whether making the quotient visible alongside each residue would help. The control used the self-check-only prompt. The treatment used the same verified rule and per-answer checks, and returned both an answer vector and a matching quotient vector under an arm-specific structured-output schema.

## Design and custody

The cohort contained six matched low/high probe pairs: 12 tasks and 24 total calls. Each task was called once per arm, with order counterbalanced. The 12 generated task commitments had no match in stored run receipts or preregistrations. The 24 persisted receipts were verified before the scoring keys were opened. Both arms had token-count-equalized prompts; the treatment also had a longer output contract because it had to return quotients. All planned calls completed, with no retries, fallbacks, truncations, malformed responses, or abstentions. The results remained experimental and were not integrated into resident cognition.

## Results

| Probe magnitude | Self-check correct | Visible quotient correct | Self-check copied inputs | Visible quotient copied inputs |
| --- | ---: | ---: | ---: | ---: |
| Low | 19/72 | 12/72 | 1/72 | 33/72 |
| High | 12/72 | 7/72 | 8/72 | 36/72 |
| **Total** | **31/144 (21.5%)** | **19/144 (13.2%)** | **9/144 (6.3%)** | **69/144 (47.9%)** |

By task, visible quotient output was better on 2 tasks, tied on 6, and worse on 4. The treatment supplied a quotient on every probe, but the quotient matched the independently computed integer quotient on 118/144 probes. The returned quotient and answer together satisfied `x = q*m + r` with `0 <= r < m` on only 18/144 probes.

## Interpretation

In this cohort, asking Hermes to expose quotient work harmed the scored answer: accuracy fell by 12 answers, while input copying increased by 60. The model often produced a plausible quotient while its remainder was wrong, or returned a quotient and remainder that did not form a valid pair. A visible intermediate value therefore did not act as a reliable check here.

This comparison bundles visible quotient output with a longer response contract and a different structured-output schema. It does not isolate which part caused the decline. It is one cohort from one model and one task family. Paired with the two self-check cohorts, the evidence favors the concise answer-level check prompt over this visible-work format, but neither establishes general transfer or resident capability.

## Provenance

- Runner: `work/run_modular_rule_visible_quotient_cohort.py` (source SHA-256: `1c5fed6ceeabce7283867c1704fa17b2ea59735a6178258e41b79aa029a607f6`)
- Fixture cohort: `modular-residue-visible-quotient-matched-20261207-v1`; manifest digest `sha256:437db7863e9e9f27395c6e3241550b2b298c02570e30ca79be05198f0519ace8`
- Run digest: `0bb31eebc38d497784a79f152bcff250083c06d9be05dd39a603b454aa7201ee`
- Score digest: `21def75847fe13e42e61c9924c275a698d1c4f9d991d48169b3bb82880bfafcd`
- Aggregated quotient-consistency audit: `modular-residue-visible-quotient-matched-20261207-v1/behavior-audit.json`; digest `sha256:d87c6237f4861376e81c536d89705fe77a3f6b8e60edcb27e55c940f22966b90`
- Model: pinned Hermes 4 14B Q4_K_M, 40 GPU layers. Prompt token counting used the already-running CPU-only tokenizer.
- Keys and raw vectors remain private; the audit stores aggregate counts only. No candidate authority or resident integration was granted.
