# Verifier-Feedback Repair Study (2026-12-07)

## Question

Does giving Hermes the failing positions from a deterministic, rule-based answer checker help it repair answers that remain wrong after an answer-level self-check? The checker evaluates only the support-verified candidate rule against Hermes's initial vector. It reports invalid positions and the failed constraints, without supplying replacement values or reading the held-out key.

## Design and custody

Five matched low/high pairs yielded ten fresh tasks. Each received one direct-rule baseline call and one self-check call in the first session; a second session then received one verifier-feedback repair call per task. The sessions used the same pinned model identity and stayed within the 32-call session limit (20 and 10 calls). The repair session was bound to the initial treatment receipt, output digest, deterministically reconstructed feedback digest, and prompt digest for each task. The 30 model calls completed without fallback or truncation. Scoring keys were opened only after both sessions' receipts had been verified.

The checker used the independently verified candidate modulus and the constraints `0 <= r < m` and `(x-r) % m == 0`. It disclosed only which one-based probe positions failed. Candidate outputs and feedback prompts remain in the private WSL experiment store; this report contains aggregates only.

## Results

| Condition | Correct | Copied inputs | Invalid under rule checker |
| --- | ---: | ---: | ---: |
| Direct verified rule, one call | 37/120 (30.8%) | 60/120 | 83/120 |
| Answer-level self-check, one call | 54/120 (45.0%) | 24/120 | 66/120 |
| Self-check plus verifier feedback and repair | 54/120 (45.0%) | 24/120 | 66/120 |

The repair condition fixed **0 of 66** invalid answers and introduced no new invalid answers. Its final answer vector was exactly unchanged from the initial self-check on 9 of 10 tasks. The remaining task changed one answer, but that answer still failed the checker. Repair and initial self-check had equal correct counts on all ten tasks.

## Interpretation

This experiment found no benefit from one feedback-and-repair turn. The earlier self-check prompt improved results over direct rule application in this cohort, but identifying failed positions did not make Hermes revise them successfully. The model usually repeated its initial vector, even when the prompt named the exact positions and the violated rule constraints.

This is a small single cohort and one task family; it does not show that feedback-driven revision is generally ineffective. It does show that another natural-language correction request is not currently a good next step. Future cognition work should examine whether a bounded, executable candidate or deterministic response verifier can contribute useful computation, while keeping model proposals, computed results, independent evaluation, and any resident adoption as distinct stages.

## Provenance

- Fixture cohort: `modular-residue-verifier-repair-matched-20261207-v1`; manifest digest `sha256:3a94269b6ccd4b42845350179bf3e7c07cc2ec445242d111eae65826bd1be9e1`
- Initial comparison run digest: `3397c3d23aca1cd83697481e9616a7489163851f2a9c879ab4f9300272d6cdfd`
- Initial comparison score digest: `34b106b1790a8e2c3548d1647433ba582f4fbfc46bd1523b9d418ec0631d3495`
- Repair run digest: `7a66902df5434a16e5f567ecea97960bff089730a9b9abffc43de8577bf2fbe5`
- Combined repair score digest: `9d0fe61b44a9a854ccd12ebd66d91307a709b744dc5dc41c5b9b2fb217150203`
- Output-change audit: `modular-residue-verifier-repair-matched-20261207-v1/verifier-feedback-behavior-audit.json`; digest `sha256:0fcf7d35b35e5264d598acae66025ff888152f04c51666ad8bd951711ed7fa93`
- Runner: `work/run_modular_verifier_feedback_repair.py`; SHA-256 `f75a936042414b88f2f805fb5866f88c9190257b7da2a15c8425f69754b5d775`.
- One earlier runner setup failed before model invocation when a JSON writer received prompt bytes. A private failure receipt records zero completed calls and zero key reads; the corrected runner was then used for the completed repair session. The failed setup did not alter the initial model run.
- Candidate authority and resident integration remained false throughout.
