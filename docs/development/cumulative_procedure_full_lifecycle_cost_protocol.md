# Cumulative procedure learning: full lifecycle cost protocol

## Status

Proposed CPU-only experiment design. This protocol has not been preregistered,
frozen, or run. It reports no experiment result.

## Research question

Does retaining and composing independently qualified procedures reduce the full
cost of acquiring later procedures while preserving exact performance on fresh
held-out tasks after restart?

A reduction in feedback required for a final target is not enough to answer
this question. The comparison must include the cost of acquiring and qualifying
the source procedures, selecting them, searching compositions, correcting
obsolete procedures, and transferring to a later task.

## Comparison conditions

Use one fixed task stream, task order, learner and executor revision, evaluator
schedule, and candidate-search budget. Randomize target assignment before
execution. Seal all qualification and held-out answers until the independent
scorer is authorized to open them.

### Primary history-only ablation

The first causal comparison should hold the available procedure knowledge
constant and vary access to records of earlier acquisition outcomes. Both arms
receive the same frozen procedure archive, exact candidate inventory,
permission inventory, learner and executor digests, task schedule, support and
qualification feedback schedule, and search budget. The archive digest and
candidate roster must match at every target. Keep this baseline archive fixed
through the diagnostic block; newly qualified target procedures do not enter
either arm's candidate library during that block.

The paired arms are:

1. **History enabled:** the selector can inspect independently scored records
   from earlier acquisitions in this block, after verifying their task-profile,
   archive, procedure, and evidence bindings.
2. **History withheld:** the same selector receives the identical procedure
   and permission inventories but cannot inspect any earlier outcome records;
   it uses the preregistered default strategy.

The intervention is access to verified acquisition outcomes. The test asks
whether those records help the system qualify procedures on fresh tasks from
the same declared family, without changing the procedure library or code.
Each arm records its own acquisition outcomes, but only the enabled arm may
reuse earlier records during later selections. The independent scorer receives
the complete sealed records only after execution. In particular, the control
must not receive a treatment-selected procedure, and the treatment must not
receive future task labels or keys.

Count history scans, receipt rechecks, selection work, candidate-example
executions, feedback labels, qualification examples, retries, and abstentions
for every target. Compare both accuracy and the full cost vector. A result
where history improves qualification but increases total measured cost is an
accuracy benefit, not acquisition-efficiency evidence. A result with lower
target-stage cost but higher source or history-construction cost is not a
whole-lifecycle saving. This ablation isolates the effect of accumulated
outcome records; it does not test the benefit of growing the procedure
archive. The sequential retention, sham-archive, correction, and transfer
conditions below remain separate lifecycle questions.

This two-arm ablation does not by itself separate structured history from
ordinary exposure to earlier examples and feedback. If an acquisition arm uses
a context-consuming proposer, preregister a third, matched **ordinary-context
exposure** arm: keep the same frozen procedure archive, candidate inventory,
selector code, and budget, but expose the proposer to a token-bounded packet of
the same prior task and feedback material while withholding the verified
strategy-record bundle from the selector. Bind the packet digest and its
construction cost to the run. Do not include candidate identities or sealed
target outcomes in the packet. If the acquisition path has no context-consuming
proposer, mark this arm not applicable rather than treating fixture summaries
as ordinary learning. This control is required before attributing an advantage
over ordinary exposure to explicit history-guided selection.

The bounded lifecycle protocol accepts up to 134 target tasks in each of its
three generations (402 targets per condition). This expands the configured
capacity only; a 402-task roster has not been generated or executed. A larger
break-even run still requires a source-pinned protocol, a frozen disjoint
roster, complete source and target cost receipts, and independent scoring
before any lifecycle claim.

1. **Retained composition:** acquire and independently qualify source
   procedures, retain them across process restarts, select eligible procedures
   using the frozen selector, and search bounded typed compositions for later
   tasks.
2. **Matched no retention:** pay its own source-stage acquisition and
   qualification costs, then withhold those source procedures from later
   acquisition. Use the same primitive grammar and candidate-evaluation budget.
3. **Matched sham archive:** retain a size-matched archive of incompatible or
   independently qualified irrelevant procedures. Keep search limits and
   feedback rules identical to the retained-composition condition.
4. **Context withheld:** provide no prior procedure packet. Measure
   inappropriate selection and abstention without supplying a source
   candidate.

