# Cross-domain composition acquisition-efficiency result

## Status

This report summarizes a completed, frozen CPU-only cohort and its saved
independent postrun audit. The private cohort was not rerun for this report.
The result is scoped to deterministic procedure composition in the tested
typed text-transformation family.

## Question

Can a previously qualified procedure archive reduce the candidate work needed
to acquire a later composed procedure, while preserving exact held-out
performance?

The experiment compared a retained-procedure treatment, a matched-sham archive,
and a no-history composition search. Each target allowed up to two feedback
labels and used six held-out examples. The 400 targets used fresh input rosters
with no overlap against the checked source exposures.

## Independently audited results

| Arm | Targets selected | Feedback labels | Candidate-example evaluations | Exact held-out items |
| --- | ---: | ---: | ---: | ---: |
| Retained acquired procedures | 400/400 | 400 | 160,000 | 2,400/2,400 |
| No-history composition search | 400/400 | 400 | 1,296,000 | 2,400/2,400 |
| Matched sham archive | 0/400; 400 abstentions | 800 | 480,000 | 0/2,400 |

The retained-procedure arm used 1,136,000 fewer candidate-example evaluations
than the no-history arm, an 87.7% reduction or 8.1 times fewer evaluations.
Both arms selected all 400 targets with one feedback label per target and
scored all six held-out examples correctly on every target. The matched sham
arm did not select a target procedure and scored none of its held-out items
correctly.

The independent audit bound its score to the frozen protocol and freeze, the
run receipt, the source archives, the procedure and archive implementations,
and the saved scorer. All frozen file hashes still matched when the result was
rechecked for this report. The audit verified 1,600 coordinator receipts,
1,600 candidate packets, and 1,600 result records. No model inference, CUDA,
GPU use, or ordinary memory writeback occurred.

The saved audit also reports upstream source feedback separately from target
acquisition: the prior and current direct integer-to-text archive stages used
20 labels each; the prior and current generation-3 text-source stages used 53
and 40 labels, respectively. It records 12,160 candidate-example evaluations
for the current generation-3 text-source stage. These upstream counters are
not included in the target-arm totals above.

## Evidence binding

The saved aggregate postrun audit remains in private custody. Its SHA-256 is
`sha256:af283bac0c4ca7f6fbc168db0338d228fca8df55a7d432aba747db9e0298dffa`.
A read-only recheck confirmed that the audit's recorded protocol, freeze,
run-receipt, and scorer-source digests still match. This recheck did not rerun
the cohort, open the sealed answer key, or open raw attempt receipts.

## What this result supports

Previously qualified, executable procedures supported downstream composition
search with substantially fewer candidate-example evaluations than the
experiment's larger no-history grammar search, at the same measured feedback
count and held-out accuracy. The sham result supports that the outcome depended
on the relevant procedure archive rather than an arbitrary archive of the same
size.

This is evidence of bounded system-level reuse of acquired procedural
knowledge. It does not show that the language model learned, or that SentientOS
improved its acquisition process across generations.

## Limits

The treatment and no-history arms did not have an identical candidate library.
Both shared 20 qualified integer-to-text procedures. The treatment also had 20
previously acquired text-to-text procedures and searched 400 compositions per
target. The no-history arm omitted that acquired archive and searched a
3,240-candidate generated grammar. This result therefore does not isolate
access to prior outcome records while holding the procedure library fixed.

The reported evaluation count includes candidate checks against disclosed
support examples. It excludes the cost of constructing the no-history grammar
and does not amortize the earlier acquisition and qualification cost of the
retained archive. The result is a target-stage candidate-evaluation saving,
not an all-in lifecycle-cost reduction. The evaluation roster used an
experimenter-selected pair inventory, so autonomous source ranking was not
tested. The result is limited to this synthetic typed composition family.

The separately recorded upstream feedback counts and current generation-3
source candidate evaluations do not close the lifecycle gap. The saved audit
does not provide a complete per-arm source-stage cost vector, including source
qualification and verification work, archive preparation, or source-stage
CPU and wall time. No-history grammar construction cost also remains
unmeasured. Consequently, these source counters must not be added to the
target totals as if they formed a complete or matched lifecycle comparison.

This cohort is distinct from the [Gen 4 paired history-enabled versus
history-withheld evaluation](cumulative_procedure_history_generation4_history_stage_score.md),
which found 0/15 qualified targets in both arms. The cohorts test different
conditions: the result here concerns access to a previously acquired procedure
archive during composition search, while the Gen 4 paired evaluation isolates
access to prior outcome records. The positive archive-reuse result does not
override that null history-only result.

The separate [full lifecycle cost protocol](cumulative_procedure_full_lifecycle_cost_protocol.md)
defines a stricter history-only ablation in which both arms receive the same
frozen procedure and candidate inventories and differ only in access to prior
acquisition outcomes. That design is needed to isolate the contribution of
strategy history from the contribution of a larger acquired procedure archive.
