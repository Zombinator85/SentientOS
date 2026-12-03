# Positive-evidence relation-fit diagnostic extension

The resident cognition owner already computes a digest-bound relation-fit
diagnostic against score-verified positive history examples for the
`negative_guidance` experiment arm. This construction-branch change enables
the same read-only diagnostic for `vector_check_positive_evidence`, so later
experiments can report whether Hermes's declared relation fit the positive
examples it actually received.

The diagnostic records counts, support-range coverage, request/output/history
bindings, and digests. It retains neither relation values nor raw prompt rows.
It does not modify the model response, generate or repair answers, alter
scoring, change authority, or activate the shadow projection gate.

The two positive-evidence cohorts published on 3 December were completed
before this instrumentation change. Their results came from receipt replay
and separate offline gate analysis; they do not include this field as a
resident-cycle observation. The changed source passed Python syntax
compilation and `git diff --check`. No test suite or new model inference was
run for this instrumentation edit.
