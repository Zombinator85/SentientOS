# Ordinary chat independent transfer and persistence study

**Status:** Current CPU-only resident-owner capture is complete for three task
instances and 24 prompts. The v16 prompts fit the live character cap, but exact
token counts are not bound because the prompt digests changed since v13. The
plan remains `cpu_design_only_not_frozen`; target runtime identity is
caller-supplied rather than runtime-authenticated, and independent review is
outstanding. No Hermes inference has been run; this remains a draft, not an
executable preregistration.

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
- Derive candidate and sham rules only for exact fixed-mapping family IDs in
  the shared task-family registry. The reused historical v5 family remains
  quarantined; matching a family-name prefix is not sufficient applicability.
- Use a randomized complete-block design: each task instance receives all four
  treatments once per session, and the 12 calls in each session are shuffled
  from the committed seed. Treatment coverage is balanced within task; ordinal
  position is randomized but not exactly counterbalanced.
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
- Shuffle the 12 calls within each session block from a committed seed; keep the
  immediate block before the later-session block. Preserve trial indices so
  any order or time trend remains visible; the three task instances do not
  provide an exact treatment-position counterbalance. Keep output text,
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
   session, treatment, and tier summaries. Its v2 report contains aggregates
   only; it does not return per-probe inputs or model answers. Paired contrasts
   are withheld when either arm is missing or has invalid output. Synthetic
   fixture checks passed against the earlier scorer contract.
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

### 2026-12-06 source and exposure inventory update

The CPU source collector reopened three distinct completed v7 cycles and
verified their resident writebacks, invocation receipts, source scores, and
three correct scored rows per cycle. The three sources share one model-content
digest while retaining distinct full model-identity digests. The owner-only
claim bundle is stored outside the repository as
`ordinary-chat-independent-transfer-support-claims-20261206.json`; its
aggregate claims digest is
`sha256:9e4e86aa3c33b9d243870b0e63c19075325632c9690496cdf24c578964422fba`.
At claim-collection time, no target plan had been generated and no inference
had been performed.

The published-artifact probe scanner now handles this Windows worktree from
WSL by invoking native Windows Git for its tracked-file manifest; it does not
change global Git configuration. It inventoried 2,174 tracked JSON artifacts,
including 55 artifacts containing the registered v8 family literal, and
found 17 unique v8 probe inputs with no unscoped family literals. Its
owner-only private report is
`ordinary-chat-prior-probe-inventory-20261206.json`, bound by source-manifest
digest
`sha256:220227d6239865084e80ae47d6cad8e01f5b8e124650dea4e2c67aaa66eddece`.
This inventory explicitly excludes private resident history and therefore
does not establish held-out probe novelty. Do not use it alone to freeze a
target plan; reconcile the private history and prior private target blocks
first.

The private scan was expanded after a repository-wide marker search found
5,944 JSON artifacts carrying the v8 family literal across developmental
history. The collector now hashes each artifact and extracts only
family-scoped `probe_input` fields; it records no observed answers or task
coefficients. It also binds the two completed v8 source task plans to the
existing receipt/score audit, reloads both CPU-preflight task plans through the
journal verifier, and includes all ten earlier affine transfer plans in the
related input ranges. The owner-only inventory reports 103 unique private
inputs, six v8 source probes, 24 CPU-preflight probes, and 90 probes from the
related plans, with zero unscoped family-marker artifacts containing probe
fields. Inventory digest:
`sha256:2104945cfe0eaade782fa309f345d49fe320f0c08e08f28c7923bddf1c83ce7e`.

At the time of the first private scan, the committed-artifact inventory was
still separate and root-wide JSONL enumeration exceeded the WSL service
window. The initial targeted scan covered 2,747 JSONL files. A follow-up
collector, `work/collect_ordinary_chat_complete_exposure_bundle.py`, now
enumerates and hashes every JSONL file in the registered private
archive root, rejects any v8 marker pending a scoped parser, and combines the
result with the published and private inventories. It covered 3,629 files
(87,994,735 bytes), found zero v8 markers, and produced path-and-content
manifest digest
`sha256:7e71b94bdce7b867fcb70827ebe3b5a2524ece6cedf5a92f6358986b9a29eeb2`.

The plan validator distinguishes the committed-artifact inventory from a
complete public/private exposure manifest. Both prompt capture and inference
require the complete manifest, a zero count for unscoped probe artifacts, and
held-out disjointness. The owner-only combined bundle reports 103 unique prior
inputs with digest
`sha256:f781f5e5087452df14f416ba85e72fe4b6c3f5a8e23746280176639905bdcc4e`.
Its complete manifest digest is
`sha256:84f81cafe423b8aebe643b3e2a6cd63eb9c38eb4a5a4e889740995380b3b74e4`.

