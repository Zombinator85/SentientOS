# Cumulative acquisition: incremental transfer baseline

**Status:** The first fresh-family, four-arm CPU cohort is frozen and its
three generations have independent close scores. Child-process cost receipts
have been reloaded and audited; coordinator-inclusive lifecycle costs remain
incomplete. This small pilot does not establish persistent developmental
improvement or complete the broader cognition goal.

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
history pilot. The saved binary-policy v2 CPU pilot is also exploratory, not a
fresh-family confirmatory result. Its independent closes qualified all six
tasks in every arm and generation. Each arm had the same target feedback-label
and candidate-example-evaluation totals within a generation (18 and 924 in
generation 0, 18 and 1,140 in generation 1, and 17 and 1,342 in generation
2). Cumulative history selected `first_discriminating_split:v1` in generation
1 while static history stayed with `maximum_entropy:v1`; cumulative returned
to maximum entropy in generation 2. Thus earlier outcomes changed one
selection, but this pilot showed no target feedback or candidate-evaluation
advantage over static history and no persistent change. A post-hoc audit
reloaded and verified all 640 child process-cost receipts and bound the three
close packets. Coordinator-inclusive lifecycle cost was not preserved because
the original orchestration stopped at the cost-reducer binding error. Neither
this cohort nor its roster may be reused.

## Fresh-family and custody gates

The preserved inventory now contains five bundles. The first v3 in-memory
proposal used target moduli 3, 4, and 5, relevant-source moduli 6 and 7, and a
sequence-length-parity negative control. Its answer-free overlap audit found
six exact target-program matches and 54 exact source-program matches against
preserved bundles. It found no semantically indistinguishable nonidentical
pairs. The exact-match gate correctly rejected that proposal; none of those
throwaway task values was frozen or executed.

The current v3 proposal uses target moduli 8, 9, and 10, relevant-source
moduli 11 and 12, and a sequence-contains-literal negative control with a
distinct marker per task. Its in-memory sample audit compared 18 target and 14
source programs against all five preserved bundles and across the fresh
roster: 3,439 same-input-type comparisons, zero exact matches, and zero
undistinguished pairs. The custodian then froze a separately generated exact
roster with that same audit bound into its freeze. The independent scorer
closed all three generations. The sample audit did not substitute for the
frozen-roster audit.

A root-only, answer-free metadata inventory confirmed four preserved v1
bundles, each with 18 target tasks and 14 source tasks; the later v2 bundle
brings the preserved inventory to five. The four v1 bundles bind the same
three target family IDs and terminal operations (`text_contains_literal`,
`text_starts_with_literal`, and `text_ends_with_literal`), and the same three
source family IDs and terminal operations (`text_length_parity`,
`sequence_first_contains_literal`, and `sequence_last_contains_literal`).
Primitive-family witness checks alone did not catch the exact modulo-program
reuse; only the pairwise program audit did. The exact audit is now part of the
frozen v3 receipt.

A prior throwaway pairwise screen is superseded by the overlap failure and
corrected sample above. The custodian freeze path audits the exact generated
target and source rosters against every sealed prior bundle before writing a
freeze, and binds a digest-only audit receipt into the freeze. The independent
scorer checks that receipt and the pinned audit implementation. The current
sample result does not stand in for the audit bound to an eventual freeze.

### Candidate family and generator status

CPU implementation now includes `text_length_modulo` in the typed procedure
runtime, independent scorer, and model-free proposal search. The v3 cohort
generator makes 18 target tasks balanced over depths 1, 2, and 3. Its pinned
grammar has all residues for each generation modulus and two ordered cohort
rewrites: symbol 0 to symbol 2, then symbol 1 to symbol 3. The independent
minimum-depth certificate exhaustively checks the matching finite grammar
against acquisition and qualification labels only, and fails closed at its
candidate bound. The fixed archive contains the corresponding target
programs, two related source families at moduli 11 and 12, and a
sequence-contains-literal negative control. Its in-memory builder produced 14 disjoint source tasks in
three repeat checks. These are generator and fixture checks, not a frozen
cohort, independent score, acquisition-cost result, or learning result.

The v3 generator certified two target tasks at each minimum depth 1, 2, and 3
per generation. The frozen cohort passed its exact-roster overlap audit and
all three independently scored generation closes. Child-process costs were
reconciled after the orchestration's outer reducer stopped on close-result
binding. Coordinator-inclusive lifecycle cost remains unavailable, so the
complete cost gate is not yet satisfied.

