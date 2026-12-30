# Typed-sequence archive composition screen: saved result and audit limits

## Scope

This note records the saved 60-target `report6-typed-sequence-composition-v1`
screen. It is separate from the three-generation transfer pilots documented in
the [cumulative acquisition cycle design](cumulative_acquisition_learning_cycle_design.md).
The screen compared one retained-archive search policy, a matched sham archive,
a full finite-grammar search without history, and a context-withheld condition.
It used CPU execution and no model inference, CUDA, or ordinary memory
writeback. The protocol marked the run as not production eligible.

The saved evidence binds protocol
`sha256:6f135787b013c1031b148afd64de9d57065ad49a1f278b6a05bc022dc9851f4f`,
freeze
`sha256:0ef32c6de7fac3cb26933273be8645735df4942d8fee056e1310ee8b92d27cb9`,
run receipt
`sha256:d4b666114409c6144f9ca920a62acca9e1a5b2ad838b7707cd4781ee3c159189`,
and result rows
`sha256:73112eb8aa3b6be52fd9bb01351b96f5d2f55e26a833552f1fcbe086c47a5107`.
The frozen roster contained 60 targets. A saved current-executor replay
reported that its aggregate matched the saved independent audit, using executor
source digest
`sha256:927345715ef1c782d96818be339eb52b0f62faf7e00ffc1e06ba064a0cd17a8c`.
The replay emitted no answer values.

## Target-stage observations

| Condition | Selected | Held-out exact | Feedback labels | Candidate-example evaluations |
| --- | ---: | ---: | ---: | ---: |
| Retained archive | 60/60 | 360/360 | 87 | 170,574 |
| Full finite grammar, no history | 60/60 | 360/360 | 120 | 389,043 |
| Matched sham archive | 33/60 | 33/198 | 60 | 117,600 |
| Context withheld | 0/60 | 0/0 | 0 | 0 |

In this finite task set, the retained-archive arm used 33 fewer target feedback
labels and 218,469 fewer candidate-example evaluations than the no-history
arm. The target-stage label difference is 27.5%; the candidate-example count
was 56.1% lower. Both arms selected and passed held-out scoring on every
target. These are stage counts, not a measured CPU or wall-time saving.

The sham arm selected 33 candidates, but none matched the exact target
signature; its 33 selected candidates passed 33 of 198 held-out cases. The
context-withheld arm abstained on all 60 targets. The sham therefore failed as
a successful target control in this cohort.

## Archive inventory mismatch

The audit flags a runner/context-filter inventory mismatch in all 60
archive-backed treatment trials and all 60 sham trials. The frozen protocol
declares 2,000 type-compatible ordered pairs per archive search and 1,960
eligible candidates after context filtering. The saved runner receipts report
3,600 ordered-pair evaluations per trial. The audit corrected the aggregate eligible-candidate count from 120,000
to 117,600 for both archive arms; the independently counted sham
candidate-example evaluations were also 117,600.

Because this mismatch is present in every archive-backed trial, the treatment
and sham measurements cannot be treated as a clean protocol-conforming
matched comparison. The label and candidate counts above remain useful
descriptive measurements of the saved run, but do not establish a causal
benefit from archive search or history-guided selection. In particular, this
screen does not isolate strategy-history effects from the presence of an
executable archive.

## Source cost and lifecycle boundary

The archive lineage ledger records three source generations. Each reports 36
target feedback labels and 120 qualification examples for 20 qualified source
skills. Across those recorded generations that is 108 feedback labels and 360
qualification examples. Against the 33-label target-stage difference, the
recorded source feedback alone exceeds the target label saving by 75 labels.
The dimensions remain separate: qualification examples are not added to
feedback labels.

The ledger excludes common distractor-library source cost and any
pre-generation-one lineage cost. It also does not provide full process CPU,
wall-time, or memory totals for archive creation and this target screen. No
full-lifecycle efficiency claim is supported.

## Interpretation

This saved screen shows that a retained typed archive and a no-history finite
grammar both solved this particular target roster. The archive arm used fewer
target feedback labels and fewer candidate-example evaluations, while its
known source-history labels outweigh the target-stage label difference. The
inventory mismatch and unsuccessful sham control prevent a clean causal claim.
The study does not show that cumulative outcomes improved later acquisition,
that the archive paid for itself, or that SentientOS acquired durable or
transferable developmental improvement.

The next native-composition comparison should use the existing typed
composition mechanisms, freeze a small exact eligible ordered-pair roster,
and match the history-on and history-withheld inventories and budgets. It
should report pair-bank creation, selector and fallback work, qualification,
fresh held-out performance, all available process costs, and negative
transfer separately. A null result remains informative.
