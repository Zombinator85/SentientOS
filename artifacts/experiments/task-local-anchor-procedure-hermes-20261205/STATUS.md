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
