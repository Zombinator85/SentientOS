# Eight-task-per-generation procedure-history CPU pilot

## Result

This fresh-source CPU pilot expanded the earlier minimum cohort to eight target
tasks per generation, with target tiers at depths 1, 2, and 3 under the
declared `sentientos.text_candidate_grammar:tokens-v2`. All depth-2 and depth-3
targets passed the finite-grammar minimum-depth verifier. The pilot used the
seven matched conditions (no-history, static-history, and
cumulative-history with and without the procedure library, plus ordinary
exposure) and the separate primitive, retained-static, and
retained-cumulative procedure-history treatment. The implementation was pinned
at `0c788ad980d74c8644bc07d0f5bb73b0def0a9f0`.

Every condition qualified all 8 targets in every generation. Held-out scores
were identical across conditions: 64/64 at depth 1, then 32/64 at depth 2 and
32/64 at depth 3. The results do not show a competence difference between
history conditions. The later tiers' 50% held-out accuracy also means this
cohort does not support a broad claim of reliable transfer.

## What history changed

Independent comparison of the signed, matched close packets found:

| Generation | Cumulative vs. static: strategy changed | Cumulative vs. static: program changed | Static vs. no-history: strategy changed | Cumulative vs. no-history: strategy changed | Program changed vs. no-history |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0/8 | 0/8 | 0/8 | 0/8 | 0/8 |
| 1 | 0/8 | 0/8 | 0/8 | 0/8 | 0/8 |
| 2 | 0/8 | 0/8 | 8/8 | 8/8 | 0/8 |

Earlier cumulative outcomes did not change a strategy choice or selected
program relative to static history in any generation. In generation 2,
history changed the strategy choice relative to no-history on every task, but
all conditions still selected the same program. This distinguishes a change
in search policy from a change in acquired competence.

## Candidate work

Candidate-example executions were equal in the library and no-library settings
for each history condition. Ordinary exposure matched no-history candidate
work.

| Generation | No history | Static history | Cumulative history |
| ---: | ---: | ---: | ---: |
| 0 | 288 | 288 | 288 |
| 1 | 4,128 | 4,128 | 4,128 |
| 2 | 88,848 | 73,296 | 73,296 |
| Total | 93,264 | 77,712 | 77,712 |

Static and cumulative history each used 15,552 fewer candidate-example
executions than no-history across the three generations (16.7%). The reduction
occurred in generation 2. Cumulative history did not reduce work relative to
static history. The larger cohort therefore repeats the earlier distinction:
history changed the path relative to no-history, but additional accumulated
outcomes did not improve on the fixed seed history.

The separate procedure-history treatment also showed no search-work benefit
from retained procedures:

| Generation | Primitive | Retained static | Retained cumulative |
| ---: | ---: | ---: | ---: |
| 0 | 288 | 720 | 720 |
| 1 | 4,128 | 4,560 | 4,752 |
| 2 | 88,848 | 89,280 | 89,664 |
| Total | 93,264 | 94,560 | 95,136 |

All treatment arms qualified 8/8 tasks per generation and had the same
held-out scores as the primary conditions. The procedure archive advanced by
eight independently qualified procedures per generation, while retained
search used more candidate-example executions than primitive-only search.
Archive growth and strategy-history effects remain separate results.

## Recorded process costs

The condition rows below are target-arm process CPU totals, excluding the
shared source/seed setup, archive-material updates, and signed close
operations. They include the runner and policy process costs recorded for each
condition.

| Condition | CPU seconds, generations 0 / 1 / 2 | CPU total | Summed process wall seconds |
| --- | ---: | ---: | ---: |
| Library, no history | 69.15 / 69.17 / 70.30 | 208.62 | 358.216 |
| Library, static history | 67.52 / 67.29 / 68.51 | 203.32 | 349.432 |
| Library, cumulative history | 67.34 / 67.51 / 68.93 | 203.78 | 351.603 |
| No library, no history | 6.02 / 5.99 / 7.23 | 19.24 | 32.081 |
| No library, static history | 4.32 / 4.32 / 5.35 | 13.99 | 23.933 |
| No library, cumulative history | 4.33 / 4.53 / 5.91 | 14.77 | 25.949 |
| Ordinary exposure | 6.03 / 6.02 / 7.22 | 19.27 | 32.596 |

Cumulative history cost 0.46 more CPU seconds than static history with the
library and 0.78 more without it. Its candidate work was identical to static
history. These condition-level process measurements do not show a cumulative
history saving.

