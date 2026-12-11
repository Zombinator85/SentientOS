# Cognition Evidence and Next Development Decision (2026-12-07)

## Evidence assembled

This campaign tested whether rule knowledge governs model answers, whether extra checking helps, and whether bounded executable knowledge can apply the rule more reliably.

| Intervention | Evidence | Outcome |
| --- | --- | --- |
| Give Hermes a verified rule instead of requiring it to infer the rule | 12-task cohort, 144 probes per arm | Correct answers rose from 7 to 45; copied inputs fell from 36 to 0 in that cohort. Most treatment answers still remained wrong. |
| Add an answer-level remainder and anti-copy check | Two fresh cohorts, 288 probes total | Correct answers rose from 52/288 to 85/288; input copies fell from 145 to 49. The treatment still made 203 errors. |
| Require visible quotient output | One fresh cohort, 144 probes per arm | Accuracy fell from 31/144 to 19/144; copied inputs rose from 9 to 69. Only 18/144 returned quotient/remainder pairs jointly met the mathematical checks. |
| Give invalid-position feedback and ask Hermes to repair | Five matched low/high pairs, 120 probes | It fixed 0 of 66 invalid answers. Nine of ten final vectors were exactly unchanged; one changed answer remained invalid. |
| Induce and execute a bounded modular candidate from correct support examples | Fresh shared cohort, 120 probes | Exact-task candidates scored 120/120. Hermes scored 5/120 with the direct rule and 18/120 with the answer check. Candidates beat both model arms on all ten tasks. |
| Inspect available guideline source contexts | Two verified variable-mapping source packets | Each had ten task groups but only one recorded condition. Neither established a semantic applicability contrast or a selector-ready bank. |
| Select among a small bank of conditional guidelines and measure answer effects | Nine contexts, three applicable and six inapplicable; 108 answer probes per arm | Selector abstained on all nine (6/9 exact set match, 0/3 positive recall). Supplying the full bank reduced correct answers from 5/108 to 4/108 and introduced 24 incorrect input copies. |
| Add an explicit task/support/invalidation checklist to guideline selection | Same nine contexts, paired instruction variant | No change: again 0/3 positive recall and no false selections. Wording alone did not fix over-abstention. |
| Gate a rule summary with a bounded verifier on modular tasks | Six positive tasks (72 probes) and twelve negative contexts (144 probes) | Positive answers rose from 5/72 to 23/72. Combined accuracy was 12/216 to 30/216. The positive targets reused the exact support examples used to induce the source candidates, so this measures rule-summary effects on held-out probes, not independent-support transfer. |
| Repeat same-support rule-summary comparison on integer-affine tasks | Two cohorts, six positive tasks (72 probes) and twelve negative contexts (144 probes) | First cohort: 0/36 to 8/36. Replication: 0/36 to 0/36. Combined: 0/72 to 8/72; one positive-task win and five ties. The pilot gain did not reproduce. These cohorts reused source support and the same three affine mappings. |
| Test verifier-gated rules against independently sampled affine support | Two corrected cohorts, six positive tasks (72 probes) and twelve negative contexts (144 probes) | Positive accuracy was 0/72 without a rule and 1/72 with one; the sole correct answer did not replicate, and treatment also produced one input-copy error. Source/target support and probe sets were disjoint. This provides no reliable benefit signal. |
| Expand independent-support affine prompt evaluation | Two cohorts, twelve positive tasks (144 probes), 24 negative contexts (288 probes) | Both conditions scored 0/144 on positive probes. Rule prompts increased abstention by 24 probes and caused 12 copied-input errors. No task improved in correct-answer count. |
| Add retained-history examples or failure checks to a matched Hermes rule prompt | Four matched cohorts, 144 positive probes across four prompt variants | The base prompt included a generic arithmetic-check note, so this does not isolate rule retrieval. On one cohort, adding the copied-input failure reminder changed the outcome from 24/36 correct to 0/36 correct and 24 input copies; see the [receipt-bound copy-error feedback report](history_rule_copy_error_feedback_study_20261207.md). A specific inverse check yielded 0/36 correct; prior successes and contrastive examples each yielded 0/36 answered. The source trace confirms the relation-specific check is ablation-only; ordinary prompts retain broader provenance guidance that this study did not isolate. |
| Add receipt-bound prior copy-error feedback to a selected historical rule | Three applicable tasks and six negative contexts; 108 selected answers per arm | Rule-only scored 24 correct, 58 abstentions, and 26 other wrong answers. Feedback scored 0 correct, 58 abstentions, 24 input copies, and 26 other wrong answers. Its changes were confined to two positive tasks; the third abstained in both arms and all negative controls were identical. This is one negative prompt result, not a general rejection of feedback. |
| Compare no, all, and verifier-selected history guidelines | One post-hoc positive target and six negative contexts; 84 answers per condition | All conditions scored 0/84 correct. The selected condition exactly matched no-guidelines; the target prompt already contained enough support to derive the rule. This does not measure independent historical contribution; see the [response-comparison report](history_rule_response_comparison_20261207.md). |
| Compare research-inspired experience-memory prompts (Reflexion, ExpeL, AutoGuide, PlugMem, ReasoningBank) | One 12-probe synthetic target, ten prompt arms | Every prompt arm scored 0/12 correct; several reproduced input-copy or internally consistent but wrong rules. A target-local deterministic candidate scored 12/12 from the same support, but this is not evidence of historical experience transfer. The method packets are prompt approximations, not replications of the full frameworks; see the [experience-induction study](experience_induction_mechanism_ablation_design_20261206.md). |
| Compare typed candidate memories with raw experience and a token-matched sham | Four task blocks in one affine family; seven token-matched arms | Prescription scored 47/48; conditional and full typed arms 46/48 each; proposition 45/48. Raw experience and sham each had 0 correct among 12 answered probes and abstained on the rest. Candidate arms beat raw experience on all four blocks, but every arm is a single-family, four-block pilot with wrong answers; no typed candidate has resident integration or authority. See the [typed-representation design and results](typed_candidate_representation_ablation_design_20261206.md). |
| Compare certified target-local candidate execution against Hermes | One fresh cohort: six positive tasks (72 probes), twelve negative contexts (144 probes), six affine mappings | After independent target support matched source candidates, target-local bounded candidates scored 72/72 and withheld all 144 negative probes. Hermes scored 0/72 without rule text and 1/72 with it. This is one narrow deterministic transfer qualification, not model learning or resident adoption. |
| Qualify certificate failure behavior and provenance limits | Eleven synthetic bounded-rule cases plus one known-limit demonstration | Mismatch, ambiguity, conflicts, and out-of-range rules withheld; invalid/insufficient evidence and certificate mutations rejected. A deliberately false evaluator-correct assertion still selected a rule and yielded 0/2 answers, showing the certificate trusts its support labels. |
| Transfer one history-derived rule with an explicit task-digest scope | One candidate; three matching and six mismatching synthetic tasks; 108 fresh probes | The full-bank arm gained 12 correct answers on one positive task, but applied the out-of-scope rule to 24/72 negative probes and made 12 other wrong answers. Two of six mismatch tasks followed the candidate exactly; three abstained. One candidate only; not a generalization or resident-integration result. |
| Revalidate the context-bound CPU selector after fixing its information boundary | 54 support-free tasks, 648 probes, one legacy candidate | Candidate withheld everywhere. Both policies abstained on all 648 probes. Changed/unseen dispositions were correct on 36/36 tasks; recurring recall was 0/18 because the stored candidate has no recurrence-context binding. No false admission or answer-quality gain. |

