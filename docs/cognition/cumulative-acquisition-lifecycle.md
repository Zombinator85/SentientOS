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
checks. Six tasks per generation is available as a broader fresh cohort. For
the typed sequence family, each generation contains two independently
certified tasks at each recursive program depth (2, 3, and 4), in randomized
order. This puts every depth in every generation, so depth is no longer
perfectly confounded with generation. It does not by itself establish a causal
cost curve; matched outcomes and complete lifecycle costs still need analysis.
Preparation also requires at least six distinct qualified source programs at
each source-composition depth (one-operation and two-operation procedures).
It fails closed if the retained archive does not provide that diversity; the
two-task historical mode remains available for those archives.

The typed-sequence form uses a fresh, verified retained archive:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m tools.cognition_cycle_lifecycle_supervisor \
  --run --target-family sequence-procedure-typed-v1 \
  --target-tasks-per-generation 6 --external-source \
  --external-source-directory <verified-archive-directory>
```

The count is bound into the protocol digest and answer-bearing roster; the
independent roster audit verifies the same count in every matched condition.
Six tasks per generation produces 18 unique target tasks and 126 matched
condition-task exposures. It is a larger exploratory cohort, not a guarantee
of improved cumulative-history selection. The two-task mode retains its
historical increasing-depth schedule. Any count change requires a fresh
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
