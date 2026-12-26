# Binary policy history adaptive acquisition adapter

The adaptive acquisition adapter composes two existing experimental kernels:

1. `select_binary_query_policy_from_verified_history` rechecks a sealed,
   answer-free outcome inventory and selects one versioned query policy for a
   target task profile.
2. `acquire_binary_policy_history_task` applies the selected policy to
   one-bit feedback for a task in the declared family.

The exact selected policy ID and selection receipt digest flow into the task
acquisition receipt. The adapter returns both component receipts and a small
lifecycle receipt that binds their digests and separates their work counts.
In particular, it reports the selector's candidate/probe evaluations and the
acquisition kernel's query evaluations independently, then sums them. The
selector currently computes the initial query that the acquisition kernel
computes again, so both evaluation costs are included.

This is an in-process composition kernel. It does not establish OS-level
answer isolation, create a cohort, write durable memory, qualify a procedure,
or independently score a held-out response. Those operations remain the
responsibility of the existing custodian, runner, qualification, and scorer
boundaries. A passing fixture test demonstrates receipt-bound wiring only; it
does not demonstrate that accumulated experience improves future acquisition
on independent tasks.
