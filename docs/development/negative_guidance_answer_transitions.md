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
