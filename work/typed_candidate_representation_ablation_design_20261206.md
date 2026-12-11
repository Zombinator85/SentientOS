# Typed developmental candidate: representation ablation design

**Status:** one-family four-block representation pilot and a separate modular executable-candidate preflight are scored; the broader multi-family model evaluation remains unexecuted

**Prepared:** 2026-12-06

**Scope:** representation design and bounded experimental evaluation; no resident behavior change

## Decision

The next experiment should compare how score-verified experience is represented
when the model answers a later task. It should not add another retrieval
mechanism. Current SentientOS already retains evaluator-labeled successes and
failures, rejected-rule diagnostics, task-family applicability metadata, and
an experimental negative-guidance prompt path. The remaining hypothesis is
that a concise, applicability-bounded prescription can govern behavior more
reliably than raw examples or a generic instruction.

This matches the reusable mechanisms in the research: AutoGuide distills
conditional guidelines from contrastive experience; PlugMem distinguishes
propositional from prescriptive knowledge; ReasoningBank distills from both
successes and failures but relies on self-judged outcomes in its formulation;
ReMe adds context-adaptive reuse and utility-based refinement. SentientOS
should retain its own independent score custody and correction lineage while
testing these representations. [AutoGuide](https://proceedings.neurips.cc/paper_files/paper/2024/hash/d8efbb5dd415974eb095c3f06bff1f48-Abstract-Conference.html),
[PlugMem](https://proceedings.mlr.press/v306/yang26g.html),
[ReasoningBank](https://openreview.net/forum?id=jL7fwchScm),
[ReMe](https://aclanthology.org/2026.findings-acl.829/)

The direct rejected-rule prompt check has already been tried in multiple
separate exploratory cohorts. In the initial five-pair cohort, it produced no
correct answers and increased repeats of the rejected rule (35/60 versus
24/60). In the separate six-pair cohort, no control repeated that rule, so the
cohort had no opportunity to measure prevention; its correct count was 5
versus 8 without the check. A later, post-result three-task counterbalance
produced 1/36 correct with the check and 10/36 without it, with identical
coverage and one rejected-rule repeat per arm. That third cohort is exploratory
and one task accounts for the large difference. These cohorts must remain
separate and do not establish a general causal effect. Taken together, they
are sufficient reason to stop treating a verbal reminder as the next
development step. The relevant question is whether score-bound experience,
distilled into a conditional prescription, changes behavior under a frozen
matched comparison. See the [resident experiment record](../docs/development/resident_developmental_cognition.md#rejected-rule-vector-check-instruction-pilot)
and the [answer-free cohort aggregate](../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_v1_answer_free_cohort_aggregate_20261202.json).

The exact frozen pair prepared from the three-record history checkpoint was
also completed on one 12-probe task. Receipt-bound rescoring reproduced the
saved score digest `sha256:4d63ffa175391cc56dcf8fd129e2b7c6529df0b082a282277070f023e0613668`:
both the check-omitted and check-present arms abstained on all 12 probes, with
zero correct answers and no outcome transitions. The control arm therefore
offered no answered response in which the rejected rule could recur; this pair
shows no response change and does not estimate prevention. Its answer-free
score is [here](../artifacts/experiments/rootless-history-campaign-v19-independent-replication-retry-20261129/vector_check_score_seed_768250505_recomputed_20261206.json).
The score was reproduced on the frozen source snapshot at commit
`9435744f56b6fdbb26fe8bf685c5d38ee59fe5f9`. A later startup attempt at the
same run ID recorded `vector_check_frozen_run_mismatch` after the completed
score and receipts already existed; it is not a second inference run and was
not retried.

### Implementation and license boundary

Reuse the published mechanisms, not their agent frameworks. AutoGuide's
official paper describes conditional guidelines, but the proceedings and
OpenReview paper provide no AutoGuide source repository or license statement;
the cited VisualWebArena codebase is the baseline implementation, not evidence
of an AutoGuide code license. SentientOS can implement the conditional
representation from the paper without copying that code. PlugMem's official
PMLR page links to the [TIMAN-group implementation](https://github.com/TIMAN-group/PlugMem),
whose repository declares Apache-2.0. No PlugMem source is needed for this
ablation; the relevant adaptation is its propositional/prescriptive split.
Revisit code licensing only if implementation later requires copying upstream
source.

## Existing resident seam

SentientOS already has a resident path for score-bound strategy projection in
[`sentientos/resident_developmental_cognition.py`](../sentientos/resident_developmental_cognition.py).
`_candidate_integer_affine_strategy_from_history` derives a provisional
strategy from selected history packets, while excluding quarantined families,
unsettled outcome groups, and unsupported model-identity relations. The
ordinary prompt builder adds its compact projection to the candidate context;
the transcript verifier recomputes the projection and checks that the exact
serialized strategy appears in the prompt. Durable source records remain in
the content-addressed [`DevelopmentalHistoryStore`](../sentientos/resident_developmental_writeback.py).

The typed and contrastive workbench should be compared against this existing
path as an experimental representation arm. It should not add another history
store or bypass selection, receipts, exact-prompt verification, or the
independent evaluator. Resident integration is premature until a frozen,
token-matched ablation shows that the new representation improves behavior.
This study isolates candidate representation. The separate
[experience-induction mechanism design](experience_induction_mechanism_ablation_design_20261206.md)
compares how research-inspired methods create and select candidate memories.

The distinction matters because the recent 18-pair positive-evidence reminder
cohort produced 62 correct answers in control and 51 with the instruction,
while repeated rejected predictions stayed at 25 and other errors increased
from 129 to 140. A verbal reminder changed answer behavior without improving
correctness. The previous retrieval and score-bound evidence path therefore
does not justify assuming that another instruction or richer memory object
will work.

## Candidate representation arms

Use a complete-block design: each held-out task is answered once in each of
the seven core arms below. Keep the task, probe vector, history source set,
model identity, generation settings, output schema, and answer budget fixed
within the block. Randomize arm order using a frozen schedule.

1. **No history:** task and answer contract only.
2. **Raw experience:** the independently scored successful and failed source
   episodes, labeled with their evaluator outcomes.
3. **Sham memory:** non-prescriptive text matched to the full candidate's
   token budget, with no task-relevant rule. This controls for added context.
4. **Proposition:** the descriptive claim supported by the source episodes,
   without advice about what to do.
5. **Prescription:** the recommended response procedure, without explicit
   applicability predicates. Its renderer instructs the model to derive the
   response with the procedure and check that the response follows it.
6. **Conditional prescription:** the same procedure with explicit conditions
   for when it applies and when it does not. Before answering, the renderer
   instructs the model to compare the target with the registered scope and
   candidate predicates, apply the procedure only when those conditions hold,
   and check response consistency. If they do not hold, it directs the model
   to use the ordinary task contract. The task-frozen scoring key, not a
   model self-report, determines whether the candidate applied and whether
   the answer followed it.
7. **Full typed candidate:** proposition, prescription, applicability
   predicates, conflict/abstention policy, score-bound support and opposition,
   ordinary-task disposition, conflict disposition, and invalidation conditions.

Add a conflict-policy arm only when the frozen source evidence contains a
genuine, independently supported applicability overlap with incompatible
prescriptions, and the candidate has a score-bound conflict policy. The current
frozen candidate has no conflict policy, and its source packet does not
establish such a conflict; the renderer therefore rejects that arm. Do not
manufacture a conflict rule to complete a fixed arm count. When a qualifying
candidate exists, preregister a separate conflict-handling comparison and keep
its results distinct from the seven-arm representation study.

The complete rendered prompts must have equal input-token counts under the
pinned model tokenizer, not merely a shared maximum allocation. Keep the task,
answer contract, and representation block at fixed boundaries; put any
tokenizer-measured, whitespace-only padding between the representation block
and the common answer contract so the shared task and output schema remain
aligned. Re-tokenize the whole prompt after padding, including the serving
template. Do not estimate padding from standalone block counts: the tokenizer
does not add tokens linearly for repeated whitespace. If the serving path
strips or rewrites that padding, stop preflight and use an explicitly
preregistered token-budget/sham design instead of claiming equal prompt sizes.
Record exact final prompt token counts and hashes for every arm before
execution. If a tokenizer cannot be reproduced on CPU, the cohort is not ready
for inference.

Prompt preparation and the representation-prompt auditor now accept an
optional caller-owned local `llama.cpp` `/tokenize` endpoint. This reuses one
loopback-only service across all padding-search and audit requests in a batch. The
report records the endpoint backend and explicitly leaves its runtime/model
identity unattested; the pinned CLI remains available when exact executable
identity is required.

## Source and target separation

For each task family, first identify receipt-bound source records with stored
score projections and freeze their record, score, and outcome-evidence
digests. Keep successes and failures in the source set; do not let the
extractor assign outcome labels.
The workbench candidate schema binds each cited example to its source task
digest as well as its record and score digests. A read-only sweep of the current
64-record checkpoint found four family/model groups with two different
score-bound affine candidates, each pair drawn from distinct task digests;
none had conflicting correct answers on a shared probe. That is evidence that
family membership alone does not establish applicability, not evidence that
the candidates conflict. Do not combine such candidates as one rule unless a
separate applicability binding supports that comparison.

### Preserve task scope when projecting conflicts

The runtime helper
[`_task_family_conflicting_probe_inputs`](../sentientos/resident_developmental_cognition.py)
now keys evaluator-correct output disagreements by exact source task digest and
probe before removing guidance. Legacy records without a valid task digest keep
the conservative unscoped numeric-probe behavior. This prevents distinct,
digest-bound tasks with different mappings from being conflated. The helper
still acts only as a retrieval filter: it does not emit a typed conflict
projection or preserve condition-specific contrasts, so it is not a complete
conflict judgment.

The experimental workbench now has an explicit condition-contrast projection
in [`work/condition_contrast_projection.py`](condition_contrast_projection.py).
It consumes only the resident's complete, digest-bound v2 controlled-task
history effect, keeps each probe bound to the exact task digest and all three
condition score/inference-receipt references, and represents each condition as
correct, incorrect, or abstained. A history-present/withheld difference that
restores under `history_restored` is recorded as a condition effect; it is never
promoted to unresolved knowledge conflict or a general abstention policy. The
projection remains historical, non-authoritative, and non-transferable. Its
verifier checks projection integrity and posture; upstream receipt validation
remains with the resident evidence path.

Before a future conflict arm can be built, distinguish two cases. Incompatible
score-correct outputs attached to the same exact task digest and probe are an
evidence-integrity anomaly: quarantine that guidance and retain the source
bindings for review, but do not call it a knowledge conflict. A genuine
candidate conflict requires independently supported applicability overlap
across source tasks and incompatible prescriptions within that overlap. If
overlap is absent or unknown, the records are merely different or
incomparable. History-condition changes remain a third category: measured
exposure effects, which do not establish either an evidence anomaly or a
candidate conflict.

A developmental conflict projection must preserve the exact source task digest,
probe, history condition, observed disposition, evaluator outcome, and evidence
receipt references. A correct answer versus a scored wrong answer is positive
and negative experience, not an unresolved knowledge conflict. A difference
between history-present and history-withheld behavior is a measured condition
contrast, not a contradiction; in particular, a withheld-condition abstention
must not become a general abstention rule when applicable positive history is
available. Only compare evidence within an exact task/probe scope, and keep a
genuine unresolved conflict state separate from both negative guidance and
condition effects. Fresh target task digests cannot inherit a conflict merely
because their numeric probe matches an older task.

Generate the full candidate once from those source cases, then freeze it and
all ablation projections before opening any target answer key. The induction
packet builder in [`contrastive_candidate_induction.py`](contrastive_candidate_induction.py)
projects one upstream-verified history example at a time, binds source cases,
and checks candidate citations. The private packet preparation verifies each
durable record/writeback-receipt binding and uses the existing history
projection. It does not reopen original inference/scoring receipts or
independently rescore outcomes; the packet labels this boundary explicitly.

A subsequent CPU-only source audit reopened the exact private task plan, the
original score artifact, and its archived inference receipt through
SentientOS's experiment store. The protocol and objective plan reloaded and
verified; the score digest and score-record digest recomputed; every stored
per-probe evaluator label and answer matched the source task oracle; all four
packet cases matched their score rows; and the invocation receipt validated
and bound the scored output digest. This is a reproducibility audit using the
repository's objective oracle, not a second independent scoring
implementation. The frozen packet remains unchanged and retains its original
caller-asserted verification posture; this audit does not certify candidate
truth or transfer applicability. Versioned answer-free audit receipts are
stored with the private packet under owner-only file permissions; they contain
source and score bindings plus check outcomes, but no answers, raw model
output, or held-out material.

A CPU-only descriptive check of that private packet found three successful
examples with three distinct inputs, which support one unique integer-affine
fit, and one failed example whose answer is inconsistent with that fit. This
shows that the frozen source packet contains a contrast for an induction
proposal. It does not prove that the relation is true outside the source task,
establish applicability to another task, or validate any model-generated
candidate. The exact relation, examples, and private packet remain outside
this design document and the repository.

The four packet cases cover all four probes in that source task, so none is
available as a held-out probe. The source family is present in SentientOS's
fixed task-mapping registry. A transfer evaluation must therefore use a new
task digest with fresh probes from that registered family; the independent
protocol should establish applicability from its frozen task plan and family
registry, while keeping the expected mapping out of the inducer's input and
revealing it only to scoring after every arm has finished.

The original frozen v3 source-induction request was tokenized on CPU against
the exact installed Hermes GGUF and its local Ollama prompt template, with no
system message: 2,133 tokens for 5,028 UTF-8 bytes. The packet remains
unchanged. A v4 packet now carries the applicability fallback instruction,
reuses the same four source cases and source-cases digest, and is linked to the
verified v2 source audit by an answer-free rebinding receipt. Its rendered
request is 2,185 tokens for 5,308 UTF-8 bytes, with 1,911 tokens remaining in
the model manifest's 4,096-token context before generation. Both counts use
the model-default BOS setting and special-token parsing. The v4 packet,
rendered prompt, rebinding, and token audit are stored outside the repository
under a Windows ACL granting access only to the current user. Tokenization used
the hash-verified Windows x64 CPU asset from [llama.cpp b13016](https://github.com/ggml-org/llama.cpp/releases/tag/b13016).
These counts cover only source induction, not the eight ablation arms.

The answer-free rebinding checker in
[`verify_contrastive_candidate_packet_rebinding.py`](verify_contrastive_candidate_packet_rebinding.py)
recomputes the v3 and v4 packet digests, verifies their shared source cases,
checks the v1-to-v2 audit lineage and rebinding receipt references, and binds
the rendered prompt to its token audit. It validates artifact integrity and linkage only;
it does not independently authenticate the historical audit claims, rescore
the source, or establish candidate truth or applicability.

The frozen v4 induction request contains only opaque family/task identifiers,
source inputs, responses, and score labels. Its instruction correctly permits
an empty applicability list, so v4 can assess contrastive abstraction but
cannot by itself establish context-dependent applicability. Preserve v4 as-is.
An answer-free v5 variant adds a separately digested context projection from
the registered task-family contract: integer input/output prediction, a fixed
hidden integer-affine mapping, and the registered source/target input ranges.
It includes no mapping coefficients, target probes, or expected answers. The
source cases and their digest are unchanged. This separates task context from
episode evidence and gives the extractor an explicit basis for conditional
applicability; the candidate remains unverified and non-authoritative.

The contextual v5 packet and its dedicated verifier are in
[`contrastive_candidate_induction.py`](contrastive_candidate_induction.py) and
[`verify_contextual_contrastive_candidate_packet.py`](verify_contextual_contrastive_candidate_packet.py).
The host rebuilds the applicability context from the registered family
registry and verifies that the v5 packet preserves v4's source-case digest.
The private v5 request is 2,288 tokens under the same pinned CPU tokenizer,
with 1,808 tokens remaining in the 4,096-token context. Its prompt-template
prefix and suffix match v4 exactly. No candidate has been generated and no
model inference was performed; v5 is a separate, prepared induction condition,
not a replacement of the frozen v4 request.

The typed candidate contract permits an empty applicability-predicate list.
This is deliberate: task-family membership and an opaque source-task digest do
not establish semantic applicability. A candidate without evidence-grounded
conditions remains unqualified for use on a new task; the extractor must not
fill that gap with a guessed condition.

Target task digests and probes must be fresh and absent from all selected
source records, earlier public artifacts, and model-facing candidate content.
The seven core arms receive no held-out answers or evaluator feedback. Score every
arm only after all calls in the frozen block finish. No target output becomes
new source evidence for that same cohort.

Start with three independently specified synthetic task families, each with
18 held-out task blocks and 12 probes per task. Analyze each family separately;
do not pool them into a single success claim. The seven-arm core design is 378
answer calls plus three candidate-induction calls, before any failure-recovery
allowance. A qualifying conflict-policy study would add its own separately
preregistered calls. These counts are planning estimates, not execution
authorization or claims about wall-clock duration. A family that cannot
provide genuinely distinct applicability conditions and answer keys should
not be counted as an independent family.

Keep this seven-arm mechanism ablation separate from a later utility
confirmation. If the next decision is only whether the full typed candidate
helps beyond raw experience and a token-matched sham, those are the three
necessary arms; proposition and partial-typed arms answer a different question.
Across three families, 18 blocks each would use 162 answer calls plus three
candidate-induction calls, but the power note below shows that this is only a
floor. Under the same illustrative no-ties sign-test assumptions, 37 blocks per
family (111 total) uses 333 answer calls and gives about 80.7% power for a
single contrast at a 70% task-win probability and one-sided `alpha = 0.05`.
If both candidate-control contrasts are co-primary, a conservative
`alpha = 0.025` per contrast requires 49 blocks per family (147 total): 441
answer calls plus three induction calls, with about 81.0% power per contrast.
That still does not guarantee the joint two-family replication claim, and
ties lower the effective sample size. Freeze the contrast hierarchy and the
number of families before inference; do not switch arms or stopping rules after
seeing outcomes.

## Outcomes and retention rule

**Primary comparison:** full typed candidate versus raw experience on
task-level correct-answer count. Report paired task wins, ties, and losses for
each family.

**Required secondary measures:** wrong answers; repeated rejected predictions;
coverage; correct abstentions; incorrect abstentions; answer-format failures;
high-confidence errors; applicability false positives and false negatives;
and per-arm prompt tokens. Report per-task and per-family results, not only
pooled probe totals.

Do not retain a representation based on pooled accuracy alone. The full
candidate must improve task-level outcomes over raw experience and the
token-matched sham in more than one family, without a material increase in
confidently wrong answers or inappropriate abstentions. A result that depends
on one family remains scoped to that family and requires replication. If all
arms tie or the candidate mainly changes coverage, keep it experimental.

ReMe-style maintenance is a later stage. ReMe tracks retrieval count `f` and
successful-use count `u`, then considers deletion after a minimum exposure when
`u/f` falls below a threshold. SentientOS already ranks score-bound family
history by outcome posture, usable examples, overlap, and repeat-run
corroboration in
[`_task_family_history_retrieval_utility`](../sentientos/resident_developmental_cognition.py).
That is retrieval ranking evidence; the function itself disclaims statistical
independence and a learning claim. It is not an empirical utility estimate for
an induced typed candidate.

For a typed candidate, count a later task as utility evidence only when the
candidate was applicable and retrieved. Compare its task-level outcome with
the matched raw-experience and token-matched-sham arms, and retain wins, ties,
losses, abstentions, confident errors, false applicability, and missed
applicability by family. A successful task with the candidate present is not
by itself a candidate benefit; the matched controls estimate whether it
changed the outcome. Set a minimum number of independent task blocks and
families before estimating utility. Under this design, require 18 independent
task blocks in each of at least two families before claiming replicated
utility; the planned cohort has three families. Once that threshold is met,
create a versioned retain, refine, or retire recommendation bound to the
candidate, cohort, and score receipts. Do not auto-delete or rewrite the candidate;
retirement and refinement preserve its original record, score, and correction
ancestry. This adapts ReMe's utility-maintenance question to SentientOS's
independent evaluation and authority boundaries. No candidate in this study
receives resident, execution, or authority status. [ReMe primary paper](https://arxiv.org/abs/2512.10696)

The 18-block requirement is a replication floor, not a power guarantee. As an
illustration, a one-sided exact sign test over 18 non-tied task blocks reaches
`p <= 0.05` only with at least 13 wins. If the candidate truly wins 65% of
independent blocks, that rule has about 35.5% power; at 70% wins, about 53.4%.
These figures do not account for ties or the two candidate-control
comparisons, both of which reduce power. Before freezing inference, state the
primary contrast, minimum practically useful task-level improvement, tie
handling, multiplicity adjustment, and desired power. Keep the task block as
the analysis unit; the twelve probes inside a block are not twelve independent
replications.

## Current readiness

The workbench contract and packet builder are experimental and have not been
connected to resident writeback. The separate frozen v4 and contextual v5
source-induction requests still have not been run. A five-block, seven-arm,
single-family typed-representation pilot has since been frozen and its prompts
token-audited. One initial block was exposed in a truncated call and excluded;
the completed run contains blocks 02–05 (28 calls). A separate later attempt
ended incomplete after one truncated call and remains unscored and unretried.
The complete four-block run has now been receipt-verified and scored. It does
not satisfy the design's multi-family or replication requirements, and no
candidate has resident integration or authority.

### Four-block typed-representation pilot

The completed run used Hermes 4 14B Q4_K_M, seven token-matched arms, and four
fresh task blocks from one registered affine family. Each arm received 1,160
input tokens per task and the frozen answer contract; the model context was
4,096 tokens. The run contains 28 completed calls and no scoring-key access.
After verifying the complete receipt roster and each invocation receipt, the
scorer opened the keys and scored the run. The verified score summary digest
is `b31c45370e89902cd545c079e124b3585c76dffdd9a13da99f71d76a1a4064a3`;
the run digest is `b1d059e1c33f45bfcf2f1042c2ab95d5c4efe80086215a402cfb2f16c55a72e7`.

The prescription arm scored 47/48 correct answers, the conditional
prescription and full typed arms each scored 46/48, and the proposition arm
scored 45/48. Raw experience and the token-matched sham each scored 0 correct
among 12 answered probes and abstained on the rest. The no-history arm scored
0 correct among 12 answered probes, abstained on 24, and had one invalid
response block. Each scored candidate arm beat raw experience on all four
task blocks; comparisons against no-history are unscorable for the block with
its invalid response. These are task-block outcomes, not 48 independent
replications.

All candidate arms still made at least one wrong answer. Using a post hoc
90%-confidence cutoff for descriptive calibration, wrong answers at or above
that threshold numbered 1 in prescription, 2 in conditional prescription, 1
in full typed, and 2 in proposition. All 12 wrong answers in each baseline
arm met the same cutoff. The threshold was not fixed in the cohort
preregistration, so these counts are exploratory; future cohorts should
preregister a confidence threshold and calibration summaries.

This is a striking one-family pilot signal that prescriptive representations
can change answer coverage and correctness under this frozen task setup. It
does not establish that typed structure outperforms a prescription, that the
candidate is valid in other families, or that the representation should be
retained. The four task blocks share a family and candidate, the candidate
arms differ in their text, and a single strong task family can dominate this
small pilot. Replicate on new blocks and independently specified families,
audit candidate claims against source evidence, and report task-level paired
outcomes before considering any integration.

### Bounded executable-candidate prototype

The follow-up research audit shifts the next mechanism from further prose
prompting toward a small executable candidate that can be checked and run
outside Hermes. The workbench now has a restricted integer-rule DSL with only
affine and modular-residue operators in
[`executable_developmental_candidate.py`](executable_developmental_candidate.py).
The candidate binds its rule to support and request digests, exact task
identity, and a digest of the permitted probe set. It records activation and termination
conditions, proposer identity, uncertainty, counterexample-search posture,
and separate candidate/execution/resident authority flags. It does not run
generated Python.

Induction enumerates every compatible hypothesis in the task's declared,
bounded rule family. Multiple fits remain an explicit ambiguous result with
the alternatives retained; no candidate is emitted. The separate disagreement
witness helper compares hypotheses without consulting an oracle. This version
does not run counterexample search automatically, and its unique-fit status is
only uniqueness within this small DSL. Applicability returns `UNKNOWN` for a
new task digest and `PASS` only for the exact bound task and probe set. Support
consistency is preliminary evidence, not general qualification.

The first fresh modular block was prepared without reading its key. The
candidate passed exact-task applicability, then its bounded evaluator scored
12/12 after the scorer verified the task plan, request, candidate digest, and
preparation receipt before opening the key. Score digest:
`sha256:0b5dbd0efd77b9a4c37d249f009fe4f85f5176b388273f8d932aaa8a1170a889`;
candidate digest:
`sha256:109dad2b450883c2a9fef8025e3f231f5e73815e8dc35811c467d454accfd822`.
No model inference occurred. The result tests deterministic execution on one
fresh block; it does not show Hermes learned or applies the procedure, support
cross-task reuse, validate the candidate outside the bounded family, or
qualify resident use.

This is a deliberately narrower implementation than a general program
synthesizer. ReaComp reports that compiled symbolic solvers can run without
LLM calls at test time, while CodeARC emphasizes distinguishing counterexamples
for program induction ([ReaComp](https://arxiv.org/abs/2605.05485),
[CodeARC](https://arxiv.org/abs/2503.23145)). Those papers motivate the
separation of induction, execution, and evaluation; their benchmark results
do not validate this prototype. Since this DSL has only two tiny hypothesis
classes, the current verifier uses exact bounded enumeration and arithmetic;
Z3 or SyGuS becomes useful when the grammar grows beyond these closed forms.

The next qualification work is frozen in the
[`executable candidate qualification protocol`](executable_candidate_qualification_protocol_20261206.md).
It first checks ambiguity preservation, no-fit behavior, oracle-free
disagreement witnesses, and exact-task applicability using public synthetic
requests only. A separate fresh, independently scored wrong-rule study is
still required before making claims about truth, transfer, or persistence.
The corrected 14-case CPU matrix passed with digest
`sha256:0376bf92d63dfc0d2323eb61646660d12c47aedf4cf9a6d4b4e627c0783814c3`.
This qualifies only those request, ambiguity, witness, and scope-gate contracts;
it is not model or held-out cognition evidence.

The private eight-case v6 packet remains preserved as source evidence; its
4,083 input tokens in a 4,096-token context leave no practical generation
allowance. A separately digested four-case request now selects two matched
probes from that same task. It reproduces the earlier v6 packet digest and
tokenizes to 2,349 input tokens, with a 1,024-token explicit generation reserve
and 723 additional context tokens. Its v3 token audit records the reserve, and
the v6 verifier now rejects requests whose input plus reserve exceeds context.
No inference was performed. Four cases across two probes from one task still
form one task-level evidence unit, not independent replications. This turn's
dedicated verifier reopened the archived run, protocol, task plan, score rows,
inference receipts, and selected case projections against the canonical WSL
archive. It reports `source_provenance_verified: true` and confirms the packet,
prompt, context, intake, and token-audit bindings.

The v6 induction instruction names the history condition on each case but does
not explicitly constrain how success/failure contrasts may cross conditions.
That leaves an avoidable abstraction error: a history-withheld abstention
could be cited against a history-present success as if both were observations
under one policy condition. The objective exact-answer score also cannot judge
whether an abstention was appropriate. V7 preserves the v6 packet and its raw
source-evidence digests, but reclassifies abstentions as neutral and
unclassified. It adds explicit rules: contrast answered successes and failures
within the same source task and condition; treat same-probe condition
differences as exposure effects; and do not infer a knowledge conflict from
them. The host candidate verifier enforces condition-comparable citations when
independently scored wrong answers are available, and permits no opposing
evidence when they are absent. V7 is a separate experimental request, not a
replacement for the frozen v6 request; its own source-intake rebinding and
prompt-token audit are reported below.

The private four-case v7 derivative is now prepared and checked against the
canonical archived run. It retains all four raw evidence digests, recodes the
single abstention as neutral, and binds an explicit v6-to-v7 intake rebinding;
the source verifier reports `source_provenance_verified: true`. It contains
three correct answered cases, one unclassified abstention, and zero
independently scored wrong answers. Thus this packet can support positive-rule
abstraction but cannot test whether success/failure contrast improves
induction. The exact local CPU tokenizer reports 2,577 prompt tokens with a
1,024-token generation reserve in the 4,096-token context, leaving 495 tokens
of headroom. The tokenizer executable hash and prompt digest are in the
owner-only token audit. No candidate has been generated and no inference was
performed. A separate source cohort with within-condition answered errors is
needed for a genuine contrastive-induction comparison.

## Archived source-evidence intake

A CPU-only inventory of one archived history set surfaced 21 objective runs
from `rootless_integer_affine_transfer_wide_range_v7`, with 21 distinct task
digests and 85 probes total. Recomputing each run and condition-score digest,
checking task binding, common probe sets, and score counts with the existing
answer-free partial-transfer score verifier succeeded for all 21 runs. The
protocol semantic digests and stored protocol/run bindings, all 21 task-plan
digests, 63 independently recomputed condition scores, and 63 inference
receipts with request/output bindings also verified. The normal store reader
declined the WSL archive path at its ACL custody boundary; the read-only audit
used the existing semantic, oracle, and receipt verifiers directly and retained
source file hashes.

One verified same-task comparison scored 12/12 with history present and 1/12
with history withheld; the withheld condition abstained on 11 probes. Both
conditions used the same 12 probes. These historical probes are in the
registered target range [10, 1000], while in-task demonstrations use [2, 9].
The old v5 context projected only the latter as source input and would have
misdescribed these episodes. The new v6 context records demonstration ranges,
historical scored-probe ranges, and future target ranges as separate roles. It
also requires future task digests to be disjoint. The historical and future
target ranges overlap numerically, so held-out integrity depends on fresh task
digests and probes, not range separation.

The private v6 packet selects two matched probes from that run under history-
present and history-withheld conditions: three cases are correct and one is an
abstention, counted as not correct by the exact-answer metric. Its source intake
receipt binds the run, plan, protocol, score, and inference receipts. The packet
is 2,349 tokens under the 4,096-token context, preserves the local prompt
template, and contains no target answer keys or future target probes. The v4/v5
packets remain unchanged. No candidate has been generated and no inference was
performed; this only establishes a provenance-bound extraction request, not
that extracted guidance improves later answers.

## Condition-matched source-stage contrast packet

The archive also contains a same-task, same-condition source-stage comparison
with three correct answers and one independently scored wrong answer under
`history_present` (run `devexp-run-fa05c56cac8e3fdaa52b8006`, task digest
`sha256:41e9ad810eefe169cf71266b70177c9a0b35524f00daef5b8c7f09786ca65c0d`).
This supports a genuine success/failure induction request without mixing
history conditions or treating source-stage evidence as transfer evidence.

The private **contrast-packet v8** uses a condition-specific record ID for
each case and records source-stage, transfer-stage, and future-target ranges
separately. Its task family remains
`rootless_integer_affine_transfer_wide_range_v7`; “v8” here is the packet
version, not the separate `rootless_integer_affine_transfer_novel_range_v8`
task family. Candidate and cohort references below use the packet version
only when they say “contrast-packet v8.”
Its source intake was verified against the archived run, task plan, protocol,
condition scores, inference receipts, and exact case projections. The rendered
request uses the unchanged prompt template and the pinned b13016 CPU tokenizer:
2,490 input tokens plus a 1,024-token generation reserve in a 4,096-token
context, leaving 582 tokens of headroom. The tokenizer archive and executable
hashes match the frozen audit values. Packet digest:
`sha256:bebcc65088796c5be2fa69669822c30791cbf5db408226ffa28cf8411db065fa`.
The packet has not been sent to a model, so no model candidate or inference
result exists. A separate deterministic-fit baseline was built on CPU, but
neither has been evaluated on later answers.

## Research integration boundary

The audited mechanisms map onto distinct SentientOS layers: AutoGuide
motivates context-qualified applicability; PlugMem motivates separating
propositions from prescriptions; ExpeL and ReasoningBank motivate success/failure
abstraction; and ReMe motivates measured refinement and pruning. These are
workbench adaptations, not framework dependencies. The [ReMe paper](https://aclanthology.org/2026.findings-acl.829/)
and [MemGuard paper](https://aclanthology.org/2026.emnlp-main.423/) both
describe model-judged quality or utility signals in lifecycle operations.
SentientOS should keep such judgments distinct from its independently scored
evidence and custody receipts.

The existing [persistent epistemic state](../docs/architecture/persistent_epistemic_state.md)
already supplies immutable evidence lineage, attributable revisions, later-tick
projection, and calibrated outcome history. This makes another memory store
unnecessary. The candidate derived from contrast-packet v8 remains
workbench-only and has no resident integration. The open engineering question
is how to carry its
condition-qualified, independently scored evidence into the existing retrieval
and later-cognition path, then measure the effect before any qualified change
to resident state.

Inspection of the resident path narrows that question. The existing
[`resident_developmental_cognition.py`](../sentientos/resident_developmental_cognition.py)
already derives provisional integer-affine strategies from exact-scored
examples, keeps wrong answers separate as negative context, accumulates
relations across runs, and withholds strategies when source outcomes are
unsettled. The existing
[`strategy_inclusion_intervention.py`](strategy_inclusion_intervention.py)
can freeze an exact resident-owned prompt pair where strategy inclusion is the
single changed context field. Its strategy evidence gate requires support
across multiple runs and distinct inputs. Contrast-packet v8 supplies a
different capability: a typed proposition/prescription proposal with same-task,
same-condition support and opposition, plus an explicit source/transfer scope.
Its present four-case, single-run evidence does not qualify for resident
strategy inclusion. Keep the two paths separate until the contrast-packet v8
candidate has been extracted and independently evaluated; then compare results
through the existing paired intervention instead of adding another resident
memory store.

## Deterministic-fit baseline

Before model extraction, a CPU-only baseline builder fits an integer-affine
relation using only contrast-packet v8's exact-score-correct source examples.
It requires at least three distinct source inputs, a same-task/same-condition
score-rejected answered example, and rejects any score-rejected output that
agrees with the fitted relation. It generated a typed provisional prescription
for `output = 2 * input + 1`, with three support citations and one opposing
citation. The applicability text limits direct support to the registered
source-stage range and condition; transfer-stage use remains an unverified
hypothesis.

The private candidate artifact is bound to packet digest
`sha256:bebcc65088796c5be2fa69669822c30791cbf5db408226ffa28cf8411db065fa`.
Its candidate digest is
`sha256:94ecef413a9b05583dcb34203b37f1897ea0b30b8eff46361196d32e4a55028e`.
This is a deterministic extraction baseline, not an LLM-generated lesson,
resident memory, or behavioral result. It gives later evaluation a concrete
rule proposal while preserving the distinction between fitting source evidence
and demonstrating that subsequent cognition follows the rule.

### Host-bound source scope

The candidate's natural-language applicability predicates remain proposal
text; shape and digest checks cannot establish their meaning. The CPU-only
[`bind_typed_candidate_scope.py`](bind_typed_candidate_scope.py) now creates a
separate binding from the digest-verified contrast-packet v8, the exact
support/opposition citations, and the registered task-family context. It records
the cited source
task and history condition, cited input bounds, and registered source-stage
and future-target ranges. It separates whether the registered task contract
places a target in the same mapping family from whether the candidate has
demonstrated transfer performance. Its scope classifier returns
`eligible_for_transfer_evaluation` only for a fresh task matching the family,
task kind, transformation class, mapping scope, and registered target input
range, with unique target probes disjoint from the cited source probes. Source
history conditions remain evidence provenance, not target conditions. It
re-verifies the candidate and source-scope binding against the packet before
classifying; the caller-supplied target context remains unauthenticated and
must be bound by the later experiment. Overlap against other history and
published materials still requires the experiment's separate custody audit.
The classifier does not score the candidate. This gives deterministic and
packet-cited extracted candidates structured scope handling without making
proposed predicates authoritative or connecting them to resident cognition.
Only the deterministic baseline binding has been instantiated so far.

The initial v1 private binding is preserved unchanged; its digest is
`sha256:c435bbfc2eccfc4cd1085bee80ac32ea7b2b3b0bff721045a5b046d0210945b9`.
The v2 binding separates the registered same-mapping-family transfer scope
from candidate performance, which remains unmeasured. Its digest is
`sha256:c1bdcca008b17424e028283088abcbb1970dd4968351c44e314edbf746595dce`.
A synthetic scope-matcher invocation returned eligible-for-evaluation for a
matching registered context; it is a code-path check, not an experiment or
target-task result. The sidecar verifier confirms packet integrity and citation
consistency only; it does not reopen the original scoring receipts or score
future behavior. Both bindings remain in the private experimental attachment,
alongside their candidate and source packet.

Binding v3 adds the exact cited source probe set to the host-derived scope and
requires unique per-probe target inputs. A matching synthetic context with
disjoint probes was eligible for evaluation; a second synthetic context with
one source-probe overlap was rejected as out of scope. The result records only
the target probe-set digest and overlap count; neither synthetic target set was
persisted. The v3 binding digest is
`sha256:5ac8cbf28dc0194923ceae667f4d13c5247d1a80f201459b8105a143747da2a2`.
This still does not audit overlap against the complete history store or all
published artifacts, which remains the frozen experiment's responsibility.

### Candidate representation projection

[`render_typed_candidate_representation.py`](render_typed_candidate_representation.py)
now renders raw score-labeled experience, proposition-only, prescription-only,
conditional-prescription, and full-typed candidate blocks for an eligible
target scope. It refuses a known out-of-scope or source-task replay context,
rebuilds the packet/candidate scope binding before rendering, and emits a
digest over the exact projection text.
The conditional block separates the source history condition (evidence
provenance) from target applicability, and labels extractor-authored
applicability text as unverified. The full block includes disposition,
invalidation, score posture, and support/opposition citations. These blocks
remain experimental prompt material with no resident integration or authority.

A CPU smoke invocation rendered and reconstructed all five available arms
using a synthetic, non-persisted target context. Exact counts were then obtained
with the pinned llama.cpp b13016 Windows x64 CPU tokenizer and the exact
`sentientos-hermes4:14b-q4km` model blob. Its SHA-256 matched the recorded model
digest; the tokenizer archive and executable hashes match the prior audit and
the [official release attestation](https://github.com/ggml-org/llama.cpp/attestations/76862420).
With model-default BOS and special-token parsing enabled, the context-only
counts are 91 raw-experience, 40 proposition, 63 prescription, 235 conditional
prescription, and 726 full-typed tokens. These counts are not complete prompt
budgets and show that the arms are not budget-matched. The private manifest and
block digests are in the attached token audit. A frozen target task and template,
equalized complete prompts, and the no-history and sham prompts are still
required before the core representation comparison can run. A conflict-policy
arm is conditional on a future candidate with qualifying conflict evidence.
No Hermes inference or held-out material was used.

[`audit_token_matched_representation_prompts.py`](audit_token_matched_representation_prompts.py)
now renders the pinned Hermes Ollama template for exactly one optional system
message and one user message, with no tools or prior turns. The private prompt
directory may supply common_system.txt, alongside the shared user-content
prefix and suffix and the seven named treatment blocks (plus an optional
qualifying conflict block). The renderer accepts only the audited template
digest and rejects a changed template or any Modelfile SYSTEM directive. It
rejects Hermes message/control tokens inside supplied message content, then
tokenizes the resulting full serving prompt with the hash-pinned CPU
tokenizer/model and verifies that the Modelfile FROM path resolves to the same
pinned model blob. It enforces equal counts and context/generation reserve and writes only prompt
hashes and counts. This is a fixed-shape renderer for that exact template, not
a general Go-template interpreter. The tool does not validate prompt meaning
or inspect treatment text for answer-key leakage; those remain separate freeze
reviews.

A synthetic CPU tokenizer probe showed why final prompts must be recounted:
the test string tokenized to 11 tokens, with one trailing newline to 12, ten
newlines still to 12, and one hundred newlines to 15. This is only a raw
tokenizer check, not a check of whitespace preservation through Ollama's
serving template. A read-only inspection of the installed Hermes Modelfile
showed that its user-message template inserts `.Content` directly before
`<|im_end|>` without trimming that content. The exact final prompt must still
be rendered and tokenized before relying on padding. The historical short model
tag in the source token audit is no longer installed; the same verified model
blob is present under `hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M`.
Future inference receipts must bind the actual resolved blob digest rather than
assume that the old short tag remains available.

### Frozen positive-evidence cohort execution attempt

On 2026-12-06, the six-pair `positive_evidence_rederive_v1` cohort was
launched from its frozen source checkpoint (`a46992ad2968eb836efe0b0218305fb9045835e3`).
The first registered slot (`rootless-cognition-cycle-cdbd15a4b766fcc7ea28`)
stopped during live prompt reconstruction with
`vector_check_live_preview_mismatch:invocation_prompt_digests`. The source
validates the live prompts against the frozen preview before entering the arm
loop, so neither arm reached inference. The slot is incomplete and must not be
retried; the other five registered slots remain unrun. This is an execution
integrity failure, not a model outcome, and yields no evidence about the
positive-evidence instruction.

The runner's CPU `--check` path calls `prepare`, which verifies the saved
preflight by rebuilding its prompts from a copy of the full source
`resident-cognition` tree, then checks model identity and the saved request
bindings. That reconstruction is useful, but it does not use the runner's
narrower seeded state and therefore cannot certify execution-time prompt
equality. The present-day reconstruction also fails against the frozen report,
so no current `--check` success is claimed. A replacement experiment needs a
non-inference preflight that exercises the same state-seeding and owner prompt
reconstruction path used immediately before inference. The original cohort
must remain frozen; any replacement previews require a new preregistered
cohort and fresh disjoint probes. The private failure record is retained with
the developmental cycle; no private prompt text, task key, or answer material
is copied into this note.

A read-only comparison of the failed slot's persisted seed with its source cycle
root found 425 source state files and 403 run state files. All 403 common files
have identical SHA-256 digests; 22 source-only files were omitted by the
runtime seed, including prior developmental-experiment artifacts and the
objective-request archive/pending request. The CPU preview builder copies the
entire source `resident-cognition` tree, while the runner seeds history plus
its narrower cognition-recovery boundary. This state-shape difference could
contribute to the prompt mismatch, but the failure record contains no live
prompt digests and does not prove causation. A correct live preflight must use
the runner's actual history-seeding path and must not infer prompt equality from
the fuller preview copy.

### Follow-up audit of frozen prompt drift

A CPU-only reconstruction with the saved private task plan and original source
cycle was repeated on 2026-12-06. It failed with
`vector_check_prompt_preview_reconstruction_mismatch`; the only differing
report fields were the instruction-ablation digests, prompt digests, request
digests, and owner protocol/task-plan bindings. Repeating the same
reconstruction against the same source state produced the same new digests, so
the drift is stable rather than a one-off rendering fluctuation. The earlier
persisted verifier report says reconstruction succeeded at its recorded time,
but does not prove the frozen prompt still reconstructs against current state.

Restoring all source-only cognition state files into the runtime-seeded copy
did not restore the frozen digests. The 22-file state-shape difference is
therefore not established as the cause. The current six-pair cohort is
unusable for inference: one slot is irreversibly incomplete and the remaining
five still have no present-day live prompt equivalence evidence. Preserve all
six frozen previews and failure records; do not retry or run the remaining
slots. Any future positive-evidence measurement needs a newly frozen cohort
whose task and live prompts are reconstructed from the exact runtime seed path.

A code-path review also rules out the evaluation clock as the source of this
pair-preview drift: `preview_objective_historical_examples_pair` invokes both
arms with `prior_epistemic_state=None`, and `_run_tick` only obtains an
epistemic evaluation time when a prior epistemic state is present. Thus
temporal-freshness review cannot account for the changed prompts in this
preview. This narrows the unresolved cause; it does not identify a replacement
cause or make any of the frozen slots usable.

### Runtime-seeded replacement cohort preparation

The CPU preflight now has an opt-in `--runtime-seeded-preview` mode for vector
check pairs. It copies the source history store, runtime admission ledger, and
digest-bound cognition-recovery files using the runner's seed boundary, then
rechecks all three source and destination boundaries before returning. The
frozen report records that seed posture and its boundary digests; subsequent
preflight verification rebuilds from the same posture. The ordinary full-tree
preview path remains available for older protocols.

A replacement six-pair cohort was prepared from the same 64-record source
history with six new 12-probe tasks (seeds 633, 634, 636, 637, 645, and 646).
The probes are disjoint from the complete source history and mutually disjoint
across all six tasks. Each pair uses the same two allowlisted history records;
the frozen treatment changes only the positive-evidence rejected-rule check.
All six owner prompt pairs were rebuilt from the runner-seeded state, and all
six runner CPU checks matched the pinned model identity before allocating a run
slot. No model was loaded and no inference was performed. Their private
previews, analysis plans, allowlists, and answer material remain in the
experimental state directory. Hermes outcome measurement is still pending.

The first live slot was subsequently allocated and stopped in
`model_and_runtime_preflight` with `epistemic_session_evidence_binding_mismatch`.
The model identity prediction matched, but the runner's runtime digest omitted
the configured Ollama API base while the session digest included it. No model
was resident and no inference was performed; the governed unload record
confirmed `target_model_not_resident`. This slot is preserved and will not be
retried, and the other five slots were not run. The frozen replacement cohort
is unusable for inference. The runner now includes its configured API base in
the runtime observation digest so future sessions bind the same runtime
evidence shape. A new cohort must be frozen after this source revision before
any Hermes comparison is attempted.

After adding the endpoint to the runtime digest, a fresh six-pair roster was
frozen from five previously unrun tasks plus one new disjoint task (seed 6505);
an intermediate seed 6500 was excluded because its probes overlapped another
task. All six CPU runner checks passed without loading the model. The first
admitted live slot (seed 634) then stopped before either arm was invoked because
the runner's live `invocation_prompt_digests` differed from the frozen pair.
The failure record contains no receipts correlated to that run ID; its 399
listed receipts are inherited source history. The model was not resident after
the failure and host GPU utilization was 0%. Preserve this slot and do not run
the other five. The runtime digest mismatch is fixed and its CPU parity check
passes, but prompt reconstruction still does not match at the live execution
boundary. The next experiment work should reproduce that live prompt boundary
without invoking Hermes, then freeze a new cohort only after exact prompt
parity is established. The live mismatch failure now records bounded expected
and observed digests per arm (never prompt text), so the next CPU-only
reconstruction can locate the differing arm without spending inference calls.

The runner dispatches this frozen pair immediately after constructing its
resident cognition owner, before the ordinary cycle's later task and writeback
stages. Those later stages are therefore not a plausible source of prompt
drift for this pair. The CPU preflight verifier previously reported only a
generic reconstruction mismatch, which hid whether the prompt arm digests or
their owner protocol bindings diverged. It now includes the mismatched field
names and digest-only expected/observed values in the failure diagnostic,
including each arm's prompt digest when available. This diagnostic does not
include prompt text or alter frozen artifacts. No Hermes inference was run;
the retired cohorts remain unusable.

The CPU reconstruction was run against retired seed 634 after adding this
diagnostic. Both reconstructed arm prompt digests exactly matched the frozen
preview. Only the two expected source-file fingerprints differed because the
current implementation has changed since the preview was saved. This confirms
that the saved preview is reproducible, but it did not yet verify the live
execution owner. At that point, `--check-vector-pair` reconstructed the frozen
preview and predicted model identity without instantiating the execution
owner; its `verified_prompt_count: 2` covered the reconstructed pair only.
The following subsection records the later fix and live-owner verification.

### Live owner parity and partial Hermes outcome, 2026-12-06

The no-inference execution-owner check now seeds the same history, admission,
and recovery boundaries as the runner, instantiates its resident cognition
owner, and compares both live prompt digests with the frozen pair before a run
slot is allocated. It also binds `max_new_tokens` to the source cycle's
configuration. The earlier seed-634 diagnosis found that the session default
was 4096 while the source run used 512; after binding the source value, both
live prompt digests matched. All six checks for the fresh roster also matched,
with no model loaded, no inference, and no run slot allocated.

The replacement roster contains six 12-probe tasks and the same two
allowlisted history records in both arms. Its prompts are about 24.2k
characters. The source request limit is 28,672 characters; the frozen owner
budget is 28,671 so the verifier retains the explicit budget rather than
falling back to the 24,000-character default when a budget equals the source
limit. Candidate 6526 was excluded for cross-task probe reuse; six admitted
tasks were seeds 6520, 6521, 6523, 6524, 6525, and 6532. The CPU cohort
verifier confirmed fresh, mutually nonoverlapping probes and shared source and
history bindings.

Seed 6520 stopped with
`source_provenance_changed_before_inference` before a complete pair score was
available. The second arm's fresh provenance observation was unavailable;
the final run record later observed the same complete worktree provenance as
at run start. The first inference sequence may have reached generation, so
this slot remains retired and is not scored or retried. The five untouched
slots completed and were independently scored from their paired receipts.
Their private previews, run logs, receipts, score files, and the full
answer-free aggregate remain in rootless experimental custody.

| Outcome across 60 scored probes per arm | Check omitted | Check present |
| --- | ---: | ---: |
| Correct | 5 | 5 |
| Repeated rejected rule | 0 | 0 |
| Other error | 55 | 44 |
| Abstained | 0 | 11 |

Correct counts were equal. At probe level, two control errors became correct
under treatment and two correct control answers became errors; eleven other
errors became abstentions. Every pair met the minimal control-answerability
gate, but none had a control repetition of the rejected rule. Therefore this
cohort does not measure whether the check prevents that specific failure. It
does show a change in answer behavior, with 11 fewer answers and no net
correctness gain in the five scored pairs. This small partial cohort does not
establish learning or a general treatment effect, and it does not justify
changing the live prompt default. The sixth pair is incomplete and excluded.

The answer-free private summary is digest-bound to preflight cohort
`sha256:acaa894ffb534d39b42ee0e6b448c84d82850abfa10bb6eb4402cd145e27799f`
and has digest
`sha256:4518ed6a9fda7e23f5ce8ff187934e59b7dc8d1e5c25956c5478443dc4873edf`.
The next cognition experiment should be the already designed, token-matched
typed-candidate comparison, with particular attention to prescription versus
conditional prescription. It tests whether evidence-bound knowledge with
explicit applicability conditions can preserve useful answering while
avoiding a generic reminder's abstention cost. Keep the no-history and sham
arms, freeze the same task across arms, and score against an independent key.
Any later claim that the rejected-rule check prevents that specific error
still requires a separate cohort where the control actually produces the
rejected rule.

### V8 contrastive source archive verification

Before using the four-case v8 source packet for candidate comparison, the
CPU verifier reopened its canonical developmental-cycle archive. It checked
the source run, objective task plan, protocol, all condition scores, invocation
receipts, and each of the four packet case projections. The packet and prompt
bindings and the pinned Hermes token audit also verified: 2,490 input tokens
plus a 1,024-token generation reserve in the recorded 4,096-token context.
The answer-free verification receipt is kept in owner-only WSL experimental
custody at `rootless-experimental/typed-candidate-induction-20261206/` with
digest `sha256:d6e41acb0843daf971bf78a5e9d3f7180c3791d4e359bc66836bcdf84680ba6f`.
No model inference or held-out material was used in this audit.

This closed the source-provenance gap for the packet; by itself it did not
establish truth or transfer. The four-block target evaluation below now
provides task-limited support for this candidate, while the stored source-scope
sidecar remains an unchanged pre-evaluation record. Do not read that frozen
metadata as a post-evaluation verdict or broaden the candidate's registered
family and range based on this pilot.

### Four-block representation pilot, 2026-12-06

The first inference attempt reached the first arm of block 1, then exhausted
its 1,024-token generation budget. Its response was truncated, so that attempt
was recorded incomplete and not scored. Block 1 was excluded from the follow-up;
its probe values were not presented again. The remaining four blocks were
re-audited at 1,160 input tokens plus a 2,048-token generation reserve within
the same 4,096-token context. A receipt-bound JSON schema constrained the
answer vector, confidence vector, and inferred relation. The amended run bound
the earlier incomplete run digest and completed all 28 calls across blocks 2–5
with no truncation or fallback. Scoring keys remained separate until all
receipts verified.

The private, receipt-bound score digest is
`b31c45370e89902cd545c079e124b3585c76dffdd9a13da99f71d76a1a4064a3`;
the run digest is
`b1d059e1c33f45bfcf2f1042c2ab95d5c4efe80086215a402cfb2f16c55a72e7`.
Across 48 probes per arm, no-history answered 12 with zero correct, abstained
on 24, and had one invalid block. Raw experience answered 12 with zero correct
and abstained on 36. Sham memory answered 12 with zero correct, abstained on
24, and had one invalid block. The candidate-bearing arms answered all 48
probes: proposition scored 45 correct, prescription 47, conditional
prescription 46, and full typed 46. Each candidate-bearing arm beat raw
experience on all four paired tasks; against no-history, each won the three
scorable pairs and the fourth pair was unscorable because no-history returned
an invalid answer. Prescription tied conditional prescription on three tasks
and scored one additional correct answer on the fourth. The two invalid
baseline outputs abstained on every probe but supplied non-null confidence,
which violates the frozen response contract; they remain invalid rather than
being credited as abstentions.

This supplies direct positive transfer evidence for the deterministic-fit
prescription on four tasks in its registered family. It remains a four-task,
one-family pilot and does not test model-produced experience abstraction,
cross-family transfer, persistence, or retention. It also does not distinguish
the four candidate representations reliably: prescription scored one more
correct answer than conditional prescription, while conditional prescription
and full typed tied. Do not integrate it into resident retrieval. The next
cognition step is replication with a separately induced candidate on a fresh
family, using the compact structured-output contract and source-claim checks.
The exposed block-1 probes and all 48 scored
probes are permanently ineligible as future held-out material. The
answer-bearing score remains owner-only; this note reports aggregate outcomes
without publishing the target probes or answer vectors.

### Response contract for the replication

The completed pilot used parallel `answers` and `confidence_basis_points`
arrays. Its deterministic scorer correctly rejects a numeric confidence paired
with an abstention, but the structured-output schema constrains the arrays
independently and cannot express that cross-array invariant. Two baseline arms
returned all-abstention answers with non-null confidence and were consequently
invalid for one block each. Preserve those completed scores as invalid; do not
repair or reinterpret their outputs.

The forward response contract now uses a per-probe `responses` array whose
items are one of two closed shapes: an answered item with an integer answer
and integer confidence in `0..10000`, or an abstention item with both values
null. The structured-output schema, task commitment, frozen cohort, invocation
receipts, and independent scorer bind this version and schema digest. The
independent scorer retains its pairing check, and the prior parallel-array
contract remains available for replaying the completed pilot. This removes a
known format failure mode; it does not alter the candidate mechanism or count
as evidence that the representations improve cognition.

The CPU-only [source-claim auditor](audit_typed_candidate_representation_source_claims.py)
verified all three supporting citations and the one opposing citation. It
recomputed that the deterministic prescription `output = 2 * input + 1`
matches all three reported correct source observations and not the reported
wrong observation. This verifies the packet's source contrast and formula fit;
it does not independently rescore those old observations. Before target
inference, the scope sidecar recorded
`semantic_applicability_verified: false`; the pilot now provides separate,
task-limited transfer evidence without rewriting that historical record. The
answer-free source-claim audit digest is
`sha256:9ffe685bb1ef5ed9b8dccaeb77a5a0ea7eac392657aa90d31a284417a1981401`.

The post-pilot CPU capacity audit reopened 546 archived cycles and 490 task
plans. After reserving the pilot's 60 fresh v7 values, only 8 globally fresh
values remain in its registered 10–1,000 target range. The separate v8 novel
range has 990,000 unused target values, but the current v7 candidate is not
eligible there. Capacity does not widen candidate scope. The archive has only
two v8-family task digests, and all six condition scores across them are
incorrect; that is failure evidence, not support for a fitted positive rule.
A next-family study therefore needs score-bound v8 source knowledge and a
candidate whose applicability is justified before it can use that large clean
target range. The answer-free capacity audit digest is
`sha256:584374ac27eecae03a8b522b9c0875f2dbadd55667e5030d122b32323640a26d`.

### Reproducible v8 failure-pattern audit

The CPU-only [v8 failure-pattern auditor](audit_novel_range_failure_patterns.py)
now independently reopens the two canonical task plans, all six condition
score records, and all six governed invocation receipts. It recomputes each
score against its task plan and checks the receipt's output and request
bindings before examining answer patterns. The answer-free result confirms
six incorrect outputs across 18 probe-answer pairs, zero input-copy pairs,
zero vectors with a perfect integer-affine fit, zero tasks whose three
condition vectors are identical, and zero truncated outputs. Its digest is
`sha256:5ae1b1f2b864a21140295ded84b0ba8d083ea35973051de8b7800d5d376eca25`.

This rules out using the initial v8 archive as evidence for a stable repeated
wrong rule. It does not show the family is unlearnable or that no other
structure exists. Do not induce an anti-rule from these six failures. The next
high-value evidence should include independently scored successes and failures
on fresh v8 source tasks, or a different family with a complete source contrast
and fresh held-out capacity. Any candidate must remain non-authoritative until
the held-out behavior comparison passes.
