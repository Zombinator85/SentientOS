# Ordinary chat independent transfer and persistence study

**Status:** design draft only. No Hermes inference has been run for this design.
The model, task instances, plan digest, and exact prompt captures have not been
bound yet, so this is not a frozen or executable preregistration.

## Question

Does the score-derived rule prompt treatment transfer better than raw scored
examples, a matched incorrect-rule sham, and empty history across independently
sampled task instances? Does that condition-specific evidence remain retrievable
in a later ordinary-chat session after reconstructing the resident history owner?

The later-session contrast tests durable retrieval of the same admitted evidence.
It does not test model weight change or establish learning.

## Design

- Pin one model artifact, serving/runtime version, generation configuration,
  ordinary-chat source revision, and resident-history source revision for the
  entire cohort. Use one inference process and isolated sessions; do not mix
  another model or generation setting into the cohort.
- Bind every source support record to its archived full model-identity digest
  and model-content SHA-256. Require the three source records and intended
  target to share one exact model-content SHA-256; retain each full identity
  digest separately because source configuration digests differ. Pin one target
  runtime and generation configuration across the cohort. This establishes
  same model content, not identical source configuration or runtime attestation.
- Use three independently seeded target task instances within SentientOS's
  registered `rootless_integer_affine_transfer_novel_range_v8` family. Bind
  each target to one score-bound source record from a distinct completed
  `rootless_integer_affine_transfer_wide_range_v7` cycle. The registered task
  contract permits the v7-to-v8 history lineage because both families declare
  the same fixed `(2, 1)` mapping, while their acquisition and transfer ranges
  are disjoint. Preserve the source family labels and bind the source family,
  record, score, model identity, and cycle digests. This tests delayed evidence
  use across registered family IDs and ranges; it does not test transfer to a
  new mapping or a genuinely different task mechanism. Keep every target probe
  disjoint from every source input and from the other target probes. Since the
  v7 acquisition range contains only eight values, source inputs may repeat
  across independent cycles; preserve cycle-level independence and report the
  repeated input count. Publish only commitments to answer keys before scoring.
- For each task instance, run four treatments in randomized, balanced order:
  1. **Raw history:** retrieve the score-bound support examples without a
     derived rule.
  2. **Derived rule:** retrieve the same examples and enable the existing
     score-derived candidate rule treatment.
  3. **Sham rule:** retrieve the same examples and present a wrong affine rule
     with the same template and character width as the derived rule. Present
     both candidate and sham under the same neutral candidate label so the
     prompt does not reveal which one was computed from the answer key.
  4. **Empty history:** retrieve no task-family history or rule.
- Collect one immediate transfer call per task and treatment. Then close the
  conversations, reconstruct the resident history owner, and collect one
  later-session call per task and treatment. The later call uses a new session,
  the same admitted history, and a second disjoint probe set. It receives none
  of the immediate session's prompts or answers through conversation context.
- Use nine probes per call: three fixed, disjoint probes in each predeclared
  near, middle, and far input range. This yields 24 calls and 216 probe outcomes
  across the cohort.

## Matching and custody

- Bind each task instance, support record, probe set, treatment prompt, and
  expected answer key to the frozen execution plan. Capture the prompt from the
  resident ordinary-chat owner, not from a separately assembled text-only
  substitute.
- Before freezing, inventory every prior public or resident-accessible probe
  input in the same task domain and pass that set to the plan builder. The plan
  records the sorted inventory, its digest, source-manifest digest, and whether
  it was supplied; future probes are sampled outside that set. Independently
  review inventory coverage before treating the resulting probes as held out.
  A caller-supplied list alone does not prove that the inventory is complete.
- Verify that each arm receives the intended history record IDs and that the
  empty arm receives none. The raw and derived-rule arms use the same verified
  examples. The sham differs only in the candidate relation. Immediate and
  later calls use identical treatment templates apart from task/probe values.
- For each non-empty arm, use the resident owner's digest-bound record allowlist
  to expose exactly the assigned source record. The empty arm has no allowlist
  and no history. This tests the answer effect of controlled evidence
  presentation; it does not measure whether automatic retrieval ranks that
  record correctly.
- Verify the candidate and sham rule strings have equal character length and
  the same formatting. Record all prompt digests and the selected-history
  evidence signature before inference.
- Randomize arm order within each task/session block from a committed seed.
  Across the six task/session blocks, balance each arm's position so every arm
  appears once or twice in each position. Keep the immediate session block
  before the later-session block. Keep output text,
  receipts, and answer keys bound to their trial IDs; the scorer must reject
  missing, duplicated, reordered, or mismatched calls.
