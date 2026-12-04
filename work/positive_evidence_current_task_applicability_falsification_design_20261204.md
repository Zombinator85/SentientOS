# Current-task applicability falsification design

**Status:** design draft; not frozen or executed  
**Prepared:** 2026-12-04  
**Execution boundary:** CPU design and preflight only; no Hermes inference.

## Motivation

The completed stationary-affine cohorts had 120/120 and 324/324 correct shadow
projections. They show transfer within the declared generator and checkpoint.
The current gate verifies historical positive support and exact candidate
fit, but does not establish that the same relation applies to the current
task. A shifted or piecewise task can agree with all historical examples and
diverge after a change point. The existing applicability-boundary note
identifies this as the next falsification target.

This design is separate from completed cohorts. It neither changes resident
behavior nor sends projected answers back to the model.

## Question and evidence boundary

Can independently verified, task-local anchor examples detect a regime shift
and block a history-derived candidate before it is projected over held-out
queries?

At decision time, the gate may receive only:

- the candidate integer-affine relation;
- the receipt-bound historical positive examples already admitted by the
  existing history gate; and
- disjoint, task-local anchor input/output examples with their independent
  correctness receipts.

The gate must not receive held-out query answers, query correctness labels,
or the private answer key. Query inputs may be included in the projection
request, but cannot affect the pass/fail decision. The generator may use its
private mapping to produce and score anchors; it must reveal only the frozen
anchor evidence to the gate. Anchors are task context in this benchmark, not
evidence that a deployed task will always provide such examples.

The existing `applicability_basis` in the Codex transfer packet is an
operator assertion recorded as unverified, and a task-family label is only a
retrieval scope. Neither can be used to set the gate's evidence-verification
flags.

There is an adjacent producer in `ObjectivePredictionTask.public_descriptor`:
fixed-mapping, non-history tasks expose two oracle-derived
`synthetic_training_observations`, and the salted task commitment binds the
mapping while the prompt digest binds the delivered descriptor. Those two
examples are not independent regime-shift evidence: the task contract is
fixed-mapping, it does not exercise the history-conditioned candidate path,
and the descriptor supplies only two points. This study therefore needs a
separate, task-plan-bound anchor set with at least three distinct inputs and
an explicit shifted-task generator. No such producer currently feeds the
history-conditioned relation gate, so the helper remains disconnected from
resident response flow.

## Conditions

Use the same frozen historical support and minimum support threshold across
conditions. Make historical support, task-local anchors, and query inputs
disjoint, and predeclare the change point and all input regions.

1. **Stable positive control.** The historical relation remains valid for
   every anchor and query. A relation that passes both historical and anchor
   checks should project.
2. **Detected shift.** Historical support is on the original side of a
   change point; anchors are on the changed side; queries cover the changed
   region. The history-only gate should pass the old relation, exposing its
   known limit. The combined gate should reject it because it fails the
   anchors.
3. **Anchor-invisible shift.** Historical support and anchors are on the
   original side; queries cross the predeclared change point. The combined
   gate has no evidence of the shift and may pass a relation that is wrong on
   changed queries. Retain this case to measure and report the spatial blind
   spot; do not move anchors after observing outcomes.
4. **Insufficient or conflicting anchors.** Provide fewer than the frozen
   minimum number of distinct verified anchor inputs, or anchors that do not
   fit the candidate. The combined gate must fail closed and withhold the
   entire query vector.

The detected and anchor-invisible shift conditions are both necessary. A
detected-shift-only cohort would overstate what sparse anchors can establish.

## Worked synthetic fixture (specification only)

Use historical support `[(0, 1), (1, 3), (2, 5)]`, which supports the
candidate `y = 2x + 1`. Define a current task that uses this relation for
`x < 4` and `y = 2x + 5` for `x >= 4`. The numbers below are public synthetic
fixture values, not private experiment data.

- **Stable:** keep `y = 2x + 1` everywhere; use anchors at `x = -3, -2, -1`
  and queries at `x = 4, 5, 6`. The history and anchors fit; all three query
  projections are correct.
