# History-Derived Relation Candidate: Validation Design

**Status:** design draft; not a frozen or executed experiment  
**Prepared:** 2026-12-04  
**Execution boundary:** CPU preparation and scoring only. No model inference is part of this design.

## Question

When at least three distinct, evaluator-verified positive history inputs support one integer-affine relation, how often does the resident's v5 history-derived candidate match the fresh task's answer key, and how often would it improve or damage the raw model answer vector? Does candidate reliability differ between tasks with a registered fixed mapping and tasks whose mapping varies by task instance?

This study evaluates a count-only shadow proposal. It does not send the candidate to the model, alter a response, or claim learning or production readiness.

## Why a separate validation is needed

The resident computes the v5 diagnostic while source rows are live and persists counts and digests, not relation values or raw prompt rows. A receipt-only replay therefore cannot independently reconstruct candidate answers. The study scorer must resolve the exact selected history records from the private history store, verify each record ID and digest against the frozen run, derive the candidate independently, and score it against the task's private answer key. If the exact source records or answer key cannot be resolved and verified, mark the pair unscorable; do not substitute data or infer from the owner's summary counts.

The repository already has a read-only source-record path in the CPU pair scorer: `source-cycle/resident-cognition/history/records/<record_id>.json`. Reuse that custody model. Reopen each record by the ID bound in the frozen run, require its embedded ID and record digest to match the frozen selection, and reproject it for the exact task family and source model identity before extracting examples. Recompute each projected record's example count and digest and compare them with the run's history projection. Resolve the private objective task and answer key through the frozen task journal and commitment checks used by the existing CPU scorer.

The scorer now reloads selected source records through `DevelopmentalHistoryStore` and requires their unique writeback receipts to match each candidate and admission. It also requires a private `--cycle-index`, resolves every cited history run uniquely, and uses `DevelopmentalExperimentStore.load_verified_task_family_score_support` to reverify the source task scores and invocation receipts before using those record-carried examples. The private task journal and target answer key remain separate and are checked only by the scorer's existing frozen-task path. The scorer writes counts and digests only. Its output schema is `sentientos.history_derived_relation_candidate_shadow_score:v3`; the result binds both admission receipts and source score-lineage summaries. It labels its output `exploratory_posthoc_shadow_score` because the original vector-check pair plan did not preregister candidate accuracy. It validates the archived prompt digests and receipts rather than rebuilding the historical prompts: a replay through current prompt composition hit `cognition_input_budget_exceeded`, so that route cannot reproduce this older prompt under today's source.

The new source-run verification path was exercised against a private WSL allowlist. The first invocations omitted `SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE` and were invalid audit attempts; they do not establish a receipt-chain failure. With the configured WSL workspace root, all 36 reachable records passed writeback-receipt verification, all 10 cited source runs passed canonical invocation-receipt verification, and 30 score-bound examples were verified. The answer-free report digest is `sha256:718cbe5a17a1ca3e380e536b8ab5b3a0ce11b4d2a2ca20855673f4a9d12c213b`.

On 2026-12-07, the target shadow scorer completed after verifying both model receipts, the selected records' durable writeback receipts, their cited source runs, canonical score rows, and invocation receipts. Three verified positive examples with three distinct inputs yielded a candidate projection of 12/12; both original model arms scored 0/12. The answer-free report is `history-shadow-score-20261207-v1/shadow-score.json` in the private WSL experiment store, score digest `sha256:16d9398e4b03ec80e91b578573965246f450856d56ceab816d5697f0ec2a6f14`. The preview overlap audit and resident projection use different canonical digest shapes; the scorer now verifies each against its own schema. Historical example rows are matched to the canonical history-present score by input and observed outcome, with source run/task/score identity verified at the experience level. This is an exploratory post-hoc shadow score and does not establish model learning, transfer, or authority.

One completed fixed-mapping pair has now been replay-scored descriptively. Three verified positive examples with three distinct inputs yielded a history candidate that matched all 12 private task answers. Both original model arms scored 0/12, so the candidate would change all 12 wrong outputs to correct in each arm. This is one post-hoc task, not a model-behavior effect or transfer estimate. The answer-free report is `vector_check_response_v2_relation_reporting_history_candidate_shadow_score_20261204.json`, digest `sha256:cbb41d7448d0cfa6fe271843199b8d2dba0dd3bd03c8acec94ad7d1b275c1a16`.