Using that bundle and the three independently scored source claims,
`work/create_ordinary_chat_independent_transfer_plan.py` created a fresh
private draft for three task instances and 24 planned
calls of nine probes each. The plan remains
`cpu_design_only_not_frozen`; its scoring key is owner-only. It passed the
builder's prior-exposure disjointness validation. No prompts were captured and
no inference was performed. The plan and key remain in the private
`cognition-preflight-private` directory; no answer material was added to this
protocol or the repository.

The plan creator now compares the exposure manifest's recorded repository
revision with the current checkout's Git `HEAD` before generating a plan. The
inference runner repeats that check while validating reviewed artifacts and
again immediately before starting the model server. If a commit advances after
the public-artifact inventory was collected, plan creation or execution fails
closed until that inventory and the complete exposure bundle are refreshed.
This guards committed-artifact freshness; the private-history and archive
inventories remain separate inputs to the complete bundle.

The scorer now requires completed execution calls to form a prefix of the
frozen trial schedule. If an inference call fails, exactly one failure record
must identify the next scheduled trial, and every completed row's trial index
must match its scheduled position. This prevents scoring later calls after a
skipped or failed slot as though the run had followed the frozen procedure.

The scorer's returned report is now aggregate-only (schema v2). Per-probe inputs
and answers remain available only in the owner-only run artifacts and are not
copied into the report, reducing the chance that a score summary exposes held-
out material when shared for review.
Because the scorer is source-fingerprinted, this change invalidates the saved
v11 preflight binding. The CPU owner-prompt recapture and preflight refresh
have now completed; no model inference was performed.

### Archived run provenance check

An older private `ordinary-chat-independent-transfer-v10` archive contains a
completed 24-call run dated 2026-12-02 with `gpu_layers: 24`. Its plan uses
schema v3 and has a different plan digest from this December 6 draft (schema
v2). It is a non-equivalent earlier run and is not evidence for the current
comparison. The current scorer rejects that older plan schema; no score was
written. The exact source fingerprint captured with the older run did not
match any retained scorer checkout found in the searched WSL and Windows
source trees, so its scoring provenance remains unresolved. The current draft
remains unexecuted, and the GPU remains paused for this work.

Because the scorer is included in the experiment's source fingerprint, the
owner capture was refreshed again. All 24 prompt hashes matched v10 exactly;
the already measured tokenizer receipt was reused only after those exact
prompt bindings and all 24 counts were revalidated. The current owner-only v11
preflight is `ordinary-chat-independent-transfer-preflight-20261206-v11-token-rebound.json`,
SHA-256 `ab6233f5704ab0bd34e5127828caa5509426ac312cc3c0f2e1ba901bcbde2bd4`.
The same 920–2,450 token range fits the 512-token reserve within the 8,192-
token context. No inference or answer-key access occurred.

### Complete CPU owner-prompt capture

The installed Windows Ollama registry contains the pinned Hermes manifest; its
SHA-256 matches the runner's pinned model-manifest digest
`ebb2efeea46036ca7f276589e710729aff06c3a4b7b7b970c09da1712daf0989`. This
establishes the local artifact's identity, not that it was loaded for the
captured prompts. The preflight model identity and generation settings remain
explicitly caller-supplied and must be authenticated against the actual
runtime before inference.

The complete 24-condition resident-owner capture now passes the independent
plan binder. Each of the three task instances has immediate and later-session
captures for raw history, derived rule, sham rule, and empty history. All
nonempty-history arms retrieve the task-bound score record; their evidence
digests match the source binding, and the later-session record and evidence
match the immediate session. The independently refit candidate and sham
hypotheses match the plan for all three tasks. The fit uses only scored-correct
rows; the complete historical packet, including its scored-wrong row, remains
visible to the resident.

The CPU capture followed two useful failure findings. First, fitting the
complete record returned no candidate when one row was scored wrong. Second,
the chat boundary validator rejected the correct-subset candidate under the
blinded `candidate` label. The resident now derives both treatment hypotheses
from the scored-correct subset, keeps all rows in the evidence packet, and the
prompt validator independently recomputes the permitted all-row and
correct-subset candidate/sham forms before accepting a blinded hypothesis.
The prompt question now names the affine task in a compact form so retrieval
selects the bound record without exceeding the ordinary-chat budget.

The private captured preflight has 24 records, semantic capture-binding digest
`sha256:2c8e392ff19168a5d845c32e4c45681d9ed5ef8198f763075f113c428597d1ff`,
and file SHA-256
`6ab621179245601e565d5686794f07d21339c6431427baba2aa26e00feb142dd`. Its
largest captured prompt is 9,294 characters against the declared 32,768
character ceiling. The capture-source fingerprint set matches the current
source files. No inference, answer-key access, or scoring occurred. The plan
remains a CPU design artifact: the final prompt token counts have not been
measured, and the model identity remains caller-supplied rather than
runtime-authenticated. Do not run the pair until those two checks and the
frozen-plan review are complete.

