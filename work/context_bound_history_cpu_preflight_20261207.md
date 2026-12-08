# Context-Bound History CPU Preflight — 2026-12-07

## Result

The frozen target cohort has a valid current-information baseline, but the
available retained candidate is not eligible for this cohort's support-free,
context-bound tasks. The CPU applicability path correctly withholds it. This
is an applicability result, not evidence that history improves answers or that
Hermes can use the rule.

## Evidence

| Check | Result |
|---|---|
| Frozen target owner audit | All support-owner receipts verified; context-roster binding verified. The audit reports no scoring-key access, held-out-output access, or inference. |
| Target roster | 54 tasks: 18 recurring, 18 changed, 18 unseen. The baseline's target-manifest digest matches the frozen manifest. |
| Current-only baseline | Digest valid; 54 tasks and 648 probes; all answers abstain. The artifact records zero support rows and no history-candidate, target-output, or scoring-key reads. |
| Live history inventory | 64 records yielded 21 owner-verified candidate facts: 7 unique-rule candidates and 14 insufficient-support candidates. All 7 supported candidates induce the same rule; all 21 facts lack recurrence-context bindings. |
| CPU pair replay | All 54 frozen tasks and 648 probes were checked with the one-candidate bank. No task selected a rule; both policies abstained on every probe. Candidate-level applicability was `withheld_changed_recurrence_context` on all 18 changed tasks and `withheld_recurrence_context_mismatch` on the 18 recurring and 18 unseen tasks. |
| Private replay receipt | Digest revalidated; file mode is `0600`; task and probe counts match the frozen roster. It records no scoring-key, held-out-output, or model access. |

The inventory receipt is
`history-affine-candidate-diversity-cognition-20261207-v1.json`, digest
`sha256:fbd3a937bf91c4baf38dcad7a4953a5c7dc0988486c00e3d8c153cf65b8d51da`.
Its digest and `0600` permissions were rechecked. It retains neither source
answers nor model inference results.

The precommitted new source cohort contains 54 slots and plans 162 model
invocations. Its precommit says new source inference has not been performed.
The retained archive has neither context-bound candidates nor distinct
supported rules, so it cannot supply the candidate bank required by this
target cohort.

## Frozen source-acquisition schedule recheck

The private source cohort plan was reconstructed from its matching roster and
commitment key using `prepare_variable_mapping_source_task.py --verify-cohort`.
It verified 18 pairs and 54 slots without inference. The existing execution
schedule was then revalidated in `--verify-existing` mode against that plan,
roster, and key. Its digest is
`sha256:30a6c8546f6ae349b2b805b829c809b839f61b2cffd1ef83398192ac1399d5dc`.

The schedule has three fixed batches of 54 model calls each: 18 source slots
with the three frozen history conditions per batch. Its per-call timeout is
180 seconds, so the sum of model-call timeouts is 2 hours 42 minutes per batch
and 8 hours 6 minutes total. That is not the complete subprocess wall-clock
ceiling: the pinned schedule runner gives each source slot an outer timeout of
three 180-second calls plus 120 seconds of overhead. Across 54 serial slots,
those subprocess deadlines sum to 9 hours 54 minutes, with schedule-level
validation overhead in addition. These are timeout ceilings, not measured
runtime.

Although the schedule labels those calls as three batches, the pinned runner
flattens all batch slots and executes them serially in one invocation. Its CLI
has no batch selector, and it refuses to start when the ledger already exists;
the runner stops at the first failed slot and does not resume. Therefore the
three labels are not safe restart boundaries. An interruption or failed slot
can leave an incomplete ledger that this runner cannot continue, and rerunning
from slot one is not an authorized recovery path. The 9-hour-54-minute ceiling
is longer than one five-hour usage window, but the schedule alone does not
establish whether a local child process would survive a ChatGPT usage pause.
Do not infer that behavior either way. If inference is later authorized, first
choose an execution arrangement that can truthfully preserve and recover the
frozen per-slot receipts, or reserve a continuous window for this all-at-once
runner; do not change the frozen cohort or silently split/retry it.