### First v3 pilot result

All four arms qualified 6/6 tasks and scored 18/18 held-out examples in every
generation. The cumulative and static relevant-history arms tied in
generation 0. In generation 1, cumulative history selected
`first_discriminating_split:v1` while static history kept
`maximum_entropy:v1`; cumulative used 12 feedback labels and 2,136
candidate-example evaluations versus static's 17 labels and 2,206
evaluations. Generation 2 returned to maximum entropy in the cumulative arm
and tied static at 18 labels and 2,436 candidate-example evaluations.

Receipt-bound target child-process cost, including selection and acquisition
calls, was:

| Generation | No history wall / CPU s | Static relevant wall / CPU s | Cumulative relevant wall / CPU s | Irrelevant wall / CPU s |
| --- | ---: | ---: | ---: | ---: |
| 0 | 11.53 / 5.01 | 15.67 / 7.89 | 15.63 / 7.91 | 15.82 / 8.14 |
| 1 | 11.37 / 4.98 | 15.94 / 8.34 | 12.26 / 6.36 | 15.47 / 7.83 |
| 2 | 11.10 / 4.96 | 16.51 / 8.32 | 16.78 / 8.87 | 16.67 / 8.65 |

Across the three generations, cumulative history used 47 feedback labels and
6,562 candidate-example evaluations versus static history's 52 labels and
6,632 evaluations. Its summed target child-process wall time was 44.66 s
versus 48.12 s; summed child CPU time was 23.14 s versus 24.55 s. These are
pilot observations, with six paired tasks per generation. The generation-1
cost reduction is matched by qualification and held-out accuracy, but did not
persist into generation 2. It is an initial cumulative-acquisition signal,
not evidence of durable learning or a general efficiency gain.

Shared child-process costs were setup 17.97 s wall / 17.88 s CPU; maximum-
entropy source acquisition 11.35 / 4.96; first-discriminating-split source
acquisition 10.95 / 4.80; source close 0.47 / 0.26; and generation closes
2.17 / 2.00, 2.07 / 1.86, and 2.22 / 2.05 for generations 0, 1, and 2.
Across all scopes, the post-hoc reducer verified 622 unique child receipts,
complete task coverage, and all signed close-result bindings. Coordinator
measurements were not returned by the original orchestration, so these sums
are not end-to-end lifecycle times.

The next experiment should replicate the generation-1 contrast on fresh
families under the corrected cost reducer pinned before freeze, with
coordinator-inclusive costs preserved. Do not reuse this cohort.

### Fresh-family v4 replication

The next CPU cohort used target length-modulo families 13, 14, and 15, a
related modulo-16 source family, and an unrelated sequence-composition control
that rotates left once and tests whether the new first token contains a
literal. A first in-memory source proposal using moduli 6 and 7 was rejected:
four source programs exactly matched preserved programs. The corrected roster
passed the answer-free audit against all six preserved bundles with 4,023
same-type comparisons, zero exact matches, and zero unresolved semantic
pairs. The audit did not access answers or probe rows. The roster then passed
its minimum-depth and candidate-archive coverage checks before freeze.

All four arms qualified 6/6 tasks and scored 18/18 held-out examples in each
generation. Cumulative history selected `first_discriminating_split:v1` for
all six generation-1 tasks; every other arm selected `maximum_entropy:v1`.
The cumulative arm used 13 feedback labels in generation 1 versus static
history's 18. In generations 0 and 2 both relevant-history arms used 18.
Across all three generations cumulative used 49 labels versus static's 54.
The selection difference therefore replicated on fresh modulo-defined task
families, while the generation-2 return to the static strategy persisted.

Receipt-bound target child-process costs, including selection and acquisition,
were:

| Generation | No history wall / CPU s | Static relevant wall / CPU s | Cumulative relevant wall / CPU s | Irrelevant wall / CPU s |
| --- | ---: | ---: | ---: | ---: |
| 0 | 10.69 / 4.96 | 15.14 / 8.11 | 15.14 / 8.20 | 15.13 / 8.19 |
| 1 | 10.69 / 5.03 | 15.04 / 8.24 | 12.26 / 6.60 | 15.09 / 8.17 |
| 2 | 10.80 / 5.15 | 15.40 / 8.51 | 15.90 / 8.80 | 15.25 / 8.29 |

Cumulative target child work summed to 43.29 wall / 23.60 CPU seconds, versus
45.58 / 24.86 for static history. The generation-1 reduction was 2.79 wall
and 1.64 CPU seconds; generation 2 cost 0.50 wall and 0.29 CPU seconds more
than static. These are six-task-per-generation pilot measurements. They do
not establish persistent efficiency improvement.

