# Generation 4 selector threshold diagnostic

**Status:** Retrospective, read-only audit of saved CPU cohort receipts. No
cohort, source attempt, or model inference was rerun. No private key was opened
for this diagnostic. The frozen Gen 4 artifacts were not modified.

## Result

The Gen 4 history phase independently scored 596 strategy-outcome records and
qualified 15 outcomes across 15 task profiles. The paired evaluation then
produced no qualified tasks in either arm. The published score summary is in
the [Gen 4 history and evaluation report](cumulative_procedure_history_generation4_history_stage_score.md).

A per-task audit of the saved evaluation and history-score receipts found the
same selection pattern on all 15 tasks:

| Check | Result |
| --- | ---: |
| Correct target semantic procedure present in support-fit inventory | 15/15 |
| Target had exactly one qualified historical outcome | 15/15 |
| Historical target outcome matched strategy revision, profile, and archive | 15/15 |
| History selector returned `insufficient_matching_history` | 15/15 |
| History selector kept its default candidate | 15/15 |
| History selector selected the target | 0/15 |
| History-enabled qualification outputs correct | 0/30 |
| History-withheld qualification outputs correct | 0/30 |

The selector requires two observations per strategy before it creates a
strategy estimate. With one historical task per profile, the correct target
had only one matching outcome; the selector produced no strategy estimates
and fell back to the default. The history-enabled arm therefore behaved like
the history-withheld arm on selection. This locates the history arm's failure
at selection, after candidate generation: every correct target was already in
the support-fit inventory.

The result explains why history did not alter the treatment selection. It does
not explain the history-withheld arm's zero score, and it does not prove that
selecting a previously qualified target would have passed fresh evaluation.
The full cohort also scored 0/180 held-out outputs in each arm. This bounded
synthetic-family result is not evidence of general transfer, reduced
acquisition cost, durable learning, or general cognition.

## Generation 3 comparison

The independently scored
[Generation 3 result](cumulative_procedure_history_generation3_result.md)
provides a relevant precedent. Each of its 20 profiles had two history tasks
and two evaluation tasks, all in distinct recurrence contexts. It qualified
40 history outcomes; the history-enabled arm passed 40/40 tasks, 80/80
qualification outputs, and 480/480 held-out outputs. The history-withheld
arm passed 1/40 tasks, 2/80 qualification outputs, and 12/480 held-out
outputs.

Generation 3 and 4 are not a controlled threshold comparison. Generation 4
also doubled the source archive from 38 to 78 procedures, reduced the profile
count from 20 to 15, and used one evaluation task per profile instead of two.
The saved results support testing the two-observation floor with distinct
history and evaluation contexts; they do not establish that the floor alone
caused the Gen 4 collapse.

## Evidence and limits

The protocol, freeze, history run and score, and evaluation run and score
recomputed to their recorded digests. Their cross-bindings matched. All 596
history outcome record digests also recomputed. The audit receipt is retained
privately under digest
`sha256:f7482abed5cb24817748591a5c30d047a7ffb3d28b1d945a8a3e15d7ba67528e`;
raw receipts and keys remain outside Git.

The freeze lists the selector module path but does not contain a per-file
source digest. The selector implementation sets a two-observation minimum,
and the result is consistent with that rule, but the freeze alone cannot prove
the exact implementation bytes used during Gen 4. Future cohorts should use a
private, content-addressed source bundle with an exact member roster, following
the repository's [source-bundle mechanism](../../work/context_bound_history_v8_source_bundle.py).

The selector's history binding records strategy revision, task profile, and
procedure archive. It does not include a separate permission digest. The
target's presence in the support-fit inventory shows it survived candidate
filtering, while the history row matched the recorded profile, archive, and
revision bindings.

## Smallest corrective experiment

Use fresh task instances and recurrence contexts from the same task family,
with independent overlap checking against prior cohorts. Preserve the
two-observation threshold, candidate archive, selector, search and scoring
code. For each profile, acquire and independently score two distinct history
tasks. Compare selection from the first history task alone with selection
from both tasks on the same fresh evaluation task. This directly tests whether
crossing the threshold changes the choice and qualification outcome; count
the cost of acquiring both history tasks in the lifecycle total.

The existing Gen 4 transfer corpus is not a source of fresh evaluation
contexts. Its independently replayed score contains 4,680 transfer rows across
60 recurrence contexts, with 78 source procedures evaluated in every context.
Forty-five of those contexts are outside the Gen 4 evaluation roster, but they
have still been exposed to the transfer procedures and must be excluded from a
fresh confirmatory evaluation. The next cohort needs new recurrence contexts
whose IDs and task packets pass answer-free overlap checks against all prior
history, evaluation, and transfer cohorts.

Each new context also needs source-transfer evidence bound to that context;
the existing Gen 4 transfer score does not certify a new context. With 15
profiles and three contexts per profile, revalidating all 78 archived
procedures would produce 3,510 source-procedure/context transfer rows. Replay
the Gen 4 receipts also show 624 transfer-input executions per context, so the
same screening would estimate 28,080 input executions. Verify the new counts
from its own receipts and include this work in experiment cost. If a smaller
source roster is used, predeclare it and bind the same roster to every arm.

Before freezing, bind the exact implementation bytes in private custody,
precommit task and recurrence-context rosters, and keep qualification and
held-out answers sealed for independent scoring. Do not reuse Gen 4 evaluation
tasks, any Gen 4 transfer contexts, or weaken the observation threshold. A
positive result would support history-guided selection in this task family,
not recursive learning or general transfer.