Conditions must start from the same declared state. No-retention and sham
conditions must not reuse treatment-selected programs. Source and target input
rosters must be disjoint from each other and from all prior exposures.

## Multi-generation sequence

Keep the learning implementation, search bounds, qualification gates, stopping
rules, and output rendering fixed across generations.

Order target tiers by preregistered compositional difficulty, with fresh,
disjoint inputs at each tier. Define difficulty before freezing the roster
using task-specification features such as required composition depth and
operator count, independent of the retained archive or selected strategy.
Report eligible source-pair count separately by condition because history can
change it. Do not reorder tasks after seeing outcomes. Report each tier
separately, since an average can hide negative transfer on harder targets.

1. Acquire source procedure A under a frozen feedback schedule. Qualify it on
   disjoint sealed examples and retain it only after independent verification.
2. Restart each condition from persisted state. Acquire procedure B. Only the
   retained-composition condition may select and compose A.
3. Restart again. Acquire procedure C. The retained condition may select A or
   B using the frozen eligibility and ranking rules.
4. Apply one preregistered correction to an obsolete procedure. Re-evaluate the
   corrected procedure and unrelated retained procedures after restart.
5. Score a fresh transfer cohort in a distinct recurrence context. Open the
   answer key only after run receipts, digests, implementation pins, and
   custody checks pass.

Every stage uses fresh inputs. Investigators do not hand-pick source procedures
after seeing target outcomes. A missing eligible source or exhausted search
budget is recorded as a failure or abstention, not a forced selection.

For the history-only comparison, keep the procedure archive and exact candidate
roster fixed across the matched arms at each target. For the separate
composition lifecycle comparison, allow archive growth only according to the
same frozen qualification and correction rules in every condition that retains
procedures. These contrasts answer different questions and must not be
collapsed into one treatment effect.

## Procedure and qualification controls

Use a fixed, bounded integer-rule language and its reference interpreter as the
only execution path. Freeze the procedure schema, integer bounds, overflow
behavior, maximum composition depth, canonicalization rules, and interpreter
revision before preparing target keys. A first cohort may cap composition depth
at two and the search budget at 128 canonical candidates per stage; finalize
these bounds during preregistration. Count a candidate only when the
interpreter evaluates it against a disclosed acquisition example.

Boolean-output predicates over integer inputs are an appropriate task family
for this design when their implementation is merged and pinned before the
cohort freeze. Keep each task family and input/output type explicit in the
roster and analysis. Do not base a frozen cohort on an unmerged operator branch.
The current Boolean-input-only domain has just two possible inputs, while the
procedure validator requires two distinct held-out inputs in addition to an
acquisition input. Exclude Boolean-input-only targets until qualification can
support that finite domain; this restriction does not exclude text-,
sequence-text-, or integer-input Boolean-output predicates.

Select sources only from a frozen, answer-free inventory. Each candidate digest
and independent qualification receipt must verify. The frozen model identity
and applicability scope must match. Reuse in a different recurrence context
or task family requires separately scored, target-bound transfer evidence;
source-acquisition success alone is not sufficient. Rank eligible candidates
with a preregistered deterministic order. Search only among selected sources
and the frozen primitive grammar. Never use held-out answers to break a tie.

Qualification remains a separate gate after acquisition. A procedure enters
the retained archive only after independent scoring on disjoint examples and
verification of the bound receipt. Context transfer and source qualification
must be recorded separately from target qualification.

The custodian's pre-freeze held-out probe selection may reuse exact execution
states for candidates with the same input and operation prefix. This preserves
the declared candidate grammar, candidate set, complete probe-input pool, and
eight-probe selection rule; it changes only repeated computation. The measured
custodian preparation process cost is bound to the `confirmatory_cohorts_prepared`
stage and remains part of lifecycle accounting.

## Cost ledger

Record measures by condition, generation, task, procedure, and evidence
receipt. Keep the following dimensions separate:

The cumulative-generation helper now accepts a verified strategy-feedback
trace for source acquisition and derives the generation's feedback-label
count from its event rows. It binds that trace to the target task and prior
archive, then rechecks it during generation replay. A bound execution receipt
must describe the same event rows and identity; its elapsed time and peak
memory remain separate cost dimensions. Creation and replay checks for both
receipts are charged as receipt-recheck work. The earlier explicit
count-and-reference input remains for replaying existing archives; new
receipt-driven stages should provide both receipts. This is an accounting and
provenance change, not evidence that experience improved later acquisition.

