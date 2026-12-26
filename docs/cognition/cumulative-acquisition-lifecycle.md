# Cumulative acquisition lifecycle

The CPU lifecycle controller runs the frozen three-generation procedure
acquisition design through the existing custodian, isolated runner, and
independent oracle roles. It does not invoke a language model, CUDA, or GPU.

The design includes an 18-task source cohort, an 18-task strategy-history
seed cohort, and three generations with two matched tasks in each of seven
conditions. Static-history arms retain the seed history. Cumulative-history
arms receive the seed and contiguous, independently closed earlier generations.
The other conditions provide no-history, library, and ordinary-exposure
comparisons.

The default target count is two tasks per generation for quick lifecycle
checks. A broader fresh follow-up can freeze six tasks per generation with:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m tools.cognition_cycle_lifecycle_supervisor \
  --run --target-tasks-per-generation 6
```

The count is bound into the protocol digest and answer-bearing roster; the
independent roster audit verifies the same count in every matched condition.
Six tasks per generation produces 18 unique target tasks and 126 matched
condition-task exposures. It is a larger exploratory cohort, not a guarantee
of improved cumulative-history selection. Any count change requires a fresh
protocol and cohort; an existing checkpoint cannot be resumed under the new
count.

## Run or resume

From the repository root in WSL, run the controller as root after the
provisioned identities and the disposable OS-boundary preflight are available:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m tools.cognition_cycle_lifecycle_supervisor --run
```

The controller pins its implementation and scorer digests before cohort
preparation. The preflight checks the seven runner identities, private answer
separation, response permissions, network isolation, and restart behavior.
Each completed lifecycle stage is recorded in a root-only digest-bound
checkpoint. A restart reuses matching child-process receipts and rejects a
protocol or evidence mismatch.

The runner receives acquisition examples and unlabeled evaluation inputs. The
oracle retains the answer material and returns signed qualification feedback
and closed score packets. The final JSON output contains aggregate scores,
search work, and process costs; it does not include task inputs or expected
answers. Private rosters, answer keys, raw receipts, and process ledgers remain
under `/var/lib/sentient-cycle/private` and `/var/lib/sentient-cycle/scores`.

A completed run demonstrates only the measurements reported by its
independently verified score packets. Durable transfer or cumulative learning
requires the matched results to support that conclusion; completing the
lifecycle or passing its tests does not establish it by itself.
