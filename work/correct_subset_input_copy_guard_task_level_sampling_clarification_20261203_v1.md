# Input-copy guard sampling clarification

No model calls have occurred in this cohort. The two CPU preflight rosters
contain 36 candidates, of which 24 passed the existing per-task gates.

This clarification supersedes amendment 1's added per-value cross-task
uniqueness gate. The established prior cohort and the analysis unit treat each
complete 12-probe task vector as the sample unit. The cohort still requires
fresh unique task commitments, unique complete probe vectors, exact history
overlap exclusion within each task, a common history record set, and all other
pre-inference gates. A single probe input may recur in two different task
vectors. Results are paired and reported at the task level; no inference is
made from treating the 216 probe slots as independent samples.

Admission is the first 18 individually verified candidates in fixed roster
order that also have unique task digests and complete task vectors. The model,
prompt contrast, outcome measures, and interpretation limits are unchanged.
