# Native pair-history correction on a fresh target profile: CPU follow-up

**Status:** completed three-generation, independently scored CPU follow-up. It reuses the previously qualified two-pair source bank and tests a second fresh target profile. It is a controlled negative-transfer challenge, not a broad sample of profiles or a new source-bank replication.

## Frozen design and custody audit

The target profile uses a new text vocabulary and a distinct profile digest. The custodian froze the protocol before generating the target roster. The roster contains four matched tasks per arm in each of three generations, with 96 fresh inputs. The answer-free overlap audit excluded 838 prior public inputs. Each worker ran inside the existing rootless chroot boundary; the disposable preflight confirmed that private answer and signing-key paths, the home directory, and GPU devices were absent from the worker.

The study reused the signed 12-record source bank from the earlier native pair cycle, with six records per ordered pair. Its source profile differs from this target profile. The target strategy was frozen to oppose the source bank's preferred strategy, making generation 0 a deliberate negative-transfer test. Source attempts were not rerun.

A later provenance audit verified all 39 stored detached signatures, recomputed the protocol, freeze, roster, and summary digests, and checked all 50 protocol-pinned files against the exact pinned implementation commit and frozen cohort snapshot. The pinned commit itself is not an ancestor of current `main`; its parent is. Of the 50 pins, 49 match current `main` byte-for-byte. The remaining file, `work/history_guided_bounded_composition.py`, differs only by a later addition allowing `boolean` output types; this cohort's output type is `sequence_text`. The earlier statement that the pinned implementation commit itself is in current `main` was imprecise. The sealed answer key's file digest matched the signed roster and its permissions were owner-only. No answer values or task inputs are included in the signed public summary.

Public evidence bindings:

- Protocol: `sha256:8ab5154893b61e3cc370a4e427b6c40d3b09ca6af0c8567cc462693d6d4407bb`
- Roster: `sha256:e343b3e346694f425483f17890af26425c9076036f29d9fe3e48e2bbdb6f2d89`
- Target pair inventory: `sha256:e2f81b05a21a2ab4bae25d8feaa3a1b3ddea8cc32a792f78ac0aa9494c3d0eb1`
- Source profile: `sha256:9c0f82bd59903a239dd236545e04ebc77a0a2cdfb223c8f860f5f5a375f5b647`
- Target profile: `sha256:c89d74999b73ac4ed2bda70d478353aff7eb6340c9718962643d5f70269f720e`
- Public cycle summary: `sha256:69708ae53b984f39f82158ea18bb3276f67d14ead3886815cf32e33c5ee5da7c`
- Pinned implementation commit: `3eab2472c42fef6111df67f257fa14771b70a17c`

The signed summary and its detached signature are preserved in [the signed summary](evidence/native_pair_cross_profile_fresh_target_cpu_v5_summary.json). The signing key is the same public custodian key already recorded for the preceding cycle ([public key](evidence/native_pair_cross_profile_correction_cpu_v4_summary.pub)). This audit validates saved receipts and bindings; it does not rerun the cohort or independently reproduce the scorer.

No GPU, CUDA, or model inference was used.

## Results

Every arm qualified all four tasks and scored 16/16 held-out items in every generation. The table gives ordered-pair evaluations, candidate-example evaluations, and support-probe example evaluations.

| Generation | Arm | Pair evaluations | Candidate examples | Support-probe examples |
| --- | --- | ---: | ---: | ---: |
| 0 | Cumulative history | 24 | 64 | 8 |
| 0 | Static history | 24 | 64 | 8 |
| 0 | History withheld | 16 | 64 | 0 |
| 1 | Cumulative history | 8 | 32 | 8 |
| 1 | Static history | 24 | 64 | 8 |
| 1 | History withheld | 16 | 64 | 0 |
| 2 | Cumulative history | 8 | 32 | 8 |
| 2 | Static history | 24 | 64 | 8 |
| 2 | History withheld | 16 | 64 | 0 |

In generation 0, cumulative and static history each selected off-target on all four tasks and invoked fallback on all four. History withheld searched without fallback. Fallback recovered the history arms' negative transfer; all three arms reached identical qualification and held-out scores.

Cumulative history then appended only its own scored target outcomes. In generations 1 and 2, it selected the target strategy on all four tasks and did not fall back. Static history selected the target on none and fell back on all four. Cumulative and static selection differed on every matched task in both generations. The history-withheld arm also reached the same final scores through exhaustive search.

The later-generation search counts were 32 candidate evaluations plus eight support-probe evaluations for cumulative history, 64 plus eight for static history, and 64 plus none for history withheld. This is a repeated selector-work reduction after cumulative correction. Held-out competence did not differ in this small cohort.

## Accounted cycle costs

Values are seconds of accounted CPU time / wall time from the signed summary.

| Generation | Cumulative history | Static history | History withheld |
| --- | ---: | ---: | ---: |
| 0 | 1.953 / 1.673 | 1.946 / 1.658 | 2.016 / 1.716 |
| 1 | 1.260 / 1.085 | 1.324 / 1.124 | 1.246 / 1.060 |
| 2 | 1.253 / 1.082 | 1.254 / 1.070 | 1.247 / 1.064 |
| **Total** | **4.466 / 3.840** | **4.523 / 3.853** | **4.509 / 3.840** |

These are small descriptive differences, not evidence of a reliable end-to-end efficiency gain. The summary declines a full-lifetime-cost claim because primitive procedure authoring is unavailable. The reused source-bank origin cost is the prior cohort's generation-zero cumulative-arm lifecycle allocation, not a bank-only marginal cost; target-profile rebind cost is measured separately.

## Interpretation

This second target profile reproduces the narrow correction pattern with fresh, disjoint tasks: source history initially transfers negatively, fallback recovers the tasks, and cumulative target outcomes change later strategy selection. The result strengthens evidence that native history-guided selection can adapt across these two target profiles under the fixed pair inventory. It does not show higher competence, independent source-bank replication, full-lifecycle savings, general transfer, or improvement of the acquisition process itself.

The next comparison should preserve the same typed pair mechanism and controls while isolating source-bank marginal creation cost. It should retain the deliberately opposing source/target schedule and report transfer selection, fallback recovery, candidate work, and full accounted costs separately.