#### Five-hour window option (not yet executable)

The frozen schedule's batch boundaries offer a possible way to fit execution
into separate operator windows without changing task order or model conditions.
Each batch contains 18 source slots. A slot's outer deadline is three
180-second calls plus 120 seconds, or 11 minutes; therefore one batch has a
3-hour-18-minute sum of slot deadlines. Three such batches account for the
9-hour-54-minute total above. This is a timeout calculation, not a measured
runtime or a guarantee that a batch finishes within five hours: schedule and
per-slot validation overhead is additional and not separately bounded here.

The current runner cannot use this option. A separate coordinator prototype
now exists at `work/run_variable_mapping_source_execution_windowed.py`. It
keeps the pinned source checkout untouched, revalidates the schedule and clean
source revision, launches the pinned one-slot command, and accepts resume only
from a completed whole-batch ledger prefix. The prefix parser rejects failed,
out-of-order, or uncertain slots; it never retries. The final ledger uses the
existing full-schedule schema so the existing auditor can verify it after all
slots finish.

This prototype has not been run or frozen for inference. It still needs a
focused verification of the partial-prefix cases, failure paths, and
final-ledger compatibility before a versioned execution freeze binds its
implementation and the existing schedule digest. Manual source review found
and closed a stale-prefix race: after acquiring its exclusive lock, the
coordinator now rechecks the ledger prefix and revalidates the cohort, schedule,
model manifest, history boundary, pinned checkout, and next-batch plans before
allocating any slot. This is still source review, not behavioral verification.
Its `--preflight-only` mode is also implemented: it reports the next batch and
timeout ceilings plus cohort, schedule, source-revision, history-boundary, and
model digests after validating the same private inputs, without creating a
ledger, log directory, or lock and without invoking a model. Actual execution
repeats the checks under the lock, so this read-only preflight cannot reserve a
window or replace the execution-time validation. The mode has not been run.
Until focused verification and a versioned freeze are complete, use the
existing all-at-once runner only when a continuous window is available, or
leave the cohort unrun. This is an operational execution variant, not
authorization to alter the scientific protocol.

The draft recovery behavior is intentionally coarse:

| Observed state | Coordinator behavior |
|---|---|
| No ledger and no started slot | Preflight can be repeated; a new run begins at batch 1. |
| All slots in a batch completed and the lock was released | Preflight identifies the next batch; execution may continue in order. |
| Every slot completed but the final schedule event is absent | Preflight reports `finalize_only`; a non-inference invocation can append the final event. |
| A slot has an unmatched start, a terminal failure, or a completed prefix inside a batch | Refuses continuation. Do not retry or skip slots; preserve the cohort as incomplete. |
| A hard stop left the window lock present | Refuses continuation. The prototype does not infer stale-lock safety or remove it automatically. |

Thus a partial batch is not recoverable even when its completed slots have
clean finish events. A window must leave enough time for the full next batch
and its unbounded validation overhead; the timeout sum alone is not a wall-clock
guarantee.

The pinned rootless runner's `variable_mapping_source_task` branch returns
after `_run_variable_mapping_source_task`; that function requires exactly
three cognition observations and three inference resource receipts. The
generic cycle's later acquisition and transfer stages are bypassed for these
scheduled slots, confirming the 162-call schedule does not omit a second
transfer set. The schedule is nonadaptive: do not omit slots to fit an
estimated window. This CPU audit did not invoke the model or touch the GPU.

### Exact execution checkout reconciliation

The cohort plan pins source revision
`322493793beab47899746699b22b1197467a4d66` and records
`inference_performed: false`. This revision exists locally and is an ancestor
of the cognition development head at audit time,
`d1435790ade331b86904ba2f1f853cabdbe6e632`.
The development head is not an execution substitute: the pinned runner checks
that the clean current source revision exactly equals the plan's pinned
revision. An existing dedicated checkout, branch
`cognition/context-bound-source-bridge-20261207`, is clean at the exact pinned
revision and is attached to this chat. The frozen source cohort can therefore
be resumed from its original source state without rebinding the plan or
creating another worktree. This verifies execution provenance only; no model
calls, scoring, or target outcomes have been produced.

