# Experience-induction target v20: support-fit and feedback result

## Question

On one fresh affine target task, did prior experience, research-derived prompting, or an answer-level rejected-rule check improve Hermes's answers? How did those answers compare with the bounded executable candidate?

This is a single-task diagnostic. It does not establish resident integration, cumulative learning, or cross-task transfer.

## Design and custody

The held-out plan bound 12 target probes to task digest `sha256:89eb42a2f274196b2fd66cfd42e2f1a14f3f16ca512567479d8e882563901d9f`, with zero overlap against the 227 probes in prior target blocks. The target request also contained two verified positive support examples. Ten Hermes arms each answered the same 12 probes. The saved run receipt records all ten calls as complete and says scoring had not occurred during inference.

After receipt verification, the saved v4 score was replayed with the v5 scorer from source commit `af6d0bc0625d27968f5e1eaf7188b3dfc9aca571`. The replay revalidated the complete invocation receipt set before opening the scoring key. Correct, answered, and abstained counts matched the saved score. The replay adds input-copy diagnostics, so its score digest differs from the saved v4 digest. It wrote no answer vectors and did not modify the frozen run. A private, digest-bound replay audit records the result.

The original summary records a ten-file implementation digest (`sha256:7946963ff1cedef91aea7bb61dc7e42ea078323ab0346ee3441e816e9a79c7eb`) covering the scorer and aggregation code. That complete digest is not reproducible from the preserved worktrees; the summary-writer file is absent from construction commit `1315d3c`, and no available worktree matched all ten files. The replay therefore supports aggregate-count verification but does not reproduce the original v4 score digest byte-for-byte.

## Results

| Arm | Correct | Wrong | Abstained | Wrong input copies |
| --- | ---: | ---: | ---: | ---: |
| No history | 0/12 | 12 | 0 | 0 |
| Raw experience | 0/12 | 12 | 0 | 0 |
| Reflexion | 0/12 | 12 | 0 | 12 |
| Reflexion with abstention allowed | 0/12 | 12 | 0 | 12 |
| Reflexion with answer-level rejected-rule check | 0/12 | 12 | 0 | 0 |
| Reflexion with formula-level check and abstention allowed | 0/12 | 12 | 0 | 12 |
| ExpeL insight | 0/12 | 12 | 0 | 12 |
| AutoGuide | 0/12 | 12 | 0 | 0 |
| PlugMem typed | 0/12 | 11 | 1 | 0 |
| ReasoningBank | 0/12 | 12 | 0 | 8 |

The answer-level check changed the Reflexion answer vector and eliminated all 12 input-copy errors. It did not increase correct answers: both arms scored 0/12. Avoiding one known failure mode was insufficient to derive and apply the target rule.

The bounded candidate scored 12/12 in deterministic execution. Its evidence posture was `task_bound_positive_support_rows`: it was fit from the target request's own two support examples and was restricted to this exact task and probe set. This is a support-fit baseline, not evidence that the candidate learned from previously retained experience. It had no authority and was not integrated into resident cognition.

## Interpretation and next experiment

The feedback mechanism affected behavior but did not improve accuracy on this task. The candidate demonstrates that the registered bounded DSL can fit the two target supports and apply the result to the 12 probes; it does not demonstrate transferable developmental cognition. Hermes also failed to use the target supports even when the prompt included explicit checking guidance.

The next transfer evaluation should keep target-specific support examples out of candidate induction. The candidate or rule must be derived only from previously retained, independently scored experience, then evaluated on a disjoint task with no answer-function-identifying target examples. Compare history-present and history-withheld conditions under the same task and preserve the generated source bytes, not only their hashes.

## Provenance

- Target plan digest: `sha256:66f5e814a8e18bacb9826010fbeabb05a825ae563c5ae55ff2fc5c3a08119d43`
- Target request digest: `sha256:ea379bce49694a38d4801629f796f160bc8e740f97f6f1e379e2ad003022230a`
- Model run digest: `66a86c98c7b8a0e2c6d8fc0276c31613f20918ff19bc5752f90ad230145ab16d`
- Saved v4 score digest: `6fc353cc5a6240d9e8f21ec54a586d7860c9dce6bf4b179e7e602afd30a3d187`
- Independent v5 replay digest: `e654f580b848e7ccda527042f4e66d4fc63ac26603c08d5460fdc0e2f4973a7c`
- Private replay audit digest: `sha256:1e28cf7d0e596e94503e7426af1d116e04cfc0f194d4713821295b61a65675de`
- Answer keys and raw answer vectors remain private.
