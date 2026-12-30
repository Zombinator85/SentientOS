# Native text pair v4: fixed-grammar complexity audit

This post-result static audit checks the four candidate compositions in the
independently scored v4 cycle against the frozen archive and declared primitive
grammar. It does not rerun the cohort or use its task inputs or answers.

The archive contains three qualified atomic procedures. Each uses one
`text_replace_after_token` leaf with one preceding-token condition, one target
token, and one replacement. Each of the four ordered candidates contains two
such executable leaves. A separate synthetic witness for each candidate
exercises both distinct target-token classes; composed execution matches
sequential execution and differs from every single archived procedure. The
witnesses and outputs are excluded from the published audit.

This establishes minimum executable leaf depth two for these four candidates
under this fixed single-replacement primitive grammar. It does not establish
global irreducibility, autonomous source discovery, or equivalence relative to
operators outside the declared grammar. The audit was performed after the
cycle result and is not a preregistered task-complexity measure.

The signed audit binds the v4 protocol, freeze, roster, cycle summary, archive,
pair inventory, and implementation commit. The detached Ed25519 signature
verifies against the included public key. No GPU, CUDA, or model inference was
used.

See the [v4 cycle result](native_text_pair_cumulative_cycle_v4_result.md) for
the independently scored outcomes, matched arms, and lifecycle-cost limits.
