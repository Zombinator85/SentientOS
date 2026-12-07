# Matched Probe Magnitude Study (2026-12-07)

## Question

The explicit-rule cohort reduced copying and improved accuracy, but many answers remained wrong. This follow-up asks whether large-number arithmetic explains the remaining errors. Within each of twelve matched pairs, the low- and high-magnitude tasks shared the same support examples and modulus; only the twelve probe values changed. Each task had the same two arms: derive the rule from examples, or apply the independently verified rule. The task order and prompt-arm order were counterbalanced.

## Protocol and custody

The 24 task commitments were distinct and had no exact digest match in 793 archived model call or preregistration records. Each task was presented in both arms, for 48 calls total. The preregistration bound the cohort manifest, task and candidate digests, source-file hashes, model identity, and live CPU-tokenizer process identity. Answer keys remained closed until receipts for each scored segment had been verified. No result entered resident cognition or gained authority.

The first session stopped at the governed session's 32-call limit, after eight complete matched pairs. The other four pairs had not been invoked. I preserved the first session as incomplete and verified its 32 receipts; only then did I score those eight pairs. A second session ran and scored the remaining four pairs with 16 calls. Completed tasks were not retried. Both sessions used the same prompt construction and inference settings, and each preregistration recorded the runner source hash used by that session.

## Results

| Probe magnitude | Arm | Correct | Input copies | Abstentions | Tasks treatment beat control |
| --- | --- | ---: | ---: | ---: | ---: |
| Low | Derive from examples | 8/144 (5.6%) | 36/144 (25.0%) | 0 | — |
| Low | Apply verified rule | 30/144 (20.8%) | 24/144 (16.7%) | 0 | 7 better, 3 tied, 2 worse |
| High | Derive from examples | 12/144 (8.3%) | 0/144 | 0 | — |
| High | Apply verified rule | 28/144 (19.4%) | 49/144 (34.0%) | 0 | 5 better, 4 tied, 3 worse |

Across matched pairs, low-magnitude treatment accuracy was higher in six pairs, high-magnitude accuracy was higher in four, and two pairs tied. Overall treatment accuracy was similar across scales: 30/144 low versus 28/144 high. The copying pattern went in the opposite direction: treatment copied 24 low inputs and 49 high inputs.

## Interpretation

This study does not show a reliable accuracy advantage for smaller arithmetic. Number magnitude alone is unlikely to explain the poor performance. The treatment still helped over derivation at both scales, but it did not consistently govern the response: high-magnitude treatment copied inputs on 49 probes, and total treatment accuracy remained below 21% at either scale. The sharp variation from the prior high-magnitude cohort also shows that the rule prompt's effect depends on task context or sampling; this needs replication.

The next useful intervention is to test a per-answer remainder check or structured quotient/remainder output. That can distinguish a rule-following failure from an arithmetic result the model cannot independently verify. Keep the same independent scoring and no-authority boundary.

## Provenance

- Cohort builder: `work/prepare_modular_residue_magnitude_cohort.py`
- Cohort runner: `work/run_modular_rule_application_cohort.py`
- Cohort manifest: `/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/modular-residue-magnitude-matched-20261207-v2/cohort-manifest.json`
- Aggregate behavior audit digest: `sha256:dae48a085f7e1941f6fbde7b4a45eaea3e133c9c26936e89dfbb60c2ce277429`
- First-session termination digest: `sha256:63a72b42b030eaa703f8c18597044f537c6511ca4572efabbe263d0685c6d284`
- First eight-pair partial score digest: `sha256:69cd6decbbc5228048db07aa2cffeb2409ceecce5d4c9e41e4ee200b35d7c1c9`
- Second-session run digest: `sha256:4a7a5dd05a548dfc4464f0fd282c0b32d2187a74c5d28efe27dd731faf09b136`
- Second-session score digest: `sha256:aea4e28320074eaca9667e50f517546d074265ad8eb13a42c6d82368b42421e4`