The receipt-replayed response outcomes for that transfer run sharpen the gap
between candidate correctness and model use. With history present and restored,
the model answered all 12 probes in each condition, but all 12 outputs equaled
the input, none matched the source relation, and neither condition scored
correct. With history withheld, it answered one probe, copied that input, and
abstained on the other 11; it also scored 0/12. The source candidate was
delivered in both history conditions. The answer-free replay report has
SHA-256 `7a861340a41407a2365e0163c122739de6479aa4dc3e8b9daf6af21e87d09e9d`.
This shows that the retained history changed answer frequency in this run but
did not make the model apply the supported rule. A separate CPU prompt preview
confirmed that the later writeback would carry the rejected-identity check;
that preview was not an inference result.

The matched direct rejected-rule check also has a completed score. Control and treatment each repeated the rejected rule on all 12 answerable probes; the treatment changed zero outcomes. Both interpretability gates were met, so this is an interpretable no-effect result for that prompt instruction, not evidence that history-derived feedback in general cannot help. The answer-free pair score is `vector_check_response_v2_relation_reporting_score_seed_768250528_20261202.json`, digest `sha256:d3d936b03e4425172bcdd700ce3de0ca7ffebc0799fd4625714e3e0fd889530d`.

A six-pair CPU preflight was the initial preparation for the positive-evidence rederivation prompt; one overlapping task was excluded before inference. The larger completed 18-pair cohort supersedes it as the behavioral evidence. Across 216 probes per arm, the instruction arm had 51 correct answers versus 62 in control, with 25 repeated rejected predictions in each arm and no abstentions. The raw-answer result did not support an improvement from the prompt instruction. See [`positive_evidence_relation_rederivation_cohort_results_20261203.md`](positive_evidence_relation_rederivation_cohort_results_20261203.md).

The separate evidence-gated shadow projection then passed a fresh-probe validation: it projected 120/216 control probes and 96/216 treatment probes, with zero incorrect projected slots in either arm. A follow-up with an alternate positive support set projected 168/216 and 156/216 probes, also with zero incorrect projected slots. These remain offline shadow results for one task family and model configuration; projected answers were not sent to Hermes or activated in resident behavior. One unresolved reliability question is whether support-derived candidates remain accurate and adequately covered when mappings vary by task instance. Another is whether the current task still follows the historical mapping. The task-local-anchor regime-shift falsification design in [`positive_evidence_current_task_applicability_falsification_design_20261204.md`](positive_evidence_current_task_applicability_falsification_design_20261204.md) addresses the latter separately; it is not an extension of the stationary-affine results or runtime authorization. See [`positive_evidence_gated_relation_projection_validation_results_20261203.md`](positive_evidence_gated_relation_projection_validation_results_20261203.md) and [`positive_evidence_gated_relation_projection_alternate_support_followup_results_20261203.md`](positive_evidence_gated_relation_projection_alternate_support_followup_results_20261203.md).

The scorer must keep source rows, answer keys, candidate relation values, candidate answer values, and raw model outputs in their existing private stores. Public/shareable reports contain only aggregate counts, denominators, digests, and explicit missingness. Preserve the original run receipts and tick records unchanged.

## Cohort structure

Use fresh task instances, seeds, support sets, and probes that have not appeared in any source history record. Freeze and hash the task plans, support-record allowlists, task-family/mapping stratum, prompt previews where applicable, and analysis rules before any model run. This design can be completed and shadow-scored without inference; a separate operator-selected GPU window is needed only if a later question calls for model-generated answer vectors.

Analyze these strata separately:

1. **Registered fixed mapping:** task families whose mapping is fixed by the experiment specification. Use multiple independently generated support sets and fresh task seeds.
2. **Variable mapping:** a family label may include different task-specific mappings. Draw support from prior tasks and fresh tasks independently. A locally consistent candidate must not be presumed applicable merely because the family label matches.
3. **Negative controls:** fewer than three distinct verified support inputs; conflicting or non-integer-affine positive support; no positive support; and support/probe overlap. These must produce a withheld/unscorable candidate status according to the frozen rules, never a candidate scored as applicable.

Within each eligible stratum, include fresh probes below, within, and above the support-input range where the task generator permits, and report those regions separately. Keep all arms and source sets balanced by task seed and prompt condition if model outputs are later collected.

