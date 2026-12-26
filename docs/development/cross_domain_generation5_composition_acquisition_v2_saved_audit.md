# Gen 5 cross-domain composition acquisition: saved audit

## Scope and status

This note records an existing CPU-only Gen 5 composition cohort from its
saved independent audit. The cohort was not rerun or modified for this report.
The audit's exact runner source was not recovered in the checked local source
snapshots, so this is a digest-bound report of saved evidence, not a fresh
source-bound reproduction. The audit's target roster digest differs from the
earlier 400-target composition cohort, but no cross-cohort overlap proof was
recovered; do not count it as an independent replication.

## Saved independently audited results

| Arm | Targets exact | Held-out exact | Candidate-example evaluations |
| --- | ---: | ---: | ---: |
| Retained procedures | 400/400 | 2,400/2,400 | 3,200,000 |
| No-history composition search | 400/400 | 2,400/2,400 | 25,920,000 |
| Matched sham archive | 0/400; 400 abstentions | 0/2,400 | 9,600,000 |

The saved audit reports 22,720,000 fewer target candidate-example evaluations
for retained procedures than no-history, an 8.1:1 ratio. It verified 1,600
attempt receipts and reports reproducing 43 interim selected candidates. The
audit explicitly says these target-search counts do not price prior source
acquisition, archive qualification, or construction of the finite no-history
grammar. It marks lifecycle cost advantage and learning as unestablished.

## Evidence bindings

The protocol, freeze, and run-receipt hashes were recomputed and matched the
audit's bindings. The interim selection audit, pre-run custody audit, and live
custody observation digests also matched their saved files. The independent
audit file hash below was computed for this public report. Public-safe
bindings:

- Protocol: `sha256:32377ff45f60f857c062afa046995705a7f49820bbbc6eabecf318ffb9170c36`
- Freeze: `sha256:ac3399202b8fb4168ff670f87d2e74865c9b3a4dc84975ca10b3eece04228cc5`
- Run receipt: `sha256:bd32e8b4203dc504e2f23e3491fcb66ae38356cd09bf38979a0d1048afcf7658`
- Independent audit file: `sha256:7e10adcf0025f322867129514515e17c17f487cc4b813729fe18c5bc94841c1d`
- Interim selection audit: `sha256:627b144359ce38a0c02196be344f6939a4d7275c1c1ddeeb09671f4cf9283e1a`
- Pre-run custody audit: `sha256:9d8d20494bf81b3147699a737f3c05be90892a5717a4f810afa2c554f7de1cdd`
- Live custody observation: `sha256:0127d24c6336ab2680796830608bef145d081cc47b44b88af965cd5d719ac7b7`

The pinned runner/coordinator digest is
`sha256:bd5e995d47c5eac20986175c939024ff695a12042f72beb2386456053b678bb4`.
No matching source file was found in current `main`, the checked cross-domain
and acquisition worktrees, or the enumerated WSL experiment state. Accordingly,
the saved audit's findings must not be described as freshly reproduced.

Private keys, task-level answers, raw attempt receipts, and frozen cohort files
remain outside Git. No model inference, CUDA, or GPU execution was used.
