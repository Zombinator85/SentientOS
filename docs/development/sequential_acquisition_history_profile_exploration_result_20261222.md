# Sequential acquisition history: family-bound exploration result

## Scope

This CPU-only study tested whether acquisition-strategy outcomes gathered
within a text/sequence profile changed later strategy selection over three
fresh generations. The study compared a fixed no-history fallback, a static
seed-history bank, and a cumulative-history arm that appended verified
outcomes from earlier generations. The procedure archive and search
implementations were held fixed. No model inference, CUDA, GPU execution, or
resident-memory writeback was used.

This is a bounded deterministic search study. It does not test model learning,
general cognition, or transfer to unrelated task domains.

## Results

Each arm qualified 54 of 54 target tasks and scored all 648 of 648 held-out
outputs correctly. Static and cumulative history chose the indexed search
strategy for all 54 tasks. Their strategy choices matched on every task, so
the 60 outcomes appended by the cumulative arm did not change a decision or
improve held-out accuracy over the static seed bank.

| Arm | Pair evaluations | Candidate-example evaluations | Feedback labels | Search + selector time |
| --- | ---: | ---: | ---: | ---: |
| No-history legacy | 73,602 | 41,814 | 216 | 19.23 s |
| Static seed history | 52,358 | 51,106 | 264 | 16.42 s |
| Cumulative history | 60,536 | 55,752 | 288 | 18.48 s |

The cumulative arm used 13,066 fewer pair evaluations and about 0.75 seconds
less search-plus-selector time than no history, while using 13,938 more
candidate-example evaluations and 72 more feedback labels. Compared with
static seed history, cumulative history used more work on every listed axis:
8,178 more pair evaluations, 4,646 more candidate-example evaluations, 24
more feedback labels, and about 2.06 seconds more search-plus-selector time.

The result supports a narrow benefit from the initial seed history for pair
search and elapsed time on this fixed archive. It finds no incremental benefit
from accumulating later outcomes under the tested strategy selector. It does
not establish lower total lifecycle cost: task preparation, independent
scoring, storage, and audit time were not included in these measurements.

## Audit and evidence limits

The saved post-score audit reports 15 of 15 implementation pins matched, an
exact materialized input-roster digest for 1,008 inputs, and zero input
overlap with eight prior cohorts. It reports that the held-out key was opened
after the runs to check input overlap and aggregate outcomes; it recorded no
answer values. The audit and final score file hashes below were rechecked
against the saved files, and the protocol and freeze self-digests and their
bindings to the audit were recomputed.

The exact source files for two pinned implementation paths are not present in
the current local source tree, which reproduces 13 of the 15 file hashes.
The frozen audit reports that all pins matched at audit time, but the exact
source checkout is not currently available for an independent rerun. This
report therefore records the saved audited result without claiming fresh
reproduction.

Public-safe evidence bindings:

- Protocol digest: `sha256:d015ee14bb46dbc7284c6ac92be962cb77468a7254f1001f799a1251abdf4022`
- Freeze digest: `sha256:4f57ee18be9b6af1132c2fe5835bc02cfe835d24499538e1ac0989f6eb6a2360`
- Independent audit file SHA-256: `0b8c2609fe38b56e9191dd589a2989a6e7142ce5a4b6b8bae234ef1580e16fa5`
- Independent audit semantic digest: `sha256:f43530747d213af9671b00601e0f91a52f50a924284dc3ef70933ddc97626347`
- Final score file SHA-256: `94c1f5a6ab014ec037cd654a2f1691672a3b5807373aea3d5b1160da4d908f55`

Private keys, sealed answers, raw receipts, and task-level records remain
outside Git. No cohort was rerun or modified for this report.
