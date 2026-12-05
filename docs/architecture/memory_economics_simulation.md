# Memory economics simulation

`sentientos.memory_economics.simulate_memory_economics` produces a deterministic,
read-only proposal over supplied entries. It does not change canonical memory,
archive records, or grant retention authority. The current source caller is
`sentientos.embodiment.simulation.simulate_signal`, which evaluates one proposed
embodiment record and exposes the plan in its simulation result. Inputs are
limited to 4,096 records; every record must have a unique, non-empty string ID
so each planned action has an unambiguous source.

## Inputs and selection

The plan combines per-class caps, configured class policies, and an intentional-
forgetting pressure snapshot. A partial custom policy mapping overrides only the
named classes; omitted classes retain their defaults. The `overload` field
escalates pressure only when it is the literal JSON boolean `true`. The
`forced_demotion_batch` is a per-cycle total, and pressure demotions do not
duplicate entries already selected by class-budget demotions. Global eviction
ordering uses the effective policy map and excludes entries already selected
for demotion: higher eviction priority is selected first, then older timestamps,
then ascending record IDs. Budget limits and class-policy overrides are validated when
constructed; caps and retention windows must be nonnegative integers, and
policy fields must match their declared types before planning begins. The
planner accepts only its implemented `demote_to_lower_class_then_evict`
overflow semantics; unsupported policy labels are rejected.

If a caller supplies an explicit timezone-aware `retention_evaluation_at`, the
simulator proposes `retention_expired` evictions for records at or beyond their
class retention window. Invalid or missing record timestamps are not expired;
timestamps without a UTC offset are also unknown rather than assumed UTC. The
plan reports their count as `retention_unknown_age_count`. Without an
explicit evaluation time, expiry is not evaluated. The current embodiment
simulation caller does not supply this time, so this optional retention path is
not active there. Candidate ordering treats missing, malformed, boolean, or
out-of-range timestamps as the Unix epoch; this keeps invalid time data from
crashing plan construction and places it at the oldest end of eviction ordering.

## Plan evidence

`overage_by_class` and `global_overage` describe the active entries after any
explicit retention-window evaluation. `unresolved_overage_by_class` and
`unresolved_global_overage` report what the proposed demotions and evictions
would still leave above the caps. The plan hash binds these values, the input
pressure snapshot, the optional retention time, and proposed actions. Plan
objects freeze nested evidence after construction; `to_dict()` returns fresh
plain-data copies.

These values are simulation outputs, not measured resource consumption or a
memory mutation record. The pressure-tier selector currently treats missing or
malformed numeric pressure as zero; callers must preserve the original pressure
snapshot to distinguish that fallback from measured quiet pressure. No result
here establishes memory utility, learning, or beneficial retention policy.
