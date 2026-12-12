# Context-bound executable strategy transfer: successor design

**Status:** prospective CPU design for a separately versioned study. It does
not modify the frozen V8 study, create target tasks, open answer keys, run a
model, or grant resident execution authority.

## Question

After score-bound source evidence yields a unique rule inside SentientOS's
bounded integer DSL, can a separately verified target-context assignment
admit that rule for a fresh hidden-rule task, and can the bounded interpreter
apply it accurately to that task's probes? How does that deterministic result
compare with Hermes receiving the same context-gated rule as guidance?

This isolates a knowledge-application comparison. It does not test whether the
model learned the rule, whether the executable candidate generalizes across
source memories, or whether either mechanism should enter resident cognition.

## Evidence-informed boundary

The completed
[`receipt-bound copy-error study`](history_rule_copy_error_feedback_study_20261207.md)
is direct negative evidence for one natural-language intervention: on 36
positive-task probes, rule-only guidance produced 24 correct answers and no
input copies, while adding a reminder about prior copying produced no correct
answers and 24 copies. The six negative controls were unchanged. This is one
synthetic cohort and does not show that all feedback is harmful, but it makes
the specific reminder a poor default for this successor. The model guidance
arm therefore tests the owner-approved rule without that copy-error warning;
the interpreter arm tests whether a bounded, verified application path can
produce correct outputs without depending on the model to obey a warning.