- Freeze the model-bound plan and answer-key commitments before any model call.
  Do not replace a failed or invalid trial; report it as missing or invalid under
  the preregistered rule.

## Outcomes

For every arm, task, session, range, and probe, score these outcomes separately:

- exact correct answer;
- non-null incorrect answer;
- explicit abstention (`null`);
- invalid or unparseable structured output, which is unscorable rather than an
  incorrect answer or abstention. Duplicate JSON keys and non-finite JSON
  constants are invalid.

Report counts and denominators for correctness, wrong answers, abstentions,
coverage, and format validity. The primary contrast is derived-rule minus
same-width sham exact-correct count, paired within task, session, and range.
Also report derived-rule minus raw-history and derived-rule minus empty-history
contrasts. Show every task-level value; do not pool away reversals across task
instances or sessions.

Describe a result as a replicated task-specific transfer signal only if the
derived-rule arm exceeds the sham on exact correctness in at least two of the
three independent tasks in both session blocks. Treat all other patterns as
mixed or unreplicated. This descriptive criterion is not a statistical
significance threshold and does not support a general-performance claim.
Answerability and invalid-output rates remain separate outcomes even when the
correctness criterion is met.

### Cohort size and confirmatory follow-up

The current three-task, 24-call design is a feasibility cohort. Its two-of-three
replication rule is descriptive and cannot establish a confirmatory transfer
effect. Do not expand its claims if the result is favorable.

For planning only, an exact one-sided sign-test sensitivity calculation at
alpha 0.05 gives about 80% power with 23 non-tied task pairs if the probability
that the derived-rule arm wins among non-ties is 0.75. At 0.70, it takes 37
non-tied pairs; at 0.65, 69. V7 had 18 ties among 64 tasks (28.1%). If a new
study had the same tie rate, those scenarios imply approximately 32, 52, or 96
total tasks. With four arms and two sessions per task, that is 256, 416, or 768
calls. These are sensitivity scenarios, not forecasts: V7 used one owner and
one lesson, so its tie rate and win probabilities may not transfer to this
resident-history comparison.

This calculation uses binary task-level wins and losses and does not power the
planned exact-correct-count contrast or the requirement to replicate in both
sessions. Before a confirmatory follow-up, use pilot task-level data to choose
one primary endpoint, account for task and session dependence, set the tie
handling and multiplicity rule, and freeze the sample size. Keep the current
cohort labeled exploratory regardless of its outcome.

## Execution boundary

The model-bound plan, source hashes, frozen prompts, and scorer must be reviewed
and saved before inference. This draft does not itself authorize inference.
GPU availability is not the current blocker: source-bound support and a real
owner preflight are still prerequisites, followed by the exact frozen-plan
review already required by the runner.

## Publication and evidence separation

Completed synthetic runs may be published with their expected and observed
answer vectors, trial ordering, scoring rules, and source/protocol digests so
that the result can be reproduced and audited. Label synthetic evidence as
synthetic and report correctness, wrong answers, abstentions, invalid outputs,
and missing trials separately. Publication does not make the result eligible
for resident cognition: published reports and outcome vectors must remain
outside resident memory, retrieval indexes, and any evidence channel available
to a subject during an independent evaluation. Keep private scoring keys and
unrun answer keys private until the evaluation is complete. Select future
held-out probes only after checking that they do not occur in published or
resident-accessible evidence; once exposed, a probe is no longer held out.
Record the publication boundary and held-out disjointness check with the
evaluation provenance.

## Remaining work before preregistration

