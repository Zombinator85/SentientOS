# History-rule response comparison

This folder preserves an aggregate-only report and the summary utility used to derive its paired condition summaries. It does not include prompts, completions, task contents, answer vectors, answer keys, or private custody paths.

The utility validates digest and ordering fields in the preregistration, run receipt, stored score, and stored receipt audit, then derives aggregate tables. It is not an independent raw-answer scorer and does not authenticate the raw receipt files itself. The historical report claims are explicitly bounded in [review.md](review.md).

The utility source SHA-256 is `9a20cbb8c508b1584c5fd584d0d6562956b0298a6d3fcde dc1adf4e6865f5d36` (without the space); it matches the source snapshot used for revalidation. The utility source is preserved as a research artifact only. It imports shared SentientOS digest helpers and is not runtime cognition code.