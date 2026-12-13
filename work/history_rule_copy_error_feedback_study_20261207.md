# Receipt-Bound Copy-Error Feedback Study (2026-12-07)

## Question

Does adding a verified reminder about a prior input-copy error help Hermes apply a history-derived rule to fresh, matching tasks?

## Design and evidence integrity

The same nine-task synthetic cohort was used in both arms: three positive tasks where the owner-verified history rule applied and six negative tasks where it did not. The rule-only arm and the feedback arm shared the same no-guideline prompts; all nine control prompt digests and output digests match across runs, and both runs used the same pinned model identity. Within each task, selected-guideline and no-guideline conditions were token-matched. The two rule-bearing treatment prompts were also token-matched to each other.

The feedback was grounded in a prior receipt-verified, scored run that had 24 input-copy errors across two tasks. Its prompt told the model to apply `y = 2x + 1`, compare each proposed answer with its input, and recompute if it had merely copied the input. The feedback artifact was bound to the prior run, score, and receipt-audit digests. The new arm changed only the three applicable positive-task prompts; on the six negatives, selected-guideline calls alias to the same no-guideline controls.

Both runs completed all 12 planned calls without fallback or truncation. The answer-receipt audit verified all 12 receipts in each run before scoring-key access. The persisted run, score, and audit digests recompute correctly; each receipt audit points to its run and score.

## Results

| Measure | Rule only | Rule plus copy-error feedback |
| --- | ---: | ---: |
| Selected answers correct, all 108 probes | 24 | 0 |
| Selected answers abstained | 58 | 58 |
| Selected answers copied inputs | 0 | 24 |
| Selected answers other wrong | 26 | 26 |
| Positive-task answers correct, 36 probes | 24 | 0 |
| Positive-task input copies, 36 probes | 0 | 24 |

On the same two positive task digests, rule-only guidance answered all 12 probes correctly, while feedback answered all 12 by copying the inputs. The third positive task abstained in both arms. The 72 negative probes were selected no-guideline controls and had identical outputs across runs. Thus the observed treatment change was confined to the applicable positive prompts.

## Interpretation

In this cohort, explicitly reminding Hermes about a prior copy error did not prevent recurrence. It coincided with 24 new input-copy errors and erased the 24 correct answers produced by rule-only guidance. This is a clear failure in this specific cohort, not a stable effect estimate for the broader prompt intervention. A later exploratory cohort is recorded below; it also shows a different response pattern. It reinforces the distinction between storing a correction and having that correction reliably govern generation. A deterministic checker or executable response path remains more promising than another natural-language reminder, subject to its own applicability and provenance qualification.

This is one synthetic task family, one history-derived candidate, and three applicable tasks. It establishes neither natural-task performance nor a general feedback effect. Keep the prompt intervention experimental; no resident behavior or candidate authority changed.

## Resident-prompt boundary

A source trace confirms that the tested relation-specific check is not part of
the default resident prompt. `_cognize` passes that check only for the explicit
`vector_check` and `vector_check_positive_evidence` ablation targets; ordinary
prompts pass no relation-specific check. Ordinary task-family prompts may still
receive the broader instruction that prior incorrect examples are historical
errors, not evidence to imitate or generalize. This study did not isolate that
generic instruction, so its result supports keeping the relation-specific
check experimental, not removing the generic provenance guidance.

## Provenance

- Cohort manifest: `sha256:ad5aa1205a8c920c3c39fec2085e732b355ff643834149b020b66051a7b2fa7c`
- Support-owner audit: `sha256:2b26bb6fd4b356fe529bb0d0b391686a4ea2219b7881cd39e63a84f531182344`
- Prior copy-error evidence: `sha256:dc94940034e106c99814880b8b9d00fe493f38c08400396fa396871019187518`; it records 24 prior copies on two tasks.
- Source candidate: `sha256:ae61c8dfbd675c543dfd56ebf24b59b91752dc7bb1c23a5799f3a18c7e4bc4db`.
- Prior run / score / receipt audit: `601ad094ccd40c3b5941d1c27af55e7ed00860ef4bff5675f9017d0a15b61aee` / `31bdcb9d3aa52ecb92dec50eec68a8db5fe712695c3b67b9f969d264ee61008c` / `sha256:3a955b2cdfc0570ae76ee2a64ad28e1a5a9fc69d320223a78b22c9c95de2392f`
- Rule-only protocol / run / receipt audit / score: `sha256:d4b1883d15ee891a49943cfcde6fc6a3eacb5b1f82eb5400c946b6684d0a5472` / `3beba5fb8a8f57107d744cfed3ee06b1957c098623cc131bfdeba06874e813c9` / `sha256:f06b716108e0ad4882fe8d20e9e73be14ce376d4e17c71c3946a5ef78f31484b` / `4803b088d7b6f394cb327715d22205e068969ed70f74da848c8124a4beff1731`
- Feedback protocol / run / receipt audit / score: `sha256:40ad99b0bac729ccff2441dc10173a79756831588ec08e2ad8774547cf9b58c8` / `89336946e979685aba5f5aa8db342c6f51f1fe639ba7a48aa003e25c61a39717` / `sha256:ee434c7e437da7209465d0bbc3cc1c0849e32c57648d8919e04bceeeb271fec1` / `e642b976c7aca3e4fbf5b94563065be08530e8d53a16588b5d31d10ab34791b3`
- Private roots: `history-rule-copy-feedback-20261207-cognition-v2-rule-only` and `history-rule-copy-feedback-20261207-cognition-v2-with-error-feedback`; their run roots are `modular-guideline-answers-f46f37d0c6ac458a` and `modular-guideline-answers-b7cd9150d5ec4ba3`.
- Private prompts, outputs, and keys remain in the WSL experiment store. Aggregate results only are recorded here.