The complete lifecycle cost gate passed. The reducer reloaded and bound 638
child receipts, verified all task scopes and signed close results, and
reported child totals of 218.61 wall / 128.87 CPU seconds. Shared child costs
were setup 25.42 / 25.78, source acquisition 19.46 / 8.22, source close 0.47 /
0.23, and three generation closes 6.76 / 6.39 wall / CPU seconds. The
coordinator measured 228.48 wall / 3.83 CPU seconds for setup and lifecycle,
then 0.23 wall / 0.24 CPU seconds for reduction, with a 35,352,576-byte
resident-memory high-water mark. Parent elapsed time includes child execution;
do not add child wall sums to the parent wall time.

The matching generation-1 strategy change and five-label reduction in v3 and
v4 justify moving beyond another same-family replay. The next comparison
should test whether accumulated experience transfers across a structurally
different task grammar, while preserving the now-working complete cost gate.
The present evidence remains limited to the declared modulo/composition
families and does not show persistent benefit in generation 2.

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
candidates, persist procedures, or score held-out inputs. The separate trusted
driver and lifecycle supervisor compose those operations with the isolated
runner and oracle. That orchestration has CPU fixture coverage. The
disposable OS preflight passed, the exact frozen roster passed the answer-free
preserved-bundle overlap screen, and all three generations were independently
closed and scored. The post-hoc child-cost audit passed; the coordinator cost
gate remains incomplete.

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

The public four-arm scorer has an oracle-side, signed per-generation close
operation. It records qualification for every arm and task before held-out
scoring, retains abstentions and failed qualifications in the signed result,
and scores held-out inputs only for qualified candidates. The close emits no
answer values. The lifecycle supervisor separately verifies selector replay,
feedback receipts, and the runner packets before invoking this close. Its
process-cost reducer reloads and verifies child receipts. It extracts the
terminal acquisition-receipt digest and feedback-label count from the
runner-owned response packet after checking its owner, mode, name, and digest,
then checks the task cost rows
and requires exactly that many paired runner and oracle feedback receipts.
The reducer also reloads each oracle result packet by its exact saved name,
verifies the outer response-file digest and the packet's internal digest, and
binds that packet to the corresponding signed source/generation close result.
Focused regressions reject missing feedback pairs, caller-supplied count
changes, and close-result digest mismatches. The oracle close operation's local
complete-process-cost flag remains false; the outer lifecycle now combines
verified child receipts with separately measured supervisor CPU and elapsed
time for setup/acquisition and receipt reduction. It marks the full gate true
only when both child-receipt coverage and coordinator measurements are
present, including a coordinator resident-memory high-water measurement in
WSL/Linux. A platform without that measurement leaves the gate false and
reports memory as unknown, not zero. The first real v3 lifecycle's child costs
were independently reloaded and verified after the orchestration stopped at a
close-binding mismatch. Its coordinator measurements were not returned, so
the full cost flag remains false. Both response-pointer corrections must be
included in the implementation pin for the next fresh cohort.

The four-arm baseline has dedicated `baseline-*` WSL runner identities and
state directories. The existing seven-arm cycle identities are not reused,
so prior or concurrent cycle state cannot leak into this protocol. The
disposable four-arm OS boundary preflight has now passed against the current
WSL identities. It verified each runner's own-input access, denial of private
and other-arm data, oracle-only score access, runner memory/environment
isolation, network isolation, restart continuity, and sentinel removal. The
preflight ran before the current freeze; repeat it after identity or
permission changes and before any new freeze.

The v3 in-memory candidate archive binds all target and source task programs
to a fixed digest. The source builder uses two relevant text-length-modulo
families and a sequence-contains-literal negative control, with acquisition,
qualification, and held-out probes. It checks cross-source and target input
disjointness and verifies that every source program appears in the archive.
The archive omits task rosters, probe inputs, expected outputs, and custody
nonces. The frozen v3 roster passed the exact overlap gate and its independent
generation closes passed. The next fresh-family run must pin the corrected
cost reducer before freeze and preserve coordinator measurements.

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

No GPU, CUDA, or model inference was used. The exact v3 roster and generation
closes passed their gates. Coordinator-inclusive lifecycle-cost attestation
remains incomplete, and the pilot's one-generation cost signal needs
replication on new families before it can support a broader learning claim.
