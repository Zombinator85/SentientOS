# Interior-shift replay through the current CPU shadow gate

This separate, public synthetic replay sends an interior-shift task through the existing task-local anchor builder, oracle-backed anchor verifier, and count-only applicability gate. The task uses `y = 2x + 1` except for an additive 7 at unanchored inputs 2 and 6. History is `(-5,-9), (-4,-7), (-3,-5)`; verified anchors are `(0,1), (4,9), (8,17)`; queries are `1,2,3,5,6,7`. These input sets are disjoint and every query is inside the closed anchor span.

The gate reports that the candidate fits available evidence, as expected. The shadow projection gets four queries right and two wrong. This directly demonstrates the implemented gate's residual false-pass case for an interior regime change. The history verification flag is supplied by this synthetic fixture; the helper does not authenticate history receipts. Anchor outputs are replayed through the task oracle. The nonce is fixed and disclosed for reproducibility, so this artifact makes no private-custody claim. This is not Hermes behavior, not held-out evidence, and not a production claim.

Reproduce the answer-free report with:

```powershell
python work/replay_anchor_span_interior_shift_gate.py
```

The serialized decision retains only finite-evidence counts, provenance digests, and posture. The public synthetic query rows are included to make the counterexample inspectable. No model inference occurs and no runtime behavior changes.

At repository snapshot `181eb365b6b81ce39b3683e2ca682e9278aa7bc3`, a tracked-source search found no references to the applicability gate under `sentientos/`; calls are confined to `work/` analysis tools. The demonstrated false pass therefore identifies a shadow-analysis limitation and is not currently connected to resident answer generation.