### CPU tokenizer reuse path

The installed Ollama 0.12.9 client exposes no documented tokenizer-only
command, and its ordinary prompt-count metrics are returned after prompt
evaluation. Avoid using that path for this audit because it can schedule the
resident Hermes model. The pinned llama.cpp b13016 CPU bundle is already
available locally, and the token-matched prompt auditors support both its
`llama-tokenize` CLI and a loopback `/tokenize` endpoint. The CLI starts a
process for every count; one CPU-only llama.cpp server can instead serve all
24 counts while keeping its model mapping resident, without using CUDA.
The local server reports build `13016`, commit `fac2b1567`, and executable
SHA-256
`e2f930d1f7a7d8207c4f8ee4185fb4b6cc3f76614d8e3a6e101d02378447c6db`; its
help exposes `--n-gpu-layers 0`, `--threads 1`, and loopback host/port options.
This checked the installed binary and its controls only; no server was started.

The existing endpoint adapter deliberately records the service's executable
and loaded-model identity as unattested. The ordinary-chat preflight stores
prompt digests and character counts, not prompt text, so it cannot yet be fed
directly to that endpoint. The next CPU-only accounting step is to tap the
already-rendered prompt at capture time: `_StrictJsonCapture.generate` receives
the final prompt, appends the planned output constraint, and stops at the
inference boundary. The counter maps it through `_ollama_chat_messages` and
the pinned Hermes template, tokenizes those rendered bytes in memory, and
persists no prompt text. The separate token receipt binds each
task/session/arm and resident prompt digest to the rendered prompt digest and
count; the existing semantic capture binder intentionally leaves token
metadata separate. The llama.cpp server's `POST /tokenize` supports the exact
`add_special` and `parse_special` settings used by the counter.

### CPU token counts captured

The private v8 preflight re-rendered all 24 trial prompts and matched every
resident prompt SHA-256 and the full semantic capture binding from v5. Counts
were 920–2,450 input tokens; every prompt plus the 512-token generation
reserve fits the 8,192-token context. The receipt digest is
`sha256:06ba122bb61e310be7f857105da2243dadb3dcfa4b30ca55c9d55e8ec279e7ca`.
The private preflight is stored at
`ordinary-chat-independent-transfer-preflight-20261206-v8-tokenized.json`,
with SHA-256
`3d3192d7864a12fad9eec80843cb84da0a6f48fbe7cf83ac56dd0350a5b3fa89` and mode
`0600`. The runner's `validate_frozen_artifacts` accepted it after recomputing
the token receipt digest, checking all 24 prompt/rendered-input bindings and
context reserves, and matching the pinned CPU server snapshot, model blob,
manifest, and template.

The tokenizer process used the pinned llama.cpp CPU build with one CPU thread
and zero GPU layers; its PID and command-line hash were observed while the
same server session served the count requests. It has since been stopped and
port 9931 is no longer listening. No Hermes inference, answer-key access, or
scoring occurred. Token budgeting is now measured for this draft, but the
plan remains unfrozen: the intended inference runtime identity remains
caller-supplied, and independent review is still required before execution.

The later exposure-freshness guard changed the plan builder and inference
runner, both of which are included in the preflight's source fingerprint set.
Therefore the saved v8 capture no longer validates against current source and
must be refreshed before execution. The old token counts remain historical
evidence only until a new owner capture reproduces the exact prompt digests and
rebinds those counts.

The v10 refresh regenerated all 24 owner captures against the changed source
set and measured their complete rendered prompts with the pinned llama.cpp CPU
tokenizer service. The frozen-artifact validator accepted that preflight and
every prompt fit with the 512-token generation reserve inside the 8,192-token
context; measured inputs ranged from 920 to 2,450 tokens. The owner-only v10
preflight is stored as
`ordinary-chat-independent-transfer-preflight-20261206-v10-tokenized.json`,
SHA-256 `a205992caacea851f6a1978b361d49ce919d7dd73de12b91d6338bebe37d60c1`;
its tokenization receipt digest is
`sha256:bebe80b4e46da9ccfb3c960901c284d662590eeee14b1160b93f5b30960aae33`.
The CPU tokenizer used one thread and zero GPU layers and has been stopped.
No Hermes inference, answer-key access, or scoring occurred. Runtime identity
is still caller-supplied, and independent review remains outstanding, so the
plan is not frozen for execution.

