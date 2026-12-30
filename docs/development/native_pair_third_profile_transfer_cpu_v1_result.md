# Native pair third-profile transfer cycle: independent audit

**Status:** completed CPU-only cycle audited from saved signed receipts. The
frozen cohort was not rerun or modified. This is bounded cross-profile
procedural transfer and selection evidence, not evidence of general or
resident learning.

## Design and custody

The cycle used a fixed two-pair procedure inventory and a new target profile
(C) over three generations. It compared cumulative history initialized with
28 outcomes from profiles A and B, static history initialized with 12
profile-A outcomes, and a history-withheld control. The signed audit reports
complete exact pair-revision coverage for both history banks. Four matched
tasks per arm were scored in each generation. Qualification and held-out
scoring remained separate. No model inference, CUDA, or GPU was used.

The cumulative and static arms intentionally started with different
histories. Their generation-zero difference therefore measures transfer from
the earlier A+B history relative to A-only history. It cannot be attributed
to new profile-C outcomes. Each generation added four profile-C outcomes to
the cumulative history, but those outcomes did not change the selected pair
in later generations.

The frozen reducer stopped at a generation-zero equality assertion between
the cumulative and static arms. That assertion did not match the protocol's
intentionally different starting histories. The independent auditor reports
results from the saved per-arm score receipts without changing the frozen
reducer or protocol. Its answer-free summary and cost ledgers are signed;
their detached signatures and canonical digests were verified.

## Scored results

All arms qualified 4/4 tasks in every generation and scored 16/16 held-out
items per generation. Across all three generations, each arm qualified 12/12
and scored 48/48. There was no accuracy separation in this cohort.

| Generation | Arm | Target pair selected | Fallback tasks | Pair evaluations | Candidate-example evaluations | History records scanned |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 0 | Cumulative history | 4/4 | 0/4 | 8 | 32 | 112 |
| 0 | Static history | 0/4 | 4/4 | 24 | 64 | 48 |
| 0 | History withheld | 0/4 | 0/4 | 16 | 64 | 0 |
| 1 | Cumulative history | 4/4 | 0/4 | 8 | 32 | 128 |
| 1 | Static history | 0/4 | 4/4 | 24 | 64 | 48 |
| 1 | History withheld | 0/4 | 0/4 | 16 | 64 | 0 |
| 2 | Cumulative history | 4/4 | 0/4 | 8 | 32 | 144 |
| 2 | Static history | 0/4 | 4/4 | 24 | 64 | 48 |
| 2 | History withheld | 0/4 | 0/4 | 16 | 64 | 0 |

Cumulative history used half as many candidate-example evaluations as either
control in each generation. Its inherited A+B history selected the target
pair in all 12 tasks; A-only static history and history withheld selected it
in none. The profile-C outcomes did not alter cumulative selection. These
results show transfer from an existing cross-profile history bank to one new
profile, but not that the new profile's experience improved later acquisition.

## Accounted lifecycle cost

| Arm | CPU seconds | Wall seconds |
| --- | ---: | ---: |
| Cumulative history | 9.961 | 8.090 |
| Static history | 6.798 | 5.412 |
| History withheld | 4.764 | 3.710 |

The audited scope includes source-history origin or prior cumulative-arm
lifecycle, target-profile history rebind or empty-history setup, roster
generation, isolated execution, scoring, history extension, and orchestration.
Primitive authoring cost is omitted, so these are not full-lifetime totals.
The cumulative arm also carries more inherited history and its origin
lifecycle; these totals do not isolate the marginal cost of adding profile-C
outcomes. Despite fewer candidate evaluations, cumulative history had the
highest accounted CPU and wall time. This pilot does not show a lifecycle
efficiency gain.

The signed summary records 28 cumulative A+B records, 12 A-only records, two
eligible pair strategies, and exact pair-history coverage. Public artifacts
are available in the [evidence directory](evidence/native_pair_third_profile_transfer_cpu_v1_audit.json).
The audit summary digest is
`sha256:6dd7e207aeca6f004dfd462735f60f07937c7b7f4b4fc12ce652accf61235a5e`.
The signed history-origin and rebind/setup cost records are included alongside
the summary. Task inputs, answer keys, raw responses, and machine-specific
paths are not published.

## Limits and next experiment

This is one two-pair library, one new target profile, and four tasks per arm
per generation. Every arm reached perfect held-out accuracy, and the selected
pair never changed after profile-C outcomes accumulated. The result therefore
does not establish that local outcomes caused adaptation, improved
qualification, reduced lifecycle cost, or generalized across libraries.

A useful next test should retain the qualified pair library and matched
controls while choosing a fresh profile and precommitting enough tasks for
new outcome history to plausibly change the selected pair. Measure source-bank
origin, profile rebind, search, fallback, and lifecycle costs separately.
Keep history-withheld exhaustive search and independent qualification and
held-out scoring, and count no-switch or negative-transfer outcomes as valid
results.
