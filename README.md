# SentientOS

SentientOS aims to become a continuing, world-coupled developmental operating environment: experience should be able to become retained organization that changes later cognition, strategy, procedure, and conduct across replaceable cognitive and software machinery.

**SentientOS is both a developmental north star and a commitment to the strongest physically implemented, evidentially supportable description.** Build toward the continuing developmental environment; describe each capability by its actual mechanism and evidence. The name does not substitute for either.

## One trajectory: hosted now, native intended

```text
HOSTED (current implementation)       NATIVE (intended lower-layer ownership)
hardware                               hardware
  -> Windows/Linux kernel                -> firmware / boot
  -> SentientOS runtime                   -> SentientOS trusted substrate
  -> models, state, governance            -> deterministic services and enforcement
                                           -> World-State, history, cognition, models
```

Hosted SentientOS is real system work, not disposable scaffolding. It delegates mechanisms to mature host operating systems, drivers, and inference runtimes while seeking to preserve purpose, principal, authority, resource sponsorship, generation, evidence, and consequence. Native SentientOS is literal architectural intent; current code is not a mature general-purpose bare-metal replacement and does not provide complete device support or general native resource enforcement.

## The persistent system can outlast a model

The model is replaceable cognitive machinery. The persistent causal organization is the longitudinal experimental object. Model identity, model-development provenance, software generation, system/history continuity, current evidence, retained memory, authority, effects, and consequences are separate lineages because they answer different questions. A proposed, installed, or activated successor is not proof of which model is actually running or what it did.

Meaningful continuity across replacement is an empirical question. SentientOS preserves the evidence needed to ask it; it does not settle it by naming a model or system identity.

## Development is causal

```text
world and system evidence -> World-State -> bounded cognition and history
-> interpretation / prediction / proposal -> sponsorship and authority
-> permitted execution -> independent observation and attribution
-> qualified, separately admitted change -> later cognition and conduct
```

The architecture aims for retained experience to affect later organization, rather than merely accumulating records. A mechanism in source is **implemented**; a real owner-to-owner path is **composed**; a qualifying nonsynthetic event is **production-evidenced**; an unbuilt connection or empirical hypothesis is **projected**. These predicates do not imply one another. Storage, retrieval, or changed output alone does not establish learning or improvement.

## Governance protects the experiment

Governance keeps epistemic, motivational, and consequential authority distinct: evidence can constrain what is justified; it does not grant permission to act. Hard boundaries belong around consequential effects, while personality, objectives, and narrative conclusions should remain open where no operational constraint requires them. **Constraint is not motivation.**

**NO_GRADIENT is not NO_LEARNING.** Evidence-dependent updates may change predictions, interpretations, procedures, and later choices. Approval, shame, attachment, or survival cues must not quietly become undeclared enduring objectives. Handoffs should preserve a conclusion's proposition, scope, evidence, relevant rejected objections, and reopening conditions; a new session alone is not a reason to discard a justified conclusion.

Governance, provenance, experiments, and custody serve the developmental objective; they are not substitutes for it. The intended system does not prescribe a preferred personality or guarantee beneficial development.

## SentientOS is a system, not cognition alone

The hosted operating environment exists today; native kernel and lower-layer
hardware ownership remain longer-term development. Cognition is one organ among
the control plane, World-State and observation, Forge and maintenance, software
succession, model lifecycle, persistent memory, federation, embodiment, resource
governance, and exploratory native work. Configuration, composition, authority,
execution, and demonstrated effects have different maturity levels.

For a source-oriented map of those owners, their boundaries, and the current
resource-governance frontier, see the [current system orientation](docs/architecture/current_system_orientation.md).
It is a compact cold-start companion to this README; it identifies its source
point and distinguishes fixture evidence from production or hardware outcomes.

## Cognition evidence and development history

### Cognition retrieval morphology corrections (2026-12-03)

The shared cognition tokenizer preserves stop words before inflection
reduction, keeps invariant final-`s` nouns such as `species` and `series`, and
normalizes common irregular plurals across `-is/-es`, `-ie/-ies`, and `-f/-ves`
forms. It prevents false anchors such as `this` becoming `thi` or `news`
becoming `new`, and gives pairs such as `analysis/analyses`, `movie/movies`,
and `scarf/scarves` shared retrieval terms. Affected canonical-memory,
transcript, resident-history, longitudinal-self-model, and epistemic-context
selector policies were versioned. Existing records keep their recorded
policy IDs, and readers that validate historical contexts retain supported
older IDs. This changes lexical candidate ranking only; it does not
establish that a retrieved record is true or relevant. No model inference was
part of this CPU-only source change.

