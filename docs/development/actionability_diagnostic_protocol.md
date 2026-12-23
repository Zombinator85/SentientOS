# Actionability diagnostic protocol

The actionability workbench separates three questions about a supplied
procedure: whether a model can execute its rule, whether it judges the rule
applicable in the current context, and whether its final answers follow that
rule. It is a diagnostic for bounded integer affine prediction tasks, not a
learning result.

Preparation binds each condition to an owner-verified task and candidate
preview, a stable recurrence context, a typed request, and a captured source
bundle. The four conditions are:

- A matching candidate from the target context.
- A same-family negative control generated from a bounded relation change.
- A candidate bound to a distinct stable recurrence context.
- No candidate supplied.

The scorer records the model's applicability report and reason, its conditional
predictions when a candidate is supplied, and its final target answers as
separate outcomes. This exposes rule-execution failures independently from
applicability and commitment failures. The frozen packet plans eight governed
invocations across two contexts. Each invocation is claimed once and bound to a
verified local receipt; incomplete or claimed-without-receipt states require
reconciliation instead of an automatic retry.

The preparation and scoring tests use fixtures only. They do not contact a
model, consume GPU resources, establish that a model performs well, or show
that SentientOS learned from experience. Any later result must be scored from
the frozen packet and held-out answers under its recorded source and model
identity. A diagnostic score alone does not establish durable retention,
transfer, cumulative acquisition, improved acquisition efficiency, or general
cognition.

Focused CPU tests:

```bash
python -m scripts.run_tests -q \
  tests/test_actionability_diagnostic_scoring.py \
  tests/test_cognition_retrieval.py
```