### Live execution-readiness recheck

In a later CPU-only session, the dedicated checkout was rechecked at exact
revision `322493793beab47899746699b22b1197467a4d66`; its worktree was clean.
The pinned `prepare_variable_mapping_source_task.py --verify-cohort` replayed
the private plan against the roster and key and returned the same plan digest,
roster digest, 18-pair count, and 54-slot count, with
`inference_performed: false`. The pinned schedule verifier returned
`verified` for the existing private schedule, digest
`sha256:30a6c8546f6ae349b2b805b829c809b839f61b2cffd1ef83398192ac1399d5dc`;
its 162 invocations remain split into three 54-call batches and its file mode
is `0600`. A process-list check found no active source schedule or source-slot
runner. No model, scoring key, or target outcome was accessed. This confirms
the frozen source cohort is still ready to resume from its pinned checkout;
it does not establish candidate yield or behavior.

## Code change

`audit_affine_support_owner_receipts.py` now recognizes the frozen cohort's
legacy builder fingerprint. Its hash was matched to
`prepare_affine_verified_guideline_cohort.py` in pinned source revision
`322493793beab47899746699b22b1197467a4d66`; the development-branch owner audit
then verified all target support receipts and the context roster.

`verified_guideline_applicability.py` now handles an empty support list before
attempting affine induction, allowing the shared-context applicability path to
reach its owner-binding checks. It also provides
`execute_history_rule_applicability_cpu_pair` and
`execute_history_rule_bank_applicability_cpu_pair` re-verify their respective
certificates, give both policies the same bounded current-support solver, and
execute a historical rule only after selection. The bank report retains each
candidate's applicability status and rule digest for stage-level analysis.
Both adapters read no target key or held-out output and grant no authority.

`run_context_bound_history_cpu_pair_roster.py` provides a roster-level entry
point. It accepts one or more source cohorts, optional source context-owner
plans, the target cohort, history-owner paths, and the support-only baseline.
It checks the baseline against the target owner roster, writes answer vectors
only under the private experiment root with mode `0600`, and emits a compact
stage summary to stdout. Its CLI help and AST parse were checked, then the
runner itself completed a full-roster replay. Its per-task vectors and
applicability outcomes match the direct replay; the runner also records an
explicit selection boolean.

The private full-roster receipt is
`context-bound-target-cohort-20261207-v2-legacy-bank-cpu-pairs.json`, with
digest `sha256:e66a471efc23b371a9c8828cf5cceb247f3c40c05d08734e641deebc0794c4fc`.
The end-to-end runner receipt is
`context-bound-target-cohort-20261207-v2-legacy-bank-cpu-pairs-runner-v1.json`,
with digest `sha256:20794a3647ba3f3558f717ed950a58100bd6798c6d84f15a783c8ce4ef9a03b0`.

Static parsing and `git diff --check` passed. This work added no inference and
did not alter the frozen cohorts. The next useful cognition result requires a
qualified context-bound source candidate; the GPU remains paused under the
current session instruction.

### Post-inference source-to-target handoff

The frozen target replay expects one owner-evidence bundle per candidate, but
the source execution schedule emits run directories and scores rather than
those bundles. `work/prepare_context_bound_history_source_bindings.py` now
provides that CPU-only handoff. It reaudits all 54 source slots, reissues
history evidence through `HistorySupportEvidenceOwner`, and verifies each
eligible candidate against its v7 source plan, roster, and key before writing
private `owner-evidence` directories. It accepts no target cohort or target
scoring material. The rule is fixed in
`work/context_bound_history_source_binding_freeze_20261207.json`, digest
`sha256:53ee9a2b4b005aa9ebcaaf861826db3abd784ed2f44a32d688aef0fa14af8ccd`;
it binds source plan digest
`sha256:134a0ba7b5c9c7e8e0bd8dd4c1c7798df7437342953ffc0285d7a675e4f2133d`
and implementation SHA-256
`0593131fb2a1d1a95071599d7d1ec68d93138d22ce21c59ce54a83c95262f3ce`.
The freeze also binds normalized SHA-256 fingerprints for its candidate
auditor, history evidence owner, source-plan loader, resident history
projection and writeback owners, inference receipt verifiers, and scoring
helpers. The bridge now rejects a dependency change unless its freeze is
explicitly updated before the source outcomes are inspected.

