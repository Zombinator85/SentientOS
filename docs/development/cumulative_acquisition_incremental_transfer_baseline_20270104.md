# Cumulative acquisition: incremental transfer baseline

**Status:** CPU-only protocol draft, not frozen or run. It supersedes the
earlier four-arm binary-policy proposal only for the first confirmatory
baseline. It does not replace the broader cognition goal or establish
developmental improvement.

## Why the next comparison changes

The independently scored three-generation #4023 pilot established that its
static and cumulative history arms selected the same strategy on every task.
The seed history changed the generation-2 choice relative to no-history, but
adding outcomes from earlier target generations did not change it further.
All seven arms reached the held-out accuracy ceiling. Thus the unresolved
question is whether adding closed target-generation outcomes can help later
acquisition beyond a fixed relevant source history, on fresh tasks and with
complete costs.

The existing four-arm draft compares no history, raw relevant history,
consolidated relevant history, and irrelevant history. It does not provide a
static relevant-history arm beside a cumulative relevant-history arm. The
first follow-up therefore tests that missing contrast and defers history
consolidation until the baseline is reliable. This keeps the first experiment
focused on cumulative learning, the most direct unresolved result.

Prior evidence remains distinct: #4023 is one three-generation strategy
history pilot; the saved binary-policy v2 pilot is exploratory, showed lower
target-stage label and candidate-evaluation counts for relevant history, but
did not establish lower lifecycle cost or isolate the contribution of later
target outcomes. Neither cohort or roster may be reused.

## Fresh-family overlap blocker

The currently implemented v2 generator cannot satisfy the strict semantic
overlap gate below. A root-only, answer-free metadata audit found four
preserved v1 bundles. All four declare the same target families
(`baseline-target-contains-v1`, `baseline-target-starts-v1`, and
`baseline-target-ends-v1`) and the same source families
(`baseline-source-character-parity-v1`,
`baseline-source-first-token-literal-v1`, and
`baseline-source-last-token-literal-v1`) as the current generator. Two prior
freezes have only partial source and generation-0 no-history process receipts;
one has the completed pilot documented in the private evidence journal; one
has no child process-cost receipts. None is a fresh confirmatory roster.

Changing task nonces, literal values, recurrence contexts, or probe inputs can
remove exact overlap, but cannot make these repeated predicate families
semantically new. Do not freeze or execute another cohort from this generator
while the protocol requires zero semantic overlap with prior binary-policy
families. The next baseline revision must define target and source families
outside the preserved family set, bind a minimum-depth certificate for the
new exact grammar, and perform the answer-free exact and semantic overlap
audit before freeze. Preserve the old bundles and their evidence. This block
does not claim that prior costs or outcomes should be discarded, and it does
not establish cumulative learning.

## Question and estimands

Under fixed acquisition code, strategy candidates, candidate procedure
archive, order, budgets, and evaluator, do independently scored outcomes from
earlier target generations improve the strategy selection and acquisition of
later fresh target families beyond a static relevant source history?

Primary contrasts are cumulative versus static relevant history at target
generations 1 and 2. Report exact held-out accuracy and qualification first.
Compare feedback labels, candidate/probe executions, selector and receipt
work, elapsed time, and lifecycle costs separately. A cost benefit is only
claimed at matched qualification and held-out accuracy. Report no-history and
irrelevant-history comparisons as controls, including any negative transfer.

## Frozen arms

All arms receive the same two versioned binary query policies,
`maximum_entropy:v1` and `first_discriminating_split:v1`, the same candidate
programs, probe order, feedback contract, qualification and held-out inputs,
attempt limits, selector code, and fixed archive digest.

The experiment-only adapter in `work/binary_policy_history_selection.py`
passes the selector's verified policy ID unchanged to the existing binary
query executor. It derives the history archive binding from the candidate
digest set and checks it against the executor receipt, then binds selection
and query digests and work counters. It does not run feedback, qualify
candidates, persist procedures, or score held-out inputs; an end-to-end runner
and OS-isolated custody preflight are still required before a cohort can be
frozen.

| Arm | History visible at each target attempt |
| --- | --- |
| No history | Empty, independently attested inventory; fixed maximum-entropy fallback |
| Static relevant | The frozen relevant-source outcome bank only |
| Cumulative relevant | The same source bank plus all independently closed outcomes from earlier target generations in this arm |
| Irrelevant control | A presealed unrelated-family outcome bank prefix matched in record count to cumulative history at each checkpoint |

The irrelevant bank is generated and scored before targets are exposed. Its
record order is frozen so the prefixes at checkpoints match the cumulative
arm's total record count. The strategy composition of those records is not
forced to match outcomes learned later; that composition is reported and
remains bound to the unrelated source family.

