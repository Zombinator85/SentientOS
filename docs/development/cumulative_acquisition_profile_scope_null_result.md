# Cumulative acquisition profile-scope pilot: null result

**Status:** completed three-generation CPU pilot with fresh source acquisition
and independently scored target tasks. Cumulative history increased search
work in later generations, but did not change the final candidate programs or
held-out results in this shallow cohort.

## Protocol and evidence audit

The frozen protocol used eight fresh text-procedure target tasks per
generation. All tasks were depth 1 in generations 0, 1, and 2. It compared a
primitive arm with retained static-history and retained cumulative-history
arms, with a 4,096 candidate-evaluation cap per attempt. The source and seed
were acquired in the recorded lifecycle. The protocol digest reproduces from
the archived implementation snapshot and the frozen depth schedule.

The independent source and seed close signatures, three generation-close
signatures, and all 72 qualification and 72 held-out score attestations
verified. The receipts report no answer values recorded or revealed. A
read-only checkpoint audit validated all 5,164 process-cost receipts with no
missing, extra, or legacy-unbound records and totals matching the checkpoint.
The 144 treatment-runner responses used for candidate-work counts matched
their checkpoint-bound response digests.

Private task rosters, answer material, signing keys, raw response packets, and
machine paths remain outside this report.

## Scores and candidate work

Each cell shows qualified tasks, held-out correctness, candidate evaluations,
and candidate-example evaluations. All three arms qualified every task before
held-out scoring.

| Generation | Arm | Qualified | Held-out | Candidate evaluations | Candidate-example evaluations |
| ---: | --- | ---: | ---: | ---: | ---: |
| 0 | Primitive | 8/8 | 64/64 | 96 | 288 |
| 0 | Retained static history | 8/8 | 64/64 | 240 | 720 |
| 0 | Retained cumulative history | 8/8 | 64/64 | 240 | 720 |
| 1 | Primitive | 8/8 | 64/64 | 96 | 288 |
| 1 | Retained static history | 8/8 | 64/64 | 240 | 720 |
| 1 | Retained cumulative history | 8/8 | 64/64 | 304 | 912 |
| 2 | Primitive | 8/8 | 64/64 | 96 | 288 |
| 2 | Retained static history | 8/8 | 64/64 | 240 | 720 |
| 2 | Retained cumulative history | 8/8 | 64/64 | 368 | 1,104 |

For every matched task in every generation, the signed static-history and
cumulative-history score packets contain the same final candidate-program
digest. The cumulative arm therefore showed no final-procedure or held-out
advantage here. Its search work exceeded static history by 64 candidate
evaluations in generation 1 and 128 in generation 2.

## Child-process costs

Each arm-by-generation row includes 24 checkpoint-bound child processes for
that treatment stage. CPU is summed child-process CPU time. Wall is summed
child-process wall time, not end-to-end elapsed time.

| Generation | Primitive CPU / wall (s) | Static CPU / wall (s) | Cumulative CPU / wall (s) |
| ---: | ---: | ---: | ---: |
| 0 | 3.770 / 4.352 | 3.670 / 4.301 | 3.770 / 4.050 |
| 1 | 3.720 / 4.408 | 3.750 / 4.210 | 3.690 / 4.256 |
| 2 | 3.750 / 4.264 | 3.750 / 4.061 | 3.730 / 4.012 |

The full recorded lifecycle, including fresh source acquisition, seed, target
arms, independent scoring, and closes, used 5,164 child-process receipts,
843.360 CPU seconds, 949.991 summed child wall seconds, and 36.1 MiB peak
recorded memory. The wall total does not include unmeasured host orchestration
delay.

## Interpretation

This is a null result for cumulative acquisition benefit on eight depth-1
tasks per generation. Prior outcomes did not change the final candidate
program digest or held-out accuracy, while cumulative history increased
candidate-search work in later generations. It does not establish transfer to
more complex compositions, broader task profiles, or improvement of the
learning process. The next useful test keeps the grammar fixed and uses fresh
depth-2/3 tasks with exact eligible pair-history coverage and matched static,
cumulative, and withheld controls.

No GPU, CUDA, or model inference was used.