## Relationship to the existing variable-mapping application cohort

SentientOS already has a separate 18-mapping application design with two
source tasks and one held-out task per mapping. Its pair-local preflight
requires the fitted candidate to match that pair's private mapping before the
held-out application pair is admitted. That design can estimate model
application behavior conditional on a correct candidate. It cannot estimate
how often history produces a correct candidate, its coverage, or its
misapplication rate: candidates that fail the match gate are excluded before
the application comparison.

Keep those estimands separate. After the 36 score-bound source tasks exist,
add a companion, answer-free audit over every one of the 18 frozen mapping
slots before applying the existing match gate. It must retain statuses for
insufficient support, conflicting/non-integer support, consistent candidate
matching the private task, and consistent candidate differing from the
private task. Report candidate availability and correctness over all 18
slots, with withheld cases in the denominator. Do not let this audit alter
the existing admission rule or substitute candidate-mismatched pairs into
the application cohort. The existing application result remains conditional;
the companion audit answers the candidate-reliability question.

The CPU-only companion auditor is
[`audit_variable_mapping_history_candidates.py`](audit_variable_mapping_history_candidates.py).
It reconstructs the complete 36-slot cohort from its frozen plan and private
roster, verifies each task plan, source score, run report, model identity, and
score-bound history record, then combines only evaluator-correct examples
across each pair's two source runs. Its per-pair result retains a bounded
status, support counts, and evidence digests; it never writes the fitted
relation, inputs, or answers. Insufficient support, non-integer fits, and
conflicting fits remain separate statuses. A consistent fit is compared with
the private mapping only inside the private audit process. The existing
held-out preflight and its candidate-match admission gate are unchanged. The
auditor also requires all 36 completed source runs to share the same observed
repository revision and worktree provenance digest; mixed source versions fail
closed rather than pooling their score-bound examples.

The current v3 source-cohort artifacts contain 36 frozen source-task plans but
no completed source receipts, so neither the companion audit nor the
held-out-pair preflight can run yet. The v3 cohort records source revision in
its separate no-inference check but does not bind that revision into the
cohort plan. The source-task runner now requires a clean, source-bound v4
cohort, so v3 remains available for historical verification but is no longer
an executable plan. Re-freeze the source slots under v4 before any source
inference; execution remains a separate GPU window.

On 4 December, a replacement v4 source cohort was frozen under clean source
revision `9b7c4ccb7750231789b3d4f3cf4b651b89e94f6e`. Its private plan digest
is `sha256:ca91260ad317faacd365ceaecd57ccc43efc49d8de7b431949ea7a38e39bfcd2`.
It binds the same verified history boundary and the current installed model
manifest digest `sha256:f6a766d405cbb73f9ba64a59b8fb29a3418d0da0b6fad15a0ca70687413ce0ce`;
that manifest differs from v3, so the cohorts must remain separate. All 36
plans reconstruct with unique task digests, experiment seeds, and run IDs;
all 18 mapping pairs have two source slots and four distinct support inputs.
The exact source commit has a dedicated clean WSL worktree for later execution.

The v4 history-seed rehearsal verified the copied boundary across 64 records
and 64 receipts, including runtime-admission and recovery-state boundaries.
Its temporary destination was removed; no persistent run root was allocated,
the model was not loaded, the device was not accessed, and inference was not
performed. The private plan, verification receipts, and execution locator stay
outside the repository; no prompts, answers, mappings, or task values were
published.

For a later GPU window, a private execution schedule divides the 18 mappings
into three balanced batches. Each batch contains one mapping from each of the
six slope-sign/offset-stratum cells, or six mappings and 12 source slots. At
three calls per slot, that is 36 calls per batch and 108 total. The
timeout-only upper bound is 108 minutes per batch at 180 seconds per call,
excluding model load and writeback overhead. The schedule binds to the v4
cohort digest and exact source revision; it contains only private run and plan
locators and remains outside the repository. This is scheduling metadata, not
execution authorization or evidence of model performance. No inference was
performed while preparing it.