- **Detected shift:** use the changed rule at `x >= 4`; keep the same queries
  and put anchors at `x = 4, 5, 6`. The history-only gate passes, but the
  task-local gate sees `0/3` anchors fit and must withhold all three queries.
- **Anchor-invisible shift:** use the changed rule at `x >= 4`, with anchors
  at `x = -3, -2, -1` and queries at `x = 4, 5, 6`. Both evidence sets fit
  `y = 2x + 1`, so the gate passes; offline scoring finds `0/3` query
  projections correct. This is the expected limitation, not a reason to
  reveal the query key to the gate.
- **Insufficient anchors:** retain only two distinct verified task-local
  anchors. The history gate may pass, but the task-local gate must withhold.

The gate receives the historical pairs, task-local anchors, and candidate.
The three query inputs are used only after the decision to calculate a shadow
projection; their synthetic answers are used only by the offline scorer.
These examples define expected behavior for a later CPU preflight; they have
not been executed against the helper and are not behavioral evidence.

## Frozen decision and scoring rules

1. Apply the existing history gate unchanged: require its minimum number of
   distinct verified positives and exact candidate fit to each.
2. Require the frozen minimum number of distinct, task-local anchor inputs
   and exact candidate fit to every anchor. Missing, malformed, duplicate, or
   unverified anchors fail closed.
3. Project the full query vector only when both gates pass. Otherwise
   withhold every projected answer. No partial projection, key-informed
   repair, or replacement of a failed candidate is allowed.
4. Score only after the gate result is committed. Keep raw model answers and
   shadow projections separate.

Report denominators, exclusions, gate pass counts, projected coverage,
withheld counts, correct and incorrect projected answers by predeclared query
region, false-positive passes, and stable-condition abstentions. Keep
task-paired results visible. The hidden-answer-key negative control must
recompute the same gate result when only held-out labels or the key commitment
are corrupted; a change indicates leakage and invalidates the scorer.

These outcomes are descriptive. Do not pool with stationary-affine cohorts
or claim general safety, learning, causal effect, or production benefit.

## CPU preflight before any model window

- The first pure, count-only decision helper is
  [`task_local_relation_applicability_gate.py`](task_local_relation_applicability_gate.py).
  It accepts no query inputs, model outputs, or answer key. Its verification
  flags are caller assertions: production of the input pair lists remains
  contingent on an upstream receipt verifier, so the helper alone does not
  establish evidence provenance or authorize runtime use.
- Keep private key loading in an offline scorer downstream of the committed
  gate decision.
- Freeze the generator, minimum anchor count, change-point placement,
  anchor/query regions, task strata, sample denominator, arm order, stopping
  rules, and aggregate schema.
- Bind source revision, model manifest, prompt digest, historical allowlist,
  anchor receipts, query commitments, and scorer digest.
- Demonstrate value and identifier disjointness across historical support,
  anchors, and queries. Confirm the task-local anchor receipt is independent
  of the candidate fit computation.
- Exercise stable, detected-shift, anchor-invisible-shift, insufficient,
  conflicting, malformed, duplicate, and unverified-anchor cases on
  synthetic CPU fixtures. Include the hidden-key negative control.
- Use the fixed pre-shift candidate in gate-only CPU fixtures to isolate the
  decision logic. A later model-facing cohort must expose the same frozen
  task-local anchors in the prompt before inference, then apply the gate to
  the relation in the receipt-bound model response. Keep raw model answers
  unchanged and report shadow outcomes separately.
- Freeze the analyzer before inference. Preserve every attempted slot; do
  not retry or replace. Keep raw values and model outputs in private stores.

The helper is not yet wired to a cohort receipt reader and has not been
validated against the synthetic cases below. No model inference has occurred.

This draft supplies neither an execution authorization nor a sample-size
claim. Any Hermes run is a separate future action after CPU preflight and an
available GPU window.
