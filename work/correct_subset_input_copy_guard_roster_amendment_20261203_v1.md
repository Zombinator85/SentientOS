# Input-copy guard cohort roster amendment 1

The fixed original candidate roster contained 24 seeds. CPU-only preflight
admitted 17; seven failed the held-out probe/history overlap gate. No Hermes
call has occurred in this cohort. The original roster and its status artifact
remain intact.

This amendment adds seeds 768251024 through 768251035 in ascending order,
with independently frozen arm-order seeds and the original task-commitment
key. Admission still requires every original pre-inference gate, including
cross-task probe uniqueness against previously admitted tasks. The cohort may
infer on at most 18 valid pairs: the original 17 plus the earliest new passing
candidate. Any additional passing candidates remain unrun. If the total valid
count is still below 18, inference remains prohibited until another amendment
is frozen.

This amendment changes candidate availability only. It does not change the
prompt intervention, task family, history set, model, score endpoints,
admission gates, or interpretation limits.
