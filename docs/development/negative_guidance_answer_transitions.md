# Negative-guidance answer transition analysis

[`scripts/analyze_negative_guidance_answer_transitions.py`](../../scripts/analyze_negative_guidance_answer_transitions.py)
combines the negative-guidance pair journal's verified correctness outcomes
with answer equality derived from its stored receipts. It separates probes
where both conditions were wrong and returned the same answer from probes
where both were wrong and returned different answers. The full correctness by
response-relation cross-tab also distinguishes corrections, new errors, and
abstention changes.

The analyzer requires both arms to be completed and a score retrievable through
`NegativeGuidancePairJournal.load_score`. It invokes no model and uses no GPU.
Its report contains probe-binding digests and outcome categories, but no answer
values, prompts, or raw model outputs. The journal owner remains the source of
correctness labels; this report is a descriptive join, not an independently
attested score. It does not establish learning or a causal effect.

Run it after a pair is complete, using the journal root and frozen protocol
digest recorded for that pair:

```powershell
python scripts/analyze_negative_guidance_answer_transitions.py `
  --journal-root <journal-root> `
  --pair <task-seed>:sha256:<protocol-digest-hex> `
  --output <new-report-path.json>
```

Repeat `--pair` for additional completed protocols in the same journal. Output
creation is exclusive: choose a path that does not already exist. The series
summary pools only the both-wrong same-answer and both-wrong different-answer
counts; per-pair reports retain the full cross-tab.

## Existing replication evidence

The archived three-pair replication compared including prior incorrect
examples with omitting them. Its verified reports show zero correct answers in
both conditions across nine fresh probes. The included-example condition
answered all nine; the omitted-example condition answered seven. Joining the
verified per-probe correctness rows with the verified response relations gives
one probe where both answers were wrong and equal, six where both were wrong
and different, and two where the included-example condition was wrong while the
omitted-example condition abstained. The verification record reports all nine
probe bindings reconciled and receipt answer relations independently
recomputed. See [`analysis_verification_v4.json`](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/analysis_verification_v4.json),
[`negative-guidance-replication-series_outcome_20261124_v1.json`](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/negative-guidance-replication-series_outcome_20261124_v1.json),
and [`response_dynamics_seed169_173_179_v1.json`](../../artifacts/experiments/negative-guidance-prompt-preview-20261124/response_dynamics_seed169_173_179_v1.json).

This was the earlier example-inclusion intervention. It does not measure the
new instruction that asks the model to check whether it repeats a rejected
rule, and it establishes no improvement or causal effect.
