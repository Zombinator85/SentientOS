# Owner-verified inventory of the 64-record cognition history

## Result

A read-only CPU inventory reopened all 64 durable records in the retained
cognition history for cycle `rootless-cognition-cycle-5e350fd54a40e08b3642`.
Every inspected record passed owner revalidation; the audit wrote no inventory
artifact and emitted only counts and digests.

| Task family | Candidate facts | Induced candidates | Distinct source tasks | Distinct rules | Registry matches / conflicts | Context-bound candidates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `integer_affine_prediction` | 0 | 0 | 0 | 0 | n/a | 0 |
| `rootless_integer_affine_transfer_low_range_v6` | 12 | 10 | 10 | 1 | 10 / 0 | 0 |
| `rootless_integer_affine_transfer_wide_range_v7` | 21 | 7 | 7 | 1 | 7 / 0 | 0 |
| `rootless_integer_affine_transfer_novel_range_v8` | 2 | 0 | 0 | 0 | 0 / 0 | 0 |

The v6 and v7 candidates share rule digest
`sha256:d63da368adda2182265232e3955628452c6c91288b0fad305a3a29b7056f4f7b`.
The v6 inventory had two additional candidate facts withheld for insufficient
positive support; the v7 inventory had fourteen. No record failed revalidation.
Context metadata was absent from all induced candidates in this cycle, so these
records cannot establish context-conditioned applicability under the newer
recurrence-context design. Every induced v6/v7 rule also matched the separate
registered fixed-family mapping; no registry conflicts were found. This
cross-check guards against a score-supported candidate contradicting the
family's fixed contract, but does not authenticate the task evaluator.

## Scope and custody

The private workspace was
`/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl`.
The history root was
`sentientos-data/rootless-experimental/developmental-cognition-cycles/rootless-cognition-cycle-5e350fd54a40e08b3642/resident-cognition/history`;
the cycle index was its parent `developmental-cognition-cycles` directory.
The index contained 225 source-run directories. The inventory used
`HistorySupportEvidenceOwner` and reloaded records and source runs through
their owners. It read no answer keys and performed no model inference. The
induced candidates necessarily used owner-projected support internally, but no
support values or model outputs were emitted or retained in the inventory.
It created no authority or resident integration. Exact answer-free inventory
digests:

- Generic family: `sha256:a83c6e135f233b19c02eb67beee41c07e6da44819e9944185d0b624638d81f7e`.
- v6 family: `sha256:6da8d707ab8e183fd757372155c85f16c3a7611c1fdec0f28a667f00a23ea886`.
- v7 family: `sha256:9e7ed01f03ae8daed0ff9a3a2a4a2c3cb105667ace10f99563b740ddbde3aef8`.
- v8 family: `sha256:41e298b52baac908a4d0ea08555f06ef3640862ec04646d96c48ec2f6b928e61`.

The implementation digest was
`sha256:bcd5fd9905b6cb0da8d50864e3037f7b846f0f6adf9aded748bb7c5603699c2f`.
The generated inventories were stdout-only and were not retained as source
evidence.

## Crosswalk to the cited affine replay

The replay artifact
`cognition-goal-20261129-v2/.../affine_transfer_replay_v2.json` (SHA-256
`7a861340a41407a2365e0163c122739de6479aa4dc3e8b9daf6af21e87d09e9d`)
names four retrieved and three delivered record IDs. The crosswalk reopened
all four IDs from the owner store, reverified their record digests and
writeback receipts, and reprojected the three delivered records through their
canonical score owners. Two delivered records yielded unique v6 affine
candidates, both matching the registered mapping. The third yielded one v7
fact that was withheld for insufficient positive support. None carried a
recurrence-context binding.

This establishes that the cited replay's record IDs correspond to durable,
owner-verified source records with relevant score evidence. The crosswalk did
not independently reverify the replay's model invocation receipts or answer
vectors; it does not replace the full replay verifier or upgrade the replay
summary into a behavioral result. The reproducible read-only crosswalk is
`work/audit_affine_replay_source_crosswalk.py`, SHA-256
`aae61c2217ac34c80bfcd4c826a6ab7b3419c9a9d4f16d3a626980f7daadb4ea`.

## Development consequence

This cycle contains repeated evidence for one fixed affine rule, not a
multi-rule applicability bank. It supports owner-verified descriptive
experience for that registered family, but not cross-rule generalization or
context-based selection. Further behavior claims require a fresh target and
independent scoring; the current inventory is not a model-behavior result.
