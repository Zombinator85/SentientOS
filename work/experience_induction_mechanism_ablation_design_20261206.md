# Experience-induction mechanism ablation

**Status:** five source-only induction candidates are frozen; held-out block was reported frozen but is not recoverable from the current local workspace; no behavioral evaluation exists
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
   guideline from contrasting source experiences. The host applies the
   existing deterministic task-scope gate; free-text applicability claims do
   not independently authorize reuse.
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
structured text nested inside scalar fields. Its private audit of the final
five-candidate run covered 21 claim fields and flagged 9 for review across all
five methods: five formula conflicts with scored-correct cases, two explicit
input/output pairs absent from the attached citations, one prescription that
repeats a scored-wrong response, one outside-scope assertion, and one
nested-JSON-like scalar. The report is bound by digest
`sha256:5d3c78f98ef1a37e98210e93168a62ef547ec9f65d0fcc12f096878de10b42e9`.
This bounded parser is a warning tool, not a semantic judge: any text it cannot
parse remains explicitly unverified.

A prior checkpoint reported a separately frozen 12-probe target block with no
overlap against the 35 source probe values and a mapping absent from the source
tasks. Its public descriptor was answer-free and its key was kept separately.
I cannot currently recover that block or the source archive records: a search of
the available local user-profile roots found no `heldout-plan.json`,
`target-request.json`, or `variable-mapping-source-task-score.json`. I have not
read or used an answer key. The induction prompts remain target-free, and the
five candidate artifacts remain non-authoritative. Do not reconstruct a target
from the incomplete six-case induction packet or infer target values from
source outputs. Resume behavioral evaluation only after the original private
block and source archive are restored, or after a new block is frozen against
complete archive-verified source probes.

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
- [Reflexion, NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html)
- [ExpeL, AAAI 2024](https://ojs.aaai.org/index.php/AAAI/article/view/29936)
- [AutoGuide, NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/d8efbb5dd415974eb095c3f06bff1f48-Abstract-Conference.html)
- [PlugMem, ICML 2026](https://proceedings.mlr.press/v306/yang26g.html)
- [ReasoningBank, ICLR 2026](https://openreview.net/forum?id=jL7fwchScm)