To avoid selecting whichever repetition happened to yield the best result,
candidate induction is fixed to `source_run_index == 1`, with no fallback.
The independent source audit still accounts for all three repetitions per
pair; a first-run candidate that is unavailable, insufficient, unstable, or
does not match its private source plan is withheld. The resulting bank is at
most 18 candidates, within the target selector's 32-candidate bound.

The bridge has only passed AST parsing and CLI-help inspection. It has not
been run against source outputs because inference remains unperformed; its
runtime handoff is therefore prepared, not yet verified end to end.

### Live freeze and target-roster recheck

After the bridge freeze was committed, its bindings were checked against the
live private source plan and target owner audit. The v7 source plan matched
the frozen plan digest, roster digest, pinned source revision, and 18-pair /
54-slot counts. Its state still records `inference_performed: false`. The
target v2 owner audit returned
`all_support_owner_receipts_verified`; its context-roster digest exactly
matched the source roster digest. That audit opened no target scoring keys or
held-out outputs and performed no inference. This verifies the cohort
cross-binding only; no source candidate or behavioral outcome exists yet.

### Frozen score handoff

The context-bound roster-pair receipt has no compatible scorer in the prior
tree. `score_context_bound_history_cpu_pair_roster.py` implements one. Its
original pre-outcome scorer freeze is preserved in
`context_bound_history_cpu_score_freeze_20261207.json`.
Before any target key access, it checks the frozen receipt digest and owner
bindings, source-candidate and source-context receipt digests, the support-only
baseline digest and roster, then recomputes every task's current-only and
history-enabled vectors and applicability result from the private inputs. A
mismatch aborts scoring. A context-bound source candidate requires all three
source owner-plan inputs; its source cohort plan, roster, and key are rechecked
through the source-plan verifier, and the replayed context receipt must match
the digest frozen into the roster-pair result (schema v2).
After that whole-roster check, it validates each target key against the task,
probe list, held-out plan, and reconstructed task digest, then reports correct,
incorrect, and abstained answers by policy, context condition, and task.
Applicability dispositions are reported separately against the frozen
recurring/changed/unseen roster.

A schema cross-check caught and removed one invalid requirement before any
candidate bank was available: `source-owner-bindings:v1` does not define an
`execution_authority` field, while the companion source-context receipt does
and records it as false. The loader now checks execution posture on the
context receipt and checks only fields actually present in the owner-bindings
schema. This correction has static validation only; the source-to-target
handoff has not been run on acquired candidates.

A second pre-outcome review found that the scorer compared the replayed pair
object with its containing row, which also carries `context_condition` and
would therefore reject every valid row before key access. The scorer now
compares the pair payload and independently checks its context label against
the target owner audit. This protocol erratum is bound by
`context_bound_history_cpu_score_freeze_20261207_v2.json`, which records the
new implementation fingerprint and supersedes the v1 freeze by file digest.
Neither version has scored a target outcome or opened a target key.

A third provenance review found that the score receipt marked
`target_heldout_outputs_read: false` even though the scorer reads the committed
answer vectors after opening the target keys. V3 records those reads as true
and binds them to completion of full-roster replay validation. The correction
is frozen in `context_bound_history_cpu_score_freeze_20261207_v3.json`, which
supersedes v2 by file digest. No version has been run against target outcomes.

