# Anchor-span hidden-regime counterexample

This artifact isolates a known limitation of the current anchor shadow gate. Three anchors fit `y = 2x + 3` exactly at inputs 95, 111, and 127. Every query lies inside their closed input span. Yet the constructed hidden rule adds 7 at the unanchored interior inputs 108 and 110, so projecting the anchor fit returns two wrong values among twelve queries.

The example is deterministic and newly constructed. It is not a Hermes run, a held-out evaluation, or evidence about model behavior. It shows that anchor-span coverage and exact agreement at anchors alone cannot establish that a relation remains invariant between anchors. A cognition mechanism using projected values needs an independent basis for ruling out hidden regime changes, or must retain uncertainty about them.

Reproduce the report with:

```powershell
python work/analyze_anchor_span_hidden_regime_counterexample.py
```

The printed JSON includes the anchor rows, query-by-query comparison, counts, and a canonical content digest. No inference is performed and no runtime behavior changes.
