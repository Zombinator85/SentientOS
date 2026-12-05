# Task-local anchor procedure Hermes comparison

This experiment asks whether a concrete arithmetic procedure helps Hermes use
verified current-task examples. It follows the v6 result, where the general
anchor prompt produced both correct and wrong answers and the inferred
relation was correct in only 3 of 18 treatment tasks.

The paired arms receive the same three historical examples, the same verified
current-task anchors, the same 12 query inputs, response schema, model, and
generation settings. The treatment adds one explicit procedure: calculate an
integer slope from two distinct anchors, calculate the intercept, verify the
relation against every anchor, then calculate and check each target answer.
This isolates the procedure instruction from the presence of anchors.

The new synthetic task inputs and query range are disjoint from v6. Stable,
detected-shift, and anchor-invisible-shift conditions remain separate. The
anchor-invisible condition is expected to expose the limit of any method that
only sees anchors outside the changed query region.

The v1-v3 plans were not used for inference: v1 had Windows filesystem modes,
v2's key was touched during a preflight check, and v3 named the Windows Ollama
endpoint, which the runner rejected before inference. The fresh v4 plan was
bound to source commit `ddc49453a24a03afaa48f22f356e273b31933a52`, validated
by both runner and scorer without opening its key, and executed on the WSL
Ollama 0.40.16 endpoint used by v6. Its plan digest is
`sha256:f3b40d50a8f725d310fcd854df745123019662a5c578755b3555608f9f06884f`.

The one-shot v4 cohort completed all 36 calls with verified receipts and no
retries. The scorer opened the private key only after receipt verification and
produced the sanitized [v4 score](result_v1.json). Across 216 probes per arm,
the anchor-only baseline had 14 correct, 48 wrong, and 154 abstained answers.
The arithmetic-procedure treatment had 0 correct, 3 wrong, and 213 abstained
answers. Paired outcomes were 154 abstain-to-abstain, 47 wrong-to-abstain, 1
wrong-to-wrong, 12 correct-to-abstain, and 2 correct-to-wrong. Neither arm
returned the exact current-task relation on any of its 18 tasks. A post-score
receipt audit found 11 null and 7 nonmatching relations in the baseline, versus
15 null and 3 nonmatching relations with the procedure; neither arm supplied
answers when its relation was null.

Counting each task pair as the experimental unit, 3/18 baseline tasks had at
least one correct answer and 6/18 had at least one wrong answer; the procedure
arm had 0/18 with any correct answer and 3/18 with any wrong answer. Entire
answer vectors were abstained on in 11/18 baseline tasks and 15/18 procedure
tasks. The probe counts above are nested within these 18 task units.

This is a selective-withholding result, not an accuracy gain: the procedure
greatly reduced wrong answers by abstaining more, but it also removed every
correct answer. It did not teach Hermes to infer the intended relation. The
cohort is synthetic, one-shot, and cannot affect resident cognition or runtime
authority. Private task keys and raw receipts remain outside the repository.
The GPU model was unloaded after inference.

## Post-hoc anchor-span shadow analysis

`anchor_shadow_gate_v2.json` records a separate deterministic shadow analysis
of the same frozen v4 cohort. It fits one exact integer-affine relation to the
three oracle-verified current-task anchors, and projects the 12 query answers
only when every query input lies within the closed span of those anchors. It
withholds the entire task vector when the relation does not fit or a query is
outside that span. The analysis replays the published raw score against the
verified receipts before producing its aggregate report; its script source is
bound by digest. V2 supersedes the earlier analysis report, whose transition
labels were not sufficiently specific.

The gate projected 12/18 task vectors and withheld 6/18. All 144 projected
answers were correct in this constructed cohort; the 72 queries from the six
anchor-invisible-shift tasks were withheld. The 12 projected tasks comprise
all six stable tasks and all six detected-shift tasks. This is a post-hoc
oracle-assisted calculation, not a Hermes result: projected values were not
sent to the model, inference was not performed, and runtime behavior did not
change. Anchor-span coverage cannot rule out a hidden regime change inside the
span, and this single synthetic cohort does not establish general applicability
or production safety. See the answer-free [v2 aggregate report](anchor_shadow_gate_v2.json)
for per-stratum counts and provenance digests.

