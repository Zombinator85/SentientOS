# Procedure-history lifecycle checkpoint limit audit

## Finding

A fresh CPU-only procedure-history v2 lifecycle with 16 matched target tasks
per generation stopped during generation 1. Its root-only lifecycle checkpoint
had a valid state digest and internally reconciled 6,567 process-cost receipt
references, but reached 1,203,934 bytes. The reader's 1 MiB file-size limit
rejected the checkpoint, so the supervisor exited before the full three-
generation lifecycle could close.

This is an execution-integrity failure, not an experimental result. The
partially completed frozen cohort and its private score/cost evidence remain
in local custody and are excluded from efficacy analysis. No answer, key,
receipt, cohort identifier, or machine path is published here.

## Change

The largest supported procedure-history run has 16 tasks per generation,
seven standard controls, and three v2 treatment arms. The root-only checkpoint
size limit is raised to 32 MiB so the declared lifecycle can retain its
receipt-bound process ledger while remaining bounded. The limit check rejects
negative, non-integer, and over-limit sizes.

## Scope

This audit and code change do not establish cumulative acquisition benefit.
The interrupted cohort was not modified or resumed under changed
implementation pins. A fresh cohort is required to verify the corrected
checkpoint path and evaluate the matched conditions.
