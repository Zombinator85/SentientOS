# Cumulative acquisition depth schedules

The cycle supervisor accepts an optional frozen text-task depth schedule via
`--target-depths-by-generation`. A three-value comma-separated schedule keeps
the original meaning: one grammar depth from 1 through 3 per generation. For
example, `2,2,2` keeps all three generations at the same verified recursive
program depth.

For a within-generation depth comparison, pass three semicolon-separated
comma-separated task rows. Each row must contain one depth for every task in
that generation. For six tasks per generation,
`1,1,2,2,3,3;1,1,2,2,3,3;1,1,2,2,3,3` balances two tasks at each depth in all
three generations. This separates depth from generation and allows acquisition
cost and competence to be summarized by both dimensions. The schedule is
included in the protocol digest, and the custodian and independent roster
auditors verify each task's minimum grammar depth against its scheduled slot.
Each task still receives fresh program constants, inputs, task IDs, contexts,
and custody nonces.

The schedule is included in the protocol manifest digest and confirmatory
roster. The independent roster auditor checks every task against its scheduled
minimum depth, reports per-generation depth counts, and continues to reject
cross-task input reuse, task or context reuse, and program reuse. If no
schedule is supplied, the existing `1,2,3` increasing-depth schedule is used.
A repeated or balanced-depth schedule controls the depth progression confound;
it is not evidence that history improves acquisition.

This option applies only to text procedure cohorts. It does not change the
seed cohort, selector, qualification rules, matched conditions, scorer, or
history policy. It does not itself run a cohort or enable model inference.
