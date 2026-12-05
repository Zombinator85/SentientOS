# Negative-guidance pair: seed 768250526

## Result

Hermes answered all 12 probes in both arms. The retained-history arm and the omitted-history arm each scored **0/12 correct**. Every paired answer differed between arms. Retaining the two selected records made Hermes's answers consistent with its reported relation on 12/12 probes, but the scorer found that reported relation disagreed with the task oracle. In the omitted-history arm, only 1/12 answers was consistent with Hermes's reported relation. The history changed the answers, but did not improve accuracy.

The owner score was reproduced by the separately implemented shadow scorer (`owner_score_recomputed_match: true`; independent scorer attestation: false). The response-dynamics report contains no answer values. It reports 12 changed answers and no abstention changes.

## What this experiment measures

This was one post-result exploratory pair. Both arms used the same v2 per-answer affine verification and correction instruction. The intervention retained or removed prior incorrect examples from selected history records. It therefore measures the effect of those history examples under the shared v2 instruction; it does **not** measure whether the v2 instruction itself helps when history is held fixed.

The arm order was fixed as omitted then present and was not counterbalanced. One pair of 12 probes is descriptive evidence only; it does not establish a causal effect, learning, generalization, or production readiness. No learning or authority was granted.

## Frozen bindings

- Analysis plan: `analysis_plan.json`, digest `sha256:a0a9a06ab20415d3f6ba69e16b0cfabee5c6c178827b5e3df2d86c9a0627c840`.
- Preflight protocol: `sha256:64e4c60ab8472cfcb108d60f87e29de868f2fe440dda6ab559a5dd58c6c3760f`.
- Runtime protocol: `sha256:c93433ff1e0023c80e6bab44a944bc42de0fc99e32749129bbc7ddfa291f49b8`.
- Owner score: `sha256:3365848cee923f326d98771a66ee0fccd86430ca4a420cbf75ceaf891c9c3dc0`.
- Shadow score: `sha256:ca6435eafa948ab4e13b12086a01a3466ae0b80310cea4a60ecd1d981a5ed5de`.
- Pair slot terminal digest: `sha256:a482bb17922b8ff709a534937a283584001ec43eeaa62a799f7e96b4c4c77dd8`.

The raw model outputs and private task material remain in the private WSL experiment custody. The committed score artifact contains aggregate outcomes and probe binding digests, not prompt or answer text.
