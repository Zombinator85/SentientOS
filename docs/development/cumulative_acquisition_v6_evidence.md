# Cumulative acquisition v6 evidence audit

**Status:** saved independent CPU audit reviewed; the frozen cohort was not
rerun. This note records aggregate results and limitations only. Task data,
answer keys, raw receipts, and machine-specific paths remain in private
custody.

## Evidence identity

The private audit identifies `cumulative-acquisition-v6` and a separate audit
interpreter with independent filtering and candidate-space enumeration. The
saved audit binds protocol digest
`sha256:9edd68a7f17fd65d71e75fb605c2640ae38334cdb802758247dbf623fa0c43e4`,
freeze digest
`sha256:f6086ca8a5ac7c0f047be18da93c85437a030c6b7c239103f29e5411a2b402d5`,
run receipt digest
`sha256:1b0941f798a452f6928d25521c4365f181afb38ef8a7b3bc7248b966c065c997`,
and run-results digest
`sha256:14e31e701319cd86c3c3bfc101608a1dd11f34234f4e46021996125978e93943`.
The audit records no CUDA or model inference and says the answer key was
opened only after the receipt gate.

## Recorded outcomes

Each arm has 20 trials and 120 held-out items:

| Arm | Selected | Abstained | False unique selections | Held-out correct |
| --- | ---: | ---: | ---: | ---: |
| Context withheld | 0/20 | 20/20 | 0 | 0/120 |
| Finite grammar, no history | 0/20 | 20/20 | 0 | 0/120 |
| Prior qualified archive composition | 20/20 | 0/20 | 0 | 120/120 |

The audit reports 80 fewer evaluator-feedback labels in the prior-archive arm
than the no-history grammar arm, a 66.7% reduction, and reverified 20 selected
context-transfer bindings. The prior archive draws 10 procedures from v4 and
10 from v5. The materialization record describes a private third-generation
archive of 60 qualified skills, replayed after fresh-process restoration
across 360 held-out validation rows. Ordinary memory writeback and production
eligibility are both false.

## Limits

The audit explicitly describes this as a purpose-built, underinformative
repeated-token task family in a finite synthetic DSL. All 40 prior archive
procedures share one core behavior; the rotation values and no-history grammar
were specified by the experimenter. The result supports transfer of a
qualified retained procedure to fresh strings in this diagnostic. It does not
establish broad transfer, autonomous operator discovery, outcome-guided
selection, full lifecycle savings, resident-memory learning, or model
learning. The saved package contains no matched full-lifecycle cost report,
so the feedback-label reduction cannot be presented as a resource-cost
advantage.

This result is stronger evidence of bounded procedural transfer than a
fixture or prompt-time effect, but it remains a narrow diagnostic. A
confirmatory follow-up should test fresh task families, include a full cost
ledger, and determine whether prior outcomes alter later selection or reduce
acquisition work without relying on an experimenter-specified shared core.