Full receipt-bound reports and private aggregate audits are linked below. The answer keys and raw vectors remain in the private WSL experiment store.

## What the evidence supports

In this synthetic modular task family, Hermes often fails to carry an explicitly supplied rule through to the answers. A concise answer-level check improved accuracy across two cohorts, while visible work and one round of natural-language correction did not help. The bounded executable candidate performed well when its rule was uniquely supported and its exact-task and exact-probe gates passed.

The executable result demonstrates a bounded deterministic procedure, not model learning. Each candidate was induced separately from the task's support examples and remained bound to that task and probe set. Although the five matched low/high pairs shared support and the same rule mechanism, the candidate records were deliberately not reused across their sibling tasks. The experiment therefore does not qualify transfer.

The source-context audit showed that the available variable-mapping packets could not support context-conditioned selection. A separate synthetic modular study supplies an explicit applicability contrast. Hermes's selector abstained on positive contexts even after a checklist prompt; indiscriminate inclusion of all candidate guidelines slightly hurt answers and induced input-copy errors. A bounded support verifier selected rules from public support, and rule-only prompts improved positive-context answers on the modular cohorts. A provenance review then found that source and target reused identical support examples, limiting that evidence to the effect of adding an explicit rule summary beside the same examples. In corrected affine cohorts with disjoint source and target support, expanded rule prompts scored 0/144 positive probes in both arms and induced abstentions and copies. A deterministic, certificate-gated target-local candidate then scored 72/72 on six positive mappings while withholding all 144 negative probes. This supports further qualification of the bounded execution path, not natural-language rule prompting or model learning.

## Development decision

Resident history retrieval already ranks score-bound records by outcome
posture, usable-example coverage, and probe overlap. That is not an empirical
utility estimate for a typed candidate. The current typed-memory pilot covers
four task blocks in one family; its design requires at least 18 independent
blocks in each of two families before claiming replicated utility or issuing a
retain/refine/retire recommendation. Keep typed candidates experimental and
outside resident writeback until that evidence exists; see the
[typed-representation design](typed_candidate_representation_ablation_design_20261206.md).

