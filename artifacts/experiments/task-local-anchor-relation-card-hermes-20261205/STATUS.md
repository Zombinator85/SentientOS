# Task-local anchor relation-card Hermes comparison

This is a one-shot, paired synthetic comparison of an anchor-only prompt and
the same prompt with a deterministic relation-and-coverage card. Both arms
received identical historical examples, three verified current-task examples,
12 target inputs, response schema, model, and generation settings. The
treatment card stated the exact integer-affine candidate computed from the
examples, its observed input interval, and an abstention rule outside that
interval. The cohort used fresh inputs disjoint from the earlier v6 and
arithmetic-procedure cohorts.

The frozen plan is privately retained with digest
`sha256:1a228239e68af07010317c88022494769041b12082f8fd20578531339b8219e2`.
It is bound to source revision `8ee4dfa40509dd5a30eb3ac31ae7dc3de79df57e`.
The scoring key and raw invocation receipts remain outside the repository.
All 36 governed calls completed with verified receipts across two session
blocks. The runner made no retries or replacements and did not read the
scoring key during inference.

## Hermes score

Across 216 probes per arm, the anchor-only control produced 1 correct answer,
12 wrong answers, and 203 abstentions. The relation-card treatment produced 2
correct answers, 26 wrong answers, and 188 abstentions. The model reported the
exact task relation on 2/18 control tasks and 12/18 treatment tasks. All six
stable and all six detected-shift treatment tasks reported the exact relation,
but those 12 tasks still contained 26 wrong numeric answers. In particular,
the stable treatment stratum had 17 wrong answers while its six reported
relations were all correct.

The relation card therefore improved relation reporting in this descriptive
cohort, while producing only one additional correct answer, 14 additional
wrong answers, and 15 fewer abstentions. Paired probe outcomes were 177
abstain-to-abstain, 25 abstain-to-wrong, 1 abstain-to-correct, 1
correct-to-wrong, 11 wrong-to-abstain, and 1 wrong-to-correct. This is not an
accuracy benefit.

The answer-free [score](relation_card_score_v1.json) is bound to plan digest
`sha256:1a228239e68af07010317c88022494769041b12082f8fd20578531339b8219e2`
and has score digest
`sha256:0b3dcfe378b4adce87eb4935b28398b54fef1f2cf7057eba11828c7200db3064`.

## Verified-anchor shadow projection

The CPU-only [shadow report](anchor_shadow_gate_v1.json) independently
replayed the completed score and verified receipts before reading the private
key. It fit the exact relation from three task-oracle-verified examples and
projected the full answer vector only when every target was inside the closed
span of those examples. It projected 12/18 tasks (six stable and six
detected-shift tasks), with 144/144 correct projected values, and withheld the
six anchor-invisible-shift tasks (72 probes). The report retains aggregate
counts and digests only; it contains no projected values or raw responses.

This comparison separates two operations that the model handled differently:
reporting a relation and calculating its answers. The shadow computation is
oracle-assisted synthetic evidence, not Hermes performance or a resident
response gate. The task oracle verified the examples in this experiment; an
ordinary deployment does not have that oracle. Span coverage also cannot rule
out a hidden regime change inside the example span. Keep deterministic
projection in shadow until it is evaluated across broader, less structured
tasks and its evidence assumptions are available in the intended runtime.

The cohort is descriptive and synthetic. It establishes neither learning nor
generalization, significance, production safety, or authority. No test suite
was run for this work; the runner and scorer performed their own frozen-plan,
source, receipt, and digest checks. Hermes was unloaded after inference.