After the scorer was changed to return aggregate-only reports, the current
source fingerprint invalidated v11. A fresh owner capture reproduced all 24
prompt hashes and byte counts exactly, allowing the prior tokenization receipt
to be rebound without reopening the tokenizer. The frozen-artifact validator
accepted the v13 preflight with the same 920–2,450 token range and 512-token
reserve. The owner-only artifact
`ordinary-chat-independent-transfer-preflight-20261206-v13-token-rebound.json`
has SHA-256
`73fa8291f627a5ce24c7df6661c0ec7c2e3b5f8a6becebebd76dfcdad2f7bf7e` and mode
`0600`; its tokenization receipt digest remains
`sha256:bebe80b4e46da9ccfb3c960901c284d662590eeee14b1160b93f5b30960aae33`.
No Hermes inference or GPU work was performed. Runtime identity is still
caller-supplied, independent review remains outstanding, and the plan remains
unfrozen.

The first v12 refresh attempt supplied a 9,216-character limit where the
existing capture contract bound 32,768; the binder rejected it and no
preflight was written. Its private scratch is retained as a rejected attempt
and must not be used as a valid capture. The v13 refresh used the bound limit
and passed the frozen-artifact validator.

### Capture artifact custody hardening (2026-12-07)

Static review found that the capture CLI wrote its result with `Path.write_text`,
which could leave captured probe values under permissive default file modes or
overwrite an existing preflight. The CLI now requires POSIX execution, a
private scratch root outside the repository, and a private output directory
outside the repository. It writes only a new file using owner-only mode,
no-follow/exclusive creation, and durable file and directory flushes. The
plan, model identity, generation settings, tokenizer snapshot, and tokenizer
response now use strict JSON decoding that rejects duplicate keys and
non-finite values. The private-write helper is included in the capture source
fingerprint. No capture, tokenization, model inference, or answer-key access
was performed for this change; existing preflight digests are therefore
historical and must be refreshed before use.

### Current-service prompt-budget failure (2026-12-07)

The next CPU-only refresh attempt reached the first resident-owner capture but
could not expose its selected source record. The live chat service enforces
`MAX_ORDINARY_CHAT_PROMPT_CHARS = 9,216`; its owner initially returned one
4,254-character history context at a 4,814-character history budget, but the
assembled prompt exceeded the cap. The service retried at 3,905 characters,
where the owner returned no context. A separate read-only owner call at a
4,600-character budget returned that same record, confirming the source record
is present and the failure is the serialized prompt budget. No preflight file
was written, and no tokenizer, model, inference, or scoring was used. The
failed scratch remains private and must not be treated as a valid capture.

The retry initially overwrote the exposure posture with
`provider_returned_no_context`, obscuring that history had first been rejected
for size. `chat_service.py` now preserves `prompt_budget_rejected` when a
smaller retry returns no context. The resident owner already validates its
complete context before rendering; `conversation_session.py` now omits the
duplicate `instruction` field from the JSON data block because the exact same
text remains in the adjacent guidance block. Capture-side verifiers restore
that guidance text before revalidating the full owner projection. All scored
rows, outcome labels, record and source digests, scope, and uncertainty remain
in the prompt. This saves the measured 1,791-character duplicated instruction
without raising the global 9,216-character cap. The change needs a fresh
CPU-only owner capture; the completed v15 and v16 captures below record those
refreshes.

The v15 owner capture completed after this change. Its owner-only private file
is `ordinary-chat-independent-transfer-preflight-20261207-v15-compact-guidance.json`,
SHA-256 `7b2453d45f0185c938cd2a39b1c181ad3f2825b0f4599a7db7ecf4d44b606787`,
mode `0600`. All 24 planned captures passed the current owner and projection
checks: six each for raw history, derived rule, sham rule, and empty history.
Each history-present prompt selected the one bound score record; empty-history
prompts selected none. Prompt lengths ranged from 4,006 to 8,510 characters,
within the 9,216-character live cap. The artifact records
`inference_performed: false`; no tokenizer, Hermes, CUDA, answer-key access, or
scoring was used. The old v13 tokenization receipt is not reusable because the
prompt digests changed. Exact token counts, runtime identity authentication,
and independent prompt review remain pending; the plan is still unfrozen.

The capture-source manifest was then expanded to include the registered task
family policy imported transitively by retrieval. That changed the capture
fingerprint and required a fresh owner capture. The v16 owner-only private file
is `ordinary-chat-independent-transfer-preflight-20261207-v16-compact-guidance.json`,
SHA-256 `53f311ac2a848df82159f048b8525d512ef12bccc868d29daab2a0c3f5584221`,
mode `0600`. It records all 25 source fingerprints and all 24 planned captures:
six each for raw history, derived rule, sham rule, and empty history. Each of
the 18 history-present prompts selected the one bound score record; the six
empty-history prompts selected none. Prompt lengths ranged from 4,006 to 8,510
characters, within the 9,216-character live service cap. The artifact records
`inference_performed: false`; no tokenizer, Hermes, CUDA, answer-key access, or
scoring was used. Exact token counts, runtime identity authentication, and
independent prompt review remain pending; the plan is still unfrozen.
