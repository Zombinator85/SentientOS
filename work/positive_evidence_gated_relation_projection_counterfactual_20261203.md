# Positive-evidence gated projection counterfactual — 3 December 2026

This is a post-hoc extension of the completed positive-evidence rederivation
cohort. It applies an exploratory support gate to each response's declared
relation: require at least three distinct probe inputs among the retrieved,
score-verified positive history examples, and require the proposed relation
to fit every such example. When the gate passes, the analysis projects the
relation over the twelve held-out probes. When it fails, the shadow result
abstains on all twelve. The current task's evaluator was used only to score
the result, never to decide whether the gate passed.

| Shadow outcome | Check omitted | Positive-evidence check |
| --- | ---: | ---: |
| Gate passed | 12 / 18 tasks | 11 / 18 tasks |
| Projected answers | 144 | 132 |
| Projected answers correct | 144 | 132 |
| Projected answers incorrect | 0 | 0 |
| Probes withheld after gate failure | 72 | 84 |

The three distinct support examples were the same across these task pairs;
they are one evidence set repeated, not 54 independent historical examples.
In this cohort, the gate separated every evaluator-correct relation report
from every different report. This is a promising result within a single task
family and one fixed evidence set, not a validated general-purpose gate.

This analysis was not preregistered, did not run a projection component, and
did not change model outputs. The support threshold was selected after the
original cohort was observed. It therefore serves only to motivate the fresh
validation plan, not to claim that the system has safely learned or improved.
The validator and projection must be evaluated on fresh held-out probes before
any runtime use.

The aggregate-only machine-readable counts are in
[`positive_evidence_gated_relation_projection_counterfactual_20261203.json`](positive_evidence_gated_relation_projection_counterfactual_20261203.json).
