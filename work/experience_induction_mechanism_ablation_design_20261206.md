# Experience-induction mechanism ablation

**Status:** v20's pre-inference affine candidate scored 12/12 on the same fresh block where all ten Hermes prompt arms scored 0/12; v19 also had ten arms at 0/12, including two that repeated the rejected input-copy rule; prior affine and modular candidates each scored 12/12 on their own blocks; all findings remain exploratory, with no candidate authority or resident integration
**Prepared:** 2026-12-06
**Scope:** method comparison and held-out preparation; no resident integration or authority change

## Question

Given the same receipt-bound, independently scored source experiences, which
experience-learning mechanism produces the strongest later behavior on fresh
held-out tasks?

This is a method-level comparison. It complements the
[typed-candidate representation study](typed_candidate_representation_ablation_design_20261206.md),
which holds one candidate fixed and asks how its representation affects
answers. The representation study cannot establish whether Reflexion, ExpeL,
AutoGuide, PlugMem, or ReasoningBank is the better way to induce or organize
that candidate.

## Evidence and freeze requirements

For every task family, freeze a source packet before generating any candidate.
It must include source runs and probes, exact response receipts, the objective
score artifacts, the task-family registration, and the independent score
outcomes. Reopen and verify the receipts and scores through the archive-backed
source verifier. Exclude all future target probes, answer keys, and target
outcomes from candidate induction.

Use a fresh target task block for each method comparison. Do not reuse target
probes exposed in the representation study or earlier public experiments.
Freeze the model identity, inference settings, induction-call budget,
retrieval inputs, answer schema, and arm order before any arm is run.

Each candidate is experimental and non-authoritative. Source success/failure
labels come from the independent evaluator; no method may substitute model
self-judgment for those labels. Model-generated explanations and claims remain
unverified until behavior is independently scored.

## Core arms

The seven runnable arms use the same task and answer contract. Each target task
is answered once per arm, with identical task details, probe vector, model,
generation settings, and answer budget.

1. **No history:** task and answer contract only.
2. **Raw experiences:** the same source episodes and their independent
   evaluator outcomes, without distilled guidance.
3. **Reflexion baseline:** a failure-triggered reflection generated from the
   source response and the evaluator's externally supplied feedback. Retain
   the reflection as text; do not let the model decide whether its response
   was successful.
4. **ExpeL-style insight extraction:** distill paired same-task successes and
   failures, plus success sets, into a small cross-task insight list. Bind each
   insight to its evidence and limitations. This first comparison evaluates
   abstraction; iterative insight-list maintenance is a later lifecycle study.
5. **AutoGuide-style conditional guideline:** derive a concise conditional
   guideline from contrasting source experiences. The candidate currently
   stores its condition and invalidation criteria as free text. The frozen
   target block binds the task scope, but no per-guideline gate evaluates
   those claims or selects the guideline at runtime. Treat this arm as an
   extraction probe until a separate applicability-selection evaluation.
6. **PlugMem-style typed knowledge:** represent the same evidence as a
   proposition and a separate prescription. Preserve their source links, but
   do not import a graph store or agent framework.
7. **ReasoningBank-style contrastive strategy memory:** distill actionable
   strategy memories from successful and failed source episodes, preserving
   each item's source lineage and retrieving only through the frozen
   SentientOS selector. Replace the paper's self-judged outcome labels with
   SentientOS's independent scores.

Add an **explicit conflict** arm only in a separately frozen block where
independently verified evidence supports incompatible prescriptions under
overlapping applicability. The current checkpoint audit found no qualifying
conflict in its inspected source set. Do not manufacture one or claim a
complete eight-arm run until the conflict certificate and matching prompts
exist.

## Separating the methods

ExpeL and ReasoningBank both use success/failure experience; their difference
must be explicit in the protocol. The ExpeL-style arm distills cross-task
insights from same-task fail/success pairs and success sets. The
ReasoningBank-style arm retains strategy items tied to individual successful
and failed episodes and uses task-conditioned retrieval. AutoGuide emphasizes
conditional applicability and selects the guideline for the current registered
context. PlugMem's distinguishing treatment is the proposition/prescription
split. Reflexion is a reflection-only comparison, not an additional input to
the other induction arms.

If the implementation cannot hold those distinctions while keeping source
evidence and target conditions fixed, stop and revise the frozen protocol
before inference. Do not merge methods into one typed-contrastive treatment
and then attribute any result to an individual paper.

## Prompt and inference controls

Tokenize each full prompt after rendering the installed model's serving
template. Match input-token budgets across arms using the pinned tokenizer and
record final prompt hashes and counts. Every arm gets the same amount of
generation space. A semantic change to the prompt template invalidates the
preflight.

Generate each candidate-bearing arm from the same frozen source packet with
the same inducer model and a bounded induction budget. No-history and raw
experience are controls, not candidate generators. Freeze all generated
candidates before exposing any target probes or scoring keys. Record
induction-call tokens and latency separately; they are costs, not evidence of
learning.

## Outcomes

Primary outcomes per task and family:

- correct answers;
- appropriate and inappropriate abstentions;
- confidently wrong answers;
- coverage;
- repeated known-error rate.

Report paired task wins, ties, and losses for every arm against no-history and
raw-experience controls. Keep task and family results visible; do not rely on
pooled probe accuracy alone. Selection precision, exact prompt tokens,
candidate-induction cost, and latency are secondary.

A model's explanation that it understood or applied a candidate is diagnostic
only. Application is established by independently scored answer behavior.
Do not promote a candidate or change resident retrieval based on this study
alone; replicate across fresh task families and use SentientOS's existing
qualification and correction-lineage path.

Report candidate fidelity separately from downstream answer behavior. For each
candidate, distinguish descriptive claims about scored source cases from
prescriptive guidance. A descriptive claim is source-faithful only when its
specific observation matches the cited case and its independent score class.
Applicability and prescription claims remain hypotheses until a frozen host
gate and later behavior support them. A structural citation match alone is not
claim-level verification.

## Readiness

The seven core conditions remain a proposed method-level study, not the
representation ablation and not a completed eight-arm experiment. The explicit
conflict condition is ineligible until independently verified evidence
supports incompatible prescriptions under overlapping applicability. The five
method prompts use one archive-reverified source set: six score-bound cases,
one success and one failure from each of three variable-mapping tasks. Their
rendered inputs match at 3,377 tokens. The latest inference audit reserves
4,096 generation tokens inside an 8,192-token context; prompt bytes were
reverified unchanged when that reserve was amended.

On 2026-12-06, the pinned Hermes 4 14B Q4_K_M model completed all five calls
through an isolated Ollama CUDA sidecar on the RTX 3060. The exact model blob
digest remained bound to the prior model observation. The latest complete run
is `rootless-cognition-cycle-3a09db726ceb4fc695a0`, digest
`sha256:68a5e4573af4addfc3064ea7a98bd00de1fac9a169b861d613ec9c666b3a706f`.
All five outputs decoded into structurally valid, source-cited, non-authoritative
candidate artifacts without truncation. Earlier 2,048-token/schema attempts and
two 4,096-token attempts are retained as preceding attempts; those runs exposed
truncation and duplicate-reference failure modes that informed the bounded
schema changes. Candidate validity establishes only structure and source
binding, not that a lesson is true or improves behavior.

A source-only content review confirms that citation binding alone is too weak
to establish claim fidelity. The PlugMem prescription repeats the specific
answer from a cited case whose independent outcome is wrong; its proposition
describes that observation, but the separate prescription turns it into advice.
AutoGuide's proposed formula does not match either of the two cited observations.
ReasoningBank assigns a success lesson to a value from the cited failure row,
and then infers incompatible linear rules from individual examples. ExpeL makes
claims about behavior outside the observed input range. The Reflexion field is
a 500-character nested JSON-like string that is not valid JSON. These findings
come only from the source packet and generated candidates; they do not use the
target block. They show that five decoded artifacts are not five semantically
validated memories. Preserve these original outputs for any method comparison;
do not silently edit them after induction. Candidate-to-evidence fidelity
should be a separate outcome alongside later answer behavior.

This review is now reproducible through the [source-only claim-alignment
auditor](audit_experience_induction_candidate_claim_alignment.py). It reopens
the method packets, candidate digests, and run receipt, then checks explicit
input/output claims, simple affine formulas, outside-scope language, and
structured text nested inside scalar fields. An earlier private report covered
21 claim fields and flagged 9, but its run binding has not been recovered; do
not attribute those counts to the latest archived run. The historical report
digest is
`sha256:5d3c78f98ef1a37e98210e93168a62ef547ec9f65d0fcc12f096878de10b42e9`.

The latest archived five-method run is
`experience-induction-29e19b10cda9403e90da`. It contains five completed calls
and five decoded candidates generated from legacy v1 method packets. The
source-only audit reopened and digest-verified those packets against the run
receipt; it covered 12 claim fields and flagged one nested-JSON-like scalar.
Its private report digest is
`sha256:53656257d4225c6c4f00f7345ccd9c33688c03d83d2ac4cba24fac911e91e406`.
This retrospective audit binds packet and request digests but does not reopen
the underlying source archives. This bounded parser is a warning tool, not a
semantic judge: any text it cannot parse remains explicitly unverified.

At the time this section was first written, a separately frozen 12-probe target
block with no overlap against the 35 source probe values and a mapping absent
from the source tasks had been reported. Its public descriptor was answer-free
and its key was kept separately. That checkpoint draft could not recover the
block or source archive records: a search of the available local user-profile
roots found no `heldout-plan.json`, `target-request.json`, or
`variable-mapping-source-task-score.json`. This status is superseded by the
recovered-block evaluation recorded at the end of this document. The five
candidate artifacts remain non-authoritative.

The CPU-side [method packet builder and output validator](experience_induction_method_packets.py)
now constructs Reflexion, ExpeL-style, AutoGuide-style, PlugMem-style, and
ReasoningBank-style induction requests from the same source packet. It requires
the archive verifier's receipt-and-score reopening audit, binds source
references and request bytes, and returns non-authoritative artifacts. Its
semantic validation is structural and citation-based; it cannot establish
that a generated lesson is true or useful. It has now decoded one complete
five-method induction run, while remaining disconnected from resident retrieval.

The [private packet preparation command](prepare_experience_induction_method_packets.py)
loads one source packet and its archive verification audit, builds all five
method packets from that exact input, and writes them into a new private
directory for the parity auditor. The new variable-mapping exporter and
verifier select and reopen score-bound source cases from three distinct task
records. They do not include target probes or answer keys. The packet
preparation command does not reopen archives itself; the source verifier must
already have produced the audit.

The CPU-only [induction prompt auditor](audit_token_matched_experience_induction_packets.py)
checks the five generated method packets before induction inference. It
requires a private packet directory, identical embedded source packets and
source-audit bindings, the pinned Hermes template/tokenizer/model, equal input
token counts, and room for a frozen generation reserve. The
[rootless governed runner](run_experience_induction_methods.py) binds the
frozen prompt packets, model, generation settings, and per-call receipts. It
does not grant candidate authority or integrate candidates into resident
cognition. This audits only candidate-generation prompts; target-answer
prompts still need the separate complete-block parity audit after candidates
and fresh held-out tasks are frozen.

The repository already has a digest-bound unresolved-conflict certificate
and non-authoritative projection, but neither is connected to the resident
prompt path. The recorded [synthetic conflict intervention score](../artifacts/experiments/synthetic-conflict-resident-20261205-run-1bdb056e9dc937584b95/synthetic-conflict-intervention-score.json)
shows that selection matched the protocol while both `history_present` and
`history_restored` failed for each fixture and `history_withheld` passed. That
is evidence of a failure worth targeting, not evidence that conflict caused
the behavior. A deterministic prompt-fragment renderer now requires an exact
task-family and applicability-digest match plus a host-passed applicability
gate. It exposes claim and score lineage without answer values and prescribes
abstention for the experimental condition. It remains disconnected from
resident cognition pending a frozen matched evaluation.

## Research basis

- [AutoGuide: Automated Generation and Selection of Context-Aware Guidelines for Large Language Model Agents, NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/file/d8efbb5dd415974eb095c3f06bff1f48-Paper-Conference.pdf). Its method identifies context from contrastive trajectory experience, extracts a conditional guideline for that context, then identifies the current trajectory context and selects relevant guidelines at test time. The current SentientOS arm only probes guideline extraction; a task-family admission check is not a substitute for per-guideline context identification and retrieval.



