# Cumulative acquisition depth schedules

The cycle supervisor accepts an optional frozen text-task depth schedule via
`--target-depths-by-generation`, with exactly three comma-separated grammar
depths from 1 through 3. For example, `2,2,2` keeps all three generations at
the same verified recursive program depth while each task still receives fresh
program constants, inputs, task IDs, contexts, and custody nonces.

The schedule is included in the protocol manifest digest and confirmatory
roster. The independent roster auditor checks every task against its scheduled
minimum depth and continues to reject cross-task input reuse, task or context
reuse, and program reuse. If no schedule is supplied, the existing `1,2,3`
increasing-depth schedule is used. A repeated-depth schedule is a way to
control the depth progression confound; it is not evidence that history
improves acquisition.

This option applies only to text procedure cohorts. It does not change the
seed cohort, selector, qualification rules, matched conditions, scorer, or
history policy. It does not itself run a cohort or enable model inference.