There is no consolidated-history arm in this baseline. The raw-versus-
consolidated comparison follows only if the baseline produces a reliable
history signal and the cost model can account for source verification,
summary construction, and summary reads.

## Task roster and checkpoints

Predeclare two relevant source families with a shared acquisition factor, one
independent source family for the negative-transfer control, and three
distinct target families in a dependent stream. All target families and
answers are excluded from source-history construction. The source bank uses a
balanced, frozen, paired assignment: in each relevant family, run both query
policies on the same two source tasks. This gives two independently scored
outcomes per policy in each relevant source family.

Use **eight** relevant source acquisitions (four under each policy, paired
over four source tasks) and **twenty** irrelevant source acquisitions (ten
under each policy, paired over ten source tasks). Acquire
six matched target tasks per generation for three target generations, with
the same paired task in all four arms. Freeze those counts before generation
or source scoring. A target task must have a distinct recurrence context and
disjoint held-out inputs.

The baseline v2 scorer enforces one declared target-family ID within each
generation and a unique ID across the three generations. It also binds each
ID to a semantic template, and rejects tasks whose terminal predicate does
not match that template. An answer-free witness set distinguishes the three
template functions.

The v2 source adds a narrow semantic family contract for the text
baseline. Generation 0 uses the parameterized `text_contains_literal`
family, generation 1 uses `text_starts_with_literal`, and generation 2 uses
`text_ends_with_literal`. Their reference functions are evaluated on a shared
answer-free witness set; the private cohort binds the witness digests, and
the independent scorer requires every task in a generation to use the
corresponding terminal predicate. The custodian-side generator emits two
tasks at each verified depth for each family and returns an answer-free roster
audit. This distinguishes the declared predicate templates; it is not
evidence that the families transfer to one another or that the baseline has
been run. The v2 cohort and score schemas supersede the unrun v1 draft.

Before freeze, bind the exact task grammar and exhaustively certify the
minimum derivation depth of every task in that grammar. Report the complete
per-task depth distribution by family and generation. Nominal program length
does not count as verified difficulty. If the current finite task family
cannot produce a complete minimum-depth certificate, replace it before
freeze with a family that can; do not weaken the certificate after observing
outcomes.

The certificate must establish actual depth variation, not merely return a
valid certificate for a cohort where every task has a primitive solution.
For the six matched target tasks in each generation, preregister two tasks at
each of minimum depths 1, 2, and 3. Keep that distribution identical in all
four arms and report costs and competence separately by depth and generation.
The independent audit enumerates the entire frozen grammar through depth 3
against acquisition and qualification rows and rejects any task with a
shorter fitting derivation. Held-out inputs and answers are excluded from this
minimum-depth calculation.

The existing `sentientos.text_candidate_grammar:tokens-v1` audit certifies
only its declared finite text grammar and task schema. The binary-policy
preflight establishes that two query policies can choose different probes;
it is not a task-depth certificate. A primitive-only integer-to-Boolean task
family has depth 1 under its primitive predicate grammar and cannot by itself
satisfy the three-depth baseline. If the confirmatory family uses a different
grammar, add and test a bounded exhaustive minimum-depth auditor for that
exact grammar before freeze. Do not infer complexity from operator count,
candidate count, or an answer-free query-policy preflight.

Checkpoint 0 uses source history only. Close and independently score the
entire generation before any result enters cumulative history. Start a fresh
runner process for the next generation. At checkpoints 1 and 2, cumulative
history contains the source bank plus every closed prior target outcome;
static history remains the same source bank. Requalify every earlier acquired
procedure on its sealed retention inputs at each later checkpoint. Holdout
answers remain unavailable to acquisition, selector, and history builder.

The resulting history-size schedule is 8 records for generation 0, 14 for
generation 1, and 20 for generation 2 in the cumulative and irrelevant arms.
Static relevant remains at 8; no-history remains empty. All source records
are still reverified, and their read and verification costs remain charged.

## Custody and execution gates

1. Freeze task-family generator, exact roster, protocol, grammar, code and
   scorer revisions, candidate archive, query-policy revision digests,
   strategy-to-query-policy identity mapping, and cost fields before source
   attempts. Bind every private object by digest without putting its contents
   in Git.
2. Use the existing custodian/oracle/runner OS isolation. The runner receives
   only its arm's authorized history and current task inputs. It cannot read
   answer keys, oracle secrets, other-arm data, or held-out labels.
3. In a disposable preflight, verify read/write separation, blocked access to
   answers and other arms, no network access, and fresh-process continuity.
   A distinct process without an OS permission boundary does not pass.
4. Run an answer-free overlap check against the two prior binary-policy
   cohorts and all source families. Any exact or semantic overlap invalidates
   the proposed confirmatory roster before acquisition begins.
5. The oracle independently checks query and feedback receipts, candidate
   qualification, held-out predictions, retention, and generation closure.
   It releases only sealed closure receipts to the next checkpoint.