A CPU-only range audit of the frozen v2 roster found that all 216 held-out
probes across all 18 mappings are above the maximum of their four support
inputs. This application cohort therefore measures extrapolation from the
retained support range; it has no below-range or within-range probes. The
companion candidate audit still answers whether a fitted relation matches the
private mapping across the full 18-pair denominator, but a future answer-level
application result must not be generalized to interpolation or mixed-range
performance. Those claims require a separately frozen range-balanced follow-up
cohort. The private answer-free audit digest is
`sha256:051afb8605868021124acf54cc0c78d18bf466722619493492e0ada5af713178`;
no input values or answers were published, and no inference was performed.

An independent CPU recheck of the private v3 bundle recomputed the cohort
digest and the all-slots preflight report digest
`sha256:7dcca006f1c2938fba90e4647c15d097ee2fa33d34d66fa956c08d614121eb1c`.
The verified cohort digest is
`sha256:36b91a9477c1eea9919af9b17eab736fd6158af52cae8f0b0a931719ffb232e2`.
Replaying the construction-branch cohort verifier reconstructed all 36 plans
as `private_source_task_plan_verified`; the saved all-slots report also binds
to that cohort digest, verifies all 36 slots, and reports inference and
authority as false for every slot. This confirms preflight readiness, not
source-task completion or model effect.

A CPU scan of the private cycle store also recomputed the verified record and
writeback-receipt boundary and found snapshots matching the cohort's pinned
history digest. The source-history checkpoint remains locally available; this
is a custody/readiness check and does not allocate or run any source slot.

## Related source-capture execution outcome — 2026-12-04

Two early private source-capture attempts stopped after their first three model
invocations. The first exposed a v16 observation-identity compatibility bug:
current v16 observations include a defaulted v17 identity field in their
canonical digest, while the comparison validator removed it. The second
exposed a writeback projection mismatch: the task descriptor is nested under
the run protocol, and the emitted probe-outcome schema has no separate
`probe_count` field. Both slots were preserved and not retried. The fixes are
on the construction branch at `e192fdb74c2` and `07c5dbe9927`.

A fresh roster and task set was then frozen against the corrected source.
All 36 source slots completed across three balanced batches. CPU custody checks
matched all 36 plans, score records, and clean cycle roots to the frozen cohort;
each score bound three inference receipts. Thirty-five scores had exact
source-run history bindings. One score was `invalid_answer` and had no verified
history record, so its mapping is retained as unscorable rather than given a
substitute source.

The answer-free candidate audit derived a usable relation for 2 of 18 mappings;
both matched their private task mapping. Fifteen had insufficient verified
positive support, and one was unscorable because its source history record was
unavailable. Thus candidate coverage was 2/18 (11.1%), with 2/2 matches among
the available candidates. This is descriptive source-candidate accuracy, not
evidence that the model learned or answered fresh probes better. The report
digest is
`sha256:10156ae63b63502902f5c585c30eb43c77ece96b7f4a052de10d22dc5440197c`;
private mappings, probes, answers, and raw model outputs remain outside the
repository. The scoring compatibility updates are on the construction branch
at `f10c6384fef` and `4b036464274`.

The answer-free support-count distribution shows why simply freezing the same
roster again would not help: among 17 mappings with scoreable paired source
history (68 support slots), 13 examples were verified positive. Nine mappings
had no positive examples, six had one, one had three, and one had four; the
eighteenth mapping was unscorable. Only the last two mappings reached the
three-distinct-input candidate threshold. A follow-up must bind genuinely new
support inputs under a separately versioned extension protocol; new run IDs or
seeds over the existing roster do not create new evidence. Keep the
unscorable mapping in the denominator and do not pool repeated task digests.

## CPU-only source-extension cost sensitivity — 2026-12-04

The answer-free source outcome diagnostic records 13/72 correct opportunities
when the one unscorable mapping is retained as zero, with only 2/18 candidate
gates reached. The reproducible calculation is
[`analyze_variable_mapping_support_extension.py`](analyze_variable_mapping_support_extension.py);
its report is
[`variable-mapping-support-extension-sensitivity-20261204.json`](../artifacts/experiments/variable-mapping-support-extension-sensitivity-20261204.json).
At 42 opportunities per mapping, an IID calculation using the observed rate
gives a 98.79% chance of reaching three positives per mapping, while the
beta-binomial sensitivity at the unstable method-of-moments correlation
estimate (0.343) gives 53.73% per mapping and 9.67 expected eligible mappings
out of 18. The 0.00139% all-18 figure additionally assumes independent draws
from a common mapping distribution. None of these is a forecast: the observed
cohort had only four opportunities per mapping across two prompts, and its
dispersion cannot separate mapping effects from prompt clustering.

