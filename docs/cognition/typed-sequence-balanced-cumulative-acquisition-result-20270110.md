# Balanced typed-sequence cumulative-acquisition pilot

## Result

A three-generation CPU pilot compared seven matched acquisition conditions on
fresh typed-sequence tasks. Each generation contained six tasks, balanced at
two tasks per certified minimum candidate depth (2, 3, and 4). Each task was
evaluated under all seven conditions, for 18 unique target tasks and 126
condition-task exposures. The reference oracle independently scored held-out
outputs.

The retained procedure library was associated with higher qualification and
held-out accuracy in this task family. In every generation, all three library
conditions qualified 6/6 tasks and scored 12/12 held-out cases. The four
conditions without the retained library qualified 2/6 tasks and scored 4/12
held-out cases. This is a narrow result using a verified external archive of
16 procedure candidates; it does not establish that SentientOS acquired that
archive efficiently.

| Generation | Condition | Qualified | Held-out correct | Candidate evaluations |
| ---: | --- | ---: | ---: | ---: |
| 0 | No library, no history | 2/6 | 4/12 | 1,520 |
| 0 | Library, no history | 6/6 | 12/12 | 11,631 |
| 0 | No library, static history | 2/6 | 4/12 | 1,520 |
| 0 | Library, static history | 6/6 | 12/12 | 11,631 |
| 0 | No library, cumulative history | 2/6 | 4/12 | 1,520 |
| 0 | Library, cumulative history | 6/6 | 12/12 | 11,631 |
| 0 | Ordinary exposure | 2/6 | 4/12 | 1,520 |
| 1 | No library, no history | 2/6 | 4/12 | 1,520 |
| 1 | Library, no history | 6/6 | 12/12 | 10,449 |
| 1 | No library, static history | 2/6 | 4/12 | 1,520 |
| 1 | Library, static history | 6/6 | 12/12 | 10,449 |
| 1 | No library, cumulative history | 2/6 | 4/12 | 1,520 |
| 1 | Library, cumulative history | 6/6 | 12/12 | 11,073 |
| 1 | Ordinary exposure | 2/6 | 4/12 | 1,520 |
| 2 | No library, no history | 2/6 | 4/12 | 1,520 |
| 2 | Library, no history | 6/6 | 12/12 | 11,434 |
| 2 | No library, static history | 2/6 | 4/12 | 1,520 |
| 2 | Library, static history | 6/6 | 12/12 | 11,434 |
| 2 | No library, cumulative history | 2/6 | 4/12 | 1,520 |
| 2 | Library, cumulative history | 6/6 | 12/12 | 12,064 |
| 2 | Ordinary exposure | 2/6 | 4/12 | 1,520 |

The static and cumulative policies selected different strategies for all six
tasks in generations 1 and 2, both with and without the library. They selected
the same strategy for all six tasks in generation 0. Selection therefore
responded to earlier outcomes, but cumulative history did not improve
qualification or held-out accuracy over static history in this cohort. In the
library condition it also increased candidate evaluations by 624 in generation
1 and 630 in generation 2.

## Measured process costs

The process-cost receipts bound each acquisition arm and report summed child
wall time, which may exceed elapsed run time when child processes overlap.
Shared stage overhead is listed separately. Memory is the peak for each arm in
that generation.

| Gen. | Condition | Processes | CPU s | Child-wall s | Peak MiB |
| ---: | --- | ---: | ---: | ---: | ---: |
| 0 | No library, no history | 18 | 10.29 | 12.216 | 30.55 |
| 0 | Library, no history | 30 | 16.14 | 19.221 | 30.58 |
| 0 | No library, static history | 13 | 4.54 | 5.924 | 30.41 |
| 0 | Library, static history | 25 | 10.48 | 13.082 | 30.53 |
| 0 | No library, cumulative history | 13 | 4.48 | 5.774 | 30.52 |
| 0 | Library, cumulative history | 25 | 10.34 | 12.935 | 30.46 |
| 0 | Ordinary exposure | 18 | 10.34 | 12.068 | 30.57 |
| 1 | No library, no history | 18 | 10.20 | 12.018 | 30.61 |
| 1 | Library, no history | 30 | 16.08 | 19.226 | 30.65 |
| 1 | No library, static history | 13 | 4.53 | 5.874 | 30.51 |
| 1 | Library, static history | 25 | 10.23 | 12.838 | 30.66 |
| 1 | No library, cumulative history | 13 | 4.85 | 6.223 | 31.65 |
| 1 | Library, cumulative history | 25 | 10.81 | 13.232 | 31.70 |
| 1 | Ordinary exposure | 18 | 10.25 | 12.121 | 30.59 |
| 2 | No library, no history | 18 | 10.40 | 12.115 | 30.54 |
| 2 | Library, no history | 30 | 16.23 | 19.130 | 30.53 |
| 2 | No library, static history | 13 | 4.45 | 5.773 | 30.40 |
| 2 | Library, static history | 25 | 10.42 | 12.682 | 30.52 |
| 2 | No library, cumulative history | 13 | 6.44 | 7.681 | 32.58 |
| 2 | Library, cumulative history | 25 | 12.16 | 14.384 | 32.71 |
| 2 | Ordinary exposure | 18 | 10.26 | 11.912 | 30.53 |

| Generation | Shared processes | CPU s | Child-wall s | Peak MiB |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | 1.34 | 1.418 | 31.50 |
| 1 | 1 | 1.33 | 1.419 | 31.41 |
| 2 | 1 | 1.33 | 1.470 | 31.59 |

The complete audited run had 495 bound process receipts, 248.58 CPU seconds,
297.834 summed child-wall seconds, and a 32.71 MiB peak. The arm rows cover the
three target generations; the total also includes seed and preparation stages.
The external archive's original acquisition-process cost is unavailable, so
these totals are not the full cost of creating and using the library.

## Interpretation and next step

This pilot establishes that the retained archive can support reliable
qualification and execution on these balanced typed-sequence targets. It also
shows that earlier outcomes alter later strategy selection. It does not show
that cumulative history reduces acquisition cost, that the acquisition process
improved, or that the result transfers beyond this task family. The observed
library advantage is confounded with access to the retained archive, and its
historical acquisition cost is missing.

The next baseline should measure fresh source acquisition and target use under
the same cost ledger, retaining the per-generation depth balance and matched
static-versus-cumulative controls. Compare cost and success by depth, and
measure whether history harms any stratum before investigating automatic
abstraction discovery. This result alone does not justify expanding the
architecture.

The cohort, private keys, task-level packets, raw receipts, and machine paths
remain outside Git. The independent audit verified the frozen protocol and
cohort bindings, current implementation and scorer pins, close signatures,
depth balance, and process-receipt accounting. No GPU, CUDA, or model inference
was used.

Public-safe evidence bindings:

- Implementation commit: `962165cca2dda25a536ce572bb44085b5ed8a64d`
- Protocol digest: `sha256:39d6e2e854687b93bab911bee3703cf64377323bc54732473ca9f54054e3fd0a`
- Target cohort digest: `sha256:bebbe654489d02c569469d742a818e80059cb33763f2af5ba0e90b15c557ae59`
- Strategy-history seed digest: `sha256:522b7a1ee2be7f5ab0614862d1075265d6da3ad2c9a1dcdd8a5c03af528bf089`
