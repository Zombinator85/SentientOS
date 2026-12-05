# Independent scoring for accumulated-strategy inclusion

`tools/score_strategy_inclusion_pair_independent.py` adds a CPU-only scoring
path for the resident accumulated-strategy pair. It does not import the pair
coordinator or its score function and does not invoke a model.

The scorer accepts the frozen v6 intervention protocol, its private
`HistoricalExamplesPairJournal` task-plan record, the two governed invocation
receipts, and optionally the owner score. It requires the protocol digest from
the preregistered source outside those artifacts. It checks the protocol and
journal-record digests, reconstructs the answer key from the private affine
task plan, binds both receipt outputs to their planned prompts and request
semantics, and recomputes correct, incorrect, abstained, coverage, selective
accuracy, and confidence Brier summaries. When an owner score is supplied, it
reports whether every field matches the independent recomputation.

The result contains probe binding digests and outcome classes, not answer-key
values, predictions, raw prompts, or response text. It is written once into an
existing private POSIX directory. Run it in the Ubuntu/WSL custody environment;
it fails closed on Windows, where the POSIX private-file publisher is
unavailable. Run it from the repository root in Ubuntu/WSL. Example invocation:

```text
python -m tools.score_strategy_inclusion_pair_independent \
  --protocol <protocol.json> \
  --task-plan <private-task-plan.json> \
  --included-receipt <included-receipt.json> \
  --omitted-receipt <omitted-receipt.json> \
  --expected-protocol-digest sha256:<preregistered-digest> \
  --owner-score <owner-score.json> \
  --output <private-output.json>
```

This is source implementation only. No qualifying pair result has been scored
with this tool, and no dedicated proof test has been added or run. Receipt
structure verification uses the shared generic governed-invocation validator;
protocol, task-plan, answer-key, output parsing, and score aggregation are
implemented separately. An exact owner-score match establishes agreement for
these saved artifacts, not model attention, learning, improvement, transfer,
or authority.
