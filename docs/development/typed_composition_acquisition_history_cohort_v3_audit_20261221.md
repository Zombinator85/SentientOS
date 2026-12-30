# Typed composition acquisition-history cohort v3 audit

**Scope:** This is a small, two-stage seed-history transfer diagnostic for a
fixed text-rewrite library. It is not a cumulative multi-generation result,
an unbiased estimate across task families, or a full-lifecycle cost result.
The target was deliberately selected from qualification-discriminable
nondefault compositions, so this result measures a targeted selector contrast
within that candidate space.

## Protocol and custody

Protocol digest:
`sha256:c7536a76854e4d7df36913abd3971c4c7c70769614412c85d777b8ca6a1da951`.
Freeze digest:
`sha256:106ae502a847a1fa1bf9dc74e52880f7be7bd6a537015a7d79024b4a559b5999`.
Source archive digest:
`sha256:097783db9654c1a70d8b7de8128fd6b43893d9cf082afe44dbcfcd18fd4be893`.

The target was selected by a private random nonce rank among
qualification-discriminable nondefault compositions. The shared protocol and
evaluation-task packet contain neither target composition metadata nor the
nonce. The selected composition differs from both v1 and v2. The preparer's
nonce was also copied into the mode-0600 seed-task manifest. The frozen
evaluation runner does not read that manifest; the nonce is absent from the
evaluation-task packet. Because both processes run under the same OS account,
this is input-path isolation in the frozen runner, not a hardened filesystem
isolation boundary. The runner, scorer, and auditor did not have distinct OS
principals. The saved process therefore does not satisfy a
privilege-separated independent-custody requirement, even though separate
scoring and audit code replayed the recorded outputs.

The cohort used two seed tasks and four fresh evaluation contexts. The
independent source-transfer score passed 48 source-by-context rows, covering
192 source/input executions. The evaluation answer key remained unopened
until both condition runs completed. No model inference, CUDA, GPU, resident
writeback, or authority was used.

## Result

| Condition | Fresh procedures qualified | Held-out exact predictions | History records scanned | Selection work units |
| --- | ---: | ---: | ---: | ---: |
| History present | 4/4 | 32/32 | 64 | 96 |
| History withheld | 0/4 | 0/32 | 0 | 0 |

The seed phase scored 72 strategy outcomes; only the hidden target semantic
strategy succeeded in both seed contexts. History selected that strategy on
each fresh evaluation task. The no-history control selected the stable
default and failed all four qualification gates and all held-out probes.

## Cost and evidence

The separate scorer and audit process agree on the execution counts:

| Shared setup or per-condition work | Count |
| --- | ---: |
| Source-transfer input executions | 192 shared |
| Seed search pair evaluations | 128 shared |
| Seed candidate-example executions | 432 shared |
| Seed scored strategy outcomes | 72 (2 qualified, 70 failed) |
| Fresh search pair evaluations | 256 per condition |
| Fresh support-candidate executions | 288 per condition |
| Fresh qualification executions | 16 per condition |
| Fresh held-out executions | 32 per condition |
| Treatment history scans and selector work | 64 scans; 96 work units |
| Control history scans and selector work | 0 scans; 0 work units |

These are operation counts, not process-time measurements. The saved audit
does not provide comparable wall-time or CPU totals, and it does not account
for the full cost of source acquisition, seed preparation, or the independent
scoring and audit processes. No lifecycle-efficiency claim follows from the
qualification contrast.

Source-transfer score digest:
`sha256:dcf8fa7f7d2310a717d778f03b57beba8fe84938710544d1b18b5b6dbf8601c0`.
Seed run digest:
`sha256:e24f53a8ff2701efa0f731aba738136d90c93ec1ba3b1d6b0a3acf484c352762`.
History bundle digest:
`sha256:9b2836437229239f619704f6f039ae6453039835904bf6a8b7542087e1414b8c`.
History-present and history-withheld run digests:
`sha256:eeb51a424edc6732781116efd3cc7c0462004b689fbbd63e5e0fefeb1cc90eb5`
and
`sha256:e9792201addcba90ae3c883ae10c3a635ec57f951d350d473a1cc4db8b5afaec`.
Evaluation score digest:
`sha256:c82412d7d312331c34406d81a420e2f99bb4cdc4f20dcc51c547e09fe45e40bc`.
Independent audit digest:
`sha256:3f6a111bc47ef9e8d30a069924479fb19da9bb7d458395490d231a8d738173ef`.

## Interpretation

This is a bounded, targeted seed-history result on one selected composition
and four fresh contexts. The saved score reports that retained seed outcomes
changed selection and qualification in this candidate space. It is not an
unbiased estimate across task families: the target was selected from
qualification-discriminable nondefault candidates, and the no-history arm
used a fixed default. The source archive and task family were experimenter
specified. The audit digest and score objects were rechecked for canonical
self-digests and cross-bindings; no cohort was rerun and no task answers or
raw responses were opened for this publication.

The frozen experiment scripts are not included in this documentation-only
change, so the published digests and aggregate audit do not by themselves
provide a complete independent reproduction package. Together with the lack
of privilege-separated custody and process-time totals, this result does not
establish lower lifecycle cost, autonomous source discovery, broad transfer,
cumulative developmental improvement, or general cognition.