1. **CPU scaffold only:** `work/build_ordinary_chat_independent_transfer_plan.py`
   creates three seeded synthetic task instances, disjoint synthetic support
   and probe sets, equal-width candidate/sham strings, randomized 24-call
   order, and a separate digest-bound scoring key. The support rows are marked
   as synthetic fixtures; they are not real score-bound history. Before this
   can be frozen, replace them with independently authenticated resident
   records from actual scored runs and bind their source score and writeback
   receipts. A caller-supplied source-claim path now checks three distinct
   records/runs, digest formats, disjoint correct rows, and reproduction of
   the registered hypothesis. Direct JSON inputs remain unauthenticated claims;
   use the collector below to validate against source cycles. Deterministic
   fixture checks passed.
   `work/collect_ordinary_chat_transfer_support_claims.py` composes the
   existing cycle archive, resident writeback, invocation-receipt, and score
   validators to collect those rows from three completed cycles without model
   inference. It accepts registered fixed-mapping source families compatible
   with v8 and checks each example against that source family's acquisition
   range. Its CLI writes a mode-restricted private claim bundle and prints only
   its digest and claim count. A v8 source scan found two completed acquisition
   cycles, each with zero score-bound correct examples; neither is eligible.
   A later private metadata audit found twelve completed v7 cycles with three
   correct acquisition rows each. All twelve share the same model-content
   SHA-256 as the v8 cohort, but have eleven distinct full identity digests,
   mainly because configuration digests differ. Three distinct v7 cycles pass
   the authenticated collector with three correct rows each; their full
   identity digests remain bound separately. The v7-to-v8 lineage is
   registered. A private source-claim bundle and still-unfrozen plan now exist
   in WSL state under owner-only permissions. Raw cycle paths, answers, and the
   scoring key remain private.
   A follow-up CPU-only audit on 2026-12-02 found 127 directories carrying
   inherited v8 history references, but only two preregistration/terminal pairs
   identify v8 acquisition cycles; these are the same two previously scanned.
   The audit exposed and fixed a collector mismatch: the shared archive records
   completion in `status`, not `terminal_status`. Reconstructing the two source
   runs then exposed a historical observation-digest compatibility defect,
   which is also fixed. Both runs now replay successfully, but their
   history-present scores are each 0/3 correct, so neither provides the three
   correct support rows required for the transfer plan. No claim bundle was
   produced. Raw paths and cycle contents remain outside this branch.
2. **Done on CPU:** `work/score_ordinary_chat_independent_transfer.py`
   separates correct, wrong, abstained, invalid-output, and missing outcomes;
   validates the plan/scoring-key binding and planned order; and reports task,
   session, treatment, and tier summaries. Paired contrasts are withheld when
   either arm is missing or has invalid output. Synthetic fixture checks passed.
3. **Synthetic capture validator only:** `work/bind_ordinary_chat_independent_transfer_preflight.py`
   checks model and generation identity, matched prompt skeletons, equality to
   the plan's expected support digest across history arms, empty-control
   isolation, and record continuity across the later session. It does not
   authenticate source scores or writeback receipts, create real owner captures,
   or invoke a model.
4. **Done on CPU, no model inference:**
   `work/capture_ordinary_chat_independent_transfer_preflight.py` rebuilds
   isolated resident owners and captures all planned prompts through the
   ordinary-chat service, then stops before inference. The captured pair set has
   24 prompts: 18 history-present prompts select the digest-bound support record
   and six empty-history prompts select none. The largest captured prompt is
   9,202 characters under the 9,216-character cap. This required aligning the
   optional-history budget and retry logic with that existing cap, compacting a
   one-record allowlist selection, and removing duplicate output-format prose
   from the query. The owner still verifies the full selection and evidence
   bindings. Capture source fingerprints and the preflight binder are included;
   the supplied model identity remains caller-supplied and unauthenticated.
   The available ordinary-chat v8 preflights do not substitute for those
   sources: 35 inspected references all reuse one history record, so they
   represent prompt variants over one support record rather than three
   independent source records/runs/cycles.
5. **Runner implemented, still unexecuted:**
   `work/run_ordinary_chat_independent_transfer.py` requires exact reviewed
   plan/preflight file hashes, validates all capture-source hashes, recaptures
   the resident-owner prompts before starting the model server, and validates
   each governed inference receipt against the frozen prompt and model identity.
   Source-bound execution now requires a v3 plan whose private byte-exact
   implementation bundle and receipt were persisted and reverified before
   target probes or the scoring key were generated. The owner preflight, run,
   and scoring key carry that precommit digest; the runner rejects legacy
   source-claim plans without it. The archive also includes the precommit
   verifier itself.
   Before writing any artifacts, it now requires a new POSIX run directory with
   owner-only `0700` mode, outside the repository and all three source cycles;
   runner-created JSON artifacts are exclusively created with owner-only
   `0600` mode. It reads the reviewed plan and preflight through bounded,
   no-follow file descriptors, rejects duplicate keys and nonfinite JSON
   numbers, and verifies the file remained stable during the read before
   comparing the reviewed hashes.
   This protects captured prompts and raw outputs and prevents the run from
   mutating source-cycle evidence. The runner has not started Hermes. The plan
   remains unfrozen, and the model identity attestation and independent review
   of the captured prompts remain prerequisites for any inference.
