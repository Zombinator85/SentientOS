# Modular Rule Application Cohort (2026-12-07)

## Question

Does explicitly supplying a verified rule make Hermes apply it more reliably than asking it to derive the rule from the same examples? This is a replication of the two-task pilot on twelve new task commitments in the same modular-residue family.

## Protocol and custody

Each task had four verified support examples and twelve fresh probes. The two prompts shared the same task, examples, probes, answer contract, and token count. The treatment stated the support-derived rule and directed Hermes to apply it. The control asked Hermes to derive the rule from the examples. Prompt order alternated by task. The cohort had 24 planned calls; all completed with retained invocation receipts. No answer key was read before all 24 receipts verified.

Before inference, the preregistration bound all twelve task, plan, public-request, and candidate digests; source hashes for the runner and its scoring/runtime dependencies; and the live tokenizer process identity. The CPU tokenizer used the pinned Hermes model, one CPU thread, and zero GPU layers, and remained loaded while prompt lengths were equalized. The model calls used the pinned Hermes 4 14B Q4_K_M model through Ollama 0.40.16 with temperature 0. The task digests were distinct, and none matched the 793 archived model call and preregistration records scanned. Neither candidates nor answers were made authoritative or written into resident cognition.

## Results

| Measure | Derive from examples | Apply verified rule |
| --- | ---: | ---: |
| Correct answers | 7/144 (4.9%) | 45/144 (31.3%) |
| Input-copy answers | 36/144 (25.0%) | 0/144 |
| Abstentions | 0/144 | 0/144 |
| Tasks with higher accuracy | — | 9 better, 3 tied, 0 worse |

Across answer slots, the treatment changed 137 of 144 outputs: 40 wrong answers became correct, two correct answers became wrong, and 95 changed answers remained wrong. Its net gain was 38 correct answers. The control copied every input on three tasks; the treatment copied none on any of the twelve.

## Interpretation

Explicit verified-rule feedback reliably interrupted input copying in this cohort and improved answer accuracy on nine of twelve tasks. That is a clear behavioral contribution in this task family. It still left 99 of 144 answers wrong, and most changed answers were still incorrect. The remaining bottleneck is now more likely rule execution or arithmetic than failure to notice the rule. The two-task pilot remains a separate, mixed pilot result: one target still copied all inputs in both arms.

This does not establish generalization beyond modular-residue tasks, nor does it establish an improvement to resident cognition. It measures a prompt-level mechanism under a narrow, independently scored condition.

## Next experiment

Separate arithmetic difficulty from rule governance. Compare matched low- and high-magnitude probe sets with the same support examples and verified modulus, while retaining both the derivation control and explicit-rule treatment. If explicit-rule performance remains low on easy arithmetic, improve the rule-application mechanism; if it rises on low magnitudes, the remaining failure is mainly computation. Keep answer keys closed until all receipts verify and preserve the current no-authority boundary.

## Provenance

- Runner: `work/run_modular_rule_application_cohort.py`
- Run receipt digest: `sha256:69cfb15c0c760a4878f3484761b767a0cf359ce6a777533469b791a82f7bb4ac`
- Score digest: `sha256:7ac38226bf1bb28ecd495002db9e422f50eb6054c5e6dfb5443d13938de88934`
- Aggregate behavior audit digest: `sha256:33fe9939d6335a8330c3ebf26cfe22e2c48ec3284c93b620e7fe7ece608c1043`
- Private run and score: `/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/modular-rule-application-pair-985f3c167c8f4955`