The scorer passed an AST parse, CLI-help inspection, and `git diff --check`.
It has not been run on the private pair receipt and opens no key during those
checks. Consequently it is a prepared, pre-outcome scoring protocol; neither
source acquisition nor target scoring or inference has occurred.

### Target-information access audit

A static trace of the exact roster, applicability, and scorer path found:

| Stage | Information used | Finding |
|---|---|---|
| Source candidate induction | Owner-verified historical packets and source task family | It constructs a candidate from source evidence. No target cohort or target task is passed to induction. |
| Source candidate contract check | `FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS` indexed by the candidate's source family | This checks the historical rule against its registered source-task mapping. The target task uses the generic `integer_affine_prediction` family; its parameter is not looked up through that registry. |
| Target applicability | Public target request, including probes, recurrence context ID/status, and the empty support list; source context plan/roster/key; target owner-audit receipt | With no support rows, selection is based on a stable matching context and a shared owner-verified roster. `_compatible_rules` sees only target support rows and therefore induces no target rule here. |
| Target owner audit | Target support oracle, task plan, request, and context roster | The audit privately reads the support oracle's multiplier/offset to validate support labels and certify the recurring/changed/unseen context labels. It does not read the target answer-scoring key or held-out outputs. It returns verified context metadata and receipts, not the target rule. |
| Deterministic execution | Selected historical rule and public target probe inputs | Applies a selected candidate to probes; no target key is needed. |
| Final scorer | Frozen pair, owner receipts, and target answer-scoring key | Opens the answer key only after full roster replay, then reports outcomes without emitting target parameters. |

This is a trusted-context-tag experiment: the selector receives an opaque
context identity and a stable/changed status whose correctness is owner-checked
against private target context data. It does not demonstrate that SentientOS
infers a changed mapping from target observations without those tags. The
current-only baseline's zero support rows are appropriate for these
support-free tasks; they establish that current-task examples alone cannot
recover the mapping, rather than testing a system that has informative local
examples. Any later claim must name the trusted context metadata and keep its
contribution distinct from the retained rule itself.

### Resident history-to-prompt trace

A read-only source trace of `sentientos/resident_developmental_cognition.py`
(working-file SHA-256
`941d86ff7fcba8cbcaf55b3f3f25bc88677e6c4672e52420dc34f24c108dcf51`)
found an existing path for retained failures to govern a later request:

1. `_prior_projection` scopes task-family examples to the current recurrence
   context. Only stable, commitment-bound examples qualify for a stable target;
   a changed-context marker revokes older examples from that context.
2. `_task_family_history_prompt_projection` validates score-bound incorrect
   examples, re-derives any rejected affine guess, and binds the serialized
   history packet and instruction to the governed prompt digest.
3. When the projection contains prior incorrect examples, request construction
   adds `TASK_FAMILY_PRIOR_INCORRECT_EXAMPLE_INSTRUCTION`; the request validator
   checks the prompt digest and recomputes the associated guidance receipt.

This establishes that the resident request builder can deliver the retained
failure and its qualified guidance. It does not establish model attention,
behavioral effect, or correct target answers. The frozen context-bound CPU
pair runner is a separate deterministic selector/executor path and explicitly
records `resident_integration: false`; its score must not be presented as a
Hermes result. Once qualified source candidates exist, a resident-model
comparison remains a separate follow-up claim requiring equal current-task
information, a frozen prompt protocol, and task-level scoring.

### Existing resident application runner reuse check

The existing `scripts/run_variable_mapping_application_pair.py` is not a
drop-in model evaluator for this cohort. It requires an
`variable_mapping_application_cohort_analysis_plan:v2`, a
`resident_correct_subset_application_prompt_preview`, and a preselected
correct-subset relation; the rootless cycle then calls
`run_frozen_correct_subset_application_pair` for two prompt arms. That studies
application of a precomputed relation. It does not retrieve and select among
the context-bound owner candidate bank or test recurring versus changed versus
unseen applicability. Reusing it unchanged would conflate the intended claim.

