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
seconds while showing lower held-out accuracy among scored tasks. Shared
generation-close work added 1.48 CPU seconds and 3.909 wall seconds. Shared
lifecycle setup used 102.45 CPU seconds and 103.308 wall seconds. The full run
accounted for 127.21 CPU seconds, 151.356 wall seconds, and 101 processes.
Shared costs are listed separately rather than assigned to either arm.

This is a bounded negative result for the proposed computational-utility
claim: recorded candidate pruning and fewer candidate evaluations did not
yield net arm-level savings, and held-out performance was lower on the
failure-conflict arm. The pilot does not establish that the explanations
transfer across tasks, that a reusable explanation library helps acquisition,
or that SentientOS has improved its learning process. No model inference,
CUDA, or GPU use occurred.
