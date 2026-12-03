# Correct-subset application instruction — full cohort results

This report covers a separate, freshly committed 18-pair cohort. It does not
complete or pool with the earlier 11-pair cohort, which remains incomplete.
The condition contrast and scoring rules are documented in the
[pre-inference plan](correct_subset_application_instruction_experiment_plan_20261202.md).

## Receipt replay

This fresh-key cohort kept the registered fixed task family, history set,
model configuration, and single-instruction contrast. All 18 pairs completed
once, with 12 probes per arm and 36/36 responses passing the response
contract. The frozen cohort and run-index record no failed pair; the saved
summary marks GPU testing complete. The CPU verifier reconstructed the
prompts and scores from all 36 governed receipts. All 18 saved pair scores
reproduced, and the aggregate counts and transition table matched the saved
summary. No retry or replacement was included. The verifier did not invoke
Hermes or use the GPU.

The frozen cohort manifest binds to source revision
`4b2b547ff6b45e9fbb6b7486d0287ab4764ec1f8`. The aggregate-only replay report
is [`correct_subset_application_receipt_replay_verification_20261203_v2.json`](../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/correct_subset_application_receipt_replay_verification_20261203_v2.json).

## Outcomes

| Outcome, 216 probes per arm | Current prompt | Application instruction |
| --- | ---: | ---: |
| Correct | 26 | 29 |
| Incorrect | 113 | 154 |
| Abstained | 77 | 33 |
| Answered | 139 | 183 |

The instruction produced three more correct answers overall and 44 more
answers. At the task level, 14 pairs tied, two favored the instruction, and
two favored the current prompt; the median pair difference was zero. Its main
observed effect was reduced abstention, accompanied by 41 additional errors.

The transition table shows how that happened. Of 77 current-prompt abstentions,
33 remained abstentions, eight became correct answers, and 36 became
incorrect answers. None of the 113 current-prompt errors became correct; 77
retained the same wrong answer and 36 changed to another wrong answer. Five
current-prompt correct answers regressed to incorrect.

The answered-only Brier difference was +28,436 millionths (instruction minus
current prompt). Because the instruction changed which probes received an
answer, this answered-only comparison is descriptive and is not a clean
calibration estimate.

## Interpretation

This cohort does not show reliable error correction. The application
instruction mostly converted abstentions into guesses, and the small net gain
in correct answers came with substantially more errors. Keep the instruction
experimental. These results are descriptive for one fixed task family and do
not establish a population effect, arbitrary rule learning, or production
readiness.

The published verification report retains aggregate outcomes, transition
counts, and digests only. Task seeds, run IDs, probes, prompts, answers, raw
receipts, and private paths remain in private custody.
