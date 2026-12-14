# V8 same-probe screen: abstention diagnosis

This addendum classifies the observable failure stage in the December 13
resident-history v7/v8 same-probe screen. It publishes only aggregate findings;
task seeds, probe values, answer keys, raw outputs, and per-task receipts remain
in the private experiment store.

## CPU re-score

I independently re-scored all 12 task pairs from the preserved execution
receipts using the current scorer and preflight verifier. Every recomputed
score exactly matched its owner score. All 12 pairs retained the frozen prompt
digests and source-identity migration binding. The included and omitted
structured responses had valid answer/confidence contracts in all 24 arms.
Neither arm contained a wrong-input-copy answer.

| Condition | Correct | Incorrect | Abstained | Wrong-input copies |
|---|---:|---:|---:|---:|
| V8 candidate included | 93 | 3 | 48 | 0 |
| Candidate omitted | 82 | 62 | 0 | 0 |

Three tasks account for 36 of the 48 included-condition abstentions: V8
answered none of their 12 probes, while the omitted condition answered all 12
correctly on each task. On another task, V8 abstained on all 12 while the
omitted condition answered all 12 incorrectly. Thus the same abstention
pattern can be harmful in one measured context and protective in another;
coverage alone is not an adequate objective.

Across all 12 preflights, the same two retained history records and candidate
strategy digest were selected. The owner evidence summary bound that candidate
to 15 distinct source inputs across two independent source runs, with zero
cross-run probe overlap. The included and omitted contexts differed only in the
top-level candidate strategy field. These checks place the first observable
failure in the three harmful tasks after candidate selection and verified
prompt delivery: the model returned valid explicit abstentions. Since no
answer was produced on those probes, this is not a computation error or a
response-parser rejection. The structured output does not reveal why the model
chose to abstain.

## Consequence for the next experiment

The result supports testing the already implemented v9 factorial projection,
which independently toggles registered applicability proof and per-probe
action guidance. The relevant unresolved question is whether explicit action
guidance reduces unnecessary abstention without erasing the useful
conservatism seen on the task where omission answered incorrectly. That
behavior remains unmeasured. Evaluate the factors on fresh probes under a new
protocol after the existing frozen study is resolved under its own rules; this
diagnosis does not authorize changing or rerunning a frozen cohort.

This screen is still one model, one task family, and one cohort. It does not
establish cumulative learning, general transfer, or a general cause of
abstention.

## Evidence custody

- Public aggregate: [`v7_v8_same_probe_aggregate_20261213.md`](v7_v8_same_probe_aggregate_20261213.md).
- Private aggregate diagnostic SHA-256: `61b975dc50e2eb8c960e849306fe2de0db49948abd5a980ea9530463c9be602a`.
- Scorer source SHA-256: `3d00d5af1fd5a4727e85c60ef26ee26c41836691902aa9ca84ab8762f6451ee6`.
- Preflight verifier source SHA-256: `796245b0d394ea9a96a7d95468a4852f773806972b07c08098d0ce0d11c376ce`.
- Re-score source checkout: `87ceae34b5f429ba3e9ecda8e5414982ecd0e47e`.
- This CPU analysis invoked no model and used no GPU/CUDA.