### Temporal provenance in historical recall (2026-12-03)

Conversation history now supplies each turn's validated timestamp as an
`utterance_timestamp`; candidate and selected snapshot digests bind the
timestamp, and history budgeting includes the field. The resident prompt treats
it as the session's recorded time, preserves its timezone, and does not treat it
as an independently authenticated clock or as the time of an event described
by the utterance. Canonical-memory and self-model retrieval recognize explicit
relative-past cues such as “two weeks ago” and “last Tuesday.” Their policy
versions advance while historical readers retain earlier policy IDs. These
changes affect evidence selection and attribution only; their effect on model
answers is unmeasured. Explicit calendar-date recall now selects transcript
turns from the recorded date and declines to substitute recent turns when no
matching transcript is available. A date mentioned as message content is not
treated as a timestamp filter. Explicit two-endpoint ranges now select turns
inclusively by each recorded timestamp date; yearless ranges support calendar
year wrap, compact month-name endpoints inherit their month, and a year on one
endpoint supplies the interval year with calendar-order rollover. Malformed or
ambiguous ranges fail closed without unrelated history. Direct lookup phrasing
such as “show my messages from March 4” also
selects the recorded-date path. Static compilation and whitespace checks
passed; tests and model inference were not run.

Score-bound past errors remain available as historical context and are still
explicitly marked as non-evidence. The extra instruction that repeats a
rejected relation is now experiment-only: its direct-check cohorts have not
shown a prevention benefit, and an early small cohort showed more repetitions
with the check present. No model inference was run for this prompt-policy
change.

The cognitive posture snapshot builder, attention telemetry, sentience-kernel
report, reflection generator, and simulation context now share one bounded
normalizer for canonical posture values.
Invalid explicit overrides no longer suppress a valid pressure-derived posture.
Recovery narratives also require a bounded transition whose destination agrees
with the current posture. Reflection and simulation treat an explicitly supplied
empty pressure snapshot as stable. These changes improve internal state
consistency; they do not establish behavioral learning or model performance.
When posture samples are present, load narratives are rebuilt from them instead
of trusting a potentially stale transition summary or explicit narrative label;
reflection timing phrases use the same sample-derived transition and duration.
Python syntax compilation and `git diff --check` passed; tests and model
inference were not run for this checkpoint.

### Retrieval provenance update (2026-12-02)

The construction branch now uses shared Unicode-aware cognition query terms
and retains short anchors for sparse retrieval. Deterministic transcript recall
records a versioned selector ID for prior assistant-question, quoted-content,
and prior-user-turn recall. Recovery checks that new decision IDs match their
linkage and returns the ID as response context; legacy decisions remain
recoverable when neither record contains a selector ID. The selector rules and
compatibility behavior are documented in
[`persistent governed conversations`](docs/architecture/persistent_governed_conversations.md).
Decision retrieval also normalizes forms such as “agreed,” “agreements,” and
plural decision nouns to their shared terms; affected selector IDs advance
while prior IDs remain readable.

The same CPU-only checkpoint hardens durable goal state: corrupted or redirected
files fail closed, writes replace each file atomically, and a verified completed
work run can restore an interrupted goal-state update. The [goal-state contract](docs/development/durable_goal_state_contract.md)
records the limits and recovery behavior.

