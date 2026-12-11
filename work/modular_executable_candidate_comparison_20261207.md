# Bounded Executable Candidate vs Hermes (2026-12-07)

## Question

When a small integer rule is uniquely supported by evaluator-correct examples, how does SentientOS's bounded executable candidate compare with Hermes applying the same verified rule? This is a shared held-out-task comparison, not an evaluation of resident integration or cross-task transfer.

## Design and custody

Five matched low/high magnitude pairs produced ten fresh tasks and 120 probe answers. Each low/high pair shared four support examples and the same modulus, while using disjoint probe sets. The ten task digests had no match in archived run receipts or preregistrations.

Before model inference, the bounded DSL induced a candidate separately from each task's support examples. All ten candidates were unique within the registered DSL, passed their exact task and probe-set applicability gates, and were prepared without opening scoring keys. Hermes then received each task under two answer-matched arms: direct application of the verified rule, and the same rule with an answer-level self-check. One 20-call governed session completed without fallback or truncation. Its receipts were verified before model answers and candidate executions were scored against the private keys.

The candidate procedure used the registered modular-residue operator. Candidate execution remained bound to the exact task digest and permitted probe-set digest; no candidate was allowed to execute on its matched sibling task. No authority or resident writeback was granted.

## Results

| Probe magnitude | Hermes, direct rule | Hermes, self-check | Bounded executable candidate |
| --- | ---: | ---: | ---: |
| Low | 4/60 (6.7%) | 9/60 (15.0%) | 60/60 (100%) |
| High | 1/60 (1.7%) | 9/60 (15.0%) | 60/60 (100%) |
| **Total** | **5/120 (4.2%)** | **18/120 (15.0%)** | **120/120 (100%)** |

The executable candidate scored higher than both Hermes arms on all ten tasks. A separate source audit confirmed that all five low/high pairs shared both the exact support digest and the same bounded rule mechanism. Their candidate record digests and permitted probe-set digests remained distinct, preserving exact-task execution scope.

## Interpretation

On this synthetic task family, the evidence supports a narrow but useful architectural result: after a rule is uniquely induced from correct examples inside a bounded DSL, a deterministic executable candidate can apply it reliably to the bound probes, while Hermes often fails despite receiving the rule explicitly. The answer-level check improved Hermes over direct application in this cohort, but did not close the gap.

This is not evidence that a model learned the rule, that the candidate transfers to a new task digest, or that SentientOS has integrated or adopted the procedure. Candidate execution was task-specific and no cross-task execution was attempted. Applicability, transfer, authority, and resident behavior remain separate qualification steps.

## Provenance

- Cohort fixtures: `modular-executable-candidate-comparison-20261207-v1`; manifest digest `sha256:a334166e053992665319653b3eaf88e6db370e12d593719d127e4e1f2ee0c0d3`
- Hermes run digest: `0957f4775a1e9fbfa951306376a805943c5af96be6102222b20865d8c4d49b56`
- Receipt-verified Hermes score digest: `4aa0e5d0929f73f9b2b7d890cf6b0c48326690b9be604d3f5fd4f938bbebb96d`
- Aggregate model/candidate audit: `modular-executable-candidate-comparison-20261207-v1/model-executable-comparison-audit.json`; digest `sha256:751a5a1f56beb7d1ef4a4078f6824feaa70cd06abbb013e1dfdd711cd61fe149`
- Matched mechanism and scope audit: `modular-executable-candidate-comparison-20261207-v1/candidate-mechanism-match-audit.json`; digest `sha256:28b99276056f363549a5cb0df3d62632788bbc2dde8ffa5ee78fab2c822c4d50`
- Candidate implementation: `work/executable_developmental_candidate.py` (SHA-256 `5174f3ca9a4af50878b2170d7639b70b7b43ad946a38b31091825f250b35f5ce`)
- Preparation and independent scoring: `work/prepare_executable_developmental_candidate.py` (SHA-256 `a017784f3da2132b9b7a47e7609d1dc6f3a223bed6b2407d05bd48e1afb02867`)
- Hermes runner: `work/run_modular_rule_application_cohort.py` (SHA-256 `88caca02b6b79fd375a4b0438764232cb310cf78aa42b4a189385b2472d463f5`)
- Model: pinned Hermes 4 14B Q4_K_M, 40 GPU layers. Token counting reused the loaded CPU-only tokenizer.
- Raw answer vectors and answer keys remain private. Reports and aggregate audits contain counts and digests only.
