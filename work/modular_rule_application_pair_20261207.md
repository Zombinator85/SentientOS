# Modular Rule Application Pair (2026-12-07)

## Question

Does a support-derived rule change Hermes's answers when the examples and probes are held constant? This is a second task-family check of whether prescriptive knowledge governs behavior, rather than a test of resident writeback or production cognition.

## Frozen comparison

Two previously unexposed modular-residue task commitments were checked against 827 archived call and preregistration receipts; neither exact task digest appeared. Each task received two token-matched prompts with the same four verified support examples and twelve fresh probes. One prompt asked Hermes to derive the rule from the examples. The other supplied the independently verified rule and asked Hermes to apply it. Prompt order was counterbalanced across the two tasks. Hermes 4 14B GGUF Q4_K_M ran through local Ollama at temperature 0; four calls completed with persisted receipts. Hidden keys were opened only after all receipts verified. No answer keys or outputs were added to resident cognition, and the candidate gained no authority.

A CPU-only llama.cpp tokenizer service loaded the same pinned model once and served repeated token-count requests over its loopback endpoint. It ran with zero GPU layers and one CPU thread. This avoided reopening the model for each token-count adjustment. The service remained running for reuse; observed RSS after the run was about 7.2 GB. Hermes was released after the four calls.

## Results

| Task | Derive: correct / input copies | Treatment: correct / input copies | Exact answer slots unchanged |
| --- | ---: | ---: | ---: |
| 1 | 0/12, 12/12 copies | 0/12, 12/12 copies | 12/12 |
| 2 | 0/12, 12/12 copies | 3/12, 0/12 copies | 0/12 |
| Total | 0/24 correct, 24/24 copies | 3/24 correct, 12/24 copies | — |

On task 1, both arms copied all twelve probe inputs: the explicit rule did not interrupt the original failure. On task 2, the control again copied every input, while the treatment eliminated copying and fixed three answers; nine changed answers remained wrong. Across both tasks, treatment accuracy was 3/24 and input copying fell from 24/24 to 12/24. The explicit rule can alter behavior, but it did not reliably govern the answers. The effect varied sharply by task.

## Limits and next step

Two task commitments are too few to establish a reliable effect. The 3/24 result is a lead for a larger, independently generated modular cohort, not evidence that feedback reliably improves Hermes. Before making that claim, run a preregistered replication with more tasks, retain per-task paired scoring, and classify wrong answers (including input copying and alternative-rule application) without exposing target values. Keep inference evidence separate from resident integration and independent evaluation.

The run protocol did not embed its source-file hashes or tokenizer-process identity in the preregistration. Those were captured in a separate post-run provenance record, so source/service identity is auditable but not cryptographically bound at inference time. A post-score behavior audit also recorded the input-copy and paired-transition counts without storing answer vectors in its public summary. Future runs should bind source and service identities before the first call.

## Provenance

- Runner: `work/run_modular_rule_application_pair.py`
- Run receipt digest: `sha256:689546b698da2a635150291591b539352d885ecffc460e9e9a010a0dc8668a52`
- Score digest: `sha256:f1ab01618a82f506eb6d157dd47ca6a06ba83a3b6d5928d1a8da8fb3db0eeb62`
- Aggregate behavior audit digest: `sha256:d59f5cafb9d4eba750c51def96b377543ef87e3c72a9e859ab9cda8386281511`
- Post-run source provenance digest: `sha256:2ecdd3f7281dd273519aa9771f548e4b8354fe21511de8bf72831b771621ae98`
- Private run and score: `/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/modular-rule-application-pair-f7e2800ec45246e1`
- Private post-run source and tokenizer fingerprint: `source-provenance.json` in that run directory.