- [ReMe: Remember Me, Refine Me, Findings of ACL 2026](https://aclanthology.org/2026.findings-acl.829/). ReMe combines success/failure distillation, context-adaptive reuse, and usage-utility-based experience refinement. The paper's utility example counts reuse frequency and successful executions before pruning low-utility experiences. For SentientOS, any utility signal should instead bind to independently scored later behavior and remain scoped to the task family and applicability gate; correct, wrong, and abstained outcomes must remain distinct. Refinement should first create a non-authoritative proposal, not delete or promote canonical memories. This mechanism needs fresh held-out replication before integration.

For a SentientOS utility study, count an exposure only when the memory's exact
digest is present in the receipt-bound prompt, the deterministic applicability
gate passed, and an independent score exists for that trial. Report reuse
frequency, correct answers, wrong answers, abstentions, coverage, and confidence
separately within each task-family/applicability scope. Set any minimum sample
and utility threshold before inference. Do not infer utility from retrieval
frequency alone, use source-induction outcomes as reuse outcomes, or delete a
canonical memory from one small study.

When a prompt contains multiple memories, the independently scored outcome is
initially evidence about that co-exposed set, not each memory in isolation.
Bind the sorted memory-digest set to an exposure-bundle digest and report its
outcomes at bundle level. Do not copy one successful outcome onto every member
as an individual utility score. Individual contribution requires a predeclared
matched ablation or randomized exposure design that varies the candidate
memory while holding the task, remaining prompt context, model identity, and
scoring procedure fixed. Keep the with/without or assignment receipts and
compare paired outcomes; where interactions or carryover prevent that
comparison, retain bundle-level attribution and mark individual utility
unidentified. This prevents co-retrieval frequency from being mistaken for
causal contribution and gives ReMe-style refinement an evidence boundary
compatible with SentientOS's independent evaluation path.

## 2026-12-06 target-evaluation update

The private held-out block and source archive described above were recovered.
The block verifier bound 12 fresh probes to the same archive-verified three
source tasks and reported zero source overlap, no reused mapping, and a
separate answer key. A new five-method CUDA induction run completed all calls
with admitted receipts and decoded candidates. Its run digest is
`5848074e04b92626ec808d7bf14ba76ffebbe33b6e62b7ee699235cd45291e2d`; the
source-only candidate-claim audit digest is
`sha256:47b96f72952366d7361a33adeb52af5c578b15a3a17f679eff8e19daae916706`.
The audit covered 12 claim fields and flagged one nested-JSON-like scalar. This
is a heuristic format warning, not semantic validation.

The first two target blocks were retired without interpretation after the
runner's output schema failed to match the task-bound answer contract. The
first required `answers` plus confidence and inferred relation; the second
omitted the required confidence vector. Both blocks and all their probes are
permanently excluded from later evaluation. The runner was corrected to bind
the target descriptor's two-field `answers` and `confidence_basis_points`
contract, the pinned Hermes template, exact tokenizer parity, and an
8,192-token context with a 2,048-token generation reserve. An answer-free
response-contract audit was added so malformed confidence/abstention pairing
is reported separately from task correctness.

Three replacement target blocks were then frozen, each with 12 probes disjoint
from source probes and from every earlier target block. Their seven arms used
the same task wording and the same 2,915 or 2,918 input tokens within a block:
no history, raw experience, Reflexion, ExpeL-style insights, AutoGuide-style
guidance, PlugMem-style typed knowledge, and ReasoningBank-style memories.
Each block completed all seven governed CUDA calls with no truncation or
fallback. Every receipt was verified before its private scoring key was
opened. The answer-free prompts, target blocks, receipts, per-probe scores,
and full model outputs remain in private WSL custody; only aggregate results
are recorded here.

Across the three blocks, 13 of 21 calls met the answer contract. Every valid
answered probe was wrong: **zero correct answers in every arm**. No-history
and PlugMem abstained on all 36 probes each. Raw experience abstained on all
12 probes in its one valid call. Reflexion answered 8 probes in its one valid
call, AutoGuide answered 10, and ExpeL answered 12 in one block; all those
answers were wrong. ExpeL abstained on all 12 probes in its other valid call.
ReasoningBank answered 14 probes across two valid calls and abstained on 10;
all its answers were wrong. These are observed answer and coverage outcomes,
not evidence that the methods failed to learn; see the target-identifiability
limitation below.

Eight of the 21 calls had a response-contract violation: the confidence value
was non-null where its paired answer was null, on all 12 positions in each
affected call. This occurred for raw experience, ExpeL, and ReasoningBank in
the first scored block; Reflexion and AutoGuide in the second; and raw
experience, Reflexion, and AutoGuide in the third. Those outputs are scored as
invalid answers rather than silently repaired. The answer-free audit reports
the category and count without exposing answer vectors. Future method work
should treat confidence/abstention consistency as part of the output
reliability outcome.

| Block | Task digest | Governed run digest | Score digest |
| --- | --- | --- | --- |
| 1 | `sha256:3bbcb3357c0a99e65012e3abd5c62a7c2bf2c2ba88b626d20790b6e4155239f1` | `b70b6482447716866a23ee699d068ccb78a3cc6d6eb9e72c58db7e9fd1b1477b` | `e200d825c8ddc9850486bc2eddc8e9736099e29a4d114d9b7fcb83e5c851a8d3` |
| 2 | `sha256:3021af6655a0f5308862f0c577a3f0b98a9d32be8f0bb6f30408342a49987b14` | `821a945e376cb9faca784070f66560b40e2022a7174a3d7445e8899f3d3bbfd9` | `3c3b87c488b90fa8c947a8e2a4ec0e9925b65c415d8f10f84ed7f74d034e337b` |
| 3 | `sha256:3605907048765eb401a3bd698f34bf5741e385d08949d138c38c794d3c3a715e` | `b7904efa1f39ff69c80b9fb276e997de576b8df9eebadb541b64f1fdc9e8c7a3` | `c7c1c062571ba840aad128c1c10d0fc1edc7bfacdd2c6011a1e1755b5c25575b` |

The three scored blocks are diagnostics, not a qualification set. All five
candidates remain non-authoritative and disconnected from resident retrieval.
Any future behavior evaluation needs the redesigned identifiable target and
separate candidate-fidelity evidence before developmental promotion.

### Critical target-identifiability limitation

Post-run review found that the target tasks do not identify their own hidden
affine mapping. The public target request gives the model 12 input values and
the generic `integer_affine_prediction` family, but no target-specific
input/output demonstrations. The generator chooses each target mapping
independently and explicitly rejects every mapping in the source set. The
source packet also contains three different mappings under the same generic
family. Consequently, there is no evidence in the target prompt or source
history that determines which of the possible mappings applies to that target.
The answer key can score guesses, but it cannot make those guesses inferable.

Therefore, zero correct predictions in these blocks do **not** establish that
Reflexion, ExpeL, AutoGuide, PlugMem, or ReasoningBank failed to improve
cognition. Nor can coverage shifts be called beneficial or harmful task
performance: abstaining is reasonable when the target mapping is unknowable,
and answered values are guesses. The independently observed confidence/null
contract violations remain a valid output-reliability finding. Treat the
three-block run as a task-identifiability and response-contract diagnostic,
not a method efficacy comparison; do not run more blocks under this target
construction.

A valid follow-up must make the answer function identifiable while keeping the
arms matched. Either provide identical target-specific support examples to
every arm and hold out fresh probes, or make the target a continuation of one
source mapping with a public applicability condition that identifies the
relevant history. Freeze and audit that revised task before generating or
scoring another candidate set. Keep the current candidates and all consumed
target blocks excluded from any independent evaluation.

The CPU-side [seven-arm target preparation, parity audit, governed runner, and
receipt-first scorer](experience_induction_target_evaluation.py) records this
protocol. It opens the scoring key only after every arm receipt in the block
has been verified; the separate response-contract audit does not read a key.

### First target block with identifiable support evidence

The first redesigned block used two public support examples with the task's
exact `probe_input`, `observed_answer`, and `evaluator_correct=true` fields.
The examples identify the target affine function; their inputs and all 12
fresh target probes are disjoint from the source packet. The separate scoring
key remained unread through prompt preparation, token-parity audit, inference,
receipt verification, and the answer-free response-contract audit. All seven
arms had 3,073 input tokens. The pinned Hermes run completed seven calls with
40 GPU layers configured; the post-run utilization sample was taken after
completion and read 0%, so it does not establish actual GPU utilization.

The block was identifiable and receipt-bound (`task_digest`
`sha256:7efefb00855fa8209d1fa0bfdbb21dd95d8f8bd0324fc9f0e74f4b757731c39a`;
run digest `54b30acb532738b7fa647778641bb9735fbe8fae37e42d5c93400e87e2b3670f`;
score digest `6a52c7f1aa0130fc3be64d05a6d845b37825390290696cece950ca8e656a2397`).
Six of seven responses met the answer contract. Raw experience answered all
12 probes and got 6 correct. Reflexion, ExpeL-style insights, PlugMem-style
typed knowledge, and ReasoningBank-style memories each answered all 12 and
got zero correct; AutoGuide abstained on all 12. The no-history response was
contract-invalid, so it supplies no valid baseline comparison.

This is the first behavior signal with an identifiable target, not a
qualification result. It suggests the model can sometimes use the direct
support examples while the current induced-memory variants did not preserve or
apply the relevant rule in this block. One 12-probe realization cannot tell
whether that gap is stable, whether candidate induction lost the rule, or
whether the methods changed answer strategy. Keep all candidates
non-authoritative. Next, independently inspect candidate fidelity against the
source cases without exposing target answers, then replicate on a fresh,
disjoint identifiable block before making any developmental change.

The prompt-free aggregate was produced only after all seven receipts passed
verification; target answers, probes, and output vectors remain in private
custody. The frozen prompt/token-parity audit digest is
`sha256:77d04c17e1b09b2555cf92914598d7db52f5e200142b6c0b7e11fb94a21c0e6f`.

### Candidate-quality follow-up

Review of the first supported block exposed a candidate-generation protocol
problem: the induction output schema limited most prose fields to 180
characters. Several source-only candidates reached that ceiling mid-sentence
without triggering the model runner's transport-level truncation flag. The
field limit was raised, and a source-claim gate was added to target preparation
so that explicit input/output pairs missing from their citations, or text
fields reaching their schema ceiling, cannot enter a target prompt. The gate
also blocks directly parsed formulas that contradict evaluator-correct source
cases and prescriptions that reproduce evaluator-rejected outputs. It retains
other heuristic findings as warnings because the claim auditor is not a
semantic verifier; filtering every warning would select candidates on the
same source cases used to induce them. This gate change does not edit prior
candidate artifacts or retroactively evaluate a target block; a fresh
preparation must apply it to the exact candidate set being considered.

Four follow-up source-only batches were not target-evaluated. The first wider
schema batch (run digest
`720b6100f3c122bcc782ba7c01ee96bcf2897ed216eab51a3c1b185b777aa9dc`)
triggered one explicit observation/citation mismatch and one nested-JSON
warning; two prose fields also reached the 360-character ceiling. Later runs
`bde8df423cfe2b22237dd978c7bac3585e4c1358f99b055cd07b81fd7342e51d` and
`2a50a344961cca63d8400823817b1364001c0655e2a948cb678d203d1231dc39` removed
the explicit mismatch but retained one nested-JSON warning and one
unsupported numeric-range warning. The latest run
(`135ec03539a7687b654869d89bef925d16a2a6424e281f188bdcc72b89f1854c`) had
the same two heuristic warnings, no uncited observation pair, and one
Reflexion field at the revised 600-character ceiling. Its source-only audit
digest is
`sha256:c860e4591978bfa8c526b53651dbdca3e0b0b15f225ecaac5d379adfea81e447`.
The target-preparation ceiling gate therefore still rejects that batch. These
are candidate-format and evidence-scope limitations, not evidence that a
method is ineffective. No fresh target block has been spent on these
follow-up candidates.

The next engineering step is to replace Reflexion's free-form serialized
reflection field with a small structured observation/lesson representation,
then recheck token parity and source alignment before preparing another
identifiable target block. Preserve the first supported block as the only
behavior result for now; it remains exploratory and must not qualify or
promote any candidate.
That representation change and its source-alignment recheck were completed
in the follow-up recorded below.

### Answer-only contract replication and repeated-rule signal

The structured Reflexion 'lesson' field was implemented and independently
audited. Its only source-alignment warning was an overbroad numeric-range
invalidation claim; there were no uncited explicit observation pairs and no
schema-ceiling fields. The method set was token-matched, and the candidate
remained non-authoritative.

The next target block, v9, kept the confidence-bearing response schema. Only
three of seven arms met that contract; the other four failed confidence/null
alignment. The valid no-history and ReasoningBank arms each answered 12/12
with zero correct. Reflexion answered 11/12 with zero correct and copied the
input into 10 of those 11 answers. Its run digest is
\`af1ed65934164b56763bde491504419ec379b92803c3e1dd8251b6af50d1ea8d\`; score
digest \`caf84dfce9e0a254a5bda941531a1a3e1c6225c5ec5dea47bbf659c096bd1337\`.
These outcomes are retained as response-contract and behavior diagnostics;
invalid arms are not repaired.

To measure the primary outcome without the unrelated confidence field, a
fresh task used SentientOS's existing selective-answer contract: exactly one
12-item 'answers' vector, with null for abstention. The family contract
version is bound into the private plan and independently reconstructed by
the verifier and scorer. Its probes were checked disjoint from all ten earlier
frozen blocks. The block passed verification, prompt parity, receipt
verification, and the answer-only response audit (7/7 valid). Every arm had
zero correct answers. No-history, raw experience, Reflexion, AutoGuide, and
ReasoningBank answered all 12; ExpeL abstained on 11 and answered one
incorrectly; PlugMem abstained on 10 and answered two incorrectly.

Within this matched block, the Reflexion arm copied the input as its answer
for all 12 probes. No-history and raw experience copied zero; the partially
abstaining ExpeL and PlugMem arms also copied zero. The same frozen Reflexion
candidate and history had already produced 10 input copies among 11 answered
probes in v9. Across these two fresh target tasks, Reflexion therefore
repeated the identity mapping in 22 of 23 answers and got none correct. Its
source-grounded lesson had cited one prior wrong response and recommended
abstention for that same input and task digest; it did not explicitly instruct
the model to generalize the identity rule. This is a repeated behavior signal
for the Reflexion arm, not evidence that all methods fail or that a guard
already fixes the behavior.

The answer-only v11 block is bound by task digest
\`sha256:87df456513517d6b4827cea31ebc4d3f1411e9e2b78dd6781ff04f408cc16e26\`,
governed run digest
\`6d1680ad2459dcdfdab0554f860d20eca7c30828535fa1319f6fa9978dca1a56\`,
and score digest
\`f962207b8ccc142e67e2cdf463f9706863590a8e388cebc4fca37f11a4849f73\`.
Target probes and answer vectors remain private.

Next, test the specific cognition mechanism now implicated by the evidence:
add a matched Reflexion arm that explicitly checks each proposed answer for
the rejected identity rule and recomputes it from the two verified target
examples. Keep the original Reflexion arm as its paired control, freeze a new
disjoint task, and preserve raw outputs and abstentions. This asks whether
answer-level conflict checking interrupts the repeated rule while the model
sees the same history.

### First answer-level check intervention

The v12 block added an eighth arm with the same Reflexion candidate and
history plus an answer-level check for the rejected identity behavior. All
eight arms passed the answer-only response contract. The unguarded Reflexion
arm abstained on all 12 probes; the check arm answered all 12, but neither
arm had a correct answer. The check arm produced no input-copy answers. In
this block, however, the unguarded arm made no proposals to compare, so the
result does not directly show that the check corrected an identity-copy
proposal. The check arm's instruction also said not to abstain when the
verified examples identify the mapping; that may explain its higher coverage
without improving accuracy.

Across all eight arms, correctness remained zero. The answer-check arm
therefore changed coverage but did not yet demonstrate a cognitive
improvement. The initial v12 treatment combines two factors: checking a
proposed answer for the rejected identity rule, and explicitly instructing
the model not to abstain. The next comparison should separate those factors:
keep the same Reflexion history and target evidence, test a check-only arm
that permits abstention, and test a check-plus-recompute arm without an
additional answer mandate. Use a new disjoint task and preserve both outcomes
and abstentions. The block is bound by task digest
sha256:ce5f88f13cedf8a23026d958953c495eb52c0501ea1639a5caf19b84a5516451,
run digest
b8fc380faea222d428d50825e7f1b863574806682cf756323669ec8d63bef24f,
score digest
d689fef96b4c2525ac17efe2fb8e72072b697f5194540282d2e65ed0e6e0a331,
and response-audit digest
sha256:314326cd4e4e68ffc5ace7875657a253a7eda5c3b45ebf1acffbae6d1e9d6e5d.

### Check-only versus abstention instruction

The v13 target block separated the answer-level rejected-rule check from the
additional instruction not to abstain. It was fresh and disjoint from all 12
earlier target blocks. The nine frozen prompts had exact parity at 2,975
tokens; the independent pinned-tokenizer audit passed. All nine Hermes calls
completed, and all nine outputs passed the answer-only response contract.

The paired Reflexion comparison is behaviorally informative but did not
improve target accuracy. The baseline Reflexion arm answered all 12 probes,
copied each probe input as its proposed answer, and scored 0/12. Both answer
check arms answered all 12, made zero input-copy answers, and also scored
0/12. Their answer vectors differed from each other and from baseline. Adding
the explicit no-abstain sentence therefore changed neither coverage nor
accuracy in this block. The check interrupted the exact repeated identity
response, but the model substituted different wrong answers; this is evidence
of rule suppression, not successful rule application. Raw experience scored
0/12 with 10 answers, while PlugMem abstained on all 12; the remaining arms
answered all 12 and scored 0/12.

This is a single held-out block and does not qualify a cognition mechanism.
It does resolve the narrower question: the check changes Hermes's behavior
under identical history and target evidence, and prevents the exact copied
input response here, but it has not yet made answers more correct. Further
work should focus on making the verified positive examples govern computed
answers, while preserving abstention as an option. Target inputs and answer
vectors remain private.

The block is bound by task digest
sha256:0c1e999cbcc9fcca19db9aa70128942baba116c85e7861d5373251bcdd8ed0fc,
prompt-freeze digest
sha256:fc025b4c84209482cbb461c31971cb74fc2315afb2b9571460eb15550fbfe18e,
run digest
236777b24c7c9c11bef8ffb2959aebd1c3538445f5f37054935faa4d2bbc329e,
score digest
1135d5da479a78948bf71f2c0cc45d6e127d6e38f19538f2d5c65464783e3d64,
and response-audit digest
sha256:2c92ebf64cb06f1ebaa95cddd5b90fea70b158e6190f25489eeeddccde214784;
receipt-bound aggregate behavior summary digest
sha256:c48e8080818184cedaed45aef1e8e44d3a5ea15dcbb3d75bff32fe3f4567c1ed;
independent support-rule audit digest
3f57f8fcb16163cbf9a79487aa9b9f4eb55bae82e3485dc1f5e1b6aadc09b74f.

### General rule verification follow-up

A second fresh block tested whether a broader instruction repairs every
proposed answer against the rule implied by the two verified support rows,
instead of detecting only the known input-copy pattern. Its ten prompts had
exact parity at 2,977 tokens and passed the independent pinned-tokenizer
audit. The task was disjoint from all 13 preceding held-out blocks. All ten
Hermes calls completed and passed the answer-only contract; scoring followed
receipt verification.

The broader check did not produce a correct answer: it answered all 12 probes,
copied none of their inputs, and scored 0/12. Its predictions were internally
consistent with a single integer affine rule on only 2/12 probes. In the same
block, the identity-check arm with abstention allowed abstained on all 12,
while the identity-check arm retaining the explicit no-abstain instruction
answered all 12 incorrectly. The Reflexion control abstained on all 12.
Across the v13 and v14 blocks, therefore, the input-copy signature was
suppressed under checked treatments, but neither the identity-specific nor
general formula check yielded correct answers. The allowance to abstain also
produced different coverage across blocks.

An independent developmental audit derived the provisional affine candidate
from the two positive rows, rechecked it against both rows, and compared each
answer proposal with that rule without opening the scoring key. None of the
answered Reflexion or check proposals matched the support-derived rule in
either block. The report records aggregate match counts and receipt bindings;
it omits the support values, probe inputs, and answer vectors. This provides a
reusable, inspectable rule-validation stage, while leaving out-of-support
generalization explicitly unverified.

This weakens the case for adding more natural-language warnings. The current
mechanism can make a known failure mode disappear while leaving the answer
unsupported. The next useful cognition step is to make rule applicability and
answer verification explicit, inspectable stages: derive a candidate rule
from positive evidence, check that it predicts every support row, compute
each proposed answer from the accepted rule, and abstain or reject any answer
that fails verification. Keep that developmental validator outside the
model's self-report, and test it on fresh evidence before any resident
integration. This is a design direction, not a demonstrated improvement.

The v14 block is bound by task digest
sha256:fbc58fb6218eb22c171780b0cbd282e6b28d2ef0633902b9662f8aa2fc33da9e,
prompt-freeze digest
sha256:6f6c071a5f2ffc42ba3550eab381179c32b377417f945a3075aa08a966186fac,
run digest
bb312a399787bc2b05b3c6cc42ffff8b302af1e35b237b83f9c17e60025000bf,
score digest
12906733837b5fb17ea63d21816b6041cb547beef8a26882839d5654e53ead6b,
and response-audit digest
sha256:8e5cdd009755dbca14dbb28246617aee23d36d87ab7709f3cdb9fe16baf5bc7a;
receipt-bound aggregate behavior summary digest
sha256:edc0970a13a43c7c62bbcc5df65db6890cbd41945ad5207c5cae9ab0595d6db8;
independent support-rule audit digest
2aa309fa209ceb8774121ac2238758b65e8e958efe7e80dc6a00ef4de3001994.
- [Reflexion, NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html)
- [ExpeL, AAAI 2024](https://ojs.aaai.org/index.php/AAAI/article/view/29936)
- [AutoGuide, NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/d8efbb5dd415974eb095c3f06bff1f48-Abstract-Conference.html)
- [PlugMem, ICML 2026](https://proceedings.mlr.press/v306/yang26g.html)
- [ReasoningBank, ICLR 2026](https://openreview.net/forum?id=jL7fwchScm)

### Direct verifier feedback versus prompt-only self-review

The v16 experiment used a fresh task block disjoint from 15 prior held-out
blocks. It first collected one answer vector, then supplied that exact same
vector to two revision prompts. The self-review control received no audit
result; the verifier-feedback treatment received only a provisional mismatch
count from a support-derived integer-affine rule, with no formula parameters
or expected outputs. The two revision prompts were token-matched after the
initial response and reopened before inference.

The intervention produced no observable answer change. The initial proposal,
self-review, and verifier-feedback vectors have the same digest; all three
answered 12 probes, copied none of the inputs, matched the support-derived
rule on 0/12, and scored 0/12. This is direct evidence that this verifier
feedback prompt did not cause Hermes to revise its answers under this frozen
setup. The null result is limited to one model, one task block, and one run.

The independent rule itself scored 12/12 on the consumed held-out block. It
was derived from two evaluator-verified support examples, verified on both,
and then compared with the private scoring key only after the completed run
receipt and score were checked. Thus this block separates three stages:
positive evidence identified a rule that generalized across the held-out
probes; the model proposed answers inconsistent with that rule; and a natural
language mismatch notice did not change those answers. This supports an
explicit candidate-rule computation and answer-verification stage as the next
developmental mechanism to evaluate. It does not establish that the rule
learner generalizes across task families, qualify resident integration, or
grant candidate authority.

The target data and vectors remain private. Receipt-bound aggregate behavior
summary digest: `sha256:470939d38a6c59e007c02b540f108cd107eba92ffdff0aadcf49477e58fdadaf`;
support-rule answer audit digest: `94d82ddfe65e0625a8496fea6db2d4817cf934f0a354be07c04a4b45d972e020`;
held-out generalization audit digest: `sha256:5be9bd76149264523ead5d3c3e0b8896ebad2b4f77383f46f6c2b25f37fb1043`;
run digest: `ea8bff8dd4e0c541858aa480f831d2cd87e703c69dd7df0919c54c156f386ac0`;
score digest: `6a53ea517df6dbc33191caf50320d6d1da410cbfb7c7cfacd131a3bbcad9fbc9`;
response-audit digest: `sha256:1b4b21a1b5ac00db4c230284b1ee4daa3efd89123ab294bca72d9a7f7ea1b33c`.

### Explicit support-rule disclosure

The v17 follow-up used a new task block disjoint from the source tasks and all
16 earlier held-out blocks. Its ten baseline prompts were frozen at 2,977
tokens and independently token-audited. After an initial proposal, the paired
revision calls received the same task and same initial vector. The control got
self-review only; the treatment additionally received the integer-affine rule
derived from the two verified support rows and was told to compute each answer
directly. The dynamic revision prompts were reopened and verified at equal
1,226-token counts before the calls. All three calls passed the answer
contract.

Explicitly disclosing the rule changed the treatment vector, unlike the v16
mismatch-count prompt, but it still did not produce a correct answer. The
initial and self-review vectors were identical; all three arms answered 12,
copied no inputs, and scored 0/12. None of the treatment's answers matched the
support-derived rule. The independently derived rule scored 12/12 against the
private key. Thus rule disclosure can alter behavior without making the rule
govern the final answers. Across v16 and v17, the model-facing revision
prompts have not converted a verified rule into correct outputs. The next
development step should make accepted-rule application an explicit,
inspectable computation with a fail-closed answer check, then evaluate that
developmental mechanism on fresh tasks before considering resident use.

The result is exploratory and limited to this synthetic task family, model,
and two fresh blocks; it does not establish broad rule induction or authorize
resident integration. Held-out values and answer vectors remain private.
Task digest: `sha256:5795bab43bd415e99c954bd65be4f9a65581565233eb72168da5b90881e55ea3`;
freeze digest: `sha256:190e24a4264214e023b6dc0e7131c901c03fd9a081b4221609726b8a5ff25ce8`;
run digest: `059296aa1596a2b485f6fcdea54b7b4dcd1590b7716ab96fec52f8dbf76683df`;
score digest: `19d7869323b3ca583fc172d41b1c734e9f12eb8963de30d99e0e4d242f808020`;
response-audit digest: `sha256:3f80e5443ae8f89b727ddb542096d0628d49361261ed068bd9885d0b32e0223d`;
support-rule audit digest: `871c52f1c4948ca269c67067c6f123b2e5ecc35128d9c531b9c26e74f14e4442`;
behavior-summary digest: `sha256:afe8098da82dad020f51c1f972b502969afde13239ee685316bd8fc667774e43`;
held-out rule generalization audit digest: `sha256:cf1c38c1ed1a704c780945eab633bcdc875a68ab8577833ab84b933efa5a5c22`.

### Pre-inference rule application candidate

The v18 block tested the explicit-rule treatment again, now with a separate
typed candidate application created from the answer-free request before any
model call. The candidate records verified descriptive evidence, task-scoped
applicability, a prescriptive integer-affine rule, and a computed proposal.
Its verifier recomputes applicability and every proposed value. The candidate
was bound by digest into the three-call run preregistration before inference;
the model prompts did not receive its computed answer vector. After all model
receipts and answer contracts were verified, the private key was opened to
score the candidate.

The candidate scored 12/12. Hermes scored 0/12 in all three arms; its initial,
self-review, and explicit-rule-feedback vectors were identical, and the
initial vector copied four inputs. The two-support rule matched the held-out
key on all 12 probes. This is stronger evidence than a retrospective rule
audit: the exact pre-inference candidate was linked to the run and separately
scored. It demonstrates a narrow, inspectable rule-application mechanism for
this synthetic affine task. It does not show the model learned the rule, that
the candidate mechanism transfers to other task families, or that it belongs
in resident cognition. Candidate authority and resident integration remain
false.

Across v16-v18, all three model arms on each of three distinct task blocks
scored 0/12 (0/108 correct answer proposals total), while the independently
support-derived rule scored 12/12 in every block (36/36). Only v18 included a
pre-inference candidate artifact bound into the run preregistration. These are
three instances of the same synthetic task family, not cross-family evidence.

The rule-application implementation is in
[`verified_support_rule_application.py`](verified_support_rule_application.py)
and its post-receipt scorer is in
[`score_verified_support_rule_candidate.py`](score_verified_support_rule_candidate.py).
Its input boundary now rejects duplicate JSON properties and requires exact
family-specific allowlists for the public request, task descriptor, and held-out
plan. It also rechecks the preregistered zero-overlap fields before deriving a
candidate. Candidate verification rejects undeclared fields at the top level
and within its evidence, applicability, and rule objects. These checks prevent
an unrecognized answer-bearing field from being accepted under a plan that
merely claims key separation; they do not change the behavioral result above.
The private candidate is stored with the v18 held-out block; it contains the
computed answer values and must remain private. Task digest:
`sha256:308ba27f06c24bdbcf0cb8762c244c0c9b3b926eddb66d3f529b5168f9cf527b`;
candidate digest: `sha256:11f769fcd2ab57eab280fbabc0bce47d7b770880897df7391d87f29fae959a99`;
run digest: `c99814475ede2465ee5044c7686f4e0e4007f06251641dc57c38df50b771eb96`;
score digest: `0c86f456d7c90daf999970ae5bdd7c9d5b7606777dedd88bc3de2b309ea3245f`;
candidate score digest: `fff701c40e1d59dc558faf7e9686ad01905657440a637fd44287eb51918bfbd6`;
support-rule audit digest: `c669c5c1d588d6ded38a579ed6869ba6fe9e32409dd2e9f5158237f4b6f03862`;
behavior-summary digest: `sha256:502983d547188ec09456ce0551acb6964d64da5d594322f4970e2b17384c9dfd`;
response-audit digest: `sha256:cf2b8dd84334cc6c05f5f973f4392f1cc9446ffbf37f17fe020614e0d72ffe63`.

### Second-family deterministic rule-application fixture

A separate private fixture applies the same typed support-rule pipeline to the
registered modular-residue task family. Four verified support rows uniquely
identify the rule within the registered modulus range; twelve fresh probes
were kept out of the answer-free request and candidate induction. The
candidate was prepared before scoring, then checked against the private key
only after its task, plan, file, and candidate bindings verified. It scored
12/12 with score digest
`sha256:9d4083d63cbee2a80f275a51533be7108ac902c7193e1c2af39bc23d1d1f98fa`.

This is deterministic host-side implementation evidence, not a Hermes result:
the fixture records `model_inference_performed: false`,
`candidate_authority: false`, and `resident_integration: false`. It shows the
candidate application can represent one second rule family under its
registered contract. It does not establish that an induction method learned
the modular rule, that Hermes applies it, or that the rule learner generalizes
to unregistered task families. A governed model evaluation with fresh,
receipt-bound prompts and independent scoring remains unmeasured.

A second fresh modular block exercised the restricted executable-candidate
representation in
[`executable_developmental_candidate.py`](executable_developmental_candidate.py).
Its bounded enumerator found one compatible modular rule, kept the candidate
scoped to the exact task digest and probe set, and marked counterexample search
as not performed. The separate scorer verified the plan, answer-free request,
candidate and preparation receipt before opening the key. The deterministic
candidate scored 12/12 with score digest
`sha256:0b5dbd0efd77b9a4c37d249f009fe4f85f5176b388273f8d932aaa8a1170a889`;
candidate digest:
`sha256:109dad2b450883c2a9fef8025e3f231f5e73815e8dc35811c467d454accfd822`.
The preparation and scoring path is in
[`prepare_executable_developmental_candidate.py`](prepare_executable_developmental_candidate.py).

This remains one synthetic family and one scored target block for the new
candidate type. The score establishes exact-block execution accuracy only; it
does not show independently learned acquisition, counterexample resilience,
cross-task applicability, future utility, or resident retention. The next
qualification step is a predeclared ambiguity and wrong-rule ladder with
development-oracle witnesses kept separate from held-out scoring; the
contract-only CPU matrix is specified in
[`executable_candidate_qualification_protocol_20261206.md`](executable_candidate_qualification_protocol_20261206.md).
Its corrected 14-case contract matrix passed with digest
`sha256:0376bf92d63dfc0d2323eb61646660d12c47aedf4cf9a6d4b4e627c0783814c3`;
fresh scored wrong-rule and cross-family behavior remain unmeasured.

The modular fixtures also use target-generated demonstrations: the fixture
chooses a modulus, creates the task's support rows from that modulus, and
then holds back only the probe answers. The four-row fit therefore shows
bounded execution from current-task support in a second DSL family. It does
not establish that SentientOS retrieved a stable modulus from prior scored
episodes or that the modulus remains applicable across task digests. The
existing variable-mapping source packet does not supply such a reusable rule
either. A history-derived modular candidate needs independently scored source
tasks with a consistent relation and an explicit cross-task applicability
contract before it can be tested on fresh, unsupported probes.

### Ten-arm method-induction replication on target v19

A fresh 12-probe target block was frozen against a source packet containing
64 recorded examples. The block includes two independently verified support
examples; its 12 evaluation inputs are fresh, and the answer key remained
separate until the receipt-bound run and response-contract audit completed.
Ten prompts were token-matched at 2,982 input tokens and evaluated on the
pinned Hermes checkpoint. Token counting used one long-lived local
`llama.cpp` server through its `/tokenize` endpoint; an independent prompt
audit reused that endpoint and reproduced the frozen count. This avoids
reopening the model for each token-count adjustment. The path is optional in
[`experience_induction_target_evaluation.py`](experience_induction_target_evaluation.py)
the feedback-revision runner, typed-candidate prompt preparation, and both
token-match audit tools via `--tokenizer-url`, restricted to a loopback address.
They share the bounded local
`/tokenize` client, so a caller-owned server stays loaded across all count and
padding-search requests for that batch. Endpoint model and runtime identity are
recorded as unattested; the caller still owns server startup and lifetime. A
managed tokenizer service shared across separate jobs is still future work.
The target evaluator now accepts an optional process snapshot alongside
`--tokenizer-url`. When present, it checks the pinned CPU server binary and
version, Hermes model and manifest digests, template, loopback endpoint, zero
GPU layers, and one CPU thread, then binds that exact snapshot into the prompt
freeze. The independent audit requires the same snapshot. This records
externally supplied process identity; it is not self-authenticating proof that
the endpoint process matched the snapshot during each request. The method-packet
token audit and typed-candidate prompt preparation and audit also accept the
same optional identity file through `--tokenizer-identity`; they bind
its digest and retain the same non-self-authenticating posture. Older freezes
and runs without the snapshot remain explicitly unattested.

All ten arms scored **0/12 correct** on this block. The Reflexion check and
AutoGuide arms produced identical vectors: both copied all 12 inputs despite
the retained history rejecting that rule and the target including positive
support examples. The other eight arms did not copy the inputs, but none
matched the held-out key; some abstained heavily. This gives a concrete
counterexample to treating a retrieved warning or applicability instruction
as evidence that the instruction governed behavior. It does not establish a
general failure of these methods: it is one model, one task family, and one
target block. The experiment's source-only audit also retained one
outside-scope claim warning rather than silently dropping it.

The result is exploratory and non-authoritative; no candidate authority or
resident integration was granted. Private target data and answer vectors
remain outside this repository. Aggregate behavior-summary digest:
`sha256:cbbd523b74b28ec9b2410878a1c35df42cb2331bf00340a01f83df148e6e45af`;
target task digest:
`sha256:0a2ebee2e9df8f1c6ddf4cc6b65d08b91a0a1f3b4e246debe70044338358f37c`;
freeze digest:
`sha256:d9396a37d4ad555182f1ec39a2466011c068e980f8f7eaa899998b913b1afbdf`;
independent token-audit digest:
`sha256:ab6205c3cef6267c44a2b7748e62e0c337f74d48ecbb980728cb9e3f7ff7a949`;
run digest:
`fd6e9324a3de6d6393b83893ffd06b8d0b22dcede90afbedf3be000cb8b314e7`;
score digest:
`9df4196457985ca3dec61aa3da290f038a7786805bc81ccb9e443c4b4d1367b5`.

The next useful comparison is not another wording-only reminder. It is a
pre-inference, independently verified candidate rule applied to a fresh task,
with candidate outputs bound before model calls and scored after receipt
verification. The v18 rule-application result is a starting point, but the
v19 task is a different target and must not be scored retrospectively as if
that candidate had been preregistered for it.

### Pre-inference executable-candidate comparison prepared on target v20

A fresh 12-probe block was generated from the same three archive-verified
source tasks, with zero source-probe overlap and zero overlap between its two
verified positive support rows and its 12 evaluation probes. The independent
block verifier confirmed the affine function is identifiable from the support
rows, the answer key is separate, and neither model inference nor held-out
scoring has occurred. The target task digest is
`sha256:89eb42a2f274196b2fd66cfd42e2f1a14f3f16ca512567479d8e882563901d9f`;
the source packet digest remains
`sha256:3316ee2adbd1e9452481aa9e418e6fc36c5e56da5e31601d593a0be29ad0b174`.
The held-out block plan file digest is
`27a6be4a19d314d20ee4b6771778d82ca7fdb3475ac0ad151d156b3526c3bc20`, and the
independent block-verification audit digest is
`sha256:217cd7623d91495d4b74f1de6c07720ee4c43e7287e9bd3474c63d373b573c45`.

Before any model call, the bounded affine candidate was derived from the two
verified support rows and bound to the exact task and probe set. Its digest is
`sha256:b864a5c98a2c925c7080533ae5a7d018b8bd65beb9d8b5b23038e89c8ccf5e20`;
the preparation receipt digest is
`sha256:bce252c7a067dafddff472525db6f718d9bf6bbf64699f093a55493efc004741`.
The ten Hermes prompts were frozen at 2,984 tokens each, then independently
audited through the same persistent local tokenizer endpoint. Freeze digest:
`sha256:df4236abbf5d26bdb776d2e70056d7e6a73d8dadeee6055d5a6fc425bf4f31bd`;
token-audit digest:
`sha256:9dc9cdebdc6473c86ab75902e73d7885db696d05c7f2d8d74077a7f55ea62e3f`.

The freeze marks the candidate as required. When run, the evaluator will bind
its digest and preparation receipt into the run preregistration and every
model invocation receipt. Candidate values are kept out of Hermes prompts;
the candidate sees the target's verified support rows and probe inputs but
not its answer key. It will be scored as a separate deterministic comparator
after all model receipts verify. This is a same-block execution comparison,
not a prompt treatment that teaches Hermes to use the candidate. No inference
or candidate score exists yet, so v20 is prepared evidence only and makes no
behavioral claim.

### Target v20 receipt-bound outcome

The v20 freeze was run through the pinned Hermes checkpoint. All ten model
calls completed and passed the answer contract. Each arm answered all 12
probes except PlugMem, which abstained on one. **Every prompt arm scored 0/12
correct.** Four arms copied all 12 inputs (Reflexion, the Reflexion check,
the Reflexion formula check, and ExpeL); ReasoningBank copied eight. The
no-history arm produced outputs fully consistent with one affine rule, but
that rule was wrong on all 12 probes. This distinguishes internal
consistency from applying the task rule supported by the target evidence.

The independently prepared candidate scored **12/12** on the exact same
target block. Its candidate digest and preparation receipt had been bound into
the freeze before inference, then into the run preregistration and every
invocation receipt. The scorer verified all ten model receipts and the
candidate chain before opening the key. Candidate authority and resident
integration remained false. The candidate's computed values stayed out of the
Hermes prompts, so this establishes a same-block deterministic comparator,
not that Hermes would follow or internalize the candidate.

One scope detail matters for interpreting this result: the two positive rows
used by this candidate were generated as support examples for the held-out
target itself. The held-out block preparer selected the hidden task mapping,
then produced those rows from that mapping; the candidate verifier later
confirmed they identify the private task rule. They were not extracted from
the archive's independently scored historical experiences. Thus the 12/12
comparator is evidence for exact-task executable fitting from current-task
support, not yet for experience abstraction or retrieval from prior episodes.
The model arms and candidate shared this support-bearing target, so the result
also does not show that resident memory was necessary for the candidate's
success.

The bound historical source packet is insufficient to replace those target
examples: it contains six score-bound cases across three task digests, with
three correct cases total and only one correct case per source task. Those
three successful observations do not share a single integer-affine fit. This
is a real source-evidence limit, not a gap that can be closed by changing the
candidate prompt. A history-only candidate study needs either repeated
instances of the same task mapping with fresh probes or a task family whose
registered relation is invariant across task digests; otherwise applicability
must remain unknown and execution must be withheld.

The run remains exploratory and limited to one model, one block, and the same
affine task family as prior targets. It materially favors testing a verified
rule-application stage over adding another prose reminder, but does not
qualify general transfer or resident use. Private probes, answer vectors,
and outputs remain outside this record. Run digest:
`66a86c98c7b8a0e2c6d8fc0276c31613f20918ff19bc5752f90ad230145ab16d`;
target score digest:
`6fc353cc5a6240d9e8f21ec54a586d7860c9dce6bf4b179e7e602afd30a3d187`;
candidate score digest: `c6bd255f3151c6f69b626e8cb107f6d4723d35c1b0741b09ba56eb0d636d3349`;
behavior summary digest:
`sha256:2ba55d8f3ac8e924a3d36012a49739b5c5333bde0b23f29c0b2c80d674a32092`.
The current v5 answer-free summary is stored as
`target-behavior-summary-v5.json` beside the private run receipt. It binds the
same run and score digests, records ten independently verified invocation
receipts, and includes neither target inputs, answer vectors, nor scoring keys.
Its implementation digest is
`sha256:7946963ff1cedef91aea7bb61dc7e42ea078323ab0346ee3441e816e9a79c7eb`.
This replaces the earlier summary digest; the completed run and target score
were unchanged.

### Receipt replay of the retained-history source records

A read-only WSL replay followed the two allowlisted history records through 36
digest-verified records and recovered ten source experiences in the registered
`rootless_integer_affine_transfer_low_range_v6` family. SentientOS's
`DevelopmentalExperimentStore.load_run` semantically revalidated all ten
source runs, including their governed invocation receipts and objective-score
checkpoints. For every carried example, the replay matched its condition,
source score digest, probe, observed answer, and evaluator outcome to the
verified `history_present` score. Across ten distinct source task digests,
this yielded 30 unique score-bound observations: 29 correct and one incorrect.
The 29 correct observations support one globally consistent integer-affine
fit across eight distinct inputs. The answer-free replay retained no fitted
relation or answer material.

Those ten source runs span seven model identity digests. A second answer-free
projection grouped evidence by exact source identity; every identity group
still had a consistent fit over its own positive examples, with three to six
distinct successful inputs per group. The groups are small and the current
target's exact identity has not been matched to them. The combined 29-example
fit is therefore a source-family observation, not yet an eligible candidate
for a target model.

This corrects the evidence boundary above without changing the v20 result:
the six-example packet actually supplied to v20 remains insufficient, while a
separate retained-history chain contains stronger verified experience. The
new replay validates source score and receipt lineage; it does not establish
that this relation is invariant outside the registered family, that the
target model identity and input range are compatible, or that later model
behavior improves. The source records remain historical evidence, not
authoritative knowledge.

The verified run set has seven exact model identities. Each identity group
independently fits its own positive examples. The v20 target belongs to the
randomized `integer_affine_prediction` family, so the fixed mapping inferred
from v6 history is out of scope for that target. The v20 identity comparison
shows the target used the same model artifact under a different configuration,
but this does not make the v6 rule applicable to v20. Keep that comparison as
runtime provenance only.

The repeatable audit is
[`audit_retained_history_source_score_lineage.py`](audit_retained_history_source_score_lineage.py).
Its private answer-free report is stored under
`rootless-experimental/audits/retained-history-lineage-20261206/score-lineage-audit-v4.json`
with digest
`sha256:b582d8d8082f5a0d51a9d48c7a09458aec315a23d9c1eed3c03d0ac7b96e227a`.
The report binds the audit and verifier source files with implementation digest
`sha256:a018862e187de89aa025da12c25c21db7fd54ea0f16cbd0a183e9d4205c3a53b`;
its target-identity comparison is bound to v20 run digest
`66a86c98c7b8a0e2c6d8fc0276c31613f20918ff19bc5752f90ad230145ab16d`.

The audit source now has a separate, answer-free opportunity summary over the
three receipt-verified history conditions. It reports per-condition and
within-model union support counts while leaving the retained-memory support
summary unchanged. The union is descriptive only: no examples are added to
resident history or the candidate source, and it does not change the
three-distinct-positive-input induction gate. The opportunity summary is
withheld unless the full selected-source lineage audit succeeds, preventing
partial per-run counts from being mistaken for qualified support. This source
update has not yet been run against the private WSL archive; the report above
remains the prior source-bound result and does not qualify the new summary.

The next experiment should use the registered fixed-mapping novel-range family
v8, whose source contract declares the same mapping as v6. Freeze fresh probes
in v8's target range with no target-generated support and exclude all prior
source and target probes. Derive the candidate only from the receipt-verified
v6 examples and bind every cited record and score before inference. Compare raw
history with a matched prescription that states the derived rule and its
registered family scope; keep candidate-derived answer vectors out of model
prompts. Score Hermes only after receipt verification and score the
deterministic candidate separately. This tests source-history transfer to a
new range under an explicit family contract, while the behavioral effect of
the prescription remains open. Candidate authority and resident integration
stay false pending independent review.

### Receipt-bound second-pass feedback outcomes

An audit of the private feedback-revision artifacts found three completed,
scored blocks on distinct target-task digests. Each run used the same pinned
model identity and provided a same-initial-answer self-review control alongside
a support-derived verifier-feedback revision. The two rule-disclosure runs
scored 0/12 on both the control and verifier-feedback arms; one of these runs
also bound the pre-inference support-rule candidate. The mismatch-count run
also scored 0/12 on both revision arms. All three initial proposals were 0/12.

On two blocks, the initial proposal, self-review, and verifier-feedback output
digests were identical, so neither second-pass prompt changed the returned
output. On the remaining block, the output digests differed across stages,
but neither revision gained a correct answer. Thus the current evidence does
not show that telling Hermes it violated the support-derived rule, or disclosing
the rule parameters, improves exact-task performance. This is stronger evidence
than a prompt-construction replay, but remains three blocks in one affine task
family with one model and is not a general estimate of feedback efficacy.

The scored task digests were
`sha256:5795bab43bd415e99c954bd65be4f9a65581565233eb72168da5b90881e55ea3`,
`sha256:308ba27f06c24bdbcf0cb8762c244c0c9b3b926eddb66d3f529b5168f9cf527b`,
and
`sha256:7c8412cc1290048bd0df57b9bbeea1f14bb3e7d5f72bd7a8efc803b7fa4c8bb4`.
Their receipt-bound score digests are, respectively,
`19d7869323b3ca583fc172d41b1c734e9f12eb8963de30d99e0e4d242f808020`,
`0c86f456d7c90daf999970ae5bdd7c9d5b7606777dedd88bc3de2b309ea3245f`,
and
`6a53ea517df6dbc33191caf50320d6d1da410cbfb7c7cfacd131a3bbcad9fbc9`.
The private vectors and model outputs remain unpublished.

A receipt-verified answer-pattern diagnostic now separates output diversity
from exact correctness. Self-review reproduced the initial answer vector on
all three blocks (36/36 positions). Verifier feedback reproduced it on both
positions of two blocks and matched six of twelve positions on the third
(30/36 overall); that block still had zero correct answers. The three arms
returned 12 distinct answers per probe set in two blocks and 10 distinct
answers, with a maximum modal count of three, in the third. Input-copy counts
were zero in two blocks and 4/12 in every arm of the remaining block. This
indicates that the observed failure is not only uniform input copying: answers
varied, while the support-derived rule was still not applied correctly. The
diagnostic replays the independent scorer before reading the bound response
receipts and stores only counts and digests. The [diagnostic implementation](diagnose_experience_induction_feedback_patterns.py)
reopens the saved artifacts without inference. Its private reports are
`feedback-pattern-diagnostic-v2.json` beside each run; their digests, in the
task order above, are
`sha256:5dbdd96ba65ad96f2f8c42c60a8dd6bdac4b5baee96a79daaf80900c38c3cd3a`,
`sha256:78eea0aa7c787ab44c2c4f12bfc3a62d7aac39a3b24a82de566d8858b42546c3`,
and
`sha256:fb8e09bc6171751abe09288ec91230baffa879cfbf2b1695c399f4631d247cb4`.
The pattern diagnostic adds no answer values, answer vectors, candidate
authority, or resident integration.

### Support-derived rule results across the same three blocks

The answer-free support-rule generalization audits were independently
reverified against all three frozen plans and completed runs. The same
deterministic procedure derived an integer-affine rule from each task's two
positive support examples and matched the sealed scoring function on all 12
held-out probes in each block (36/36 total). On those exact blocks, all three
model arms—initial proposal, self-review, and verifier feedback—scored 0/12.
The existing private audit reports were preserved; versioned mode-0600
implementation receipts beside each report bind its file hash, the current
auditor/scorer source fingerprint, the independently reproduced score digest,
and aggregate counts. The current implementation fingerprint is
`sha256:0d2fe7929807cc475f84499c85e45a4f4868796c0b1db898d71c170d6ad988cb`.
No answer values or vectors were added.

The answer-free cohort aggregator independently reopened all three run,
score, support-audit, historical generalization, and implementation receipts.
Its private summary is
`experience-induction-feedback-revision-cohort-20261206/support-rule-generalization-cohort-summary.json`,
digest
`sha256:97a0802f3b85450849e752794d94e4f48cdee2b20cbccecc18bac9d1b6772b5b`.
It records three distinct task digests, 36/36 support-rule predictions, and
zero correct answers for each model arm, with no key access or inference by
the aggregator.

On 2026-12-07, the three consumed blocks were re-scored through the receipt-
aware CPU scorer and their support-rule audits were rebound to the current
implementation. The answer-free v2 cohort summary is privately stored at
`experience-induction-feedback-revision-cohort-20261207-cpu-reverification/support-rule-generalization-cohort-summary.json`
with digest
`sha256:1b105dfbc7ae0021b0c42a23e1048baa28b4efe9490ce59ffbd81147ebe9235b`.
It confirms 36/36 support-rule predictions, 0/36 correct model responses in
each of the three arms, and one model-identity group across three distinct
tasks. The current support-audit implementation digest is
`sha256:fdd32e6b2e134ce936a2d2c442f78cacbc764f94f33f1c1812eee18c91b8e4fc`;
the summary and its private parent have modes 0600 and 0700. The earlier v1
summary and its receipts remain preserved as historical evidence. This
reverification strengthens the receipt and source binding, not the behavioral
scope: the deterministic comparator receives two task-specific positive rows,
so it does not show cross-task rule learning or resident cognition improvement.

This shows that the bounded support-derived comparator works on these three
fresh probe sets when given task-specific support. It does not show that Hermes
learned or followed the rule, that one task's rule transfers to another task,
or that the mechanism improves resident cognition. No positive feedback effect
was observed in these three blocks; general efficacy remains uncertain beyond
the tested prompts, model, and task family.

### v6-to-v8 resident preflight scope

A CPU-only sweep compared the resident's eligible v6 history across the eleven
completed numeric source snapshots with at least twelve v6-family tags and no
v8-family tags.
All eleven produced the same retrieval summary: three selected history records,
three supporting source runs, seven distinct v6 inputs, and two independent
input-anchor runs. Each constructed an exact matched pair. The frozen pair uses
source cycle `rootless-cognition-cycle-20261124000000000009`; its persisted
preflight passed the independent check for source receipt and selected-history
record verification. Raising that source's retrieval ceiling from eight records
to sixteen in a non-persisted CPU preflight did not change the selection or
support summary, so the configured cap is not what limits this snapshot.

This reconciles the 30-observation archive audit with what the current resident
actually retrieves. The 30 verified v6 observations across ten source tasks
remain useful archive evidence, but this resident experiment presents only the
seven distinct inputs selected from three runs. The v7 history is excluded by
the task descriptor, and the selected snapshot has no v8 history, so earlier
target-family evidence cannot answer the fresh transfer probes. The experiment
tests whether this resident's current retrieval and accumulated prescription
change behavior at that evidence scope; it does not test retrieval of all 30
observations. No model inference or behavioral result is claimed here.

The three selected source runs bind three model identities, all different from
the target model identity; the summary reports zero same-identity source runs.
This is therefore a cross-model transfer test of the accumulated prescription,
not a same-model self-correction test of Hermes repeating its own prior mistake.
Keep those claims separate when interpreting the eventual paired outputs.

### Multi-task procedure-induction source cohort

The archived generic affine-prediction family contains ten distinct source task
digests under one source model identity with both independently scored correct
and wrong answered responses. A private source packet was prepared from those
ten runs, selecting one correct and one wrong answered example per task. This
gives ten success and ten failure cases across changing task mappings, with no
target probes or answer key included. Source receipts, run files, scores, and
packet bindings were reopened successfully by
[`verify_variable_mapping_experience_packet.py`](verify_variable_mapping_experience_packet.py).

The archived scoring schema records abstentions with null evaluator labels.
They remain represented in the source score counts but are excluded from
contrastive success/failure cases because their correctness is unclassified.
The source intake's omitted-probe count now uses the full source probe count,
including abstentions. The corrected private artifacts are under
`variable-mapping-procedure-source-20261206-v2/`; their source packet digest is
`sha256:c669ec8c3954bb9dc73df1833d8a5609c5b39fa48c829767fafdd3ee119fe024`.
The separate verification audit digest is
`sha256:d15175a98c8e503a6024092333fdc8238bd011eaf94df85d27a15b4717b1884f`.

Five private method requests were prepared from that verified packet:
AutoGuide, ExpeL insight, PlugMem typed prescription, ReasoningBank, and
Reflexion. These are non-authoritative requests; they contain neither future
target probes nor answer keys, and no model inference has run. This cohort can
compare how each induction method abstracts contrasting evidence across tasks.
It does not itself show that any method learned a reusable procedure or that a
candidate transfers. The eventual candidate must be independently checked
against held-out tasks before behavioral evaluation. GPU inference remains
paused until it is available.

The held-out preparer and verifier now accept the complete verified source
packet manifest. They independently reopen its receipt-bound provenance and
check all ten source task digests, rather than relying on the older three-run
list. A fresh private 12-probe target block is frozen at
`experience-induction-target-variable-mapping-20261206-v1/`; the public request
and scoring key are separate. Reverification found zero overlap between the
target probes and the 70 source probes, zero overlap for the two public support
examples, and a target mapping not present among the ten source mappings.
The target task digest is
`sha256:5f4a7b59751da74f9eb2bb5a67be6489fb9753a32a93e9e3089dd327a84c1b9e`;
the answer-free verification audit digest is
`sha256:344c2a54ae7da01479acf8a2de9ba6988fad599bd922363987d6ba10542cd62e`.
No candidate induction or held-out evaluation has run. The next model-dependent
step is to run the five frozen induction requests when inference is available,
then evaluate the resulting candidates against this sealed target block.

A second 12-probe block is now frozen from the same verified ten-task source
cohort at `experience-induction-target-variable-mapping-20261206-v2/`. Its
answer key is separately stored and remains outside candidate induction. The
CPU verifier confirmed zero probe overlap with the 70 source probes or the 251
probes in 21 prior target blocks, a target mapping absent from the ten source
tasks, and no target exposure to candidate induction. Its task digest is
`sha256:f96273b269d1ac252dfa759686b2dfe0eca009d0d66f643dd2d55d377aaa8173`;
the answer-free verification audit digest is
`sha256:73bfeeb7003861127a9225c87d4c4609ca3c49dd1017bc7e33f226e8679ed3b3`.
The mapping relationship between v1 and v2 has not been inspected, so these
blocks currently establish fresh task/probe scopes, not two independent target
mappings. Neither block has been evaluated, and no model inference occurred.

A third 12-probe block was frozen and verified before any induction output
exists at `experience-induction-target-variable-mapping-20261206-v3/`. Its
probes are disjoint from the 70 source probes and all 263 probes in 22 prior
target blocks; its mapping is absent from the ten source tasks, and its key
remains separate from the public request. The verifier confirms no target
exposure to candidate induction. Task digest:
`sha256:04d6dc83f7471f01ebaa685b3f8254d59d45a7ad5c52d3a9c1b8aeacb172b7fd`;
answer-free verification audit digest:
`sha256:93e032b9884babceaec99f0719b0ca6097f1f318eee005ec64128cdff49a9286`.
The mapping relationship between v3 and v1/v2 is uninspected; the three blocks
therefore provide independent task/probe scopes, not a claim of three unique
target mappings. No inference or held-out evaluation has occurred.
A joint read of the three public requests confirmed three distinct task
digests, 12 probes per task, zero pairwise probe overlap, and 36 distinct
probes in total; no scoring key was opened for this check.

The CPU-only cohort freezer now binds those three plans and answer-free
requests into one private manifest. It independently rechecks each plan
digest, request-file hash, task-family contract, source-packet binding, and
probe-set digest, then records all three pairwise overlaps as zero. The
initial manifest digest is
`sha256:448d7dfcefc71405fff2d563c32721458560fad2aededd45a6c85240b889ae13`;
the strengthened v2 freezer also requires matching source-audit digests and
two support examples per request, and produced a second manifest with the same
digest. Both files are mode 600 in the private rootless state. The manifest
records that scoring keys were not accessed, inference and held-out evaluation
were not performed, and the relationship between target mappings remains
uninspected. This is a provenance/cohort record, not a qualification of the
target blocks or evidence that any induced rule transfers.

### Induction-source binding check for the three-block cohort

A CPU-only readiness check compared the cohort's source packet digest
(`sha256:c669ec8c3954bb9dc73df1833d8a5609c5b39fa48c829767fafdd3ee119fe024`)
with the archived complete five-method induction run. That run binds a
different packet (`sha256:3316ee2adbd1e9452481aa9e418e6fc36c5e56da5e31601d593a0be29ad0b174`)
and a different source-case digest, so its candidates cannot be used as if
they were induced from the cohort's ten-task source packet. No completed
induction receipt matching the cohort packet was found in the inspected
rootless experimental state. The three target blocks therefore remain sealed
and unprepared for behavioral evaluation until a matching candidate set
exists. This is a provenance mismatch, not a negative evaluation result; no
model call, score-key access, or GPU activity occurred in this check.

Follow-up inspection of the exact private packet files confirmed that all five
packets in `experience-induction-methods-fresh-20261206-v5/` still bind to the
older `sha256:3316ee2adbd1e9452481aa9e418e6fc36c5e56da5e31601d593a0be29ad0b174`
packet. The CPU-only preparation command has now created a new five-method
packet set under `experience-induction-methods-c669-20261206-v1/` from the
verified source packet and audit. Each packet binds source packet
`sha256:c669ec8c3954bb9dc73df1833d8a5609c5b39fa48c829767fafdd3ee119fe024`
and audit `sha256:d15175a98c8e503a6024092333fdc8238bd011eaf94df85d27a15b4717b1884f`;
the output directory is mode 0700, all five packets exclude target probes and
answer keys, and inference was not performed. The pinned b13016 Windows x64
CPU tokenizer has now verified all five rendered prompts at 1,482 tokens,
leaving the 2,048-token generation reserve within the 8,192-token context.
Audit digest:
`sha256:8094048b603968c56d4635990885b2e988caa43982e71a6b52a5ec232feeb7b6`.
The private receipt is under
`rootless-experimental/experience-induction-prompt-audit-c669-20261206-v1/`;
it records the exact prompt digests and confirms that inference, answer-key
access, target-probe inclusion, authority, and resident integration are false.
The source-binding mismatch and token-budget gate are resolved. Keep the
target blocks sealed pending the next separately authorized inference and
behavioral evaluation stage.

### Compact evidence references and method prompt preflight

The first token audit of the complete ten-task prompts measured 9,898 tokens,
which exceeded the existing 8,192-token context before the 2,048-token output
reserve. The prompt now presents 20 contrastive examples using short task and
case aliases. Each private method packet also retains the complete verified
source packet; the response decoder expands every cited case alias back to its
six exact record and score reference fields before candidate validation. Thus
the prompt is smaller while the evidence and citations remain bound to the
same ten source tasks.

The pinned CPU tokenizer verified all five rendered prompts at 1,482 tokens,
with the required 2,048-token generation reserve inside the 8,192-token
context. Prompt-audit digest:
`sha256:8094048b603968c56d4635990885b2e988caa43982e71a6b52a5ec232feeb7b6`.

A subsequent CPU-only model attempt used zero GPU layers. Ollama loaded the
model on CPU, but the governed call reached its 180-second limit with a
`ModelLoadError` receipt and zero output bytes; no candidate was decoded. The
runtime log recorded 8.3 GiB free system memory before loading and 9.8 GiB of
CPU model, KV-cache, and compute memory required. This suggests memory pressure
but does not prove the failure cause. The incomplete attempt is
`rootless-cognition-cycle-97ef8aac70b0461b9170`; preserve it as a preceding
attempt if this method set is rerun. The GPU was not used. Candidate induction
and held-out evaluation remain pending.

### Fidelity limits of the five induction arms

These are prompt-level probes of how methods abstract a shared, independently
scored evidence packet. They are not full replications of the named systems.
AutoGuide's context identification and runtime guideline selection are absent;
PlugMem's proposition graph, retrieval, and adaptation are absent; ExpeL's
iterative insight add/edit/vote cycle and similar-trajectory retrieval are
absent; and ReasoningBank's retrieval and continued learning are absent. The
ReasoningBank arm deliberately uses independently scored labels instead of
letting the model judge its own success or failure. Consequently, this stage
can compare candidate extraction, but cannot establish runtime applicability,
memory retrieval quality, or resident behavioral improvement.

The official PlugMem and ExpeL repositories identify their code as Apache-2.0
licensed ([PlugMem](https://github.com/TIMAN-group/PlugMem),
[ExpeL](https://github.com/LeapLabTHU/ExpeL)). AutoGuide's paper is available
from [NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/file/d8efbb5dd415974eb095c3f06bff1f48-Paper-Conference.pdf),
but this audit did not verify an official implementation repository or its
license. No source code from these projects is incorporated by this experiment.

### AutoGuide applicability-selection follow-up

The current split lesson stores a free-text `scope` and `applicability` and
asks the answer model to assess fit. That is an explicit representation of
applicability, but it is not a selector: no separate context-identification
result or selected-guideline set is recorded. AutoGuide's reported procedure
identifies the current context, retrieves guidelines associated with that
context, and selects relevant guidelines before constructing the action
prompt. The distinction matters because exposing every extracted prescription
can introduce irrelevant or conflicting advice. See the primary [AutoGuide
paper](https://proceedings.neurips.cc/paper_files/paper/2024/file/d8efbb5dd415974eb095c3f06bff1f48-Paper-Conference.pdf).

The c669 five-method run is a candidate-extraction comparison, not a suitable
selector bank: it produces one output per method, and the outputs have
different representations. Selecting among them would confound method and
applicability. A CPU grouping audit of its verified source packet found 20
cases across 10 source-task digests, with exactly one independently scored
correct and one wrong case per task. The packet identifies one task family,
`integer_affine_prediction`, and declares `one_hidden_mapping_per_source_task_digest`;
the compact model-visible cases contain only `probe_input` and the shared
`history_present` condition. The task digests therefore establish provenance
groups, not ten model-visible applicability contexts. The grouping binds to packet
`sha256:c669ec8c3954bb9dc73df1833d8a5609c5b39fa48c829767fafdd3ee119fe024`,
case set `sha256:4afda7d46d8d6117004c32fbaffcdb668e5f86f5f2196b75b694f3986fd27ea1`,
and source audit
`sha256:d15175a98c8e503a6024092333fdc8238bd011eaf94df85d27a15b4717b1884f`.
The repeatable CPU context-coverage audit is stored at
`rootless-experimental/experience-induction-context-coverage-c669-20261206-v3/context-coverage-audit.json`
with digest
`sha256:57432b85a32ac4a25b60eb95f741f506af767e917d340cf2d605027f731030ef`.
It binds the audit implementation and dependencies, records
`selector_bank_ready=false`, and confirms no target or inference access.
The CPU audit was repeated on 2026-12-07 after the method-packet source
changed. The current private report is at
`rootless-experimental/experience-induction-context-coverage-c669-20261207-v4/context-coverage-audit.json`,
digest
`sha256:4e1c51f474f6fecc2094f51dd779af5cf01687cff805c09cbba37ec8bf35098a`.
It binds the same source packet, case set, and source-verification audit to
current implementation fingerprints. It again found 20 cases in 10
provenance groups, only the model-visible `history_present` condition, and no
established semantic applicability contexts. The file is mode 0600 in a mode
0700 directory; target probes, answer keys, and inference were not accessed.
This packet cannot support a ten-context selector bank as-is. Do not treat
task aliases, hidden mapping boundaries, or individual probe inputs as
semantic contexts without independent evidence that they identify when a
guideline applies.

A metadata-only inventory of the private contrastive induction packets found
no replacement selector bank. The two stored v9 variable-mapping source
packets have identical packet and case digests: 20 cases (10 correct, 10
wrong) from one `integer_affine_prediction` family, with one hidden mapping
per source-task digest. They describe ten distinct source input ranges, but
the already audited model-visible cases still expose only one shared
`history_present` condition. Range diversity is not evidence that a particular
guideline applies to one range and not another when each task digest has its
own hidden mapping. The separate four-case typed-candidate packet has three
correct and one wrong case, all in the registered v7 wide-range family. It
also does not supply cross-context applicability evidence. Neither packet
changes the selector-bank readiness result.

A separate metadata-only screen of 29,184 canonical resident-history record
files found only the randomized `integer_affine_prediction` family and the
fixed affine range families v6, v7, and v8 across `objective_task_family`,
`task_family_id`, and other family-named string fields. This is only a
family-label inventory: inherited records repeat across histories, and the
scan did not reopen receipts or source scores. The randomized family has
per-task mappings, while the registered fixed families all declare the same
mapping. The screen did not establish a cross-family source comparison, so it
did not qualify any record for induction. The broader archive screen found no
obvious additional family source.

A separate metadata scan of the current checkout's `artifacts/` tree found
task-family labels for low-range v5/v6, wide-range v7, novel-range v8, and
source-near v9. The exact task-family registry confirms v6-v9 all declare the
same `(2, 1)` mapping; v5 remains quarantined because its identifier was
reused for independently randomized mappings. The artifact scan is not a
receipt or score audit and adds no applicability evidence. It confirms that
range labels alone provide no evidence that different guidelines apply in
different contexts, so they cannot support selector-accuracy claims.

The fixed-family registry
[`objective_task_family_registry.py`](../../sentientos/objective_task_family_registry.py)
does identify a stronger context lead than range variation: v6-v9 declare the
same `(2, 1)` mapping, while the c669 source packet declares one hidden mapping
per source-task digest. Those contracts represent different rule-reuse scopes.
They are not yet a selector bank: no current source packet joins
receipt-verified contrastive examples from both scopes, and a selector that
reads only the explicit task-family identity may add nothing over the existing
deterministic family gate. Any follow-up must compare against that gate and
show useful context information beyond registered family identity before
adopting a learned selector.

The CPU metadata inventory
[`audit_variable_mapping_source_family_coverage.py`](audit_variable_mapping_source_family_coverage.py)
checked 162 source-score/run records in 542 private cycle directories; all
162 are from `integer_affine_prediction` (153 eligible and 9 ineligible).
It skipped four nonprivate cycle directories. It did not reopen score receipts
or report source values, so this is archive coverage evidence, not source
qualification. Its private report is at
`rootless-experimental/variable-mapping-source-family-inventory-20261207-v1/source-family-inventory.json`
with digest
`sha256:c5cf40f903ead52663255232821c3d5b657d1594ef6c70c233df837705dd8435`.
The archived source-stage set therefore contains no fixed-family score records
to pair with c669. A future contrast needs new independently scored fixed-scope
source records and a receipt-reopening audit before a guideline bank can be
considered. The GPU and held-out data were not used.

An AutoGuide-style follow-up first needs a new verified source packet with at
least two explicit, model-visible context classes, each supported by
independently scored contrastive examples. The context descriptors must be
bound to source-task records and available at test time; the applicability
reference must be frozen without held-out outcomes. Only then prepare a
consistent bank of conditional guidelines, validate citations and context
coverage, and freeze the bank before opening held-out inputs.

Only after the bank is frozen, open the held-out probe inputs while keeping all
three answer keys sealed. Freeze an answer-free context/selection request per
input, including the exact current task state and candidate bank. Bind each
request to its task digest, input digest, bank digest, and the exact candidate
IDs and digests offered to the selector. The selector may return only those
IDs or an empty set; malformed, unknown, or duplicate IDs fail closed. It
must not receive target answers or scoring keys, and no selected prescription
gains authority or developmental writeback eligibility. Audit source lineage
and token budget before selector inference.

The behavioral comparison should hold the scored source evidence, target
support rows, target inputs, answer renderer, and scoring fixed across three
conditions: common evidence with no guidelines; common evidence with every
bank guideline; and common evidence with only guidelines selected for the
current context. Record the selector's context digest and selected IDs
separately from the answer receipt. Score correctness, abstention, and wrong
answers independently. Do not claim that selection itself was accurate from
answer scores alone; any selection-precision claim needs a frozen
task-applicability reference prepared without opening the target answer key.
This is a planned adaptation, not an AutoGuide replication; induction outputs
are not yet available, the held-out inputs remain sealed, and the GPU is
reserved.

Implementation boundary: [`experience_induction_target_evaluation.py`](experience_induction_target_evaluation.py)
currently freezes a ten-arm answer roster and places each method's candidate
output directly into its corresponding answer prompt. It has no separate
context-selection receipt. The follow-up therefore needs a new preregistered
selector call roster and output verifier before answer-prompt freezing; adding
selected IDs after the existing run would not establish the intended
intervention or its provenance.

The CPU-only contract prototype is now in
[`experience_induction_guideline_selection.py`](experience_induction_guideline_selection.py).
It builds digest-bound, answer-free selector requests, freezes a call roster
with distinct input digests and exact rendered selector-prompt digests and
byte lengths. The model-visible prompt contains only the current context and
offered guideline IDs/text; it omits opaque source-record and task digests.
Each request's bank digest must equal the digest of its complete, sorted
offered guideline list. The roster's shared bank digest therefore commits
every context to the same guideline contents.
It accepts only unique IDs from that request or an empty abstention, rejects
forbidden answer/applicability field names in structured context, and binds
both rendered guideline digests and opaque source-record digests. Free-text
context descriptions still need human/source-side leakage review. This content
binding also does not authenticate those source-record digests against an
audited store, score selections, invoke Hermes, or modify the existing answer
runner. Do not use it for an experiment until a source-bank verifier binds
each candidate record to independently scored contrastive evidence and the
target runner verifies governed selector receipts before freezing answer
prompts. No model call, GPU work, or resident integration was performed.

The CPU-only [`score_experience_induction_guideline_selection.py`](score_experience_induction_guideline_selection.py)
now defines a separate applicability reference with one expected guideline-ID
set per frozen context, and makes the call roster bind that reference digest
before selector inference. Its aggregate scorer reports micro precision,
recall, specificity, F1, exact-set matches, and abstentions without publishing
context labels or candidate IDs. This is a contract prototype: it does not
authenticate the adjudication basis, prove the reference was frozen before
inference, authenticate source-record lineage, or verify provider receipts.
It has not been qualified or connected to the answer runner. It cannot
establish selector accuracy until those provenance boundaries are verified
against real source evidence.

The CPU-only [`build_guideline_selection_answer_conditions.py`](build_guideline_selection_answer_conditions.py)
now renders the three planned behavioral conditions from one byte-identical
common prefix and suffix: no guidelines, every bank guideline, and only the
schema-verified selector output. Opaque guideline IDs stay in the receipt
rather than the model-visible prompt. It requires the request, applicability
reference, and full call roster to verify together, and rejects requests not
present in that roster. This builder does not verify selector provider
receipts, check the common evidence for leakage, perform tokenizer parity, or
integrate with the target runner. Its verifier re-renders all three prompt
byte strings and checks their condition receipt before a later freeze; no
prompt freeze or inference has occurred.

The CPU-only [`audit_token_matched_guideline_selection.py`](audit_token_matched_guideline_selection.py)
uses the pinned Hermes template and token counter to measure every frozen
selector prompt against the context reserve. It can reuse a caller-owned local
llama.cpp `/tokenize` service, keeping the CPU tokenizer process resident
across request prompts. It binds the audited prompt digests to the exact
request roster and applicability reference, and performs no inference. No
source-audited selector bank currently exists, so this audit has not been run.

### Structured Reflexion observation boundary

The CPU method-packet builder now emits method packet v3. Its Reflexion arm
returns a compact structured observation containing one failed case's exact
case ID, task alias, probe input, observed answer, and independent outcome,
alongside a separate short lesson. The schema restricts observations to the
failed cases in the frozen source packet; the decoder rechecks the complete
field tuple against that case and derives the source citation itself. This
keeps the observation descriptive and the lesson interpretive, while leaving
the lesson's meaning as free text and therefore unverified. The claim-alignment
auditor now reopens the full verified source packet, checks the structured
observation against the cited archive case, and reports that check separately.

The prior v2 packet and v1 candidate formats remain available to historical
decoding and source audits. Fresh inference refuses legacy packets, so the new
prompt and output schema require a new packet set and token audit. No inference,
target access, candidate authority, resident integration, or GPU use occurred
for this implementation. The c669-aligned packets and parity audit are
recorded below. After GPU access is available, run only these frozen source
induction calls, then audit each structured candidate against its source
citations before any behavioral evaluation.

The first v3 packet set was prepared under the private
`experience-induction-variable-mapping-methods-20261206-v12` directory and
revalidated against source packet
`sha256:3316ee2adbd1e9452481aa9e418e6fc36c5e56da5e31601d593a0be29ad0b174`.
Its pinned-tokenizer audit measured 674 tokens for AutoGuide, ExpeL insight,
PlugMem typed, and ReasoningBank, and 750 for Reflexion; this failed exact
parity. A concise rewrite retained the structured observation, no-success
citation rule, outcome distinction, and scoped corrective lesson. The v15
packets now pass full source-binding and token-parity verification: all five
rendered prompts are 674 tokens under llama.cpp b13016 CPU tokenization, with
the 2,048-token generation reserve inside the 8,192-token context. The
independent audit is stored privately at
`experience-induction-variable-mapping-methods-20261206-v15-audit.json`
with digest
`sha256:aa075f09d85fd8ff15617d757ccb766661c2ce8ca2f74e3986bb14407ae100be`.
It confirms no inference, target probes, answer keys, authority, or resident
integration. The v12 and v13 packet sets remain private historical records of
the failed parity revisions; do not use them for inference. The v15 prompt set
binds the older source digest `sha256:3316ee2adbd1e9452481aa9e418e6fc36c5e56da5e31601d593a0be29ad0b174`.
It is not eligible for the c669 held-out cohort and must not be substituted
for a candidate set induced from that cohort's source.


Keeping the report beside the packet directory preserves the five-file input
contract enforced by the runner. The source-packet, method-packet, token-audit,
candidate-claim, and inference-runner JSON readers now reject duplicate keys
and non-finite values at their evidence boundaries. Static AST parsing passed
for those five cognition-boundary modules, and a source-only recheck verified
all five v15 packets bind to one source digest after the strict-decoder change.

The target runner already uses the strict decoder for its private inputs and
model outputs. This pass also moved the target behavior summarizer's saved
receipts and answer vectors to that decoder. Its implementation fingerprint
now includes `sentientos/strict_json.py` and the target runner dependency, so
future aggregate reports bind to both. The support-generalization scoring path
was left unchanged to preserve the implementation fingerprints of its three
existing scored audits. AST parsing passed for the target behavior summarizer.

A source-only preflight for the 3316-bound v15 packets also constructed the
five structured response schemas used by the runner. Their digests are:

- AutoGuide: `sha256:fdf9b50f854f8c16ff5b8d9d3e74365bc5fbf5c68288bb07e6c2f13754b69e1b`
- ExpeL insight: `sha256:03c483971b95ed03ca7a3f75ba6908c761f72b73d225ac653e82486e4e51ae29`
- PlugMem typed: `sha256:c7852f37b03a2e44ae6f4598137fc0dd1c17b7d045d55ef9be766f3800b22c90`
- ReasoningBank: `sha256:567cde764ea2fd16b9ec440e2b8d25617dd9ac9a603a01c9da9fc9e9d880646b`
- Reflexion: `sha256:baa8f9ec31c0e80718a95458a29ce2834ac8c47db859fcc418a32837879ad132`

This confirms schema construction and packet compatibility only; the runner
will bind the same schemas into the preregistration and invocation receipts.
No targets, keys, or model outputs were opened for this preflight.

### Structured method packets aligned to the c669 cohort

Because the c669 held-out cohort was prepared from source packet
`sha256:c669ec8c3954bb9dc73df1833d8a5609c5b39fa48c829767fafdd3ee119fe024`,
the 3316-bound v15 packet set cannot supply its candidates. I rebuilt the five
v3 method packets from the verified c669 source packet and source audit. The
private packet directory is
`experience-induction-methods-c669-20261206-v2/`; its sibling token-audit
report is `experience-induction-methods-c669-20261206-v2-audit.json` with
digest
`sha256:64c75858adca4cddbeb79aba25c90d14c6ed9b78953b7fcf2c1d5093787eeaec`.
All five rendered prompts pass exact parity at 1,482 tokens, leaving the
2,048-token generation reserve within the 8,192-token context. The audit
confirms the c669 packet and score-audit bindings and records no target probes,
answer keys, inference, authority, or resident integration. The report stays
outside the packet directory to preserve the runner's exact five-file input
contract.

The c669-bound response-schema digests are:

- AutoGuide: `sha256:fdad58eeedf4ee9febe8eefdca61a37b1067bf68b5065b9e671512e05fb4b241`
- ExpeL insight: `sha256:3fff95f6c49a376ad877873c87e5628899d22e6ff002846bf5a9973959a6c489`
- PlugMem typed: `sha256:a1e6de8ad438f6fbe4dce6a39cdeac54e7364ec58ff09a3efcba2908681257a0`
- ReasoningBank: `sha256:71bd01e194419a312b90a0a1b4b929c472cf4d8d9e6bc2bcdf4b9db269f143c4`
- Reflexion: `sha256:7ef31adbea342181a1a9213938ac2f190986b22f02925951fcfafbf751f9f791`

This set is now source-matched and runner-compatible, but no model output has
been generated or behavior measured. Keep the c669 target blocks sealed until
the candidate calls are run and independently scored under the frozen cohort
protocol.

A metadata-only scan of 29 induction preregistrations found no run bound to
the c669 source digest. There is therefore no recorded c669 model attempt or
receipt to exclude from this cohort's call list. This scan read no candidate
outputs, target probes, or answer keys and did not contact the model runtime.

### c669 target-arm roster reconciliation

The earlier cohort description specified seven arms: no history, raw
experience, and the five method candidates. The current target evaluator's
freeze code defines ten arms, adding three Reflexion-check prompts
(`reflexion_check_allow_abstain`, `reflexion_answer_check`, and
`reflexion_formula_check_allow_abstain`). The cohort freezer binds blocks,
source provenance, and probe separation, but does not freeze an arm roster;
the later prompt freeze records the arm list and token parity. No c669 prompt
freeze exists because no matching candidate run exists.

For the c669 study, preserve the original seven as the primary
method-comparison arms and include the three newer Reflexion checks only as
exploratory controls. The ten-arm roster and its prompt digests must be frozen
before target inference. Do not pool the three controls with the five method
candidate comparisons when interpreting the primary result.

The answer-free v2 arm-role record is privately stored at
`rootless-experimental/experience-induction-c669-arm-roles-v2.json` with
digest
`sha256:f81c59e552e2b55640a613c7ef7e30fa09db7061f5cc8d8cce7962ebece5920a`.
It supersedes the preserved v1 role record because the scorer now classifies
wrong versus coincidentally correct input copies. Before any target prompt was
frozen, the evaluator source changed, making v2 stale for the current run.
The preserved v3 record at
`rootless-experimental/experience-induction-c669-arm-roles-v3.json` rebinds the
same ten roles, source packet, method packets, and token audit to the current
target-evaluator digest. Its digest is
`sha256:8b764dd36c3b42b90c62ff9676cd3ac381777d9e37a4613e0e523f8069f5acb9`;
it supersedes v2 and retains target-score schema v5 and target-behavior-summary
schema v3. Both records are private mode 0600 and contain no target probes,
answer keys, or model outputs. V3 was current when originally frozen; the v4
method packet set now supersedes its packet and token-audit bindings.

The verifier `work/audit_experience_induction_arm_roles.py` checks the plan
against the exact five method packets, their token-parity audit, and the target
evaluator source fingerprint; it can also check a frozen prompt record, run
receipt, and aggregate score report. It reads induction source packets and
token-audit metadata, but does not open target prompts, model outputs, target
probes, or scoring keys. This closes a stale-plan gap: the earlier verifier
checked the plan's packet and prompt-audit digest fields structurally without
recomputing them from the private artifacts. The current verifier revalidates
all five packet digests and source bindings, recomputes each rendered Hermes
prompt digest and byte length from the exact packet request, and checks token
parity and the context reserve before accepting the plan. The preserved v3 plan references
the prior packet set and is stale for the current v4 packets; prepare a newly
bound answer-free role plan only after the current CPU token audit exists. When
given a score report, it emits
the seven primary and three exploratory results in separate groups without
pooling their outcomes. When given the receipt-bound aggregate behavior
summary as well, it adds per-arm counts for all input copies, wrong input
copies, and coincidentally correct input copies, plus affine consistency,
without exposing answer vectors. The score-key-derived wrong-copy count is
available in target-score schema v5; it does not count a matching input that
the evaluator marked correct as a repeated failure. Use the audit before
interpreting a future run so the three Reflexion-check controls remain
exploratory rather than entering the primary method comparison.

Run the final audit from the WSL repository root after the current packet set,
token audit, role plan, freeze, run, score, and behavior-summary artifacts
exist:

```text
python work/audit_experience_induction_arm_roles.py \
  --arm-role-plan <private-root>/experience-induction-c669-arm-roles-v4.json \
  --target-evaluator work/experience_induction_target_evaluation.py \
  --method-packet-dir <private-root>/experience-induction-methods-c669-20261207-v1 \
  --prompt-audit <private-root>/experience-induction-methods-c669-20261207-v1-audit.json \
  --freeze <private-freeze-root>/freeze.json \
  --run-receipt <private-run-root>/run-receipt.json \
  --score-report <private-run-root>/target-score.json \
  --behavior-summary <private-run-root>/target-behavior-summary-v5.json
```

The v4 role plan must bind the five current packet digests and the current
token-audit digest before it can pass; the preserved v3 record remains
historical evidence only.
The current CPU replay of cohort v2 reopened only its three private plans and
public requests, reproduced the frozen digest
`sha256:448d7dfcefc71405fff2d563c32721458560fad2aededd45a6c85240b889ae13`,
and reconfirmed three distinct tasks and 36 non-overlapping probes. It did not
open scoring keys or model outputs. The role audit and cohort replay establish
pre-inference consistency; the c669 induction calls and target behavior remain
unmeasured.

### Anchor-span applicability safeguard

The task-local-anchor comparison exposed a scope gap: fitting verified
examples does not justify extrapolating beyond their observed input span. The
future Hermes treatment prompt therefore instructs abstention for targets
outside the closed interval covered by current-task examples, while stating
that an unobserved change inside that interval remains possible. This prompt
change uses cohort schema v5; v3 and v4 prompt verification retains its
original wording so frozen historical plans remain interpretable.

The deterministic preflight now projects only queries inside that closed span
and counts outside-span targets as abstentions; an extrapolating target no
longer suppresses the entire vector. Its answer-free coverage summary is
computed from the committed public anchors and query inputs before the held-out
query key is opened. This per-target scoring posture is schema v3. The Hermes
cohort scorer also reports outcomes separately for inside-span and outside-span
probes, alongside the coverage counts. Score schema v3 additionally reports
wrong input-copy answers separately from coincidentally correct copies, by arm
task stratum, and anchor-span stratum. This diagnostic can identify whether
that failure pattern occurs inside or outside the observed support, without
exposing answer vectors. The scorer binds each private scoring-key schema to
its exact plan version, and both runner and scorer enforce six pairs in each
frozen task stratum. The span is only a necessary applicability condition, not
proof that the rule is valid between the anchors. Before emitting a report, it
checks that copy counts reconcile across task and span strata and that the
span-specific outcome totals match the frozen query counts.

These are source and scoring changes only. No prompt cohort was regenerated,
no Hermes call or CUDA work was performed, and no existing frozen result was
rewritten. The effect of the new abstention instruction remains unmeasured.

### Current affine candidate-plan schema alignment (2026-12-07)

A CPU source review found that the exact affine plan-field allowlist in
`verified_support_rule_application.py` omitted
`source_verification_audit_digest`, a field emitted by the current held-out
block preparer. The allowlist now includes that field so current plans can pass
the candidate applicator's schema gate. This is a source-level correction only;
no private held-out block, key, candidate, or model output was opened or
recreated, and runtime behavior remains unverified.

That review also tightened public plan consistency checks: affine candidates
must use a supported family-contract version, and the plan's sorted probe-set
digest and identifiability declaration must match the answer-free request.
The modular fixture plan must continue to deny resident integration.

The applicator now also exposes separate `induce_prescriptive_rule` and
`apply_prescriptive_rule` operations. Rule induction accepts only the family
and admitted support rows; target probes are available only to the later
application step, which rechecks the rule against every support row before
computing answers. The application step also independently rejects duplicate
probes and any probe reused from support. Candidate derivation and independent
verification use that same sequence. This makes the support-to-rule and
rule-to-answer boundary visible in the API; behavioral or runtime effects were
not evaluated.

The aggregate candidate scorer now also validates the exact private affine
key shape and checks each advertised positive support row against the bound
private task rule after model-receipt verification. It emits no support answer
values and leaves the existing aggregate score shape unchanged. This closes a
gap where a correctly scored candidate could otherwise coexist with a
mislabeled support row; no private fixture was reopened and the new check has
not been exercised against a stored run.

### Method-output decoder enforces its schema bounds (2026-12-07)

A CPU source review found that decoded experience-induction outputs could
exceed several limits imposed by their JSON schemas. The decoder now enforces
the current ExpeL evidence counts, AutoGuide evidence counts, PlugMem
predicate and evidence counts, and method-specific text limits. The current
ReasoningBank shape remains exactly one success and one failure memory,
normalized to success-first order in the decoded candidate. Historical method
packet v2 and v3 outputs retain their prior prompt bindings and bounds.

The ExpeL method packet is now v4. It requires success and failure evidence
from at least two comparable source tasks before decoding a transferable
insight. It permits an empty insight list when the source does not support a
repeated pattern; the held-out treatment then uses the same experience text as
the no-history arm. This removes the conflict between “do not invent
transfer” and a schema that required an insight, and makes the current arm
measure cross-task abstraction instead of one task-local pair. The six-case
source packet has three same-task success/failure pairs; the current method
output-schema builder rejects a source set with fewer than two comparable
tasks.
These are source-level changes only. No private packet, held-out material, or
answer key was opened; no model inference, GPU work, or tests were performed.

### Retained-history answer-check target results (2026-12-07)

A CPU audit of existing receipt-bound aggregate summaries found two completed
target blocks using the same induction run, source packet, model manifest,
runtime bundle, and answer schema. The blocks have different target-task
digests, so they are independent held-out blocks rather than a rerun of the
same probes. Within each block, the Reflexion baseline and the
`reflexion_answer_check` arm use the same retained source history and target
task, with distinct frozen prompt digests.

On the block where the Reflexion baseline copied all 12 inputs, the answer-
check arm copied none. Both arms still scored 0/12 correct and answered all
12 probes; their answer vectors differed. On the second block, neither arm
copied inputs and both again scored 0/12, with different answer vectors. The
answer-check instruction therefore changed behavior in the first block, but
the available paired evidence shows no accuracy gain across these two blocks.
The intervention is not a demonstrated correction mechanism; at best it
suppressed one particular failure mode once.

This conclusion comes from answer-free aggregate summaries whose receipts and
score digests bind to completed runs. No target inputs, answer keys, or model
answer vectors were copied into this document. Future work should focus on
whether verified structured rule application can improve correctness over
prompt-only feedback, rather than treating reduced input copying as success.
