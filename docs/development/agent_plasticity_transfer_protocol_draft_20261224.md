# SentientOS agent plasticity transfer protocol (draft)

**Status:** CPU-only design draft. This is not a frozen protocol, completed
experiment, or empirical result. No cohort, answer key, or private receipt is
used by this document.

## Research question

Does experience with an acquisition method improve later acquisition of
held-out competence in a task family that was excluded from that experience?
Measure the change at successive fresh-process checkpoints and account for
the cost of successful and rejected acquisition attempts.

The treatment is access to verified records about *which acquisition
strategies worked*. It is not access to the target-family solution, target
answers, or a larger candidate-procedure library. A positive result would be
evidence that the external acquisition method transferred. It would not show
that model weights changed or that the system acquired general intelligence.

## Research basis and limits

- [Agent Plasticity](https://arxiv.org/abs/2610.08902) evaluates held-out
  competence at repeated checkpoints, inherited artifacts, and learning cost.
  Its paper describes a metric for improvement efficiency. SentientOS should
  borrow the trajectory view while reporting its heterogeneous cost measures
  separately; a weighted all-resource scalar would need its own justification.
- [MetaExp](https://arxiv.org/abs/2610.21492) builds verifiable task families
  that preserve shared tools or workflows while changing task realizations,
  and tests domain-excluded transfer. Its reported system fine-tunes model
  parameters. The proposed SentientOS test instead concerns transfer of an
  external acquisition policy under fixed code and fixed model parameters (or
  a deterministic model-free task family); these are different claims.
- [Break It Down, Pass It On](https://arxiv.org/abs/2608.20274) reports that
  skill granularity and representation affect transfer and that skills can
  hurt relative to no-memory controls. This motivates small qualified
  procedures, a no-history arm, and explicit negative-transfer measurement.
  Its reported specificity/abstractness utility score is a candidate
  pre-execution diagnostic, not a substitute for held-out transfer scoring.
- [Learning How to Remember](https://aclanthology.org/2026.findings-acl.1535/)
  treats memory abstraction as a learnable capability and transfers it through
  a trained memory copilot. That is not evidence that SentientOS's current
  untrained CPU selector will transfer. It motivates testing whether the
  external strategy-history method itself transfers, without adding a new
  memory-management subsystem.
- [ContinualSkillBench](https://arxiv.org/abs/2608.03874) finds that retained
  context can rival maintained skills on some tasks. Raw-history and
  consolidated-history arms therefore both matter.
- [AgentCL](https://arxiv.org/abs/2606.02461) distinguishes dependent,
  conventional, and independent task streams. SentientOS should include a
  dependent stream to test positive transfer, a stream with unknown
  dependencies to test ordinary conditions, and independent tasks to expose
  interference. Results from one stream type must not be generalized to the
  others.
- [VEL](https://arxiv.org/abs/2612.18128) motivates verifiable progress
  between episodes. [KEEL](https://arxiv.org/abs/2610.34043) motivates
  verification and correction of accumulated claims. [Learning to Evolve](https://arxiv.org/abs/2612.32082)
  motivates measuring downstream utility,
  though its learned reward and policy-training machinery is outside this
  CPU-only protocol.

These papers inform the design; none establishes SentientOS performance.

The [Agent Plasticity paper](https://arxiv.org/abs/2610.08902) and its
[Berkeley summary](https://bairblog.github.io/2026/12/23/agent-plasticity/)
use held-out gain divided by learning cost and also fit plasticity to a
90%-of-fitted-rise saturation point. The saturation statistic depends on the
curve fit and cost definition; it should not be the headline for a short,
small CPU pilot. Report checkpoint curves and the full cost vector first.
Also distinguish one lineage's repeated checkpoints from independent
replications: a trajectory can show within-lineage cumulative progress but
does not by itself establish cross-task transfer or between-lineage
reproducibility.

## Existing SentientOS substrate

Current `main` has bounded procedure composition and qualification, a
receipt-rechecked strategy-history selector, and a unit-preserving lifecycle
cost ledger. PR #3957 adds a digest-bound consolidated strategy-history input
to the existing experiment-only selector; it is open and all required CI
checks passed at its recorded head. Until it merges, a study using that
adapter must bind the exact PR commit or use only current-main functionality.

The current selector has fixture tests, not evidence of developmental
improvement. This protocol does not add resident-memory writes or runtime
authority.

The selector already accepts an explicit source-profile scope and rejects a
scope containing the current target profile. Therefore relevant and
irrelevant profile histories can use the same selector and pair inventory,
while an empty, independently bound inventory can serve as the no-history
arm. Its outcome schema records qualification status and several cost
dimensions. In the bounded-composition wrapper, however, strategy IDs identify
specific procedure pairs from one frozen archive. Cross-profile selection
with this wrapper tests reuse of pair-outcome history; by itself it does not
demonstrate transfer of an acquisition method to a new task family. The
consolidated path is available in PR #3957 at commit
`95a928a29a51164f829759ca3f16336a1ce73cbb`; bind that exact revision unless
the PR has merged.

An additional current-main callable audit found
`sentientos.experimental_binary_feedback_acquisition`, which chooses a
maximum-entropy binary candidate-output query, and composition search in
`sentientos.experimental_procedural_skill_archive` and
`sentientos.experimental_learner_composition_search`, which enumerate
type-compatible ordered procedure pairs under different archive contracts.
The binary routine is a candidate-acquisition method; the composition
routines are candidate-generation methods. Their input pools, evaluator
feedback, and cost units differ, so they are not a valid pair of strategy arms
under one outcome ledger without a common frozen task and feedback contract.
The current branch's second query policy uses the existing binary feedback
contract instead of claiming that the composition routines form a method
library.

This branch now adds `first_discriminating_split:v1` beside the existing
`maximum_entropy:v1` query policy in the binary-feedback module. Both policies
operate over the same candidate/probe contract, one-bit evaluator response,
and receipt-verification path. A CPU fixture verifies their query choices can
differ and that both replay through the verified feedback sequence. This
establishes a second executable query policy for future comparison; it does
not establish that prior experience selects the better policy, improves
qualification, or transfers across task families. Method-history records
still need an independently scored, family-disjoint source/target study.

This branch now exposes the existing selector's source-profile scope through
the bounded-composition wrapper and tests that records from one profile can
select for a different target profile while the pair inventory is fixed. That
adapter is not in `main` until this branch is reviewed and merged. The test
uses fixture receipts and establishes only the scope-wiring behavior.

The remaining work is a frozen cohort and an independent four-arm runner/
scorer that enforces family exclusion, identical initial archives, checkpoint
restarts, and retention evaluation. It needs a frozen executor map from
method-level query-policy IDs to the two current binary-query implementations,
plus independently scored outcomes that do not reveal or identify the
target-family procedure. These are experimental orchestration and custody
requirements. The shared query-policy implementations do not justify a
second selector subsystem.

## Design

### Task stream and separation of knowledge

Define bounded dependent, conventional, and independent task streams, with
at least two held-out target families in the dependent stream, before freezing
the study. Each dependent family must have task realizations that vary surface
inputs while preserving a declared reusable acquisition factor. Keep
independent families in the campaign as negative-transfer controls; do not
relabel a task as dependent after seeing outcomes. Within each family, prefer
small composable subtasks and qualify their procedures separately before
testing a composed whole-task procedure. Record specificity and abstractness
as descriptive diagnostics, but do not use them to select or exclude skills
after outcomes are known.
Target family identities and all target answers remain absent from the source
history. Use family construction and exclusion checks inspired by
MetaExp, but do not reuse its model-training claim.

Keep these objects distinct in every record:

1. **Acquisition strategy:** a fixed, versioned candidate from a shared
   strategy library. No current-main method-level strategy library or
   executor map has yet been verified. Existing history IDs describe
   procedure candidates/pairs or their semantic outcomes, not stable
   acquisition methods. A study cannot claim method transfer until candidate
   methods are concretely implemented and their IDs are independent of
   source-family winning solutions.
2. **Family procedure:** the executable knowledge acquired for one task
   family.
3. **Outcome evidence:** independently verifiable qualification and held-out
   outcomes tied to a family, strategy revision, archive revision, and task
   roster.

All arms start with the exact same strategy library, procedure archive,
acquisition code, ordering rules, and resource budget. Only the allowed
strategy-history input differs. A strategy candidate that changes during the
study invalidates the affected paired block.

### Four paired conditions

For each target-family block and seed, fork four identical starting states:

| Arm | Strategy-history input |
| --- | --- |
| No history | Empty history; fixed tie-break and fallback policy |
| Raw history | Verified, source-family strategy outcomes in their original records |
| Consolidated history | A verified summary derived from exactly the same raw records |
| Irrelevant history | Equal-sized verified records from predeclared families with no shared reusable factor |

Use the same selector implementation and ranking rule in every arm. The
no-history arm still receives the same candidate strategies and procedure
library. The consolidated arm must be charged for source-record verification,
summary construction, and summary reads. The raw arm must be charged for
record scans and receipt checks. The irrelevant arm must receive the same
history volume, outcome-label count, approximate representation size, and
verification opportunity as the relevant raw arm.

If the current selector cannot safely represent an arm without a code change,
do not emulate it by hand. First add only the smallest schema-bound adapter
and its tests in a separate change; preserve identical selector code across
the experiment arms.

### Bounded CPU pilot candidate

The first method-level pilot can use eight fixed sequence-rotation hypotheses
(`sequence_rotate_left` by amounts 0 through 7) with a common candidate pool.
The maximum-entropy and first-discriminating-split policies already run over
that same pool and a bound probe pool; target feedback remains one bit per
query. Define two source profiles whose task realizations share the
multi-length probe structure, and two excluded target families with distinct
task/context identities and disjoint sequence alphabets. Add an irrelevant
source profile whose single probe makes both query policies observationally
equivalent. The profile-specific source outcomes must be independently scored
and bound to the exact policy revision, archive digest, and costs before they
can enter target selection.

Use three arms for this initial slice: fixed no-history fallback to
`first_discriminating_split:v1`, verified raw history from the two relevant
source profiles, and an equal-count verified history from the irrelevant
profile. Hold the procedure library, candidate order, probe roster, selector,
code, evaluator, and attempt limits fixed. Score a chosen rotation on a
separate length-nine sequence roster that was never queried during acquisition.
Record feedback labels, candidate/probe executions, qualification, held-out
accuracy, elapsed time, and prior-family retention. This pilot omits the
consolidated-history arm until its adapter is available on the experiment's
pinned base; it cannot establish that consolidation adds value.

This candidate family is a bounded test of transfer of a query-selection
method within one deterministic procedure domain. It does not test transfer
to unrelated domains or model learning. Any final target roster must be
generated after this design is fixed, independently scored, and disjoint from
the source families. Design-time fixture simulations that inspect target
answers are excluded from confirmatory evidence.

### Sequential checkpoints

At checkpoint zero, score every arm against the same sealed baseline roster.
Then run a predeclared sequence of acquisition blocks. After each block:

1. Independently score the block's qualification and held-out roster.
2. Persist only artifacts that pass the frozen structural and evidence gates.
3. Start a fresh process for the next block with the arm's allowed persistent
   inventory only.
4. Score the newly acquired family and retest every previously acquired
   family's retention roster.

At least one target family must be excluded from the strategy-history source
bank and serve as the first transfer target. Later checkpoints may use newly
verified experience from prior target families for the next unseen family;
the sequence must never expose the current target's answers or winner before
its acquisition and held-out scoring complete.

The task order, seed roster, attempt limit, feedback schedule, stopping rule,
selector and procedure revisions, verifier versions, and answer-key digests
must be frozen before the first acquisition attempt. Use multiple held-out
realizations per family; a single tiny target block is a pilot, not
confirmatory evidence.

### Outcomes

**Primary competence measure:** exact held-out success rate at each checkpoint
on the currently unseen target family, with denominator and paired roster
shown. Also report prior-family retention at every checkpoint.

**Primary plasticity view:** plot target held-out competence and its change
from checkpoint zero against cumulative learning expenditure. Present
separate curves for candidate-example evaluations, evaluator feedback labels,
elapsed time, and model calls/tokens if a future authorized model arm exists.
Do not sum unlike units. Report gain-per-cost separately for each frozen
resource axis. Do not report a saturation score unless the checkpoint count
and spacing support a predeclared curve fit; always show raw paired checkpoint
scores, uncertainty, and unsaturated curves. A normalized area-under-curve
may be added only if its resource axis and normalization are frozen in
advance and it is shown alongside raw curves.

**Acquisition-method transfer:** compare strategy choice, qualification rate,
held-out competence, and cost for raw, consolidated, and irrelevant history
against no history on paired target blocks. Raw versus consolidated isolates
representation and amortization; relevant versus irrelevant history tests
whether outcomes transfer rather than mere record volume driving behavior.

**Complete cost vector:** include source-task and feedback acquisition;
candidate queries, candidate-example executions, and procedure-pair checks;
selector scans and ranking work; receipt verification; summary construction
and reads; qualification; failed and rejected attempts; process restarts;
archive maintenance; held-out evaluation; and elapsed time. Missing receipt
measurements remain unknown, never zero. Report source preparation costs
separately from per-target costs and include both in lifecycle totals when
their units permit.

### Inference and custody

The initial study is CPU-only and model-free if the task family can test
strategy acquisition deterministically. If model inference is later needed,
freeze model identity, prompt construction, generation settings, and weights;
run it only after explicit GPU authorization. Never mix those results with a
CPU-only run without a separately labeled arm.

Keep frozen prompts, answer keys, raw outputs, private receipts, and custodian
records outside Git. A scorer independent of the acquisition runner must bind
the frozen roster and implementation digests, verify every pair, and retain
an immutable score record. Public documentation may contain aggregate counts
and a sanitized digest binding only after custody review.

## Decision rules

- **Evidence of transfer:** relevant history improves target held-out
  competence or reduces a preregistered acquisition cost at matched
  competence, across paired seeds, while using the same strategies and code.
  State which resource axis improves; do not claim a universal efficiency
  gain.
- **Evidence for consolidation:** consolidated history retains the raw arm's
  target competence and has a lower predeclared lifecycle cost on at least one
  resource axis after source verification and summary construction are
  charged.
- **Negative transfer:** relevant or irrelevant history lowers target
  competence, raises acquisition cost at matched competence, or degrades
  previously acquired-family retention. Report it as a result.
- **Null result:** if arms tie, target acquisition fails, or sample size is
  insufficient, report the paired counts and cost vector without asserting
  plasticity.
- **Qualification is not transfer:** qualifying a source procedure on a
  target does not establish that strategy-history improved target acquisition.
  Transfer requires the frozen acquisition and held-out endpoints.

## Preflight checklist before freezing a cohort

- Task-family generator, shared factor, family exclusions, and target roster
  are specified and independently checked for overlap.
- All four arms receive identical strategy candidates, procedure library,
  selector code, attempt budget, and task order.
- Relevant, irrelevant, raw, and consolidated histories have bound digests;
  summaries are derived from the declared raw bank and leak no target answers.
- Baseline and every checkpoint have sealed independent held-out rosters.
- Cost fields and missing-measurement rules are fixed; failed attempts count.
- Fresh-process restart and prior-competence retention are exercised in a
  CPU-only harness before any cohort is frozen.
- Independent scoring authority, key custody, and stop conditions are
  assigned without exposing held-out answers to acquisition.

Until these gates pass, this remains a design draft and no developmental
trajectory or agent plasticity result should be reported.