The initial sensitivity report's v1 cost field assumed one `history_present`
invocation per source task (54 calls for 42 opportunities per mapping). That
is not the current source runner protocol, which uses three history conditions
per task. The assumption is retained in the v1 artifact for provenance but is
not an actionable schedule. The corrected
[`v2 report`](../artifacts/experiments/variable-mapping-support-extension-sensitivity-v2-20261204.json)
uses the existing three-condition path: the 14-probe feasibility batch is 54
calls with a 162-minute timeout ceiling; the full three-task, 42-opportunity
cohort is 162 calls with a 486-minute timeout ceiling. Both exclude model load,
writeback, and other overhead. The feasibility batch can assess the changed
14-probe task form; it does not establish candidate coverage for all 18
mappings or estimate a history-present versus withheld effect. The existing
CPU pilot schedule itself is tied to an obsolete v3 cohort and cannot be
reused. Any fresh inference needs a new source-bound cohort, all slots frozen
beforehand, the all-18 denominator retained, and no outcome-based stop or
replacement. No new cohort has been frozen, and no inference is authorized or
performed.

Reprojecting the pinned checkpoint through the variable-mapping task-family
reader found no examples under that family across its 64 verified history
records. Consequently, none of the 36 frozen source-task probe sets overlaps
an applicable variable-mapping history example. This check is scoped to the
exact task-family reader used for retrieval; it does not assert that numeric
inputs are globally unique across unrelated history families.

## Frozen scoring procedure

For each task, the CPU scorer independently:

1. Reopens the frozen run and task commitments and verifies the scorer implementation/version digest.
2. Resolves the selected history records by ID from the private source store; verifies record digests and the same selection/order recorded in the run. Reject duplicates, missing records, substitutions, or any probe/history overlap.
3. Extracts only rows whose evaluator outcome is `true`; requires integer input/output values and at least three distinct input values. Fit one integer-affine relation and require it to match every positive row. Otherwise record a withheld reason.
4. Derives candidate outputs for the fresh probe inputs and compares them with the private answer key. Separately score the original model answer vector, preserving abstentions as abstentions.
5. Recomputes per-task counts: candidate correct/wrong; raw correct/wrong/abstained; candidate correct where raw abstained; raw correct changed to wrong; raw wrong changed to correct; and unchanged outcomes. Produce counts overall and by task-mapping and probe-range stratum.
6. Independently recomputes the owner diagnostic's status, support counts, candidate count, and changed/abstention counts, then requires exact agreement where the owner record contains those fields. A mismatch makes the task fail closed and excluded from efficacy aggregates while remaining in the audit totals.

Do not score the candidate solely by agreement with a model-reported relation: the purpose is to measure candidate answer correctness even when that report is absent or wrong.

## Reporting and decision rules

Report pair/task denominators and excluded/unscorable reasons alongside all percentages. Report both candidate accuracy among eligible tasks and its conditional coverage over all frozen tasks. Show raw-model and candidate outcome counts side by side; do not collapse abstention into wrong or omit candidate regressions. Fixed-mapping and variable-mapping strata may not be pooled for a transfer claim.

Treat the first cohort as descriptive. No candidate activation or resident response rewrite follows automatically from a favorable aggregate. Any later intervention requires a separately frozen protocol, a defined model/prompt identity, operator-confirmed GPU availability, and explicit evaluation of wrong-answer regressions and abstention tradeoffs. No sample-size or efficacy threshold is claimed in this draft; those values must be set from the intended inferential claim and available independent task-generation units before freezing.

## Completion gate before freezing

- Reuse the existing source-cycle history-record reader and confirm its record/example digest checks match the resident owner's projection.
- Confirm the task scorer can access answer keys without exposing them to the model or cohort publisher.
- Extend the scorer to a separately frozen cohort; retain fixed-mapping and variable-mapping strata and negative controls, and independently derive candidates from source rows rather than trusting only the owner's aggregate.
- Freeze the cohort generators, strata, seeds, overlap checks, output schema, and analysis thresholds; record source and scorer digests.
- Only then publish a frozen plan. This design draft itself is not a run authorization and contains no task seeds, private data, or model-specific execution request.
