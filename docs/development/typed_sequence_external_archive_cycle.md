# Typed-sequence cycle using an externally retained archive

This mode lets the existing three-generation CPU cycle test a previously
qualified procedure archive on fresh typed-sequence tasks. It keeps the
external source receipt and archive in the custodian's sealed area, publishes
only the answer-free candidate inventory to the library runners, and binds the
verified evidence digest into the new cycle protocol.

The root WSL coordinator stages only these exact files from the supplied
directory:

- `warm-source-archive.json`
- `protocol.json`
- `run-results.json`
- `run-receipt.json`

It rejects symlinks, non-regular files, oversized inputs, unexpected entries
in the sealed staging directory, and changes to an already staged file. The
custodian independently revalidates the four exact byte streams before it
imports the archive. The public result records digests and counts, not raw
receipts or answer material.

Run from the provisioned root WSL environment with a new cycle namespace and
the private source directory supplied at invocation time:

```text
SENTIENT_CYCLE_RUN_ID=typed-sequence-transfer-<fresh-id> \
python -m tools.cognition_cycle_lifecycle_supervisor --run \
  --external-source \
  --external-source-directory /private/path/to/prior-run \
  --target-family sequence-procedure-typed-v1
```

The root supervisor creates and validates the run namespace's private root
before staging evidence. It rejects an existing incomplete namespace instead
of repairing or reusing it.

The private source path is not written into the protocol, checkpoint, or
result. The source evidence digest is. The external-source checkpoint has
explicit verification and archive-publication stages, then follows the
confirmatory freeze, strategy seed acquisition, and three target generations.
Each target requires fresh acquisition. Its attempt must resolve through
qualification or the explicit terminal abstention rule described below before
the independent held-out score.

The typed-sequence seed roster contains two independently instantiated,
fresh-context examples per acquisition strategy and each generation-zero
profile, with distinct probe inputs. Later cumulative selection can also use
profiles from its own contiguous, independently closed target history. Static
history remains limited to the frozen seed profiles. Both paths retain the
selector's minimum evidence threshold and bind the exact authorized profile
scope.

Each target attempt must resolve as either a qualified candidate or an
explicit terminal search abstention (`search_exhausted` or
`search_budget_exceeded`). The oracle waits for the complete matched roster,
then scores abstentions as zero. A malformed response or a proposed candidate
that fails qualification still aborts the generation before held-out scoring.
Public generation summaries report qualification-barrier status and counts of
each acquisition outcome by arm.

The source archive's prior acquisition cost is not complete in the saved
receipts. Results therefore set
`historical_source_process_cost_complete` to `false`. The initial evidence
staging copy is also an invocation setup step outside the lifecycle child
process-cost receipt ledger; the reported lifecycle process costs do not
include its cost. Neither value should be presented as a complete end-to-end
acquisition cost.

This code path has CPU fixture coverage and a disposable WSL staging preflight.
Those checks do not establish transfer, durable learning, or a completed
three-generation pilot. Always use a fresh run namespace for a changed
protocol; do not resume an incomplete namespace with changed implementation
digests.
