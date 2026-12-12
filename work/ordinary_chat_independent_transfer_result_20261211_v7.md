# Ordinary chat independent transfer V7 result — 2026-12-11

## Result

The frozen 24-call cohort did **not** show a positive transfer effect for the
score-derived rule on its scheduled task set.
Across the 54 probes in each arm, the derived-rule arm had 0 correct, 33 wrong,
and 21 abstentions. The same-width sham-rule arm had 7 correct, 28 wrong, and
19 abstentions. Raw history had 0 correct, 27 wrong, and 27 abstentions; empty
history had 0 correct, 38 wrong, and 16 abstentions. There were no invalid or
missing outputs.

The preregistered descriptive criterion required the derived rule to beat the
sham rule on at least two of three task instances in both session blocks. It
was met in neither block: no task instance favored the derived-rule arm over
the sham. This is a failed replication of the proposed transfer effect, not a
statistical significance result. Provenance qualifications below prevent
interpreting it as a definitive test of authenticated retained experience.
The 7 sham-rule answers were concentrated in one task/session; they do not
establish that the sham is useful.

## Custody and limits

The scorer validated all 24 scheduled calls against their governed receipts;
all outputs matched their receipts, and none was truncated. The score reports
`learning_established: false`. This was a synthetic, three-task comparison
with nine probes per call. It does not establish resident retrieval,
cross-memory generalization, cumulative learning, or a general advantage for
any treatment. The observed gap between the derived and sham prompts is a
reason to inspect rule application and task calibration before spending another
large inference cohort.

Private prompts, answer keys, raw outputs, per-probe vectors, and receipt files
remain in restricted local custody and are not copied into this report. This
research report must not be ingested as resident developmental history; future
held-out probes must be sampled against the exposed run inventory. The private
score artifact's SHA-256 is
`63afe00687bd945fb6090d0de8be2612772b7123b0d65cd0933a5982d6d86343`; its
frozen plan digest is
`sha256:8824e0f2278791e276d335e55904666f4be2ab827bca984c16602dab845fd2eb`.

### Exposure inventory qualification

A read-only audit on 2026-12-12 reproduced the bundle and plan digests, checked all listed source-file fingerprints, reconstructed the declared prior-input set, and reproduced the zero-overlap calculation for the 54 unique target inputs. The preflight itself labels the inventory `caller_supplied_with_source_manifest_not_independently_authenticated`. The audit verified the declared sources but did not independently enumerate every possible source artifact, so the cohort's novelty is not confirmed. Treat this as a failed comparison on its frozen task set, not a verified held-out transfer result. The private audit receipt remains local.

### Support and model provenance qualification

A second read-only recheck reproduced the source-claim payload digest
`sha256:fac90fe056a7703fae63e52c591082075475cf4c3f75a592e20c2b2265babb95`
from the v22 preflight. Its receipt explicitly says this reproduction does not
authenticate the source run or grant authority: two dependencies differed
from the frozen source capture, and the reproduction checkout was dirty. The
preflight labels the capture attestation
`caller_supplied_not_owner_authenticated` and the source support claims
`caller_supplied_with_source_manifest_not_independently_authenticated`.
Therefore, the derived-rule arm is the arm labeled as using that rule, but its
claimed support lineage was not independently authenticated.

The preflight reports matching semantic artifact identities for source and
target, but not matching model-content digests: source
`sha256:ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c9da1712daf0989`,
target `sha256:7ad9be1e446e3da0c149fdf55284c90be666d3e13c6e2581587853f4f9538073`.
Model identity and generation configuration were caller-supplied rather than
runtime-authenticated. The receipts establish the observed scores and their
receipt checks, but not exact source/target model-content identity or
independently authenticated source support. These results are descriptive and
cannot establish that retained SentientOS experience caused the outcomes.

## Next step

Use the contrast to diagnose why the score-derived rule underperformed the
matched sham in these new task instances. Keep this result and the frozen cohort
unchanged. Any follow-up should use a new held-out cohort and preserve the
separation between published results and evidence available to resident
cognition during evaluation.