Do not add more natural-language self-check or repair variants to resident prompts based on this evidence. Keep the answer-level check as an experimental prompt mechanism. Preserve the bounded executable DSL as a promising, task-scoped computation path, with its current exact-task gate and authority separation intact.

The bounded verifier now produces a non-authoritative applicability certificate and reconstructs its wording from an admitted DSL candidate. Historical modular gains concern rule summaries added alongside the same support examples, not independent-support transfer. Expanded affine prompting over six mappings achieved 0/144 positive accuracy in each of two cohorts. In a separate independent-support cohort, a certificate-gated, target-local DSL candidate scored 72/72 positive probes and withheld all 144 negative probes, while Hermes scored 1/72 with rule text. An 11-case synthetic contract qualification confirms fail-closed handling for bounded ambiguity, conflict, out-of-range, insufficient support, and certificate tampering. A false evaluator-correct claim still produced a false selection, because the certificate binds support bytes but not the evaluator's identity. The run store now exposes a reusable score-support projection that reloads and verifies the canonical run and its evaluator scores. The retained-history audit now reloads allowlisted records through `DevelopmentalHistoryStore`, verifies each record’s sole durable writeback receipt against its candidate and admission metadata, and then matches carried examples to the canonical score projection. The history-derived shadow scorer now reloads selected records through the owner operation, verifies their unique durable writeback receipts, resolves each cited source run through a private cycle index, and asks the canonical run store to reverify the source task scores and invocation receipts before deriving support from the record-carried rows. With `SENTIENTOS_ROOTLESS_EXPERIMENT_WORKSPACE` set to the configured WSL root, the source-lineage audit verified all 36 reachable record receipts, all 10 cited source runs, and 30 score-bound examples; the answer-free report digest is `sha256:718cbe5a17a1ca3e380e536b8ab5b3a0ce11b4d2a2ca20855673f4a9d12c213b`. Earlier attempts without that environment setting were invalid audit invocations and have been superseded. The receipt- and score-lineage-gated, post-hoc target shadow scorer now reproduces the exploratory 12/12 candidate projection against a target where both Hermes arms scored 0/12; its answer-free score digest is `sha256:16d9398e4b03ec80e91b578573965246f450856d56ceab816d5697f0ec2a6f14`. The first research-only owner-mediated evidence adapter now resolves both stores, bundles same-family history records with conflict checks, revalidates the bundle, and can derive a non-executable affine rule candidate from the combined positive support. A separate history-rule applicability certificate now joins that source candidate to the synthetic target builder's support receipt, requires distinct source and target tasks and disjoint support inputs, and re-resolves both source and target on consumption. A later owner-bound synthetic cohort was accepted: the matching context selected the candidate, six mismatches withheld it, and all seven certificates reverified with zero source/target support overlap. This was a post-hoc contract qualification fixture, not blind transfer evidence. Adversarial tampering and missing-owner cases remain to be qualified; no model-behavior result follows. Keep this separate from model learning, selector competence, execution authority, and resident integration.

The provenance bridge is now specified in [Verified Support Provenance Bridge](verified_support_provenance_bridge_20261207.md). Its key constraint is that a score digest is an integrity reference, not evaluator authentication. Real-history evidence must be re-resolved by the resident history owner when admitted and again when a candidate or certificate is consumed. Synthetic fixture support remains useful for contract qualification but must be reported as unauthenticated synthetic evidence.

The run store now exposes a reusable score-support projection that reloads and verifies the canonical run before returning condition rows and their source identities. The retained-history audit uses it instead of reconstructing the score projection itself. The separate owner-backed history adapter now consumes this projection during evidence-packet issuance and re-resolves it when inducing a history rule or consuming an applicability certificate. This closes the source-score revalidation gap for that research-only path. The generic workbench candidate request and certificate remain caller-asserted, and the audit's record-discovery/custody layer remains specialized; neither is upgraded by the adapter. A copied score digest still is not sufficient.

The affine cohort's target-support provenance gap now has a synthetic-only bridge: its builder emits a support-only oracle and task-owner receipt, and a verifier checks the support labels and binds them to the task, request, builder, and cohort plan without opening the held-out answer key. Answer preparation and transfer scoring recheck the receipt audit digest. This is controlled synthetic builder attestation, not external evaluator authentication or real-history evidence. The owner-backed history adapter also revalidates canonical source score projections during candidate creation and certificate consumption. Remaining gaps are the synthetic-only target issuer, specialized record discovery/custody, and the generic workbench path's caller-provided support; none establishes resident integration.

