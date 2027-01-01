# Native failure-conflict pilot result

The fixed CPU pilot completed on a fresh three-generation cohort with four
matched tasks per generation at declared depths 1, 2, 3, and 3. The primitive
arm and the native failure-conflict arm received the same released examples
and search budget. Qualification and held-out scoring used the existing
independent scorer. The supervisor verified all three signed generation-close
packets before reducing this answer-free summary.

Protocol digest: `sha256:a79aed6c519bb1c93d67a11074484da68bb969d19f2274d776f4b162df19cf41`.

| Generation | Primitive qualified | Primitive held-out | Primitive candidate evaluations | Primitive arm CPU / wall | Failure-conflict qualified | Failure-conflict held-out | Failure-conflict candidate evaluations | Failure-conflict arm CPU / wall | Shared close CPU / wall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2/4 | 12/16 (75.0%) | 2,184 | 3.71 s / 7.231 s | 4/4 | 20/32 (62.5%) | 1,982 | 4.05 s / 7.437 s | 0.48 s / 1.269 s |
| 1 | 2/4 | 12/16 (75.0%) | 2,184 | 3.68 s / 7.083 s | 4/4 | 20/32 (62.5%) | 1,982 | 4.06 s / 7.536 s | 0.49 s / 1.320 s |
| 2 | 2/4 | 12/16 (75.0%) | 2,184 | 3.63 s / 7.166 s | 4/4 | 20/32 (62.5%) | 1,982 | 4.15 s / 7.686 s | 0.51 s / 1.319 s |

The primitive arm qualified 6/12 tasks and exhausted its search budget on the
other six. The failure-conflict arm qualified 12/12. Held-out denominators
differ because the scorer evaluates held-out probes only after qualification;
the observed accuracy among qualified tasks was 75.0% for primitive and 62.5%
for failure-conflict.

Across all three generations, failure-conflict recorded 948 derived
explanations, 58,008 applicability checks, 16,818 candidate prunes, and
59,592 partial operator applications. Its exact no-op cache recorded 55,800
hits, 2,208 misses/entries, and zero capacity bypasses. The primitive arm
performed 6,552 candidate evaluations; failure-conflict performed 5,946,
606 fewer (9.25%). Candidate-example evaluations were 19,656 for primitive
and 17,838 for failure-conflict.

The prune counter increments before candidate execution when an exact ordered
tuple of first rewrite, later rewrite, and final predicate is in the
task-local conflict set. The enumerator generates these tuples in order, so
the counter represents distinct, unevaluated program digests at the syntax
level. It does not establish that those programs are semantically inequivalent
to all other candidates. The applicability conclusion was task-local; this
pilot did not test cross-task transfer.

The lower candidate count did not produce a lower complete arm cost. Across
the 48 measured processes per arm, primitive used 11.02 CPU seconds and
21.480 wall seconds; failure-conflict used 12.26 CPU seconds and 22.660 wall
seconds. Thus failure-conflict used 1.24 more CPU seconds and 1.180 more wall
seconds. Shared generation-close work added 1.48 CPU seconds and 3.909 wall
seconds. Shared lifecycle setup used 102.45 CPU seconds and 103.308 wall
seconds. The full run accounted for 127.21 CPU seconds, 151.356 wall seconds,
and 101 processes. Shared costs are listed separately rather than assigned to
either arm.

## Coverage-weighted correct-answer yield

The arms had different numbers of qualified tasks, so their total correct
held-out outputs per arm CPU second provide a separate coverage-aware utility
measure. This is not conditional accuracy and does not include the shared
setup or close costs above.

| Arm | Qualified tasks | Correct held-out outputs | Arm CPU seconds | Correct outputs per arm CPU second |
| --- | ---: | ---: | ---: | ---: |
| Primitive | 6/12 | 36 | 11.02 | 3.27 |
| Failure-conflict | 12/12 | 60 | 12.26 | 4.89 |

On this fixed cohort, failure-conflict produced 24 more correct held-out
outputs while using 1.24 more arm CPU seconds. Its derived correct-output
yield per arm CPU second was 49.8% higher. This reflects the two additional
tasks qualified in each generation; it does not mean conditional accuracy
improved. Among the outputs that were scored, primitive accuracy was 75.0%
and failure-conflict accuracy was 62.5%. The result is a positive bounded
coverage/yield signal alongside a negative arm-cost-savings result, not a
full-lifecycle efficiency or transferable-learning claim.

The separate [failure-conflict no-op follow-up](../research/native-failure-conflict-noop-followup-result-20270101.md)
reports the same coverage pattern: equal 36/48 held-out correctness on the
common depth-1 and depth-2 tasks, plus 24/48 on the additional depth-3 tasks
qualified by failure-conflict. A later custodian-side audit, recorded in
[PR #4229](https://github.com/Zombinator85/SentientOS/pull/4229), verified the
signed closes and compared only SHA-256 digests of the probe input strings:
each roster had 156 unique inputs and exact cross-run overlap was zero. This
establishes disjoint probe inputs for the two runs. It remains a bounded
replication within the same task family, not evidence of broad transfer.

This pilot does not establish that the explanations transfer across tasks,
that a reusable explanation library helps acquisition, or that SentientOS has
improved its learning process. No model inference, CUDA, or GPU use occurred.