This separation also follows useful distinctions in prior memory research:
[AutoGuide](https://arxiv.org/abs/2403.08978) makes guideline applicability
conditional on context, while [PlugMem](https://arxiv.org/abs/2603.03296)
represents propositional facts separately from prescriptive knowledge.
[ReasoningBank](https://arxiv.org/abs/2509.25140) derives strategies from
self-judged successes and failures; [ExpeL](https://arxiv.org/abs/2308.10144)
reports that adding free-form reflections can disadvantage insight
extraction. SentientOS's stronger boundary is to ground candidate lessons in
owner-verified, independently scored evidence and recheck applicability before
the prompt or interpreter receives them. These papers motivate the design;
they do not establish that this SentientOS mechanism works.

## Why this needs a new version

`work/executable_developmental_candidate.py` deliberately binds a candidate
to the exact task digest and probe-set digest from which it was induced. The
120/120 modular comparison therefore demonstrates exact-task execution only.
The V8 owner gate can select a source rule for a matching stable recurring
context, but its certificate explicitly records `execution_authority: false`
and its output is a prompt guideline. Reinterpreting either artifact as
permission to execute on another task would erase a boundary the existing
work intentionally enforces.

The successor must keep the source candidate immutable and issue a distinct,
target-specific experimental execution plan only after source provenance and
target applicability have both been reverified. It must not broaden the old
candidate's activation scope, edit V8 artifacts, or turn a research permit
into a resident capability.

## Frozen comparison

Use a fresh versioned target cohort, prepared only after the V8 study has been
scored and its outcome interpreted. Bind all source, target, owner, renderer,
executor, runner, receipt, and scorer fingerprints before target generation.
Use 64 freshly generated recurring target tasks with 12 answer-free probes
each, unique task digests, and probe inputs disjoint from all source plans and
every other target task. Keep the existing task-level sign-test analysis and
stopping rule; the 12 probes are repeated observations, not independent
sample units. Independence among task-level outcomes remains a design
assumption and must be stated as such in the report.

For each target, prepare these bounded outcomes:

1. **Model current-only:** target question without source guidance.
2. **Model owner-approved guidance:** the exact source rule and provenance
   projection admitted by the context gate.
3. **Experimental interpreter:** outputs from the same source rule, but only
   through a new per-target experimental execution plan described below.

The two model arms use the same target request, model/runtime settings, output
contract, and governed receipt checks. Counterbalance their order from a
precommitted seed. The interpreter is deterministic and consumes no model
call. It is a comparison arm, not an agent or independent source of truth.

Changed, unseen, and foreign-recurring contexts are selector controls only.
The owner gate must withhold the candidate before plan creation; no
experimental execution plan may be emitted for those targets. Where history
is withheld, paired model prompts must be byte-identical. Controls do not
increase the 64 recurring task-pair sample size.

## Experimental execution-plan contract

Create a new schema and module rather than changing the V8 certificate or the
existing exact-task candidate. The plan should bind all of the following:

- source candidate digest, source evidence digest, source task-family ID,
  source rule digest, DSL version, and reference-interpreter identity;
- target request digest, target task digest, exact target probe-set digest,
  target context ID and status, and context-owner receipt digest;
- retrieval-decision digest and the source/target owner-proof digests;
- exact executor source digest, result schema, output limit, and the fixed
  no-I/O execution posture;
- an explicit scope label such as `experimental_target_task_only`, with
  `resident_integration: false` and no production execution authority.

The plan issuer must verify the target owner and source owner independently.
The target-owner verifier consumes only the answer-free target request,
context-owner roster/key, and their bound receipt; it must not open target
answer keys or held-out outputs. Source-owner and target-owner records are
separate verification roles, not proof of independent human authorship or an
independent oracle. The retrieval gate may select only when both contexts are
owner-verified, stable, and
identical; the family matches; the target task digest is absent from the
source-task roster; and source/target probe sets are disjoint. A mismatch,
missing receipt, ambiguous candidate, or unsupported DSL node means no plan.
There is no fallback to free-text execution, model-generated code, or a second
candidate.

The executor accepts only the validated plan, the source candidate's
allowlisted rule node, and the exact probe vector named by the plan. It calls
the existing reference interpreter for each probe and emits a receipt binding
the plan digest, candidate digest, probe digest, executor fingerprint, and
ordered output-vector digest. It must not accept arbitrary Python, read
workspace files, open target keys, select tasks, or write resident memory.
The experiment coordinator may dispatch only plans in the frozen cohort; the
target-specific plan is not reusable for a sibling task or a changed probe
set.

The output receipt must say that scoring keys and held-out outputs were not
read, model inference was not performed by the interpreter, and resident
integration did not occur. These are auditable posture claims, not signatures
or proof by themselves; the scorer must revalidate every binding from the
frozen plan and source artifacts.

## Scoring and interpretation

After the complete 128-call model roster and all 64 execution receipts pass
their frozen completeness and identity checks, independently score all three
outcome vectors against the still-private target keys. Primary comparisons are
task-level exact-accuracy difference for history-guided versus current-only
model answers, and executor versus each model arm. Secondary outcomes include
per-probe accuracy, abstention, wrong-answer and input-copy rates, task ties,
execution-plan exclusions, and all protocol deviations.

An executable win would show that the source-verified rule matched the
registered synthetic context assignment and that the bounded interpreter
applied it correctly to these held-out tasks. It
would not show that the model adopted the rule, that the rule applies in
another context, or that a persistent strategy should be installed. A model
win would still be conditional on this source candidate, context, model, and
task family. One source memory cannot establish cross-memory generalization.

Do not claim the interpreter's exact accuracy as evidence of resident
cognition. Keep evidence induction, applicability authorization, execution,
and subsequent model behavior as separate recorded events. Any eventual
resident integration requires a later authority review and an independent
evaluation of subsequent cognition; this study grants neither.

## Gates before any inference

- Finish and score V8 under its own frozen protocol; do not reuse its target
  tasks as V9 outcomes.
- Precommit the complete fresh cohort, source candidate, sample size, task
  generator, owner roster, context controls, arm order, runtime, executor,
  scorer, exclusions, and output paths.
- Audit rendered model prompts and executor inputs for target-rule leakage;
  confirm target keys and expected outputs are unreachable from preparation,
  owner verification, tokenization, execution, and receipt validation.
- State plainly that synthetic source and target construction does not provide
  independent oracle authorship; owner-role separation and sealed keys are
  protocol controls, not evidence of independent authorship.
- Verify that every recurring execution plan is minted only after both owners
  approve, while all negative-control targets produce no plan.
- Validate all model receipts and interpreter receipts before opening any
  target key. Any incomplete pair or custody failure blocks scoring; no
  observed-outcome-dependent retry or cohort reduction.

The current GPU pause does not block this design work. No V9 cohort or plan
has been created, and no inference or execution has been performed.

## CPU implementation checkpoint — 2026-12-09

`work/context_bound_experimental_execution.py` now contains the target-scoped
plan issuer, bounded in-memory executor, and deterministic receipt verifier.
Plan issuance calls the existing source and target owner verifiers and the
same-context retrieval gate. The executor admits only the affine node in the
registered integer DSL, binds the exact 12 target probes, and recomputes its
own and the reference interpreter's source fingerprints before execution.
The public execution coordinator reruns both owner gates and requires the
resulting target-specific plan to equal the supplied plan before dispatching
to a private pure in-memory interpreter core. Owner-gate file reads are
limited to the bound source and target context inputs; the interpreter core
does not read workspace files or scoring keys. This prevents caller-created
proof objects with self-consistent digests from authorizing dispatch.
The issuer also requires the private V8 score receipt and checks its status,
score digest, pinned r6 precommit and execution-plan digests, and complete
128-call / 64-task paired roster, scored task rows, and answer-key binding
roster before it can mint a successor plan.
Receipts remain experimental evidence; their digest and embedded owner proofs
are not signatures or independent authorization. No cohort, target plan,
execution receipt, model call, or target answer-key read has occurred. This
implementation does not change the V8 protocol or its frozen artifacts.

### Additional source audit: predecessor receipt authentication (2026-12-08)

The current issuer's V8 score-receipt check validates schema, status, the
receipt's self-reported digest, cohort shape, arithmetic consistency, and its
claimed r6 bindings. It does **not** independently authenticate the receipt
against an immutable digest or re-run the V8 scorer from its source-bound
inputs. Since the digest is unkeyed and included in the same caller-supplied
file, a fabricated but internally consistent receipt could satisfy this
prerequisite. The check is therefore structural validation, not proof that the
V8 score receipt was genuinely produced by the frozen scorer.

Do not issue a successor execution plan from this implementation yet. After
V8 is genuinely scored, the successor precommit must bind the exact V8 score
receipt file digest (and the source audit must verify the scorer's production
path), or the issuer must revalidate the V8 score from its bound source
artifacts and receipts. The bound digest must come from the frozen successor
precommit, not from an unanchored call-site argument. No V8 run or score
receipt is available now, so this gate cannot yet be satisfied. This is a
provenance limitation in the experimental workbench, not evidence of a defect
in resident cognition or of an invalid existing V8 result.

The V8 scoring implementation is source-bound by the frozen
precommit: its implementation hash roster includes both
`score_context_bound_history_v8.py` and `context_bound_history_v8_scoring.py`,
and `score()` rebuilds the frozen plan before it reads target keys. This pins
the scorer code but does not authenticate a later score file: a caller can
still construct a self-consistent receipt without running that code. The
issuer now fails closed while `V8_SCORE_RECEIPT_FILE_SHA256` is unset. After
V8 scoring, the exact score-file SHA-256 must be anchored in this source and
the resulting source fingerprint frozen into the successor precommit before
any successor target is generated. Plan issuance compares the receipt file
against that source-anchored value. The successor precommit must also record
the matching receipt-file digest explicitly. The successor plan carries
the verified V8 execution-receipt,
prompt-pair-manifest, and prompt-fit receipt digests alongside the score
and plan digests, preserving direct links to every upstream result used by
the gate.

### Ordering clarification

The current `_verify_v8_score_receipt()` call is inside `issue_plan()`. That
function accepts an already-created target request and target-owner receipt,
so this call blocks successor plan issuance but does not enforce the earlier
target-generation boundary. No V9 target generator, precommit issuer, or V9
target cohort exists yet; therefore this is a required future ordering
invariant, not a guarantee implemented by the current issuer. Once a genuine
V8 score receipt exists, the V9 preparation path must verify its exact bytes
against the precommitted score-file SHA-256 before writing any target task,
request, key, or owner receipt. The V9 precommit must bind that digest and the
verifier/source fingerprints before target generation. Plan issuance must
then repeat the score-receipt verification. Until that path exists and is
source-reviewed, do not claim that score verification precedes target
generation.

A follow-up source review tightened this prerequisite to the exact V8 score
receipt v1 field set, exact call/key/task-row shapes, bounded per-task outcome
counts, confidence-summary nullability, and consistency between per-task
metrics, task-level sign-test summary, and aggregate counts. Unknown fields
are rejected so an extended receipt cannot smuggle answer material into a
later plan. This is a source contract correction only; no score receipt exists
to exercise the gate, and no test or inference was run.

At 2026-12-09 03:04 UTC, the private r6 directory contained the frozen
precommit and target cohort but no execution directory or score receipt. The
new prerequisite therefore cannot pass in the current state; no V9 plan was
issued. This check read directory metadata and plan metadata only, not target
answer keys or outputs.

### Status update — 2026-12-12

The V8 r9 score is now available. Its raw score-receipt SHA-256 is
`94bcc3e753f619e5d3d9f29fb5459b1e4784a71b838f4487e1b0ca15203111c2`, and
that exact value is source-pinned with the r9 precommit and execution-plan
digests in `context_bound_experimental_execution.py`. The V8 r9 report records
497/768 correct in the history-enabled arm and 0/768 in current-only, while
also recording that resident integration and cross-memory generalization were
not established.

The V7 successor preparation path now calls the pinned score verifier before
writing its source bundle and before generating target tasks, requests, keys,
or owner receipts; it records the verified source fingerprints in its frozen
precommit. The completed successor report records 565/768 correct in the
history-enabled arm and 0/768 in current-only. This is evidence that the
history condition affected answers on that cohort, not evidence of durable
learning or resident cognition improvement.

Source attribution for that successor remains incomplete: two of the 50
precommitted implementation byte sequences could not be recovered from the
inspected worktrees or reachable Git-ref history. Preserve the result and its
file-fingerprint provenance, but do not claim exact clean-commit source
reproducibility. The separate V8 response-v3 cohort scored on 2026-12-12 has a
different execution plan and receipt hash; it is not the r9 receipt and cannot
substitute for it in the successor gate. No resident integration or cumulative
learning claim follows from either result.
