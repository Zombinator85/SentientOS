# Resident-history paired result — 2026-12-11

## Result

In one synthetic 12-probe pair, including a retained history example changed
the answer vector on all 12 probes. It did not improve exact correctness:
both the history-included and history-omitted arms answered all 12 probes and
scored 0 correct, with no abstentions or wrong input copies.

A separate answer-quality audit found that the included answers were closer to
the target on all 12 probes. Mean absolute error was 1 with the example
included and 13,288 with it omitted. Treat this as an exploratory diagnostic;
exact correctness was the scored endpoint, and neither arm was correct.

## Interpretation and limits

This establishes an immediate prompt-conditioned output change for this one
pair. It does not establish improved accuracy, durable learning, transfer to a
new context, cumulative acquisition, or a production effect. The result is
restricted to one synthetic task and one retained example.

The independent score reconstruction bound the exact score file and its
receipt journal. A later source audit found that the current resident-cognition
source differs from the source fingerprint captured at preflight, so the
historical setup cannot be exactly reproduced from the current checkout. Keep
that provenance qualification attached to any use of this result.

Prompts, probes, answers, target values, and invocation receipts remain in
private WSL custody. No new model calls were made for this report.

## Bindings

- Run: `rootless-cognition-cycle-dcc7191a1aa8b1b1415e`
- Protocol digest: `sha256:88b54a0c2372cc3026c15c4406515735d5759450be192a3ff09d908847956312`
- Execution-plan digest: `sha256:dcc7191a1aa8b1b1415e85bbbd70a24b7882ea7020c53fbba29e6f23f47dc1f9`
- Score-file SHA-256: `04fc8694be2a0d0c038e4adc911b75c581ef924f9883acb0627cc62b63fa72d5`
- Score-reconstruction status: `independent_score_and_exact_file_hash_reconstructed`
- Source-audit digest: `sha256:97e7b8e8b4ce481831a7b3f38010ee3877fe5f7c5d2581c8373ec4da04941af5`
- Learning established: `false`
- Authority granted: `false`