The first history-derived transfer case now shows both useful rule use and costly scope failures: one positive task improved, while two mismatch tasks exactly followed the rule outside its declared task-digest scope. The result uses one candidate and remains a synthetic case study. The next broader qualification is **multi-candidate transfer**, not resident adoption. Extend the fresh source/target design with:

An owner-verified inventory found seven distinct source-task candidates in retained affine history, but all induce the same rule. Three source-task replication packages are now frozen and independently preflighted on CPU. They can test source-candidate repeatability, not cross-rule generalization. The 54 planned Hermes calls remain unrun while GPU access is paused.

1. A candidate induced from evaluator-correct support evidence before target scoring.
2. Disjoint source and target probe sets with explicit provenance and no target-key access during induction.
3. Matched contexts where the same candidate is applicable and contexts where it must be withheld or marked unknown.
4. Separate measures for applicability decisions, candidate execution correctness, model-only accuracy, abstention, and false application.
5. An independent scoring pass after all model receipts and candidate records verify.

Only a result showing useful transfer and acceptably low false application would support considering a broader applicability gate. It would still require a separate behavioral and authority review before resident use.

### CPU-only rule-family expansion (2026-12-07)

The owner-reverified historical support adapter now dispatches score-verified
positive examples to the bounded affine or modular rule inducer. The affine
candidate schema and statuses remain unchanged. Modular candidates use a
separate schema, require at least three distinct positive inputs, and are
withheld when support inputs or outputs fall outside the modular DSL bounds.
Candidates remain descriptive, non-executable, and without authority. This is
an implementation expansion only: no modular history bundle was generated or
consumed, and no behavior result was measured. The owner-mediated applicability
certificate still uses the affine synthetic support owner; modular history
induction does not yet establish modular applicability, transfer, or execution.
The existing modular guideline-selection cohort builds its source candidates
from synthetic support examples, so its results cannot qualify transfer from
retained resident experience.

An owner-backed refresh of retained wide-range affine history revalidated all
64 records in its private store and 21 candidate facts. Seven distinct
source-task/record pairs yielded one unique affine rule, with three or twelve
verified positive inputs per candidate. The private answer-free inventory is
`affine-history-inventory-20261207-bounded-induction-refresh.json`, mode
`0600`, SHA-256
`39da57b4dbb8b4918b2774e716de20dd5af45ae5ab6ba0beff901ca7750c2665`;
inventory digest `sha256:3806ca6cfd5f27f10be90a6c58c8aea19f4a51cf4722df8c897cbdad8a5477a8`.
It retained no support answers and performed no inference. This confirms the
existing affine history route remains usable after the inducer refactor; it
does not demonstrate cross-rule generalization or behavior improvement.

A separate owner-backed inventory searched the full private cognition-cycle
index for the generic `integer_affine_prediction` family. Of 29,244 retained
history record files, 153 stores contained that family. Revalidation yielded
151 candidate facts: 149 were withheld for insufficient distinct positive
support, and two induced different bounded affine rules. Each rule has only
one source candidate, so this supplies a two-rule bank but no replicated
cross-rule evidence. Two records failed owner revalidation. The private
answer-free inventory
`affine-generic-history-candidate-bank-20261207.json` is mode `0600`,
SHA-256 `d037d2dc27dc97249ff451fd35e1172e56048381ebe303cd49ad810a25a2b5a1`,
inventory digest
`sha256:4e018f6e3c4ed4e1ee7c0d59f55a79a427a6fc8254af959879f832482c777a53`.
It retains candidate rules and source references, but no support examples,
answer keys, or model outputs. No inference was performed.

The exact two-candidate bank was subsequently re-resolved through
`HistorySupportEvidenceOwner`. Both live inductions matched the stored
candidate digests and both source score paths reverified, but neither carries
a recurrence-context binding. A private answer-free readiness receipt records
2/2 owner revalidations, 2/2 candidate-digest matches, and 0/2 context-bound
candidates. These candidates therefore cannot enter the context-conditioned
selector; the gate should withhold them rather than infer applicability from
the generic family label. No scoring keys or model outputs were accessed.
The reusable audit is
[`audit_history_candidate_context_readiness.py`](audit_history_candidate_context_readiness.py).
The mode-`0600` private receipt is stored at
`/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/history-context-readiness/affine-generic-history-20261207.json`;
its audit digest is
`sha256:99a8a147cf93fa703c32e92d6f81a6ba2ffd58f1da05063ae0e0033b6592b548`
and file SHA-256 is
`812da3c4afc5ad980f5c32e43b0247fc8fe00bbc48828e06a8d8066733f5fff8`.