In the procedure-history treatment, target-arm CPU totals were 18.60 seconds
for primitive, 18.52 for retained-static, and 18.51 for retained-cumulative.
Archive-material updates cost another 1.19 CPU seconds across the three
generations. This narrow target-stage difference does not establish a
break-even point: the one-time source, seed, archive, and inventory setup was
shared by the conditions and was not allocated to each treatment arm.

Across all recorded lifecycle processes, the checkpoint-bound ledger totaled
919.370 CPU seconds and 1,470.870 summed process wall seconds over 5,128
processes, with a recorded peak memory of 53,121,024 bytes. The reconciled CPU
decomposition was 682.990 seconds in the seven primary target arms, 55.630 in
the three procedure-history target arms, 175.630 in shared setup, 1.190 in
archive-material updates, and 3.930 in generation close operations.

The shared setup can be separated by lifecycle stage:

| Shared stage | CPU seconds | Process-cost receipts |
| --- | ---: | ---: |
| Source roster preparation | 41.930 | 2 |
| Source acquisition and independent close | 17.260 | 91 |
| Source archive publication | 0.490 | 2 |
| Strategy-seed acquisition and close | 17.390 | 91 |
| Matched target roster preparation | 98.560 | 1 |
| Total shared setup | 175.630 | 187 |

Source roster preparation, source acquisition/close, and archive publication
therefore account for 59.680 CPU seconds before later target use. The current
supervisor charges that source/archive work to one shared setup stage; it does
not produce a matched, arm-specific source-acquisition ledger for retained
versus no-retention conditions. The target-arm and lifecycle totals above are
still useful measured costs, but they do not establish the all-in break-even
point for acquired procedures.

The receipt audit matched all 5,128 runtime-observed calls to checkpoint-bound
receipts: zero missing receipts, zero unbound extras, zero digest mismatches,
and totals matching the checkpoint. The reducer's
`complete_process_costs_validated` field remains false. Accordingly, these
are recorded process-cost totals with successful receipt reconciliation; this
report does not claim that every lifecycle cost dimension or per-arm source
cost allocation is validated. The shared setup prevents this run from
establishing the all-in break-even point for acquired procedures.

## Evidence and limits

The custodian and oracle ran under the existing OS-separated workflow. The
source close, strategy-seed close, three primary generation closes, and three
procedure-history generation closes were independently signature-verified
against the frozen protocol (8/8). The run records no answer disclosure,
authority, GPU use, or model inference. No task text, program, answer, key,
raw receipt, or machine-specific path is included here.

This is one 24-target-per-condition stream in one finite text-procedure task
family. It confirms history-guided strategy selection relative to no-history
in the deepest tier, but not cumulative improvement over static history,
better held-out performance, retained-procedure search savings, or
cost-effective amortization. The next break-even test must bind source
acquisition costs to the conditions that rely on retained procedures and
compare them with matched no-retention source acquisition. This result does
not establish durable learning or recursive improvement.

Public evidence bindings:

- Implementation pin: `0c788ad980d74c8644bc07d0f5bb73b0def0a9f0`
- Protocol: `sha256:5aa8e583b860571918a56e5fde36eec0d811ea88099735d2e9e8892697602656`
- Source close: `sha256:b4ab26f687a2dac249a4ab22272a66bb71abb98724e19f50f02c3b063fc66fd0`
- Strategy-seed close: `sha256:5cd686a6f1bc829993cdc838ad690ae057d2e32e11809a1d74cd216a74e4ffd9`
- Pre-reduction cost-audit checkpoint: `sha256:b5907035f7f21544be5940e76a5c4ca6a81ffad9fc225cf673b08b60e4d14398`
- Final checkpoint: `sha256:ab42dec311b3cda9329253845cd28b5bb63fa4ca8ee0a4657d9d3ac80211ab8d`
- Process-cost receipt audit: `sha256:4097de930842fba098e27f9bc99029b6cd2c25e10530018ef677a723ac77a843`
- Primary generation closes: `sha256:0d46dedb946604cf1f4c06ac0084a96ca106fc3ce7782b6267cb578c79759e3d`, `sha256:d7f62e186d102ab15eb2a2db8d38773e14ec32290eb4b203fd1d80d197d9b32b`, `sha256:7fc64d2dfe74df952916dde872bee6c60927ebcbb8adc55458f49b52280f79dd`
- Procedure-history closes: `sha256:4a287c1b3166893932a88669b6e5fbf2ceaf8be7c0b4cf6d2fdcf270e10340c0`, `sha256:0b11e3c2c77dcdc4c825376bd5b294690ecc9966d8a313fe856ee89ed0a462f1`, `sha256:01638b05a01b33a30fbbb2b56f18c552e3e615a8cf8affa17da9d1d4fdcb5854`

No GPU, CUDA, or model inference was used.
