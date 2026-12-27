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

## Completed CPU pilot: 2027-01-09

A three-generation run completed on fresh typed-sequence targets with two
tasks per generation. The source archive and each generation were closed by
the isolated oracle. All three generation-close attestations were independently
verified against their embedded public key, protocol, scorer, and close
digests. Each close reports complete held-out scoring and no answer values
revealed.

The run bound protocol digest
`sha256:a2b6b35a733181f7998dc43c487d21e89041d9bfa07d03870e02c816ccf413fd`
and external-source evidence digest
`sha256:b5a1051399cbfc30273bba64369790833de56bdd0880e9e7513dfe2d959dc3b8`.
No task prompts, answers, keys, raw receipts, or machine paths are published.

| Generation | Arm | Qualified | Held out | Candidate evaluations | Arm CPU seconds | Arm wall seconds |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Library, cumulative history | 2/2 | 4/4 | 736 | 1.60 | 2.45 |
| 0 | Library, static history | 2/2 | 4/4 | 736 | 1.60 | 2.45 |
| 0 | Library, no history | 2/2 | 4/4 | 736 | 1.96 | 2.96 |
| 0 | No library, cumulative history | 2/2 | 4/4 | 136 | 1.58 | 2.45 |
| 0 | No library, static history | 2/2 | 4/4 | 136 | 1.57 | 2.44 |
| 0 | No library, no history | 2/2 | 4/4 | 136 | 1.94 | 2.96 |
| 0 | Ordinary exposure | 2/2 | 4/4 | 136 | 1.91 | 2.96 |
| 1 | Library, cumulative history | 2/2 | 4/4 | 5,575 | 1.90 | 2.69 |
| 1 | Library, static history | 2/2 | 4/4 | 2,495 | 1.65 | 2.54 |
| 1 | Library, no history | 2/2 | 4/4 | 2,495 | 2.01 | 3.06 |
| 1 | No library, cumulative history | 0/2 | 0/4 | 653 | 0.63 | 0.90 |
| 1 | No library, static history | 0/2 | 0/4 | 653 | 0.58 | 0.85 |
| 1 | No library, no history | 0/2 | 0/4 | 653 | 0.94 | 1.37 |
| 1 | Ordinary exposure | 0/2 | 0/4 | 653 | 0.94 | 1.26 |
| 2 | Library, cumulative history | 2/2 | 4/4 | 5,377 | 2.00 | 2.85 |
| 2 | Library, static history | 2/2 | 4/4 | 5,377 | 1.82 | 2.70 |
| 2 | Library, no history | 2/2 | 4/4 | 5,377 | 2.15 | 3.11 |
| 2 | No library, cumulative history | 0/2 | 0/4 | 689 | 0.79 | 1.05 |
| 2 | No library, static history | 0/2 | 0/4 | 689 | 0.57 | 0.85 |
| 2 | No library, no history | 0/2 | 0/4 | 689 | 0.94 | 1.26 |
| 2 | Ordinary exposure | 0/2 | 0/4 | 689 | 0.94 | 1.37 |

The cumulative-history policy selected `text_literal_predicate` at generation
0, `double_conditional_rewrite` at generation 1, and
`single_conditional_rewrite` at generation 2. Static-history and no-history
policies selected `text_literal_predicate` throughout. Thus earlier outcomes
did change cumulative selection. They did not improve qualification or held-
out accuracy: all library arms matched at 2/2 qualified and 4/4 held out at
every generation. At generation 1 cumulative history used 5,575 candidate
evaluations versus 2,495 in each library control, with no accuracy gain. At
generation 2 all three library arms used 5,377 evaluations and had the same
accuracy. The no-library cumulative arm also changed strategy at generations
1 and 2, but failed both tasks in each generation, matching its static and
no-history controls.

This is evidence that a retained executable procedure library supported
acquisition and held-out execution on the later typed-sequence generations.
It is not evidence that cumulative outcomes improved acquisition: library
availability explains the observed success, while the cumulative-history
contrast shows no accuracy benefit and incurs greater search work at
generation 1. The pilot is small and does not establish durable or general
developmental learning.

### Grammar-certified target complexity

The frozen cohort's answer-free sequence-depth audit has digest
`sha256:3b36f0711cd8ee57343a511a1f60210e42e6a89c6b210c91d2b5d093bf13b610`
and six task certificates. Generation 0's two targets are both minimum depth
2; generation 1's two targets are both minimum depth 3; generation 2's two
targets are both minimum depth 4. For every target, the intended program fits
the visible examples, has the certified minimum depth, and is the unique
minimum-depth fitting candidate in the declared finite grammar. Each
certificate records four acquisition and two qualification probes; the two
held-out probes are excluded from the minimum-depth check, with
`heldout_answers_accessed: false` and `answer_values_recorded: false`.

This verifies genuine complexity under the declared grammar. It does not
establish global semantic minimality. Depth is fully confounded with
generation in this roster, so the observed cumulative-arm candidate counts
(736, 5,575, and 5,377) cannot identify a depth-cost curve or separate a depth
effect from experience and selected strategy. A cost-curve follow-up needs
fresh matched tasks at each certified depth within each generation, with
depth assignment/order randomized and full shared and task-attributed costs
reported separately.

The lifecycle recorded 219 process-cost receipts totaling 46.03 CPU seconds
and 67.45 wall seconds. Per-generation totals, including one shared process
not attributed to an arm, were 12.59 CPU / 19.23 wall seconds for generation
0, 9.06 / 13.19 for generation 1, and 9.64 / 13.74 for generation 2. Strategy
seed acquisition and closure used 12.13 CPU / 18.27 wall seconds. Shared
source verification/publication and cohort preparation used another 2.61 CPU
/ 3.03 wall seconds. The receipt references and totals match the checkpoint,
but the audit leaves `complete_process_costs_validated` false. These are
receipt-backed process measurements, not independently validated end-to-end
costs. Historical source acquisition cost is unavailable, and the initial
source-evidence staging copy is outside the lifecycle ledger. No complete
end-to-end acquisition-cost claim is supported.

The run used CPU-only model-free search (`gpu: false`, `model_inference:
false`). Always use a fresh run namespace for a changed protocol; do not
resume an incomplete namespace with changed implementation digests.