- Evaluator feedback labels for source and target acquisition.
- Qualification and correction examples disclosed or executed.
- Candidate count and candidate-example executions.
- Model calls, prompt and completion tokens, and backend duration, if a model
  arm is separately authorized.
- Wall-clock runner time, separate from backend and CPU device time.
- CPU/GPU device time and memory when directly measured.
- Archive bytes written, restored, and replayed.
- Selector scans, receipt rechecks, search operations, and failed or repeated
  attempts.
- Search breadth (ordered pairs and candidate-example evaluations) separately
  from search depth (composition depth and any depth-specific expansions).
- Context construction, prompt tokens, and proposer calls for an ordinary
  exposure arm, if that arm is authorized and applicable.
- Held-out validation examples, derived from the independently scored
  task-bound score receipt rather than a caller-entered count.

The retained condition includes the source acquisition and qualification costs
needed to create every retained procedure. The no-retention condition includes
its own source-stage costs. Report source-stage, target-stage, and total
lifecycle values. If a source procedure serves multiple target cohorts, report
its unamortized cost and use only a preregistered allocation for per-target
figures.

Do not combine labels, candidate executions, tokens, time, and storage into an
unweighted scalar. If a scalar is needed, freeze its conversion weights and
sensitivity analysis before the cohort runs. Missing measures leave the
corresponding cost comparison incomplete.

Represent source-selection scans, evidence-receipt rechecks, and ordered-pair
search evaluations as separate typed dimensions in receipt-bound cost records
before a cohort is frozen. Keep receipt rechecks separate from the selector's
general work count. If the current ledger schema cannot express them, add a
versioned extension or companion ledger rather than folding them into
candidate-example executions or omitting them from lifecycle accounting.

## Analysis and claim limits

Predeclare sample size, budgets, exclusions, scoring procedure, matching, and
analysis before any cohort is frozen. Report held-out accuracy, qualification
rates, abstention, correction retention, each cost dimension, and matched
condition differences. Stratify outcomes and costs by the preregistered task
difficulty tiers. Report negative transfer, inappropriate reuse, and fallback
or abstention rates separately for harder targets. Include archive
construction, history construction, context construction, and selector costs
in the lifecycle accounting. Report search-breadth and search-depth effects
separately; do not infer a learned abstraction from fewer candidate checks
unless composition depth or the reusable library itself changes under the
frozen protocol.

For every target, the independent scorer should also decompose acquisition
failures after the run, without returning these diagnostics to either arm:

1. **Candidate coverage:** whether the frozen candidate inventory contains at
   least one candidate that satisfies the sealed qualification examples.
2. **Selection:** when qualifying candidates exist, whether the procedure
   selected by the arm is among them, and how many frozen candidates were
   considered before the selection budget ended.
3. **Qualification generalization:** whether a selected candidate that passes
   qualification also passes the disjoint held-out inputs.
4. **Search exhaustion or abstention:** whether a candidate was not selected
   because the fixed search budget was exhausted or the selector abstained.

Bind this analysis to the exact frozen candidate-inventory digest, target
input-roster digests, selection receipt, and scorer implementation. The scorer
may inspect sealed qualification answers only after both arms have completed
selection and recorded their runs. Held-out answers remain unopened until
selection and qualification records are complete. Report the candidate counts
and all four outcomes separately; do not use an oracle candidate, rank, or
answer to alter a run or grant qualification. This distinguishes a missing
candidate from poor selection and from a candidate that overfits qualification
examples, including when both paired arms have zero accuracy.

Equal held-out performance with lower final-target feedback but no lower
whole-lifecycle cost supports only a target-stage reuse result. Claim improved
acquisition efficiency only if the preregistered full-lifecycle measures are
complete and show lower cost with preserved held-out performance. Transfer
without acquisition evidence remains a transfer result. Fixture tests of
selection, qualification, and archive replay are implementation checks, not
empirical learning evidence.

## Existing implementation boundary

Current CPU workbench components provide bounded composition search, evidence
gated source selection, append-only procedure archives, and receipt-bound cost
vectors: [`bounded composition`](../../work/bounded_executable_procedure_composition.py),
[`source selection`](../../work/qualified_procedure_source_selection.py),
[`procedure archive`](../../work/qualified_procedure_archive.py), and
[`cost ledger`](../../sentientos/durable_learning_cost_ledger.py). They remain
workbench mechanisms. This protocol does not imply that a resident learning
path or the proposed multi-generation comparison has been implemented.