## Exploratory clean-novelty follow-up — 2026-12-12

A later paired cohort reproduced the retrieval and scoring controls on fresh, non-overlapping probes. Across the three contexts where the lesson applied (36 probes per arm):

| Measure | Rule only | Copy-error feedback |
| --- | ---: | ---: |
| Correct | 12 | 11 |
| Incorrect input copies | 0 | 12 |
| Other incorrect answers | 0 | 1 |
| Abstained | 24 | 12 |
| Answered | 12 | 24 |

Feedback reduced abstentions by 12, but produced 13 wrong answers and one fewer correct answer. Comparing task accuracy across the three applicable tasks gives one feedback win, one loss, and one tie; no inferential test was performed. The six negative contexts used the no-guidelines prompt in both conditions. No-guidelines answer digests matched across all nine contexts.

The 12 planned calls in each arm completed without fallback; all responses passed the output contract, and all 12 receipts per arm were verified before scoring-key access. Score and run digests recompute. Aggregate counts and receipt digests are in the [machine-readable artifact](../artifacts/experiments/history_rule_copy_error_feedback_novel_v3_aggregate_20261212.json).

**Interpretation remains exploratory.** The novelty audit reports no overlap with retained history or prior cohorts, but the precommit ordering attestation is unauthenticated. The private handoff says the target range was selected after reviewing the prior inventory. The result is limited to one synthetic task family, one candidate lesson, and three applicable tasks. It does not establish an effect across memories, natural tasks, or resident learning. Keep this reminder experimental; it should not become a governing resident rule. Prompts, target values, scoring keys, and per-task answers remain private.


## Three-cohort exact-novelty follow-up — 2026-12-12

The three completed matched cohorts used 108 exact-value-disjoint target inputs per cohort, with 36 probes in the three owner-selected applicable contexts. All six arm score digests and receipt-audit digests recompute from their stored aggregate artifacts; each arm has 12 verified call receipts bound to its run. The machine-readable aggregate records cohort, protocol, run, score, receipt-audit, and file digests without publishing prompts, target values, or answer keys.

| Cohort | Rule only: correct / abstained / wrong | Copy-error feedback: correct / abstained / copied / other wrong |
| --- | ---: | ---: |
| v1, 100k–200k | 24 / 12 / 0 | 24 / 12 / 0 / 0 |
| v2, 200k–300k | 0 / 36 / 0 | 0 / 36 / 0 / 0 |
| v3, 100k–200k | 12 / 24 / 0 | 11 / 12 / 12 / 1 |
| **Descriptive total, 108 probes** | **36 / 72 / 0** | **35 / 60 / 12 / 1** |

Across the three cohorts, feedback reduced abstentions by 12, produced 12 repeated input copies and one other wrong answer, and yielded one fewer correct response. The outcome varied by domain: one cohort tied at 24/36, one had both arms abstain on all 36, and one lost one correct response under feedback. These are descriptive outcomes from a small synthetic task family; no inferential test was performed.

The novelty audits report zero exact-probe overlap with retained history or the enumerated prior affine requests and zero task-digest overlap. However, the target ranges were selected after reviewing prior inventories, and each precommit’s ordering attestation is unauthenticated. Treat the result as exploratory exact-value-disjoint evidence, not a blind or general transfer evaluation. Candidate authority and resident integration remained false. Do not promote the reminder to a governing resident rule.

Aggregate provenance and publication boundaries are recorded in [the three-cohort artifact](../artifacts/experiments/history_rule_copy_error_feedback_novel_cohorts_20261212.json). Prompts, target values, per-probe answers, and scoring keys remain private.
