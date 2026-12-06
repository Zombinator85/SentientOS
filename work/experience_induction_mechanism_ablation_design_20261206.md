# Experience-induction mechanism ablation

**Status:** induction attempts timed out; a private held-out target block is frozen; no candidate or target evaluation exists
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

## Readiness

The seven core conditions are a proposed method-level study, not the
representation ablation and not a completed eight-arm experiment. The explicit
conflict condition is presently ineligible because the inspected checkpoint
contains no independently certified qualifying conflict. The five method-level
candidate-generation prompts are now privately frozen and token-audited against
one archive-reverified source set. It contains six score-bound cases, one
success and one failure from each of three distinct variable-mapping tasks. The
five rendered prompts match at 3,377 input tokens; the bounded SentientOS
Ollama session has an 8,192-token context and a 256-token generation budget.

Three 14B attempts were made without producing candidate text: the first was
interrupted before a receipt was written, the second timed out on the 12-case
packet, and the third timed out on the six-case packet. Ollama reports
CPU-only execution and its server log records zero of
41 layers offloaded to the RTX 3060. No method candidate was decoded, no target
probe or scoring key was exposed, and no held-out evaluation was performed.
Candidate induction therefore remains incomplete. The frozen candidate
prompts and their audits remain in private custody. The installed model and
serving-template identities were verified read-only. The published affine
campaign directory explicitly excludes raw source runs, prompts, and private
history bundles, so its public summaries cannot serve as archive-verified
induction inputs by themselves.

A separate target block has now been frozen privately from a fresh
variable-mapping task. Its 12 probes do not overlap the 35 distinct source
probe values reconstructed from the three source tasks, and it uses a mapping
not used by those tasks. The public request contains no answer values; the
oracle key is held in a sibling private directory. The verifier binds the
block to the actual source-packet digest, reconstructs the target task from
the private key, and reopens the three archived source task records. This
preparation does not expose the target to candidate induction, run inference,
or evaluate any method. The block is ready for a future matched evaluation
only after candidate generation succeeds and target-answer prompts are
independently frozen and audited.

The pinned 14B model did not produce candidate text in three bounded attempts.
Windows Ollama detected the RTX 3060 but selected its CPU backend and offloaded
zero model layers; the two CPU attempts timed out at 180 seconds. The held-out
block remains sealed and unevaluated. No resident cognition change or
candidate authority follows from this preparation.

The CPU-side [method packet builder and output validator](experience_induction_method_packets.py)
now constructs Reflexion, ExpeL-style, AutoGuide-style, PlugMem-style, and
ReasoningBank-style induction requests from the same source packet. It requires
the archive verifier's receipt-and-score reopening audit, binds source
references and request bytes, and returns non-authoritative artifacts. Its
semantic validation is structural and citation-based; it cannot establish
that a generated lesson is true or useful. It has not been exercised against
an experiment packet or connected to resident retrieval.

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

- [Reflexion, NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/1b44b878bb782e6954cd888628510e90-Abstract-Conference.html)
- [ExpeL, AAAI 2024](https://ojs.aaai.org/index.php/AAAI/article/view/29936)
- [AutoGuide, NeurIPS 2024](https://proceedings.neurips.cc/paper_files/paper/2024/hash/d8efbb5dd415974eb095c3f06bff1f48-Abstract-Conference.html)
- [PlugMem, ICML 2026](https://proceedings.mlr.press/v306/yang26g.html)
- [ReasoningBank, ICLR 2026](https://openreview.net/forum?id=jL7fwchScm)