A resident-model follow-up should extend the existing resident owner path to
the frozen context roster, keep current task information and generic checking
instructions equal across arms, bind history-present records to the qualified
source candidate set, and compare against history-withheld. Freeze its prompt,
resource, failure, and scoring protocol before opening any target keys. The
existing application runner may supply receipt and execution patterns, but its
two-arm result cannot stand in for the memory effect.

### Pre-outcome scorer erratum v4

A CPU review of the synthetic answer-key path found that v3 rechecked the keyed
outputs with the same direct `multiplier * probe + offset` expression used by
the cohort builder. Before any scoring, the scorer now also recovers the affine
slope and offset from the first two distinct keyed probe/output pairs, requires
an integral slope, checks the recovered parameters against the committed key,
and checks every keyed output against the recovered relation. This is an
independent arithmetic consistency path for the fixture; it does not replace
owner receipts or establish independent ground truth. The correction is frozen
in `context_bound_history_cpu_score_freeze_20261207_v4.json`, which supersedes
v3 by digest. No scoring run has occurred under v1-v3, and no target key has
been opened by this change.

### Target parameter boundary clarification v5

The score-freeze v4 statement that no target key was opened "by this change"
means this scorer edit did not execute against a key. It does not mean the
applicability path is free of target-parameter access. `verify_cohort` opens the
target support oracle before selection, and the shared-context audit compares
private target rules with the declared condition labels. The held-out scoring
key remains separately gated until full replay validation. Freeze v5 records
this distinction and supersedes v4 by digest; no target scoring was performed.

### Selection-scoped context-owner correction v6

The previous applicability audit opened the target support-oracle before
selection and used target rules to confirm recurring/changed/unseen labels. The
selection path now uses a public support-free request and its owner receipt,
plus the shared source context roster to verify context ID/status. It does not
read target support-oracle or scoring-key files. The scorer first replays all
selection and answer pairs through that path, then runs the private target-rule
condition audit, then opens held-out scoring keys. Score freeze v6 binds the
revised audit, applicability verifier, runner, and scorer implementations.
The older paired receipt was produced under the earlier audit mode and must not
be used to score this revision. At the v6 checkpoint, no inference or revised
CPU pair replay had run.

### Final implementation fingerprint v7

V6's source fingerprint preceded the final audit-flag rename. Freeze v7 binds
the current audit, applicability, runner, and scorer hashes and distinguishes
the public support-owner receipt read from the unopened support-oracle key.
Selection still requires support-free tasks; only after every frozen pair is
replayed does scoring open the private target-rule audit and then held-out
answer keys. V7 supersedes v6 by its recorded file digest. At the time the v7
freeze was created, no revised pair replay, model inference, or score had run.
The later v7 CPU replay and score are recorded below; no test suite or model
inference was run.

### V7 CPU replay and score

After v7 was frozen, the revised runner replayed 54 tasks and 648 probes using
the same legacy source candidate. It opened no target scoring key or held-out
output. The private answer-vector receipt is
`context-bound-target-cohort-20261207-v2-legacy-bank-cpu-pairs-runner-v2.json`,
mode `0600`, digest
`sha256:fc120c97f123bd97dd58f1b3568f08f72fe58b3f81cd18c30dea74dbd82c828d`.

The scorer reproduced all frozen pairs, then opened held-out scoring keys. The
private score is
`context-bound-target-cohort-20261207-v2-legacy-bank-cpu-pairs-score-v2.json`,
mode `0600`, digest
`sha256:f2b943e5c8a205c500ef4543b3dc912cffba553e49504074b559e5010476d1f4`.
Both policies abstained on all 648 probes. The candidate was withheld on all
18 recurring, 18 changed, and 18 unseen tasks. Changed and unseen disposition
was correct; recurring recall was 0/18 because the legacy candidate has no
recurrence-context binding. This is a measured selector coverage failure, not
a false admission. The separate context-bound source cohort remains unrun; do
not relax the gate to compensate for missing qualified source evidence.
