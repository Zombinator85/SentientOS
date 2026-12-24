# Qualified procedure source selection across recurrence contexts

## Scope

This CPU-only study tested whether independently scored transfer outcomes
could help choose among eight already-qualified procedures for eight fresh
recurrence contexts in a deterministic text DSL. Each target behavior appeared
once. The history arm ranked the eight source procedures from retained
candidate-transfer records. The control saw the same source archive and
acquisition evidence but selected the first procedure in frozen archive
order.

The history-target, source-transfer, and fresh-evaluation input rosters were
pairwise disjoint. Both arms used the same code to copy the selected procedure
into a fresh context, apply support labels, qualify it, and score held-out
inputs. No model inference, CUDA, GPU execution, or resident-memory writeback
was used.

## Results

| Arm | Target-matching source selected | Qualified targets | Held-out outputs correct |
| --- | ---: | ---: | ---: |
| History-selected source | 8/8 | 8/8 | 64/64 |
| Frozen archive-order control | 1/8 | 1/8 | 47/64 |

The independent audit reports that its reference interpreter matched all 512
history candidate predictions and all 256 evaluation predictions. It found no
input overlap between the history-target, transfer, and evaluation sets. The
history arm paid 512 candidate-transfer feedback labels to create its records
and rechecked 64 transfer receipts, 64 source qualifications, 64 source
acquisition records, and eight disjointness proofs. The control used no
candidate-transfer labels and performed none of those history checks. Both
arms shared the source archive's 24 acquisition-feedback labels and 16
qualification examples. Each arm used 32 evaluation support labels, 32
qualification examples, and 64 held-out examples.

This supports a narrow finding that retained, independently scored procedure
transfer outcomes improved source selection and held-out performance in these
fresh recurrence contexts. It does not establish autonomous source discovery,
new procedure acquisition, cumulative learning across generations, or lower
total cost. The task family is small and synthetic, and wall-clock cost was
not measured.

## Audit and evidence limits

The saved audit reports zero interpreter mismatches in both history and
evaluation scoring, 64 candidate-specific transfer receipts, eight unique
transfer winners, and no source-attempt reruns. Protocol and freeze
self-digests and their bindings to the saved audit were recomputed. The
saved run-receipt and score-file hashes match the audit.

The freeze contains seven implementation-file digests. Six match files in
the current local source tree; the exact source for
`sentientos/experimental_procedural_skill_archive.py` was not recovered. The
audit verifies the saved scoring records, but the exact implementation
checkout is not available for a fresh independent rerun. This report records
the saved audited result with that provenance limit.

Public-safe evidence bindings:

- Protocol digest: `sha256:143c0e7f88edf56692738b1329b83e3b6226b074830a19206732cc31d8556c3e`
- Freeze digest: `sha256:30d8d4c1611a38d82134300a9de4af3e6013e3a43b8750fe89571e4d6282676f`
- Independent audit file SHA-256: `7f7f85edf61576febf5141df32c531ce203a7f1ced4226f110da49955a704291`
- Independent audit semantic digest: `sha256:cef7518517ab56db73008c147a52b9b1aaede38ddd2d35d526ec2dafeb4df70c`
- History score SHA-256: `6330f2219c0c83bdf6a430524b69fec74a15e3ec13303974280027f8a2dffcf3`
- Evaluation score SHA-256: `cb9e87a99376b158f052ac67cccb21be68c7fe40774f530365403cf43c23693b`

Private keys, sealed answers, raw receipts, and task-level records remain
outside Git. No cohort was rerun or modified for this report.