A separate structural scan covered all 545 retained-history stores: 29,244
record files parsed without error, containing 153 descriptors for
`integer_affine_prediction`. All 153 were contextless; none carried a
recurrence-context binding. This scan is metadata coverage, not owner
revalidation; the exact two usable candidates were independently reverified
above. The reusable scanner is
[`audit_history_context_binding_coverage.py`](audit_history_context_binding_coverage.py).
Its private mode-`0600` receipt is
`/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/history-context-readiness/archive-affine-context-coverage.json`,
with audit digest
`sha256:9b59bfff83bb77170fd393a41e79bf38d41c7196b3b944a62bc3fa57683a2d82`
and file SHA-256
`b8b27890e9b1cc082338de94a6a37f1b81347a2c0f9c06d32dd6619f1e1ff025`.
Static source tracing confirms that the v7 task context is projected through
run persistence, resident writeback, and history retrieval, then cross-checked
against canonical score support by `HistorySupportEvidenceOwner`. This path
has not yet been exercised by a new v7 run. The next useful acquisition is one
scored v7 source task through that exact path, followed by record-level owner
reverification before any contextual target is built.

The cognition-cycle store referenced by the existing modular-guideline
comparison path was separately inventoried read-only: its 64 records contain
12 v6 and 21 v7 owner-verified
candidate facts. Ten v6 source tasks and seven v7 source tasks induced the
same single rule, and all 17 unique induced candidates matched their separate
registered fixed-family mapping. This checks contract consistency, not
evaluator authenticity. None carried the newer recurrence-context binding.
The generic family yielded no examples in this particular 64-record store.
This store provides repeated descriptive support for one fixed mapping, but
cannot provide a context-conditioned source bank. See the
[64-record owner inventory](retained_64_history_owner_inventory_20261207.md)
for answer-free digests and limits. Its crosswalk to the cited v19 replay
reopened all four retrieved record IDs and reverified all three delivered
records: two supported unique v6 candidates consistent with the fixed-family
registry, and one v7 fact was withheld for insufficient support. The replay's
model receipts and answer vectors were not reverified by this crosswalk. This
is not a new behavior result.

The resident prompt path now treats a rule derived under generic
`integer_affine_prediction` as scoped to its source task digest; the family
identifier alone does not establish cross-task applicability. The accumulated
rule prompt is restricted to explicitly registered fixed-mapping families,
and fixed-family candidates must match their registered mapping. This follows
the observed two-rule diversity in the generic family while preserving its
score rows as descriptive history and leaving owner-verified research
applicability available separately. No resident behavior was measured.

The history applicability adapter now has a separate bounded-bank wrapper.
It reuses the single-candidate owner checks, rejects duplicate candidate
identities, and emits a prompt guideline only when exactly one distinct rule
matches the independently verified target support. Equivalent candidates for
that rule count as corroborating sources; the v2 certificate and prompt
projection retain the selected rule digest and all matching candidate
digests, and bind the sorted candidate roster and every child certificate.
Multiple distinct matching rules and empty matches withhold the guideline.
This preserves the existing single-candidate
API. The underlying source gate now accepts owner-verified generic affine
history candidates only for this separate target-support applicability check;
the generic family label alone does not qualify a match. Fixed-family sources
must also match the registered mapping. The wrapper has only received static
parsing and hygiene review so far; it has not been exercised with the private
two-rule inventory, and it grants no candidate, execution, or resident
authority.

## Reports and evidence

- [Verified-rule application cohort](modular_rule_application_cohort_20261207.md)
- [Matched probe-magnitude study](modular_residue_magnitude_study_20261207.md)
- [Replicated answer-level check study](modular_rule_answer_check_study_20261207.md)
- [Visible quotient output study](modular_rule_visible_quotient_study_20261207.md)
- [Verifier-feedback repair study](modular_rule_verifier_feedback_repair_study_20261207.md)
- [Bounded executable-candidate comparison](modular_executable_candidate_comparison_20261207.md)
- [Applicability-bank readiness audit](applicability_bank_readiness_audit_20261207.md)
- [Modular guideline selection and answer follow-up](modular_guideline_selection_and_answer_followup_20261207.md)
- [History-rule digest-scoped transfer](history_rule_digest_scoped_transfer_20261207.md)
- [Fresh verified-guideline application cohort](verified_guideline_application_fresh_cohort_20261207.md)
- [Verifier-gated guideline application replication](verified_guideline_application_replication_20261207.md)
- [Affine verified-guideline application replication](affine_verified_guideline_application_replication_20261207.md)
- [Affine rule use with independent support](affine_disjoint_support_application_20261207.md)
- [Expanded affine guideline prompt study](expanded_affine_guideline_prompt_study_20261207.md)
- [Certificate-gated affine candidate application](certified_affine_candidate_transfer_20261207.md)
- [Verified applicability edge-case qualification](verified_guideline_applicability_qualification_20261207.md)
- [Verified support provenance bridge](verified_support_provenance_bridge_20261207.md)
- [Context-bound history information-flow audit](context_bound_history_information_flow_audit_20261207.md)
- [Context-bound history score freeze v7](context_bound_history_cpu_score_freeze_20261207_v7.json)
- [History-rule response comparison](history_rule_response_comparison_20261207.md)
- [Prospective history-rule behavior protocol](prospective_history_rule_behavior_protocol_20261208.md)
- [Retained-history rule transfer and error-feedback results](../artifacts/experiments/history-rule-transfer-20261207-selector-gated/RESULTS.md)
- [Bounded applicability certificate implementation](verified_guideline_applicability.py)

