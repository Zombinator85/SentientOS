# Answer-Level Remainder Check Study (2026-12-07)

## Question

Does adding an explicit per-answer remainder and anti-copy check improve Hermes's use of an already verified modular rule? Both arms received the same verified rule and probes. The treatment added a requirement to verify `x = q*m + r`, `0 <= r < m`, and divisibility of `x-r`, and to reject copying `x` unless it is a valid remainder. Both prompts requested only the 12-answer JSON vector. Token counts were equalized before inference.

## Design and custody

Two independent cohorts each contained six matched low/high magnitude pairs: 12 tasks and 24 model calls per cohort. Each low/high pair shared the same four support examples and verified modulus. Each task was run once per arm, with prompt order counterbalanced. The second cohort used newly generated task digests; they had zero matches in prior run receipts or preregistrations. The held-out keys were kept separate until all persisted receipts had been verified. No task, score, or candidate was integrated into resident cognition or given authority.

The first cohort was run in one complete 24-call session. The replication also completed in one 24-call session. Both stayed under the 32-call session cap. No retries, fallbacks, truncations, or abstentions occurred.

## Results

| Cohort / scale | Direct rule correct | Remainder-check correct | Direct rule copied inputs | Remainder-check copied inputs |
| --- | ---: | ---: | ---: | ---: |
| Cohort 1, low probes | 8/72 | 16/72 | 24/72 | 12/72 |
| Cohort 1, high probes | 13/72 | 20/72 | 24/72 | 0/72 |
| Cohort 2, low probes | 23/72 | 23/72 | 37/72 | 27/72 |
| Cohort 2, high probes | 8/72 | 26/72 | 60/72 | 10/72 |
| **Combined, low probes** | **31/144** | **39/144** | **61/144** | **39/144** |
| **Combined, high probes** | **21/144** | **46/144** | **84/144** | **10/144** |
| **Combined total** | **52/288 (18.1%)** | **85/288 (29.5%)** | **145/288 (50.3%)** | **49/288 (17.0%)** |

Across 24 task-level comparisons, the checked prompt was more accurate on 13 tasks, tied on 7, and less accurate on 4. It reduced copied-input answers in both cohorts, but did not eliminate them: 49 treatment answers were still copies, including 39 on low-magnitude probes. No answer was an abstention.

The error breakdown shows why fewer copies did not translate one-for-one into correct answers. Among 236 wrong direct-rule answers, 145 copied the input and 91 were incorrect residues within the allowed numeric range. Among 203 wrong checked-prompt answers, 49 copied the input, 137 were in-range but wrong residues, 3 were congruent but out of range, and 14 were out of range and incongruent. The check reduced copying by 96 answers, but accuracy rose by 33; many model outputs changed into plausible-range errors.

## Interpretation

This is replicated evidence that an answer-level validity instruction changes behavior in a useful direction: overall accuracy rose by 33 answers out of 288, while input copies fell by 96. The gain appeared in both magnitude bands, and was larger on high-magnitude probes in the second cohort. The result is not uniform across tasks, and the treatment still produced many wrong answers.

The observable check is whether the returned integer is a valid remainder and matches the independently held-out answer. The output does not establish that Hermes actually carried out the stated quotient/remainder reasoning internally. These are two cohorts from one model, task family, and prompt template; they do not establish transfer to other tasks or resident cognition. Treat the check as a promising experimental prompt mechanism, not a validated cognitive capability.

## Provenance

- Runner: `work/run_modular_rule_copy_check_cohort.py` (source SHA-256: `d92457c21b72bb323ef4b72a16da5b9987f7bbdb21b4c712ee6b1180066e90db`)
- Cohort 1 fixtures and aggregate audit: `modular-residue-copy-check-matched-20261207-v1`; audit digest `sha256:fad9cfe48fee698c316f8917dccd516e31ba0da1382e72a14776b336430a0498`
- Cohort 1 run digest: `a3142b1a87e24026c621eac7b2ca300693d7063736435ab11139575e20b8111f`; score digest: `dc5223cc8e2907da2557e12c1e72e651bec8431740447254f6c60a251c971e27`
- Cohort 2 fixtures and aggregate audit: `modular-residue-copy-check-matched-20261207-v2`; audit digest `sha256:0e7f3478ae51b236fff103e5d5639ab7e7c570c5790aefb80fafacdf624fbe95`
- Cohort 2 run digest: `c7e75642dcb61f3da7d266cbf7ecf44f98c97486949f27cdc067000f32b148c7`; score digest: `d482539ada7fa0d121d0b3224ef86b6f6b8410c2bd42b19c12b2d845ae20dc4d`
- Combined behavior audit: `modular-residue-copy-check-matched-20261207-v2/combined-behavior-audit.json`; digest `sha256:360e49ba8a33446b4bc038612b32a70982c50052288d4a865af1434d84dc2e86`
- Both sessions used the pinned Hermes 4 14B Q4_K_M model with 40 GPU layers. Token counting used the already resident CPU-only llama.cpp tokenizer process.
- Artifact roots and keys remain private under the WSL rootless experimental data directory. No answer vectors are included in the aggregate audit or this report.