6. Bind each lifecycle process-cost entry to its unique request and record
   digests in the private checkpoint. Audit totals from only those bound
   receipts, and report unrelated saved receipts separately. A legacy
   checkpoint without receipt references has unbound costs and cannot satisfy
   the confirmatory cost-accounting gate.

If an existing custody component cannot represent one of these boundaries,
add only the narrow adapter and focused tests required to close that concrete
gap. Preserve the frozen prior cohorts; do not adapt their protocol or rerun
them.

The public four-arm scorer now has an oracle-side, signed per-generation
close operation. It records qualification for every arm and task before
held-out scoring, retains abstentions and failed qualifications in the signed
result, and scores held-out inputs only for qualified candidates. The close
emits no answer values. It does not yet validate selector, feedback-ledger, or
complete-cost receipts. It is a scoring barrier primitive, not an executable
acquisition runner; those bindings remain required before freezing or running
the confirmatory cohort. The semantic family contract and in-memory cohort
generator also do not freeze or execute a cohort.

The four-arm baseline has dedicated `baseline-*` WSL runner identities and
state directories. The existing seven-arm cycle identities are not reused,
so prior or concurrent cycle state cannot leak into this protocol. After
provisioning, run
`python3 tools/preflight_cognition_cycle_os_boundary.py --four-arm-baseline`
inside WSL as root. This uses disposable sentinels; it does not preflight a
real cohort or prove that a cohort has been generated or frozen. The baseline
remains blocked until this OS preflight, overlap audit, and the remaining
scorer and generation-close gates pass.

The in-memory cohort generator now samples one four-literal symbol table for
the whole cohort and uses task-specific neutral input salts to preserve
cross-task input disjointness without changing predicate behavior. The
custodian-side candidate-library builder enumerates the declared one-, two-,
and three-operation target templates over that table for all three terminal
predicate families. It also includes candidate templates for proposed source
families: first-token and last-token literal search over `sequence_text`
inputs, plus text-length parity over `text` inputs as the unrelated control.
The sequence operations are represented directly in the supported typed
grammar; they do not depend on the scorer accepting a text-splitting opcode.
The source relationship is a
design hypothesis, not a transfer result. The 982-candidate archive binds its
digest into the target cohort audit and verifies that every target program is
represented. A custodian-side in-memory builder now produces the proposed
four related (two first-token and two last-token) plus ten parity-control
source tasks, with acquisition, qualification, and held-out inputs. It checks
input disjointness from the generated target cohort, verifies every source
program against the same 982-candidate set, and returns an answer-free audit
binding both the full private source-roster digest and its source
program-manifest digest. The audit binds the planned paired task counts per
query policy: four relevant and ten negative-control tasks each. CPU tests
execute each proposed source procedure on its inputs and confirm both Boolean
outcomes are represented. This is generator validation, not an overlap audit
against prior cohorts or a frozen source roster. No acquisition attempts or
transfer results exist from this roster. The archive omits task rosters, probe
inputs, expected outputs, and custody nonces. The acquisition runner and
signed generation-close archive binding are also still missing.

## Cost accounting and analysis

Record source acquisition, feedback labels, candidate/probe executions,
selection and receipt verification, failed attempts, qualification,
held-out scoring, retention, restart/setup work, and elapsed time. Keep unlike
units separate. Missing measurements are unknown, never zero. Report each
arm's per-generation target costs and shared source/setup costs separately,
then show the complete lifecycle totals without arbitrarily allocating shared
costs among arms.

For each paired target task, report the selected query policy, qualification,
held-out exact count, feedback labels, candidate/probe executions, selection
work, and receipt checks. Report family- and generation-level aggregates with
denominators. Show both the selector behavior and competence: an unchanged
choice is not evidence that outcomes changed selection, and a changed choice
without held-out or cost improvement is not transfer benefit.

Interpretation rules:

- **Incremental cumulative benefit:** cumulative history improves a
  preregistered cost axis at matched competence, or improves held-out
  competence without damaging retention, versus static relevant history on
  fresh target families.
- **Negative transfer:** irrelevant history or relevant history raises cost
  at matched competence, reduces held-out accuracy, or damages prior-family
  retention. Preserve and report it.
- **Null:** choices and outcomes tie, or the small paired cohort is too
  uncertain. Do not convert a tie into a learning claim.
- **Scope:** even a positive result demonstrates transfer of this fixed,
  deterministic acquisition method under this task-family protocol. It does
  not establish model-weight learning, autonomous objective discovery,
  broad cognition, or goal completion.

No GPU, CUDA, or model inference is part of this protocol. The protocol is
not frozen or executable until the implementation pins, custody preflight,
answer-free overlap audit, scorer proof, and independent generation-close
path all pass.
