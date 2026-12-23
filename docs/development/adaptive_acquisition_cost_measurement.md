# Adaptive acquisition cost measurement

The durable-learning workbench can freeze a task-specific feedback schedule and
a bounded acquisition stop rule before acquisition starts. The plan binds the
protocol digest, every task digest, each task's feedback digests, a minimum
task count, a maximum task count, and a mastery accuracy threshold.

After a verified acquisition prefix, the evaluator reports per-condition
accuracy, completed invocation count, disclosed evaluator-feedback count,
prompt and completion tokens, backend duration, and end-to-end latency. A cost
total is `null` when a required invocation lacks that receipt measurement; an
unobserved cost is not treated as zero. The terminal decision must be rebuilt
from the verified prefix and frozen plan before it can be persisted.

This implementation does not include the cost of acquiring or selecting source
history. It does not authorize delayed probes and does not establish learning,
retention, or transfer. It is experiment-control and measurement plumbing; a
developmental result still requires independently scored held-out performance
under the frozen protocol and its complete cost scope.

The focused CPU tests exercise plan binding, immutable persistence, prefix
stopping logic, receipt-cost aggregation, and the non-claim boundary. They do
not run a model or cohort.