## Rejected-rule vector-check outcomes

The original frozen 12-probe comparison has a completed private run. An
independent CPU replay of its receipts and frozen plan reproduced score digest
`sha256:4d63ffa175391cc56dcf8fd129e2b7c6529df0b082a282277070f023e0613668`.
Both arms abstained on all 12 probes, so this pair did not test whether the
instruction prevents a repeated error. The answer-free [score report](../../rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_score_recomputed_20261130.json)
records the result.

In a later exploratory five-pair counterbalance with identical selected
history within each task, the instruction changed 43 of 60 paired answers.
The omitted-check arm had 18 correct, 41 other errors, one repeated rejected
error, and no abstentions. The check-present arm had one correct, 46 other
errors, two repeated rejected errors, and 11 abstentions. The descriptive
difference was 17 fewer correct answers and 11 more abstentions with the
check. The sole control repetition was not prevented. This pilot was selected
after an earlier result and has no inferential significance test; it cannot
establish a causal effect or learning. See the [answer-free aggregate](../../rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_five_pair_descriptive_counterbalance_20261201.json).

A separate six-pair follow-up used a distinct task-commitment key and must not
be pooled with that pilot. Across its six valid tasks, the omitted-check arm
had 8 correct, 41 other errors, no repeated rejected errors, and 23
abstentions; the check-present arm had 5 correct, 44 other errors, no repeated
rejected errors, and 23 abstentions. No control answer repeated the rejected
rule, so this cohort provided no opportunity to estimate prevention. Two more
pairs had inference but were unscorable, and one pair was excluded before
inference. The [answer-free follow-up summary](../../rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_v1_followup_six_pair_descriptive_summary_20261202.json)
retains the cohort boundary, counts, and summary digest.

These small, descriptive cohorts show that the check can change answers, but
they do not show an accuracy benefit. The original pair was uninformative due
to abstention; the five-pair pilot scored worse with the check; and the
separate follow-up also had fewer correct answers while lacking a rejected-rule
opportunity. Keep the cohorts separate. No result establishes learning,
generalization, or runtime authority.

## Relation-reporting variant and history-derived shadow candidate

In a separate one-task relation-reporting comparison, both arms answered all
12 probes with the same rejected prediction: 0 correct and 12 repeated
rejected-rule errors per arm. The model also reported a relation matching the
task oracle, while none of its answers was consistent with that relation. This
is an observed output diagnostic, not evidence about private reasoning. The
[answer-free pair score](../../rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_score_seed_768250528_20261202.json)
retains the counts and score digest.

A later post-hoc shadow calculation derived a candidate from three positive
history examples and scored its projected vector as 12/12 correct for this
task. The candidate values were not retained or sent to Hermes; the endpoint
was not preregistered and no runtime behavior changed. This is one synthetic
task and does not establish that history-derived projection is safe when a
mapping shifts. The [shadow score](../../rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_response_v2_relation_reporting_history_candidate_shadow_score_20261204.json)
records its exploratory posture and digests. Together with the anchor-span
analysis above, this makes deterministic, fail-closed answer verification a
useful next cognition question, but not a production result.

## Runtime boundary audit

At the current mainline base, the resident owner computes answer-to-reported-
relation consistency only for authorized objective historical-example
interventions that request a relation report. It stores the resulting counts
in the completed experiment tick; strategy-arm runs retain no canonical memory
record. History-derived answer projections are separately labeled
`verified_positive_history_shadow_only_not_used_for_model_response`. The
current path records these diagnostics but does not suppress or replace a
model answer when they disagree. Any answer gate therefore requires a separate
design and multi-cohort evidence; the existing diagnostics do not implement
one.
