# Procedure-history treatment attempt budget

The procedure-history v2 treatment binds a 4,096-candidate search budget to
each proposal attempt. Its protocol manifest also binds the 100-attempt task
limit and the resulting 409,600-candidate theoretical task ceiling. A proposal
that reports `search_budget_exceeded` ends acquisition for that task, so the
per-attempt budget is the operative bound when no candidate is produced.

The completed balanced-depth CPU pilot showed that the ordinary acquisition
arms needed about 3,394 candidate evaluations per depth-three task. The
procedure-history arms reached only 1,000 per task under their v1 budget and
stopped on `search_budget_exceeded`. The 4,096 bound gives this treatment a
single-attempt budget above that observed baseline. This is a protocol change
to investigate a specific acquisition ceiling; it does not establish improved
qualification or transfer, which require a fresh matched cohort.

This v2 budget is separate from the 1,000-candidate attempt budget used by the
Stitch treatment protocol. Both values are included in their respective
protocol digests and treatment attestations. Changing either budget requires a
fresh protocol-bound cohort. The setting does not change the target grammar,
candidate qualification rules, independent scoring, history policy, or model
inference behavior.
