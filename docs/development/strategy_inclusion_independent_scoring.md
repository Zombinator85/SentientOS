# Independent scoring for accumulated-strategy inclusion

`tools/score_strategy_inclusion_pair_independent.py` adds a CPU-only scoring
path for the resident accumulated-strategy pair. It does not import the pair
coordinator or its score function and does not invoke a model.

The scorer accepts frozen v6 and v7 intervention protocols, private
`HistoricalExamplesPairJournal` task-plan records (v1 through v3), affine task
specifications through family schema v7, the two governed invocation receipts,
and optionally the owner score. Family schema v7 binds the recurring-context
identifier and its stable/changed status while keeping the existing exact field
allowlist. It requires the protocol digest from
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

Focused proof tests now cover recurrence-bound family-v7 task validation,
rejection of malformed context metadata, and independent-score parity against
the owner score for both legacy and v7 task plans. No qualifying result from
the frozen six-pair source-feedback cohort has been scored with this tool yet.
Receipt structure verification uses the shared generic governed-invocation
validator; protocol, task-plan, answer-key, output parsing, and score
aggregation are implemented separately. An exact owner-score match establishes
agreement for these saved artifacts, not model attention, learning,
improvement, transfer, or authority.

## Source-feedback strategy inclusion

The evidence summary in a strategy-inclusion protocol can use schema v4 for a
candidate derived from one source attempt. The validator admits this posture
only when the source is verified evaluator feedback, one run and one source
contributed the candidate, at least 14 distinct inputs are represented, the
feedback observation count covers those inputs, there are no independent-run
anchors, and independent-run replication remains required. Such a summary
still says learning, transfer, current truth, and authority are unestablished.
Existing multi-run summaries retain schema v3.

Six CPU preflights now prepare one candidate-included versus candidate-omitted
pair for each of six distinct feedback lessons, using six disjoint held-out
tasks. Their prompts differ only in the accumulated candidate-strategy field;
the selected verified history record and all other task context are held
constant. These preflights and their independent verifications did not load or
invoke a model. The separate six-pair raw-example-ablation cohort remains
unstarted and has a different estimand; the two protocols must not both be
executed on the same held-out tasks. No answer improvement has yet been
measured for the source-feedback candidates.

## Six-lesson cohort reduction

After independently scoring each available pair, reduce only those
answer-free reports with `tools/reduce_strategy_inclusion_six_lesson_cohort.py`:

```text
python -m tools.reduce_strategy_inclusion_six_lesson_cohort \
  --analysis-plan <private-six-lesson-analysis-plan.json> \
  --score <private-pair-independent-score.json> \
  --score <another-private-pair-independent-score.json> \
  --output <private-cohort-summary.json>
```

Repeat `--score` for each scored pair; an incomplete cohort is summarized
without replacing missing pairs. The reducer accepts only the frozen analysis
plan (semantic digest `sha256:1ee143edb94ae56192aa94805e57d0900ede2751d3ea07cbd99b97ffcfa9c807`,
file SHA-256 `f411edbeb48936875d29b55c368fcabf962b3af86a187f4925fe92c62e95232b`)
and pair reports from one scorer source revision. It reads no task plans,
answer keys, prompts, or inference receipts. Run it in the Ubuntu/WSL custody
environment; it fails closed where POSIX private-file custody is unavailable.
The immutable private summary preserves the six pair-level primary outcomes,
descriptive matched transitions, the reviewer-unblinding disclosure, and
score-file hashes. It makes no population or learning claim.