No resident behavior was changed. No candidate was granted execution or adoption authority. At the time of that experiment checkpoint, no commit or push had been made.

### Context-bound selector result and next step

The revised public-only owner path has now completed its 54-task CPU replay
and its frozen post-replay score. The selection receipt records no target
scoring-key access; the scorer opened held-out keys only after reproducing the
complete pair roster and checking private context conditions. All 648 outputs
were abstentions for both current-only and history-enabled policies. The
legacy source candidate was correctly withheld in all changed and unseen
contexts, but was also withheld in every recurring context because no retained
candidate carries a recurrence-context binding. Keep that gate strict; this
is missing qualified evidence, not evidence to broaden applicability.

The supplied follow-up audit's executable-candidate architecture is already
represented in the bounded workbench DSL: affine and modular mechanisms,
activation scope, termination conditions, support provenance, ambiguity
handling, and separate authority flags exist. That workbench is not resident
integration and exact-task candidates do not transfer by family label alone.
The highest-value next step is a context-bound source acquisition through the
precommitted 54-slot source cohort, then owner revalidation and a fresh
prospective target test. Those 162 model invocations remain unrun while GPU
inference is paused; do not claim system-level learning or relax the selector
until that evidence exists.

The external solver results support trying this architecture, not skipping its
qualification. ReaComp reports 84.7% on PBEBench-Hard under the benchmark's
example-consistency criterion. Its author response also acknowledges that
91 induction tasks overlap the Hard evaluation set; after re-running selected
programs on 100 unseen inputs per task, exact held-out task accuracy is 51.2%.
Treat it as a design precedent for amortized execution and held-out testing,
not a performance target for SentientOS ([paper](https://arxiv.org/abs/2605.05485),
[code](https://github.com/cmu-llab/ReaComp),
[author response](https://openreview.net/forum?id=L6KjqbN9Mj&noteId=YU4x21YxG2)).

## 2026-12-08 CPU follow-up

The history evidence owner was exercised against two retained records from the frozen affine-vector-check history. After correcting a module-name typo in its score-support loader, both records reloaded through their admission receipts and canonical score projections. Their bundle contained 16 distinct scored examples and induced a unique bounded affine rule candidate. This is source-side evidence only; the candidate remains non-authoritative and non-executable.

The planned source-to-target applicability certificate was not issued. The available `affine-independent-support-contexts-20261207-v2` cohort predates the current support-owner audit contract: its manifest lacks the task-builder fingerprint required by the verifier. The verifier rejected it at the manifest gate before inspecting target support or answer keys. Do not relax this check to reuse the old cohort; rebuild or select a cohort whose manifest binds the current task builder, then rerun the certificate and verify both owners. No target applicability or model-behavior result is established by this attempt.

### Fresh owner-bound transfer check

A fresh synthetic cohort was built after resolving two contract defects found during the attempt: the cohort builder's support-overlap field did not match the verifier's field name, and the history evidence owner imported the experiment store under a misspelled module name. The builder now accepts explicit positive rule mappings and labels those cohorts `explicit_positive_rules`. The frozen cohort uses independently sampled source and target support, with a positive mapping matching the history-induced candidate and six negative contexts.

The synthetic target support owner verified every task. The independently reloaded history candidate selected in the matching positive context and was withheld in all six mismatching contexts. All seven certificates reverified against the source history owner and target support owner; all reported zero source/target support overlap. The operation read no answer keys or target outputs and invoked no model. Since the matching target mapping was chosen after inspecting the source rule and passed explicitly to the synthetic cohort builder, this is a post-hoc contract qualification fixture, not blind transfer evidence. It establishes that the bounded applicability certificate can join these two owner-attested synthetic evidence sources and reject mismatches. It does **not** establish that Hermes behavior improves, that the target support owner is an external evaluator, or that any candidate should be executed or integrated into resident cognition.

Final private artifact: `/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/history-applicability-fresh-support-20261208-v4/`. Cohort manifest digest: `sha256:075c667581fbbb244a329fc586eb131a03bd51796797260263599a6ca07e6e08`. Support audit digest: `sha256:469c18e9dc2b6b07c5cbcb15c8f6488f700659f1d3d16df10da5178fb16abc83`. The answer-free applicability summary is mode 0600; the cohort directory is mode 0700.

### Owner-bound guideline projection and response-prompt preparation

The research adapter now converts a selected, reverified certificate into a task-digest-bound guideline and emits no guideline when applicability is withheld. Its verifier re-resolves both owners on consumption. It returns prompt content only: no computed answers, candidate execution, or resident integration.

Using that projection, the answer-free prompt packet at `/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/history-rule-response-prompts-20261208-v1/` contains seven contexts with the same source candidate bank. The verified selection includes the rule only in the matching target; it withholds it in six mismatch contexts. The matched-condition builder rendered and reverified 14 distinct prompt bodies after condition aliases. Plan digest: `sha256:f5419e75298cbcc243e8c1bdc34369a437781926653815f5569b0b49378807c9`. The original prompt-freeze file SHA-256 is `61e9cb7d89f5e272852c98c4c3e29d39a89bb05dd79daad95efb49be281af53a`. All files are private. No answer keys, target outputs, tokenizer, or model were accessed for this preparation.

The v1 packet was not token-matched and is not an inference-ready freeze. It was superseded by the v2 rebuild documented below, which used the resident CPU tokenizer endpoint and matched prompts before inference. Do not spend more work token-matching v1. The v2 response result found no behavioral benefit and was limited by post-hoc target selection and rule-revealing support in the task context. The next study must use a prospective target cohort, make the committed task identity visible, and keep the target prompt from revealing the rule; keep cohort preparation CPU-only while inference is paused.

### Completed response comparison after GPU release

After GPU access was released, the prompt packet was rebuilt as a private token-matched v2 freeze. The pinned Hermes tokenizer CLI and the resident one-thread, zero-GPU-layer Ollama tokenizer endpoint agreed on a 456-token calibration prompt. The v2 run used the resident CPU endpoint for the full audit and recorded its PID, executable hash, command-line hash, model digest, and CPU/GPU settings. Exact within-task counts were 614 tokens for the four high-scale tasks, 584 for one low-scale task, and 588 for the other two low-scale tasks. All three condition prompts matched within each task. Freeze digest: `sha256:b68a2c496575f5a49eed1270a304e8ed472ece5e8b887c4c90427077e601b16c`.

The seven support-owner receipts reverified before inference. Fourteen governed Hermes calls then completed with valid JSON contracts, no truncation, and no fallback. The run used the pinned Hermes-4-14B Q4_K_M manifest and was configured for 40 GPU layers. All inference receipts were verified before the scoring keys were opened. Private run: `/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/modular-guideline-answers-c9d507e9f21c4820/`.

The no-guidelines arm scored **0/84 correct**, with 48 abstentions and 36 wrong answers. The all-guidelines arm also scored **0/84**; it had 49 abstentions and 35 wrong answers. It fixed no answers and broke none, but changed 47 already-wrong answers to different wrong answers. The selected-guideline policy aliases to all-guidelines for the one positive context and to no-guidelines for the six negative contexts; that derived comparison also scored **0/84**, with 48 abstentions, 36 wrong answers, and no answer changes. On the positive context, both prompts produced twelve abstentions.

The result establishes no behavioral benefit for this packet. Its design has two limits that make it unsuitable as a transfer claim: the cohort selected the matching target after inspecting the source rule, and the visible target prompt already provides the affine rule derivation plus enough correct examples to compute the answers. The prompt also omits the current task digest even though the guideline's applicability condition is expressed in terms of that digest. The model therefore cannot directly check the stated condition from its input. Treat this as a post-hoc synthetic plumbing and behavior observation only.

Before another model cohort, run the target-support-only CPU baseline on the
same frozen requests. The current support suffices to identify each affine
mapping, so a prompt-only treatment can establish a rule-interface effect but
not incremental system-level memory value. Keep the selected-rule comparison
as an interface study if it proceeds. For a memory-contribution study, use a
prospective context contract where current support does not already provide
the same capability, and explicitly handle changed, ambiguous, and no-match
contexts. No GPU window is needed for the CPU baseline or information-flow
audit.

The prompt preparer also has a support-matched Hermes profile via
`--include-current-support`. It binds the same owner-verified support into
both arms, preserving the selected rule as the only treatment difference.
That is a fairer model-interface comparison but still cannot establish
memory's informational advantage on these tasks.

### CPU-only precommit implementation

`freeze_history_rule_transfer_precommit.py` now records the source record IDs,
opaque candidate-digest commitment, seed, probe range, positive/negative
roster, abort conditions, protocol digest, and relevant implementation
fingerprints plus Python implementation/build/platform before the history
cohort builder can run. The builder requires that artifact, rejects source,
runtime, or implementation drift, validates record-ID syntax, and writes the
candidate artifact only after creating the target tasks. Prompt preparation
rechecks the precommit binding. The artifact labels
its ordering as an unauthenticated operator assertion: this worktree cannot
prove it was created before source inspection. No precommit or cohort has been
created with this path, and no source-owner or behavior run was performed.
Static review found that the first builder draft derived the model-visible
task-digest nonce from the public seed and hidden mapping, which would permit
enumeration of the small mapping space. The builder now uses an independent
OS-random 256-bit nonce, keeps it in private task-key artifacts, records the
salt posture in the manifest, and requires that posture in owner-receipt and
prompt-freeze verification. This is a source-level correction only; no cohort
has been generated to verify it end to end.
The cohort builder now completes all seeded support/probe draws and generates
all digest salts in memory before it creates the output directory. An
unsatisfiable sampling range therefore fails without leaving a partial cohort
that blocks a clean retry. This was verified by source inspection and AST
parsing only; the private source workspace was unavailable, so no cohort was
prepared.
The precommit creator and cohort builder now share a lower bound of 108
distinct probe values (nine tasks times twelve probes) and cap the configured
range at 100,000 values. They reject impossible or oversized ranges before
source-owner resolution.
The independent prompt-freeze verifier now checks unique per-task private
nonces and rejects any prompt containing one; its audit receipt records the
nonce count and zero-exposure result. This verifier change is source-fingerprinted
by the precommit, but has not yet been exercised on a generated cohort.
The new [support-only CPU baseline](history_rule_current_support_information_audit_20261207.md)
is a deterministic support-sufficiency/competence control, not a matched Hermes
arm. It reads no historical candidate, mapping registry, support oracle, or
target scoring key. A receipt has now been generated inside WSL for the legacy
Dec 7 v4 cohort as a support-sufficiency diagnostic: unique bounded fits on
9/9 tasks and CPU answers on 108/108 probes. The cohort has no precommit
binding, so this does not qualify as prospective transfer evidence. Receipt
digest: `sha256:c48f1eedcb2b6ad638e49ae207524ee4d1fd7ff1d000d924d528641e56585443`.
Source inspection also confirms that answer prompts receive the task digest,
not the nonce or answer key, and the support-owner audit projection omits both
the nonce and target mapping. The support oracle is read on the owner-verifier
path. These are code-path observations only; they do not substitute for a
private-artifact audit after a cohort is generated.

### Source-run retention cross-check (2026-12-07)

The frozen variable-mapping source runner has an explicit retention bridge:
after an eligible source run, it writes the developmental record through the
resident owner, verifies that a task-family fact was retained, audits the
record's projected source-run score, and binds the record and writeback receipt
IDs and digests into a private score. The experience-packet builder already
verified that the record and receipt were individually valid and score-bound,
but it did not independently check that the record's selected-fact projection
actually contained the same run and score it was about to package.

The packet builder now reruns the read-only `audit_task_family_history_projection`
on the verified record and requires an exact single-experience match for source
run ID, probe/correct/incorrect/abstained counts, zero unknown outcomes, and
history-present score digest. It does not infer or touch the model, the GPU,
the target key, or source execution. This is a CPU code-path hardening only;
the planned 162 source invocations remain unrun while GPU inference is paused.

### Historical-transfer information-flow cross-check (2026-12-07)

I re-traced the exact owner-backed transfer path highlighted in the supplied
review. `induce_verified_history_rule` reopens historical records and score
support through `HistorySupportEvidenceOwner`, then fits the bounded rule from
positive scored examples. `certify_history_rule_applicability` consults
`FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS` only to admit/check the *source*
fixed-family candidate. Its target family is the generic
`integer_affine_prediction`; target-rule selection calls the bounded affine
fitter on support rows already checked against the target support-owner
receipt. No target mapping registry lookup enters that selection branch.
The target cohort builder intentionally uses the known source candidate to
construct its positive matches, however, so this is candidate-conditioned
feasibility evidence rather than a prospective estimate of natural match rate.

Keep the two CPU baselines scoped to their own cohorts. The legacy nine-task
transfer diagnostic had four target support pairs per task; its support-only
solver uniquely fit all nine tasks and produced answers for all 108 probes.
That demonstrates that current support alone already determines those targets,
so it is an interface/capability comparison, not incremental information
from memory. The separate 54-task recurrence-context target has zero support
rows; its no-history baseline abstains on all 648 probes. Those results do not
contradict each other: they have different frozen target contracts. Neither
baseline is a Hermes result. The candidate-conditioned 9-task roster, the
legacy support-rich diagnostic, and the 54-task support-free context roster
must not be pooled or represented as one prospective study.

Source inspection and receipt crosswalk only; no private target key, new
outcome, or model call was opened for this check. The remaining causal question
requires the separately frozen prospective target/source protocol and, for
behavior, a future authorized Hermes window.