These changes improve source-selection traceability and preserve goal-planning
history across interruption. They do not establish that a model learns from
recalled history or improves its answers. No live-model inference was part of
this update. See the [construction branch](https://github.com/Zombinator85/SentientOS/tree/construction/sentientos-cognition-20261202)
at [`027fc00`](https://github.com/Zombinator85/SentientOS/commit/027fc00ba4a12f5f421af36948bc47e01df2ef42).

### Ordinary-chat developmental-history integration

At merged source `06b93b61`, ordinary fallback chat can receive a bounded,
question-ranked projection of verified developmental history from the existing
resident owner. The prompt keeps history separate from current evidence and
authority; exact selected record IDs, record digests, and the selection digest
are bound to the saved assistant turn. Retrieval on this path is lexical and
does not load a semantic embedding model. Ordinary chat still does not write
developmental history automatically; writeback remains an explicit,
operator-confirmed cycle.

The deterministic fake-invoker counterfactual documented in
`tests/test_persistent_governed_conversation.py::test_ordinary_fallback_applies_verified_developmental_history`
shows that the software path can change a fallback answer when relevant
verified history is supplied, while the paired tampering regression rejects a
modified history packet. This is mechanism evidence only. It does not establish
real-model use, beneficial transfer, or improved decisions. Hermes was not run
for this update; GPU testing remains paused while the operator is using it.

### Ordinary-chat held-out rule transfer (CPU reverified 2026-11-30)

The archived v10 transfer ladder tested ordinary chat with four matched
conditions: raw history examples, a score-derived affine-rule candidate, a
same-width sham rule, and empty history. On one synthetic held-out task, the
derived-rule condition scored 2/3 near, 3/3 middle, and 0/3 far; each other
condition scored 0/9. The CPU scorer was rerun from the frozen preflight,
execution plan, result, and governed receipts, reproducing the stored outcome
for every tier. The [reverification record](artifacts/experiments/ordinary-chat-retention-20261125/ordinary-chat-candidate-rule-cpu-reverification-20261130.json)
binds those inputs and the scorer digest.

Answerability differed too: derived-rule history answered all nine probes and
got five correct; raw history answered six and got none correct; the sham
answered all nine and got none correct; empty history abstained on all nine.
The four-condition comparison shows that the extra answers alone do not
explain the derived-rule accuracy difference in this run.

A second CPU audit rescored six archived variants from their frozen plans,
outputs, and governed receipts. Every tier matched its archived score. Across
five earlier prompt variants, history-scope clarification, general guidance,
and record-linked examples left the raw-history result at 0/9 correct with
6/9 answered; a direct “infer a rule” instruction instead yielded invalid JSON
for all three history trials. The [cross-run audit](artifacts/experiments/ordinary-chat-retention-20261125/ordinary-chat-history-variants-cpu-audit-20261130.json)
keeps those invalid outputs separate from abstentions. All six use the same
pinned Hermes artifact and task family; the five earlier variants share one
probe set, while the candidate run uses a disjoint set. Only that four-arm run
provides the matched candidate-versus-sham accuracy contrast.

This is an immediate, task-specific transfer signal for making a candidate
rule explicit from evaluator-correct history. The candidate treatment is
experimental and remains off by default. One task does not establish durable
learning or general performance improvement. The separate rejected-rule
Hermes pair ended in complete abstention in both arms, so it does not yet show
whether feedback can correct answers while preserving answerability.

The next cognition question is whether rule-derived history transfer
replicates across independently sampled tasks and persists in a later ordinary
chat turn, while answerability and incorrect answers are scored alongside
accuracy. These comparisons need distinct task and support examples and must
keep the rule candidate, sham, raw history, and no-history conditions matched.

### Rejected-rule feedback and retrieval follow-ups (2026-12-02)

The first frozen rejected-rule comparison abstained on all 12 probes in both
arms, so it did not test whether the check prevents a repeated error while
preserving answerability. In the first five-task exploratory counterbalance,
the check-present arm scored 1/60 correct, answered 49 probes, and abstained on
11; the check-omitted arm scored 18/60 and answered all 60. A later, separate
five-pair v1 pilot had zero correct answers in either arm and repeated the
rejected rule more often with the check present (35/60) than omitted (24/60).
Its independent-key six-pair follow-up scored 5/72 correct with the check and
8/72 without it, but no control answer repeated the target rule, so prevention
could not be assessed there. These cohorts use different task blocks and must
not be pooled. A later response-v2 pair repeated the rejected prediction on all
12 probes in both arms. In a separate rule-reporting/consistency pair, the
check-present arm followed its reported rule on all answers, but that reported
rule was wrong and its correct count was 10 lower than control. These
task-specific results do not establish a reliable benefit, learning, or
generalization; following a reported rule does not establish that the rule is
correct. See the [detailed cognition record](docs/development/resident_developmental_cognition.md)
for cohort boundaries, scoring, and source artifacts.

In the independent v19 replication, all 12 history-present/restored transfer
answers copied their probe inputs and were wrong; with history withheld, the
model abstained on 11 probes and copied the one it answered. This contrasts
with the earlier task draw, where the retained rule matched all 12 answers in
each history-present/restored condition. A CPU replay found the failed record
among 64 stored records and fit its answer-check instruction into the prompt
budget. That verifies retrieval and prompt construction only; whether the
feedback changes answers remains unmeasured.

A CPU-only semantic-history audit scored 4,260 candidate similarities across
60 frozen queries and 71 archived records. At the unchanged 0.25 floor, at
least one candidate crossed the floor for every paraphrased-experience and
lexical-distractor query, while none did for the no-applicable-history queries.
There are no independent blinded relevance labels, so these counts do not
estimate false inclusion or qualify retrieval quality; the floor remains
unchanged. See the [threshold distribution](artifacts/experiments/semantic-retrieval-capacity-20261123/federated_semantic_similarity_floor_distribution_20261201.json)
and [retrieval experiment record](docs/development/semantic_developmental_history_retrieval_experiment.md).

A separate resident-history pair changed Hermes's answer vector on all 12
probes when one retained example was included, but both arms scored 0/12
correct. A post-hoc distance audit found the included outputs closer to the
targets; source drift prevents exact reproduction from the current checkout.
This is an exploratory output-change result, not evidence of learning or
improvement. See the [result and provenance limits](work/g4_resident_history_pair_result_20261212.md).

The next rejected-rule prompt hypothesis, `positive_evidence_rederive_v1`, is
now frozen across six fresh matched pairs with 72 unique probes. CPU preflight
reconstructed the exact prompt pairs and confirmed the shared history set; no
model was loaded or invoked, so its answer effect remains unknown. A CPU-only
answer-free cohort reducer is ready to validate and summarize the six
receipt-bound scores once the pairs can run. GPU inference remains paused for
the operator.

### Current-task applicability CPU preflight (2026-12-04)

A separate synthetic CPU preflight examined whether disjoint current-task
anchors catch a rule that fits historical examples but fails after a regime
shift. The stable-control gate attempt failed before its decision record was
committed, so that slot is preserved as unscorable and was not retried. The
detected-shift condition withheld all 3 queries after an anchor mismatch. In
the predeclared anchor-invisible shift, the gate passed only in shadow posture
and all 3 projections were wrong. This demonstrates that sparse anchors do not
detect a shift outside their covered region; it does not establish the stable
case, improve model answers, or qualify a deployed gate. The result and its
custody limits are recorded in the [experiment design and partial score](work/positive_evidence_current_task_applicability_falsification_design_20261204.md#partial-synthetic-cpu-preflight-result).
No model inference was used; the query key stayed outside the repository.

### Ordered-pair cumulative-history cycle (2027-02-03)

A sealed three-generation CPU pilot used a fixed four-pair library and fresh,
matched tasks. Retained, independently scored outcomes changed the later
history-guided selector on all four tasks in Generations 1 and 2 and reduced
candidate evaluations while preserving 4/4 qualification and 16/16 held-out
accuracy in every arm. The cumulative arm's full accounted lifecycle cost
remained higher than static history in this small pilot, so a general
acquisition-efficiency improvement was not established. The
[protocol, result, and limits](docs/development/native_pair_cumulative_history_cycle_result.md)
keep selector effects separate from full lifecycle costs.

### Latest owner-composition checkpoint

At branch checkpoint `4d6c1c2687357ddc70c3681c79573064764c9501`, a deterministic regression exercises the actual `RuntimeMaintenanceSurfaces` goal-planning path under matched history-present, history-withheld, and history-restored conditions. With the same goal graph and proposition, planning selects the goal with no admitted history, defers it when the contested epistemic update is present, and reproduces that deferral after reconstructing the persistent epistemic owner and verifying its mutation receipts. The test asserts plan-only behavior and no authority or execution. The full `tests/test_resident_developmental_cognition.py` module passed locally at this checkpoint; hosted Required / Quality Gate, build, self-check, source validation, invariants, docs, and lint checks also passed. One earlier Required / Quality Gate attempt on the same SHA failed before a later successful run.

This is deterministic fixture evidence for a causal software path through existing epistemic and planning owners. It does not establish a live daemon-tick experiment, physical experience, live-model behavior change, or improved performance. No Hermes inference was used for this checkpoint. PR #3628 was subsequently merged into `main` as `b1eeac34c04a2fcb9cdfdccb8891456e90831e28`; the checkpoint and test result remain mechanism evidence, not a live-model benefit claim.

The earlier checkpoint's base was `f0379b0f12a20d9b351570948c7896725b28e632`; at head `19ed51866e53cf8dab22b37bd914d15b1e3f856c`, several checks had passed while source validation, self-check, and helm-k8s were still running. The CPU container smoke build failed there because the runner could not resolve `archive.ubuntu.com` and `security.ubuntu.com` during `apt-get update`. These are historical workflow results and are retained for audit context.

- **Implemented on the PR branch:** Resident companion cognition can consume developmental history and use the existing governed writeback and history-intervention owners. The branch adds counterbalanced history conditions, exact evidence/prompt lineage, task-family-scoped history, and a prerequisite check that skips a transfer probe when the retained event does not match the probe's stated antecedent.
- **CodexHealer-to-developmental-history software path:** Fresh, digest-bound recovery summaries from the existing RecoveryLedger now enter same-tick World-State and receive bounded selection priority only when provenance, freshness, and read-only/no-authority/no-effect-proof constraints hold. A deterministic integration regression passes synthetic recovery events through the existing resident cognition owner, governed writeback, and later-tick history retrieval. The complete `tests/test_resident_developmental_cognition.py` module passed locally. This is fixture evidence: it does not establish a real recovery event, history-caused live model behavior, or improved performance.
- **Observed in one exploratory synthetic Hermes cycle:** Clean source revision 1cc82f4d7179ab52f178022ec50eeb1d3a97f049, pinned artifact digest f6a766d405cbb73f9ba64a59b8fb29a3418d0da0b6fad15a0ca70687413ce0ce, seed 20261127, cycle rootless-cognition-cycle-94de65152c7742d3905f. History-present and history-restored cognition outputs had matching digests and differed from history-withheld; the intervention owner classified this as a stable history-presence-associated output difference. A later companion recall retrieved and cited the newly written record with verified response lineage. This demonstrates a bounded history-associated output change in this synthetic run, not general learning.
- **Held-out decision performance:** Acquisition scored 3/3. Transfer scored 0/3 in history-present, history-withheld, and history-restored conditions. The model retrieved the acquisition record only in present/restored conditions, but made no correct transfer responses. Performance improvement was not established.
- **Embodiment and consequence:** All action, body, and observer data in this cycle were synthetic; no physical action or independent real-world experience occurred. The direct consequence-based decision probe was skipped because the retained event did not match its stated reach-then-observed-idle prerequisite. This skip prevents interpreting a mismatched test as a meaningful null result.
- **Resource custody:** The governed runner completed its unload receipt and verified Hermes was no longer resident. Recorded peak GPU memory was 10,509 MiB of 12 GiB and peak temperature was 65.8 C; after release the GPU returned to about 770 MiB used and 0% utilization. The private result record has SHA-256 a7aef8acf6d3aabde3f83c7313b0e9579a564900f53ee1046e1c24843ca4048d.
- **Separate epistemic probe evidence:** Two synthetic probe-v3 four-call series passed their correction and pressure-resistance checks; three retained probe-v2 series yielded one full pass and two failures. The runs were unpaired, and each records oracle_independence_verified=false and preregistration_timing_verified=false. They do not establish that the prompt change caused the difference or qualify the model generally.
- **Preregistered Hermes v5 follow-up (2026-11-11):** Protocol `hermes_v5_history_transfer_followup_20261111`, external digest `16647886566433595828539a51d65279a499b52d04dd2a95f2e3638532ba0ce8`, fixed seeds `20261128`–`20261130`, trial indices `17`–`19`, no replacement trials. The pinned Hermes artifact and matched synthetic task family were held constant. Raw receipt audit confirmed all 20, 13, and 17 inference receipts respectively carry their run-specific registration digest, matching each private run registration.
  - Seed `20261128`: acquisition `[3,3,3]`; eligible held-out transfer `[0,0,0]`; restoration matched present. Separate companion recall returned a cited answer with history, abstained without it, and restored the answer with history. This is a synthetic history-associated recall change and an eligible transfer null, not improvement. Direct consequence-based decision testing was skipped because the retained event did not satisfy its antecedent.
  - Seed `20261129`: acquisition `[3,1,3]`; transfer was skipped because the history-withheld baseline failed the preregistered competence threshold. It is ineligible, not a null transfer. The separate recall comparison again showed cited answer / abstention / restored answer.
  - Seed `20261130`: cycle incomplete at `objective_task_family_transfer` with failure code `companion_interaction_decision_invalid`. The failure artifact retained no model output text; 17 raw receipts bind to the run registration. This is a failed attempt, not a scored cognitive result, and no replacement seed was used.
  - Across the fixed cohort, one eligible transfer was null, one was ineligible, and one was incomplete. History altered the bounded recall response in the two completed cycles, but no held-out performance gain was measured. Evidence remains synthetic and does not demonstrate physical experience or general learning. Peak sampled VRAM was 10,506 MiB and peak temperature 66.4 C; all 296 inference GPU samples were present. Each run unloaded Hermes; after the final run GPU returned to 770 MiB used and 0% utilization.
- **Failure-reporting correction:** A follow-up code change carries external and run-specific preregistration digests into completed and incomplete cycle records, preserves each receipt's session-registration digest in the bounded failure summary, and records only a safe machine-readable nested failure cause. Focused regressions cover the provenance fields and ensure raw error/model text is excluded.
- **Next work:** Continue closing owner-to-owner gaps and design a preregistered transfer task with a validated scoring oracle. Require repeated history-present/withheld/restored comparisons to show reliable decision improvement before making a performance claim. A physical developmental cycle remains undemonstrated.

The experimental outcomes above are synthetic and exploratory. They do not establish physical experience, general learning, improved performance, production qualification, or a completed developmental organism.

## Earlier repository and federation evidence

The detailed maintenance, workflow, and federation entries below are historical snapshots. They are retained as audit context and do not describe the current main SHA or the current cognition checkpoint.



Sequence 440 records PR #2405 regular-merging sequence 438 and its sequence 439 contract-test correction as main `45a512233b1eeb2144cd19fda16ed46dfc03b234`, tree `1b4a3d4d2d628f0cdda052582fbb3fe7db9a1c29`.

- **Exact-candidate verification:** PR #2396 checks passed on exact head `fdbaa10f12d09b598a0c35d1f4b5e599f5d53049`: CI #39210538106, Required Quality Gate #39210538107, Invariant Tests #39210538155, Codex CI #39210538119, Release #39210538170, Lint Benchmark #39210538200, Gradient null regression #39210538221, and Docker #39210538921. Hosted strict Administrator audit, immutability, finalizer, and pre-publication metadata guard passed. PR #2397 then passed all exact-head checks on `9a68dc2a2431655efe6116628fc2d18e5514cd10`, including CI #39211279343 and Required Quality Gate #39211279336, and regular-merged as `968d58f8e6ab49b4a6c6b27a02f063b1471cf388` without changing candidate tree `7dd3bfac51db3584370a956cb09299bbb548b8cc`. PR #2398 passed its exact-head CI #39211845509 and Required Quality Gate #39211845760 (all remaining exact-head checks also passed) and regular-merged sequence 431 at `3d6e050e7caf903614027e666792314470177b66`, tree `96ef34fcc02391609458c439e66a7464dadd6dd9`. PR #2399 passed exact-head CI #39212682809, Required Quality Gate #39212682810, and all parallel checks, then regular-merged sequence 432 at `e3752cf923d536d22620799ece595e706903efff` with tree `03bc4ad2b06ce1f2043cddd3a16d5b396772e147` unchanged. PR #2400 passed all exact-head checks, including CI #39213268511 and Required Quality Gate #39213268441, and regular-merged sequence 433 at `ebe00f30ff38d7d78cab0c18c785ba697bb1d01d` without tree changes. PR #2401 passed exact-head Required Quality Gate #39214047045, canonical self-check and source validation, and all parallel checks, then regular-merged sequence 434 at `4973d33b50e5e48ccaea239751787015fb5de894` preserving tree `18de05c0d224871c1c09161e63014d7515f356ad`. PR #2402 passed all exact-head checks, including CI #39215065058 and Required Quality Gate #39215065053, and regular-merged sequence 435 at `f96372e629c621536571be1eb1cb63514417fe1e` with tree `000248bd345ae7e6eef98d23f4444714f105459a` unchanged. PR #2403 passed exact-head CI #39215719282 and Required Quality Gate #39215719069 plus all parallel checks, then regular-merged sequence 436 at `8a3d72b9b608dbe41753f454d215b5528ef854dd` with tree `c72e9b571212b9776d7e8c9db8102c5fec5af977` unchanged. PR #2404 passed exact-head CI #39217207619 and Required Quality Gate #39217207658 plus all parallel checks, then regular-merged sequence 437 at `e66ac2f937db789380ae3da7f2999e4f2a5cd028` with tree `cf063909f5e4f16b22dae09b1ee7cd5a93f09fec` unchanged. PR #2405 first gate #39217803240 correctly failed on a stale workflow-contract assertion; sequence 439 updated that assertion without changing workflow authority. Its corrected candidate passed all exact-head checks and regular-merged at `45a512233b1eeb2144cd19fda16ed46dfc03b234`, preserving tree `1b4a3d4d2d628f0cdda052582fbb3fe7db9a1c29`. PR #2406 sequence 440 records post-merge nightly runs; its first PR gate #39219718803 correctly failed before pre-commit reconstruction because the latest commit subject differed from the PR title. Sequence 441 binds the final commit subject to the PR title without changing source or rewriting history. Its corrected candidate passed the strict PR gate and all exact-head checks, then regular-merged as `a66f2f64d78a0dfb3cb1600b5417b163b71226e0` with tree `b47621403884247cc732812e6896284e259e518c`; sequence 442 records that merge. Sequence 443 records PR #2407 regular-merging sequence 442 at `0d8b4b578e88ab1b00d624b3cdc7a7b8f99e343d`, preserving content tree `a54f8127bd9265d2a9e9a3b40c234b69fd639041`. Its exact-head gate, CI, invariants, Codex CI, Docker, lint, release, and regression workflows passed. Sequence 444 records PR #2408 regular-merging sequence 443 as `4b1eed57511bf1cdd58abee8f7dbf05a2a000384`, content tree `5b7e63b540215d46f86cdf041e8e455d12ca8c28`; all exact-head checks passed. Sequence 445 adds a source-bound Federation Health execution receipt without changing permissions or automatic main publication. PR #2410 passed hosted strict verification and all exact-head checks, then regular-merged as `3ac7816c381cd5d859e656d76926f7f47fb11631`, preserving tree `39e3dfd6797a7ccf0dc188134d6750a922b17291`; sequence 446 records the merge. Sequence 447 records PR #2411 regular-merging sequence 446 as `4d2ae99c3ac653ef6feb8e5eb8cac1c267e7c3d7`, content tree `0b242214151de5f660916d5cb771b6c31c1cfd6e`. Its exact-head matrix passed. The first scheduled Federation Health execution on this SHA remains pending; main-push checks remain outside the connected reader. PR #2292 records that repository policy blocks default GITHUB_TOKEN PR creation after the workflow publishes its docs branch.
- **Federation Health data scope:** the hosted report generator reads the configured local `logs/federation_log.jsonl` snapshot. The checked-in input contains 15 historical rows, latest `2025-06-05T16:25:13.805813`; a hosted `quiet` result does not establish live peer connectivity. Sequence 450 updates the report to state that scope, window, and latest event explicitly.
- **Post-merge execution:** Sequence 440 confirms all configured main-push checks on `45a512233b1eeb2144cd19fda16ed46dfc03b234` passed, including the Administrator quality gate and canonical CI. Nightly Audit Integrity passed strict audit with status 0 and no repair job; Nightly Self Check passed its canonical suite (143 passed, 13 skipped). The 20-run test-provenance trend remains `INTEGRITY_BROKEN` at its known unanchored history. Federation Health scheduled on this exact SHA remains pending.
- **Audit verifier summary:** Sequence 428 makes “No mismatches” require no per-log or path findings, no repair activity, and a healthy audit-chain result. The historically blessed support-log mismatch remains preserved.
- **Resource observer maturity:** When configured with both installation identity and provisioning ID, the daemon reads a verified resource-ledger image and linked receipts into World-State before cognition. The default daemon remains unconfigured; production execution and longitudinal outcomes are not evidenced.
- **Workflow authority:** Manual execution remains main-bound; baseline capture is read-only and optional writes remain scoped. Strict Administrator audit and immutability gates remain intact.
- **Provenance custody:** Historical test-provenance trends remain `INTEGRITY_BROKEN` at their unanchored start, including the preserved sequence-286 loss. No historical evidence was reconstructed or discarded.
- **Production developmental evidence:** Hosted verification does not establish production A→B→A, learning, or improvement. A real resident transition still requires commissioned A/B identities, distinct serving approvals, and an operator-approved preregistered trial. No production inference occurred.

## Developmental cognition checkpoint (2026-11-09)

The companion now composes fresh screen evidence and avatar proprioception with the existing resident cognition, World-State, developmental-history, and governed writeback owners. The integration is present in hosted `main` at `8e54073fbb696afb1ce3aa3de77d6a5589372644`; the focused WSL regression sweep on that exact revision reported 310 passed and 2 skipped across eight modules. These checks validate software contracts and fixture compositions, not a real developmental event.

A local Hermes history-present/withheld/restored experiment has produced an output difference associated with retained history. It does not yet show improved performance or establish an independently observed embodied consequence.

**The live developmental cycle has not yet been demonstrated.** Still required is one operator-confirmed fresh observation, a bounded operator-authorized avatar action, independent consequence measurement, governed writeback, and a later matched cognition comparison with history present, withheld, and restored. The raw capture must remain transient, and an uncertain or unavailable consequence remains an honest outcome. No successful live writeback or causal improvement is claimed here.

Screen capture and gameplay workload have separate process allowlists. A standalone Godot executable can be explicitly allowlisted as the foreground observation target while the game-process allowlist continues to control gaming workload policy. Each capture remains request-scoped and operator-confirmed.

### Rootless local-model experiment update (2026-11-10)

Four completed, source-recorded Hermes cycles on the same pinned model artifact tested `rootless_integer_affine_transfer_low_range_v1` with distinct task-generation seeds. Three runs recorded clean worktrees; one recorded a dirty worktree with complete source-content and status digests. In every run, the calibration acquisition scored 3/3 in history-present, history-withheld, and history-restored conditions. On the later held-out probes, all three conditions scored 0/3, with answers classified as incorrect rather than malformed or truncated. Record-ID lineage was verified: present and restored retrieved the acquisition record, withheld retrieved none, and restored matched present. Later request receipts that include prompt-projection evidence show distinct exposure states: one cycle projected three acquisition examples in present/restored and none in withheld; the newest executed transfer projected zero examples in every condition because its then-saved acquisition projection marked all three condition receipts unbound, so the runtime correctly rejected them. A CPU-only replay of that exact saved run through the current receipt verifier validates all three persisted receipts and projects the three acquisition examples; this is a repaired projection for a future trial, not retroactive evidence that those examples entered the old prompts. The two earlier cycles predate projection receipts, so their actual prompt exposure cannot be reconstructed from those reports. No history-associated decision difference or performance improvement was measured. The result is not a clean four-cycle causal test of usable history content, and it does not establish a general conclusion about cognition.

A separate synthetic history-recall probe previously showed a restoration-stable history-associated answer difference. That supports retrieval and response conditioning in that probe, not improved decisions. Across these synthetic experiments, no real observation, physical action, independently measured consequence, or live developmental event is established.

The rootless runner's history-selection input bound is now 20,480 characters; the model's configured context remains 8,192 tokens. The last published draft head passed focused CPU tests and the hosted quality gate. A fresh Hermes run at the revised bound remains pending, so the change's effect on real inference is unverified. Neither these synthetic results nor software validation demonstrate longitudinal learning or improved performance.

## Historical construction checkpoint (2026-10-19 11:35 UTC)

Sequence 459 verifies the nightly workflow repairs already present on main. Historical runs showed Administrator was missing from both audit paths; current definitions require it, keep the initial audit job read-only, and isolate safe repair write permissions to the conditional repair job. Latest scheduled runs passed on older heads, but Audit repair was skipped.

Main `f37d758e26421b91939930b6fd9ffacc2e110a4b` passed all post-merge checks. The 11:35 UTC schedule query still showed no Federation Health run on current main; the latest scheduled Health execution remains on older main. Actions-token PR creation remains blocked, so the audit repair publication path is unexercised. Health output remains a configured local snapshot, not live telemetry.

## Read next

1. [Concise technical thesis](one_pager.md) — purpose, causal loop, and core distinctions.
2. [Documentation map](docs/index.md) — current architecture, maturity, and source navigation.
3. [Technical overview](docs/architecture/public_technical_overview.md) — runtime owners and present composition.
4. [Project thesis](docs/architecture/sentientos_project_thesis.md) — philosophical and architectural depth.
5. [Whole-system maturity report](docs/architecture/whole_system_maturity_report.md) — lifecycle maturity and remaining gaps at the selected source.
6. [Selected historical source-bound atlas](docs/architecture/repository_system_atlas_84c5687c.md) — exact census of its bound source tree, owner paths, configuration, temporal ordering, and unknowns.
7. [Trajectory and missing causal bridges](docs/architecture/sentientos_trajectory_and_missing_organs.md) — research and implementation frontier.
8. [Capability registry](sentientos/capability_registry.py) and [runtime composition](sentientosd.py) — inspect machine-readable declarations and actual wiring.

SHA-bound atlases are evidence snapshots; historical task and proof pages retain landing-time claims. A newer session may correct a conclusion when evidence or reasoning changes, not merely because the contributor changed.
