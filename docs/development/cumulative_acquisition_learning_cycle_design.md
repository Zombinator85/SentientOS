# Cumulative acquisition learning cycle: design and current gates

## Purpose

Test whether experience acquired by SentientOS improves later acquisition
efficiency under fixed, independently measured resource budgets. The endpoint
is a repeated developmental trajectory: each generation must acquire
qualifiable knowledge, retain it across restart, use it on new tasks, and make
the next generation cheaper to acquire without reducing accuracy. Prompt
effects, larger archives, or perfect isolated held-out scores do not satisfy
that endpoint.

## Research implications

- [ContinualSkillBench](https://arxiv.org/abs/2608.03874) reports that ordinary
  retained context and feedback can perform similarly to explicit skill
  maintenance on some benchmarks. It also finds selective skill benefits for
  reusable procedures and precise outputs. A SentientOS study therefore needs
  an exposure-only control alongside structured procedure and history arms.
- [When Continual Learning Moves to Memory](https://arxiv.org/abs/2604.27003)
  finds that external memory shifts rather than removes the stability-plasticity
  problem. Abstract procedures transfer more reliably than detailed traces in
  its tested settings, while negative transfer harms harder tasks. Report
  difficulty-stratified interference and keep applicability checks in front
  of reuse.
- [Bayesian Program Learning by Decompiling Amortized Knowledge](https://proceedings.mlr.press/v235/palmarini24a.html)
  separates search breadth reduction from search-depth reduction through
  program abstractions. SentientOS should measure candidate evaluations,
  composition depth, and qualification cost as separate quantities.
- [DreamCoder](https://arxiv.org/abs/2006.08381) alternates library growth and
  search guidance. This motivates testing whether verified procedure reuse
  and acquisition-history guidance help each other; it does not justify
  assuming recursive improvement in SentientOS.
- [OOPS](https://arxiv.org/abs/cs/0207097) is a close historical analogue:
  it incrementally reuses earlier executable solutions and searches both
  task-solving programs and search procedures. SentientOS's current archive
  and history selector do not implement OOPS's universal search or its
  optimality claims. The relevant testable connection is whether verified
  prior procedures or strategy records lower later acquisition cost at
  unchanged qualification and transfer accuracy.
- [PowerPlay](https://arxiv.org/abs/1112.5309) adds a stronger developmental
  criterion: jointly find a new task and solver modification, verify the new
  solver still handles all earlier tasks, and verify the predecessor fails
  the new task. The current fixed, externally generated three-generation
  cohort does not search for its own tasks or establish predecessor failure.
  The current roster audit verifies increasing reference-program length and,
  for generations 1 and 2, excludes every shallower candidate in the declared
  `sentientos.text_candidate_grammar:tokens-v1` that fits acquisition and
  qualification rows. Held-out rows are not used in that minimum-depth audit.
  This is a finite-example, finite-grammar certificate; it does not establish
  equivalence over the full input domain or greater empirical task difficulty.
  Treat the cycle as externally tasked cumulative acquisition, and make no
  autonomous task-invention or PowerPlay-style preservation claim. A future
  task-invention study would need PowerPlay's preservation and novelty checks
  as a separate estimand.
- [Conceptual bootstrapping](https://www.nature.com/articles/s41562-023-01719-1)
  and DreamCoder both motivate compositional reuse, while testing different
  mechanisms and domains. They support hypotheses about reusable abstractions,
  not claims that SentientOS already learns concepts or compresses its search.
  The descriptive phrase "cognitive compounding" names the goal in this
  project; it is not an established unified research-field label.

## Evidence already available

## Versioned procedure-history treatment path

The v2 treatment contract now distinguishes a primitive search arm, a static
seed-procedure arm, and a cumulative-procedure arm. Both library arms bind an
exact answer-free inventory digest and the same current archive identity; the
static inventory is restricted to seed procedure IDs while the cumulative
inventory can include procedures qualified in prior generations. The v2
generation close independently qualifies all three matched arms before held-
out scoring, and the custodian-side archive projection accepts only the
cumulative arm's signed qualification evidence. The CPU OS-boundary preflight
includes separate identities for the static and cumulative runners.

The lifecycle coordinator now has an opt-in v2 mode that feeds each closed
generation's persisted material into the following generation. Restart replay
reuses digest-bound close and custodian-material receipts. Focused fixtures
exercise the three-generation handoff twice, and a disposable WSL preflight
passes the v2 runner identity isolation checks. These are implementation and
custody checks only: the change is still local, no fresh v2 cohort has been
frozen or executed, and no developmental improvement has been demonstrated.

- The existing [Agent Plasticity transfer protocol draft](agent_plasticity_transfer_protocol_draft_20261224.md)
  already specifies a four-arm method-history comparison, sequential
  checkpoints, retention checks, lifecycle cost dimensions, and custody gates.
  Reuse its frozen-design structure and existing selector mechanisms. This
  note adds the missing distinction between procedure availability,
  history-guided search, and ordinary exposure; it does not replace that draft
  or reuse its prior target rosters.
- The saved sequential affine chain reports identical 78/78 held-out accuracy
  across 13 stages, with 12 versus 24 evaluator labels over the 12 extensions.
  Procedures were experimenter specified and the result excludes complete
  source and lifecycle costs. It supports bounded sequential reuse, not
  autonomous learning-to-learn.
- The saved [cumulative acquisition v5 audit](cumulative_acquisition_v5_evidence.md)
  reports matched 120/120 held-out accuracy for finite-grammar and prior-
  archive composition arms, with 4,172,116 versus 9,780 candidate replays.
  Feedback labels did not change selection, and the replay metric excludes
  archive construction and other lifecycle costs.
- The saved [cumulative acquisition v6 audit](cumulative_acquisition_v6_evidence.md)
  reports 20/20 target transfers and 120/120 held-out items for a prior-
  archive composition arm while both the context-withheld and finite-grammar
  no-history controls abstained on all 20 trials. Its 40 prior procedures
  share one core behavior in an intentionally
  underinformative finite DSL; task operators were experimenter specified.
  The audit reports 80 fewer feedback labels but has no matched full-lifecycle
  cost ledger, so this is bounded transfer evidence rather than a cost or
  autonomous-learning result.
- The independently audited [400-target cross-domain composition cohort](cross_domain_composition_acquisition_efficiency_result.md)
  selected all 400 targets and scored 2,400/2,400 held-out items in both the
  retained-procedure and no-history arms. The retained-procedure arm used
  160,000 candidate-example evaluations versus 1,296,000 for no-history; the
  matched sham selected none. This supports bounded reuse of acquired
  procedures. Its candidate libraries differed, and prior archive acquisition
  and grammar-construction costs were excluded, so it does not isolate
  strategy-history effects or establish all-in lifecycle savings. Keep it
  distinct from the Gen 4 history-only 0/15 null result.
- The separate [cumulative cross-family prefix v2 cohort](cumulative_cross_family_prefix_v2_result.md)
  reports 400/400 exact targets and 2,400/2,400 held-out items with retained
  procedure composition and finite no-history search. The retained arm used
  400 fewer target-feedback labels and about 75.6% fewer target candidate-
  example executions, but its source-stage costs are incomplete and its
  candidate library differs from the no-history grammar. It is bounded
  composition evidence, not an all-in lifecycle saving or a history-only
  ablation.
- A separate [Gen 5 400-target saved audit](cross_domain_generation5_composition_acquisition_v2_saved_audit.md)
  reports 400/400 exact target performance in both retained-procedure and
  no-history arms, with 3.2M versus 25.92M target candidate-example
  evaluations. It explicitly leaves lifecycle savings unestablished because
  source acquisition, archive qualification, and no-history grammar
  construction are unpriced. The saved receipt and audit bindings were
  rechecked, but the exact pinned runner source and cross-cohort overlap proof
  were not recovered. Treat this as saved audited evidence, not a fresh
  reproduction or independent replication.
- The typed-composition history replication reports 4/4 versus 0/4 targets
  qualified and 32/32 versus 0/32 held-out outputs. History scans and selector
  work were extra costs; source acquisition and full lifecycle cost were not
  included.
- The three-generation strategy-history exploration found that cumulative
  history made the same choices and scores as static seed history, while
  consuming more work on every listed axis. It is direct evidence that merely
  appending records does not establish cumulative improvement.
- The exploratory cross-family acquisition-method result found equal target
  qualification (16/16 in both arms) while relevant source history increased
  target feedback from 60 to 82 labels and candidate-example evaluations from
  1,616 to 2,552. The source policy ranking reversed on the excluded target
  family. Source cost was reported separately, selector wall time was missing,
  and the inspected pilot had no irrelevant-history control. Preserve this as
  exploratory negative cost transfer and do not use its target roster again.
- The existing cross-family applicability proof requires an exact registered
  target mapping and verified source bindings. It does not provide a general
  cross-family selector. Preserve failed or uncertain transfer candidates and
  test fail-closed fallback as a separate control.

- The fresh batch-selection CPU cycle used the corrected lower-depth history
  scope and completed its source, seed, and three-generation lifecycle. The
  preserved frozen roster binds three generations, seven conditions, and two
  matched task indices per condition-generation cell. Its declared
  `sentientos.text_candidate_grammar:tokens-v1` audit checked the increasing
  minimum-depth schedule; generation-close evidence covers the frozen task
  roster. There are six generation-specific task entries per condition across
  all three generations, not six tasks in each condition-generation cell.

  The signed selection records show that static and cumulative history chose
  the same strategy for both task indices in every condition-generation cell.
  In generation 0, both selected `text_literal_predicate`. In generations 1
  and 2, both selected `double_conditional_rewrite` in each library setting.
  The no-history arms remained the matched baseline. Thus the seed history
  changed later selection; adding closed generation outcomes to that history
  did not change selection relative to static seed history.
  The cumulative policy requests bind seed history alone in generation 0,
  seed plus generation 0 in generation 1, and seed plus generations 0 and 1
  in generation 2. Prior-generation outcome records were therefore eligible
  and included in the later cumulative selection inventories, but did not
  change the selected strategy relative to static history.

  Across target generations, no-history arms used 18,972 candidate evaluations;
  static-seed and cumulative-history arms each used 16,344. This 13.85% search
  work reduction versus no-history came from generation 2; cumulative history
  added no evaluation reduction over static seed history. All conditions were
  at the accuracy ceiling.

  A read-only recheck of the frozen roster corrected the earlier coverage
  interpretation. The canonical digest of the preserved cohort matches the
  cohort digest in its freeze, and all three generation-close packets bind that
  same cohort and protocol. The frozen roster contains three generations,
  seven conditions, and two tasks per condition-generation cell: task indices
  0 and 1, not six tasks per cell.

  The 1,454 saved process-cost records pass their record and request digest
  checks. Four are additional generation-zero cumulative-policy process
  receipts: each has the same request payload digest and saved response packet
  digest as its corresponding canonical policy request. They were recorded
  after the canonical calls and before the lifecycle checkpoint was written.
  Excluding those four records leaves 1,450 records and 1,450 CPU and
  peak-memory measurements whose totals exactly match the v1 checkpoint:
  376.000 CPU seconds, 725.047557584 wall seconds, and 31,072,256 peak bytes.
  The v1 checkpoint has no per-stage receipt digests, so the matching aggregate
  does not prove that these four process invocations were outside the completed
  lifecycle. The regular and `.history` generation-close artifacts have
  identical signed close digests; they do not bind these extra calls to either
  lifecycle accounting interpretation. No frozen cohort or receipt was
  modified during this audit.

  The 1,224 target-generation records remaining after excluding the four
  unassigned calls match their request payload and saved runner or oracle
  response digests. They cover both task indices in every
  generation-by-condition cell. The table is the checkpoint-matching
  reconstruction, in CPU seconds / wall seconds; it is not a certified
  complete per-arm lifecycle ledger:

  | Generation | No library, no history | No library, static | No library, cumulative | Library, no history | Library, static | Library, cumulative | Ordinary exposure |
  | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
  | 0 | 2.23 / 3.663 | 3.15 / 4.581 | 3.28 / 4.709 | 26.90 / 42.802 | 29.31 / 46.394 | 28.06 / 44.337 | 2.19 / 3.478 |
  | 1 | 2.37 / 5.418 | 3.16 / 6.310 | 4.15 / 7.228 | 29.05 / 67.646 | 31.04 / 70.537 | 29.39 / 65.481 | 2.29 / 5.401 |
  | 2 | 4.04 / 9.029 | 4.91 / 10.032 | 7.39 / 12.212 | 29.99 / 68.629 | 30.27 / 68.903 | 32.76 / 71.037 | 4.15 / 9.131 |
  | Total | 8.64 / 18.110 | 11.22 / 20.922 | 14.82 / 24.149 | 85.94 / 179.077 | 90.62 / 185.834 | 90.21 / 180.855 | 8.63 / 18.010 |

  The 42 canonical target-policy attestations contribute 31.260 CPU seconds
  and 43.157466639 wall seconds and are included. If the four additional
  policy calls are charged to acquisition, generation-zero no-library
  cumulative cost increases by 1.60 CPU and 2.275073475 wall seconds, and
  library cumulative cost increases by 1.47 CPU and 2.110403218 wall seconds.
  The corresponding target total is 313.150 CPU and 631.342859194 wall
  seconds; the full receipt population is 379.070 CPU and 729.433034277 wall
  seconds. The saved evidence cannot determine which interpretation is the
  completed lifecycle cost.

  In the checkpoint-matching reconstruction, cumulative history costs more
  than static history without the library (+3.60 CPU seconds; +3.227 wall
  seconds) and slightly less with it (-0.41 CPU seconds; -4.979 wall seconds).
  If all four additional calls are charged, those comparisons become +5.20 CPU
  / +5.502 wall seconds without the library and +1.06 CPU / -2.869 wall
  seconds with it. Shared source, seed, setup, and close work accounts for the
  remaining 65.920 CPU seconds and 98.090175083 wall seconds in either
  aggregate. Because the four calls remain unassigned, no complete per-arm
  lifecycle cost advantage is established. These receipt-derived
  reconstructions replace the earlier impossible table but do not resolve
  lifecycle membership.

  The accounting defect is also confirmed in the implementation: for
  non-batched policy attestations, receipts were added to the generation's
  overall process-cost list but not to the per-task `policy_costs` list used
  by the public summary. This affected the no-history and ordinary-exposure
  summaries. PR #3986 corrected that per-task assignment. The 42 canonical
  policy receipts are included in the checkpoint-matching target costs above;
  the four extra cumulative-policy calls remain unassigned. This audit does
  not rely on the defective public per-task subtotals.

  The lifecycle runtime now fails closed if it finds a published runner or
  oracle response without its payload-bound process-cost receipt. A response
  with a valid saved receipt remains reusable; a response left behind by a
  crash before receipt publication cannot silently advance a checkpoint with
  an omitted process cost. This guard prevents that replay path from creating
  new incomplete ledgers, but it does not reconstruct missing historical #4023
  costs or by itself prove that a completed ledger contains every child call.

  The signed policy records show that cumulative-history requests included
  prior closed-generation outcomes in generations one and two, and their
  history/selection digests differ from static-history requests. The selected
  strategy ID nevertheless matches the static arm in each corresponding
  generation and library setting. Earlier outcomes therefore changed the
  selector inputs but did not change the selected strategy in this cohort.
  Cumulative history also did not reduce candidate evaluations relative to
  static history. It is not evidence of recursive improvement. The next baseline
  should replicate acquisition-cost curves across fresh, distinct task families
  with the accounting fix in place, and measure negative transfer before
  adding abstraction or consolidation mechanisms. Private rosters, keys, and
  raw receipts remain in private custody.

These saved results are design inputs. Do not rerun their audits or cohorts
without a material, documented reason.

## Reuse current SentientOS mechanisms

1. Use the existing qualified-procedure archive and restart verification for
   retained procedural knowledge. Preserve correction lineage and invalidate
   descendants when a source changes.
2. Use `work/acquisition_strategy_history_ablation.py` for the existing
   history selector and independently verified outcome records. The selector
   already has explicit minimum-history fallback and exact task-profile,
   archive, and strategy-revision binding.
3. Use the existing composition search and qualification gates for procedural
   acquisition. Measure breadth (pair and candidate evaluations) separately
   from depth (composition length and reusable components).
4. Use `sentientos.durable_learning_cost_ledger` to keep costs by lifecycle
   stage and unit. Missing or partial evidence leaves a total incomplete.
   `compare_durable_learning_lifecycle_cost_conditions` reports paired
   treatment-minus-control differences only when both condition vectors are
   complete and dimension-matched, and the caller supplies an exact ordered
   pairing of all stages in both conditions. It keeps units separate and does
   not compare performance or establish learning.
5. Use cross-context preflights and applicability proofs for transfer
   candidates. They are candidate controls, not runtime permission.

The new strategy receipt contract in
[`strategy_feedback_trace_receipts.md`](strategy_feedback_trace_receipts.md)
derives per-replay event counts and runtime measures from captured execution
events and independently verified receipts. The bounded durable attempt path
builds its outcome record from those measured events; its caller supplies
opaque evidence references and verifier callbacks, not feedback counts or cost
totals. Those references must resolve to the real execution, evaluator, and
scorer evidence before a study result is accepted. Fixture tests establish
contract behavior only; fixture verifiers are not study evidence.

The workbench adapter in `work/cumulative_strategy_history_cycle.py` connects
the durable attempt path to one already frozen task order. It reopens the
durable store object for each task, re-verifies any existing contiguous receipt
prefix, and derives available-history inputs from the exact preceding task
prefix. The adapter accepts evidence references and verifier callbacks, but
not caller-supplied accounting fields; the store derives the measured outcome
record from the captured attempt. For each stage it also calls the existing
receipt-to-cost projector and returns typed per-stage observations bound to
the reverified receipt bundle. These observations cover that acquisition
attempt only; they do not make the full lifecycle ledger complete. Its focused
tests use fixtures and establish orchestration and projection wiring only. It
does not run a cohort, independently score targets, establish an operating-
system process restart, or demonstrate learning; real evidence still requires
the independent custody, scoring, and complete lifecycle-cost gates below.
When resuming a stored prefix, the adapter also checks each verified outcome
record's ID, source task digest, and procedure archive digest against the
frozen attempt specification. Matching only the protocol and envelope identity
is insufficient to resume an attempt.

`run_static_seed_strategy_history_condition` adds the matched available-
procedure arm with a fixed seed history. It accepts only fully verified source
receipt bundles, rejects source-task overlap with its fresh target roster, and
requires the source generation index to precede the target generation. It
rechecks the same seed roster before each new target attempt. It records those
bundle rechecks through the existing attempt receipt and retrieval-cost path;
later target outcomes remain in the target protocol and are not appended to
the seed. The static and cumulative conditions must use separate arm protocols
with matched task order, source procedure revision, and budgets. The helper is
also requires a closure receipt that binds the exact source protocol,
generation, scorer revision, and seed bundle roster, and whose verifier attests
that the generation is closed and independently scored. The closure receipt is
rechecked with the bundles before each target attempt. The helper is still a
workbench adapter: fixture tests do not provide real custody, a process
restart, complete lifecycle accounting, or evidence that static history
improves acquisition. Its initial seed preflight duration is reported as an
unscored workbench observation; it is not a verified ledger cell. Only
per-attempt rechecks currently flow through the receipt-bound cost projector.

`run_cumulative_closed_generation_strategy_history_condition` is the separate
confirmatory adapter for history from multiple prior generations. It requires
the source generation indexes to be exactly `0..target_generation_index - 1`,
re-verifies each generation's closure against its own protocol, scorer revision,
and exact receipt roster, and supplies the combined verified records to each
target attempt. Current-generation outcomes are excluded by construction. The
older `run_cumulative_strategy_history_condition` is an online within-generation
prefix runner; its prefix includes prior tasks from the same open generation,
so it is not evidence for the closed-generation cumulative arm. All these
helpers are fixture-tested workbench orchestration, not empirical evidence of
improved acquisition efficiency. A future confirmatory cycle still needs
independent custody and scoring, matched exposure controls, increasing task
composition difficulty, full lifecycle cost accounting, and fresh disjoint
targets.

The existing history selector also binds outcomes to the exact procedure
archive digest and strategy revision used by the target attempt. This closed-
generation adapter therefore supports cumulative outcome history only when
source records and target attempts share those exact frozen identities. If an
acquisition cycle changes the archive between generations, the current
selector must reject those older records; do not weaken that binding or
retag outcomes after the fact. Cross-archive history reuse needs a separately
reviewed projection contract and its own evidence.

The cumulative procedure-generation chain records serialized archive bytes
written and archive bytes deserialized during fresh-process and parent-process
reload. Its cost projector derives per-generation source-selection, search,
qualification, history, source-feedback, persistence, and restore observations
from digest-bound chain stages. On an idempotent checkpoint replay, persisted
bytes written are zero while restore work remains measured. Correction receipts
also bind projection scans, dependency-edge checks, and rebuilt projection
counts; the cost projector accepts them only after the caller re-verifies the
receipt against its prior and corrected archives, replacement projection, and
protocol. These are deterministic operation counts, not time measurements,
qualification, or correction efficacy. Fixture verifiers remain contract tests
only, and the full lifecycle still requires held-out scoring and custody gates.

The durable store also exposes a condition-scoped history loader that accepts only an exact precommitted task prefix, requires and re-verifies each prefix receipt, and rejects records outside that prefix. The runner currently receives history-selection inputs from its caller rather than loading that prefix itself. A supervisor must bind selector input to the store-loaded prefix and independently verified inventory evidence; fixture tests cover those pieces separately, not an end-to-end closed-generation-to-next-generation run.

## Staged archive and history bootstrap

The archive used by library arms must be fixed before the strategy-history
seed is scored. One cohort cannot both create that archive and produce history
records bound to its final digest: the source close contains the seed policy's
archive digest, while the archive digest is only known after that close. The
workflow therefore has two separately frozen stages:

1. Freeze and independently score an 18-task, no-library source-acquisition
   cohort. Its policies bind to a canonical empty-library bootstrap identity.
   Those outcomes are used only to build the qualified procedure archive; they
   are never presented to the strategy selector as history.
   The source preparation action can optionally bind one typed text operator
   profile to each of its three six-task depth blocks. Such a scheduled source
   roster uses the v2 seed-roster schema and audits its profile/depth binding;
   existing unscheduled v1 rosters retain their original format. This supports
   preparing a compatible archive for a later exact-pair study, but it does not
   establish eligible pair-history coverage or transfer efficacy. Profile
   selection and any follow-on cohort remain separately frozen protocol choices.
2. After the source archive is closed and its digest is known, generate a new
   18-task strategy-history seed cohort and the matched three-generation target
   cohort. Freeze both to the exact source archive digest and independently
   close the strategy seed before generation zero. Verify that source, strategy
   seed, and target tasks share no task digests, recurrence contexts, or input
   strings.

The seven target conditions and their matched rosters remain unchanged. The
static-history conditions use only the independently scored strategy seed in
every generation; cumulative-history conditions add only outcomes from the
exact closed target-generation prefix. Include source acquisition, source
qualification, archive construction, projection, strategy-seed acquisition,
selector work, target acquisition, restart, and scoring in lifecycle costs.
The same frozen implementation pin must cover both stages; a code change after
source acquisition invalidates the confirmatory run.

## Confirmatory cycle to prepare

Use the existing Agent Plasticity protocol draft as the method-history base:
its no-history, raw-relevant, consolidated-relevant, and irrelevant-history
arms isolate relevance and representation while holding the procedure
library and code fixed. Add a separately scored procedure-availability
comparison rather than silently changing the estimand of those four arms.
That matched comparison must distinguish no structured memory,
ordinary-context exposure, retained procedures without strategy history,
strategy history without prior procedures, and procedures with static versus
cumulative history. The static and cumulative conditions share the same
generation-zero history and procedure revision; only independently scored
records from closed earlier generations may enter the cumulative arm.

### Conditions

Use matched fresh task blocks at each generation and hold the source archive,
candidate search inventory, acquisition code, and per-task budget fixed across
conditions. Vary the declared access to the earlier procedure library and the
history records as the treatment factors. Use a 2-by-3 comparison plus an
exposure arm:

For this binding, distinguish the immutable **source candidate archive** from
each arm's **learner archive**. The source archive is the verified procedure
inventory that candidate search may consult; keep its bytes and candidate
search inventory fixed across generations and arms. The treatment controls
whether a runner identity is granted read access to that fixed archive. Newly
qualified target procedures are persisted in the learner archive and checked
across restart, but they do not silently replace or extend the source
candidate archive used to bind strategy outcomes. If a later target attempt
must search an expanded source archive, the existing exact archive binding
rejects prior outcomes; do not retag them. That cycle needs a separately
reviewed projection contract before its records can be reused.

| Earlier procedure library | Strategy history | Purpose |
| --- | --- | --- |
| withheld | none | no structured retained experience |
| available | none | procedural reuse without history-guided search |
| withheld | frozen seed history | history-guided acquisition without procedure reuse |
| available | frozen seed history | procedural reuse plus static-history control |
| withheld | cumulative history | effect of accumulated strategy outcomes without procedure reuse |
| available | cumulative history | combined cumulative procedure and strategy-history system |

The seventh arm retains the same earlier task and feedback exposure as ordinary
context while withholding both the structured procedure library and explicit
strategy-history records. The static and cumulative-history conditions use the
same frozen seed-profile scope for each target generation. Generation zero
uses its exact-profile seed. Later generations use only seed profiles from
lower composition depths, excluding the current and future profiles. The
cumulative condition adds independently scored prior-generation outcomes from
that same allowed profile scope. This binds the transfer hypothesis before
results are available, prevents future-depth seed information from entering a
target, and makes appended outcomes eligible for the selector. The exact
profile scope and independently verified outcome roster must be bound into
each selection receipt; the selection digest binds that list. Cross-profile
eligibility is a study hypothesis, not evidence that a strategy transfers.
Report profile-specific cost and keep negative-transfer controls. All arms
use the same CPU-only execution path and fixed per-task resource caps.

The primary contrast is cumulative versus static seed history at the same
procedure-library setting. The no-history and withheld-library cells estimate
procedure and history main effects and their interaction. The exposure arm
tests whether structured retained experience adds value beyond ordinary
context. A cumulative-history effect is not claimed if it merely reflects
having a different procedure archive or candidate inventory.

### Optional Stitch treatment comparison

The lifecycle supervisor has an opt-in `--include-stitch-treatment-comparison`
mode for a separate matched comparison on fresh text-to-Boolean targets. It
runs three arms at each target generation: primitive search, retained source
procedure search, and Stitch abstraction search. The three arms share the same
frozen tasks and source archive. Stitch uses the custodian-published template
inventory and deterministically chooses the eligible template with the highest
verified source-use count (digest order breaks ties); this selection does not
use target answers or prior treatment outcomes. Each proposal still requires
target qualification, and the independent scorer closes the generation only
after all matched acquisitions resolve. Failed or exhausted searches remain
in the close packet and cost report.

This comparison does not feed its own treatment outcomes into later Stitch
search. It measures procedural reuse and abstraction search against matched
controls, not cumulative abstraction learning. The reported treatment costs
separate per-task process cost, shared generation-close cost, and common
lifecycle setup cost, which includes source and seed acquisition, archive and
inventory publication, oracle identity setup, target freeze, and template
publication. The opt-in
protocol has its own digest and close stages; the ordinary lifecycle mode
remains separately selectable. This path is limited to fresh text-to-Boolean
source acquisition and does not accept an external source archive or typed
sequence targets.

### Sequential difficulty

Use at least three acquisition generations with preregistered increasing
compositional difficulty: a primitive predicate, one typed transformation
followed by a predicate, then two typed transformations followed by a
predicate. A text example is `text_contains_literal`, then `text_reverse` plus
`text_contains_literal`, then `text_replace_after_token`, `text_reverse`, and
`text_contains_literal`. The independent Boolean procedure scorer implements
these same text operators and bounded `integer_affine` stages, then checks the
full typed program before scoring. Repeated `boolean_not` alone does not count
as deeper composition. Generate fresh held-out tasks and unseen parameter/input
instances for every generation. Freeze task relations, source and target
contexts, roster digests, and non-overlap evidence before any target answer is
available. Promote a generation's records only after independent scoring for
that generation is complete. Restart between generations and verify the
restored archive and selector inventory by digest.

The typed-sequence family uses a distinct increasing schedule: the two-task
mode binds depths 2, 3, and 4 across generations; its six-task mode binds two
tasks at each depth in every generation. The protocol manifest records both
the generation depth anchors and exact per-generation depth counts, so the
text-family default schedule cannot stand in for sequence task complexity.
Typed-sequence cycles also require a custodian-verified external text-to-text
archive; the fresh source stage in this lifecycle produces text-to-Boolean
procedures and cannot seed typed-sequence composition.

The cycle's task-profile digest includes the exact operator sequence and
composition depth. A selector restricted to the target profile cannot use
outcomes from shallower prior generations. The current profile-scope rule
therefore admits only frozen seed profiles below the target's composition
depth and gives static and cumulative arms the same allowlist; the cumulative
arm may additionally use independently closed prior outcomes whose profile is
in that allowlist. Do not label a cycle cumulative when the prior-generation
outcome set has no eligible profile under the signed selection scope. Do not
broaden the scope to arbitrary profiles: freeze the depth relation and audit
each profile's records and costs separately. The earlier Dec. 25 exploratory
supervisor run used the target-profile-only scope, so its later selections did
not use prior-generation outcomes and it is not a test of cumulative selection
on deeper profiles. Do not conflate that run with the later batch-selection
cycle reported above: its signed cumulative requests included prior-generation
outcomes, but those outcomes did not change selection relative to static
history.

Use the existing Boolean and integer-to-Boolean procedure research only after
its implementation PRs and custody prerequisites pass their review gates.
Implementation PRs #3965 and #3969 are merged; their code is available on
`main`. Do not treat green CI as approval of study custody or reuse saved
evidence whose implementation pins do not match the frozen protocol.

### Outcomes and costs

Primary outcome: later-generation qualification and exact held-out accuracy
under the same frozen budget, paired with a complete per-condition cost
vector. Report the number of examples, feedback labels, evaluator calls,
candidate evaluations, pair evaluations, strategy-selection work units,
composition depth, qualification work, wall time, memory, prompt/completion
tokens if present, stored history bundle rechecks, history retrieval time, and
failed candidate work separately.

The lifecycle ledger must cover source acquisition, history construction,
selection/retrieval, qualification, persistence and restore, correction and
descendant invalidation, later acquisition, and held-out evaluation. Charge
shared setup to the arms that require it; never report marginal target savings
as total savings. If any required stage/dimension lacks complete verified
coverage, report the lifecycle total as incomplete.

Score correct, wrong, abstained, and invalid results separately, with
input-copy errors and difficulty strata reported explicitly. Reserve an
applicability-negative block where a transfer candidate is expected to fail
the existing evidence gate; compare fallback with candidate withholding
without bypassing the gate. Include a small correction block that revises an
obsolete procedure, checks recursive invalidation, and verifies that unrelated
acquired competence survives restart.

## Freeze and custody gates

- Pin every runner, selector, archive, scorer, and reducer source file by
  digest before task generation. The oracle freeze verifier checks the exact
  implementation file set and current bytes for the cohort generator, arm
  runner, candidate search, procedure archive and executor, strategy selector
  and trace contract, cycle closer/scorer, lifecycle ledger, and OS provision
  and preflight tools. It separately derives the scorer software digest used
  by signed score receipts. A missing or changed file fails closed.
- Use an automated privilege-separated custodian and scorer. Give each of the
  seven arms a distinct unprivileged runner UID and arm-specific input and
  response directories, plus an arm-private learner-state directory so
  procedures can persist across fresh runner processes. Keep answer keys and
  score receipts out of learner-state directories. One arm cannot read
  another arm's history, response packet, or learner state. A custodian process
  generates and seals the roster and
  answer material; each runner receives only its current generation's labeled
  acquisition examples and unlabeled qualification/held-out inputs; a scorer
  process with a separate OS identity and file permissions scores responses
  without importing the acquisition runner or its score function. Runners
  must be denied access to private files, other arms' inputs, scorer process
  memory/environment, signing credentials, and outbound network. Route only
  response packets to the scorer and only answer-free receipts or authorized
  feedback back to the corresponding runner. A separate process under a
  shared runner filesystem identity is not an isolation boundary.
- Verify the actual OS boundary with disposable sentinel files and processes
  before generating the confirmatory cohort. Then freeze code and protocol
  digests, generate the roster, and release generations in order. The
  WSL setup and preflight are `tools/provision_cognition_cycle_os_boundary.py`
  and `tools/preflight_cognition_cycle_os_boundary.py`. Provisioning is
  additive; the preflight creates and removes disposable sentinels and fails
  closed if the configured identities or permissions do not match. It verifies
  a fresh runner process can restore its own learner state while other arm
  identities are denied. No person needs to handle individual tasks, keys,
  answers, digests, or score calls. The fixed procedure source archive is
  owned by the custodian and readable only by the three `library-*` arm
  identities; the disposable preflight verifies denial for all other arms.
  The existing `/var/lib/sentient-cycle` root remains the default for legacy
  runs. New runs set a validated `SENTIENT_CYCLE_RUN_ID`, which selects a
  separate run directory and is bound into the frozen protocol digest. The
  provisioner creates that namespace additively and refuses unexpected owner
  or mode state; never reuse a run ID for a new cohort.
  The custodian can read the `no-library-no-history` response channel to
  rebuild the procedure archive from the independently closed source cohort.
  It is denied response access for the other six arms; the independent oracle
  remains responsible for qualification and held-out scoring.
  An arm may return a proposed typed program without answers. During
  acquisition, `score_boolean_procedure_cycle_qualification` evaluates only
  acquisition and qualification rows and returns answer-free outcome counts
  plus a candidate digest; it never evaluates held-out answers. The oracle
  must withhold held-out scoring until the generation is closed, then release
  only the sealed held-out receipt to the custodian. Qualification requires a
  full acquisition fit and every qualification probe to pass.
  `tools/search_boolean_procedure_cycle_candidates.py` is a model-free
  proposal search over the released acquisition examples. Its current bounded
  strategy families are a literal predicate, one conditional-token rewrite
  followed by parity, and two conditional-token rewrites followed by parity.
  It returns the next support-fitting candidate and explicit enumeration and
  candidate-example counts; failed candidate digests can be excluded on the
  next process invocation. It does not inspect qualification or held-out
  labels. This is the model-free proposal engine used by the seven-arm cycle
  supervisor.
  `tools/run_boolean_procedure_cycle_acquisition.py` binds that proposal loop
  to a per-arm, per-task state file. It accepts only an attested
  qualification-only score for the exact pending response, excludes failures,
  and retains a qualified typed program across fresh processes. Its POSIX
  state-file checks bind owner and private modes and reload pins for arm,
  task, release, protocol, scorer, signing key, and strategy-policy digest.
  Runner output v4 includes a bounded-memory streaming commitment over each
  candidate/example evaluation, with exact per-call counts and the last
  candidate digest. Retained-candidate output also carries the exact
  cumulative search-work counters across restarts so source outcome records
  can account for acquisition effort. The oracle validates the proposal
  payload digest, task/release/
  policy bindings, count consistency, and selected-candidate binding. It does
  not independently replay the event stream; the supervisor must bind the
  commitment to the runner response, private input release, and measured
  process lifecycle before it can support a strategy-history outcome receipt.
  `tools/cognition_cycle_runner_process.py` is the fixed process adapter for
  one runner or oracle request. It maps only allowlisted roles to provisioned
  UIDs and fixed module entrypoints, clears the inherited environment, starts
  the child in a network namespace, bounds its resources and output, and
  returns answer-free wall-time, CPU-time, peak-memory, and response digests.
  It is included in the implementation freeze. It does not choose policies,
  release a cohort, route qualification feedback, assemble history, or close a
  generation; it is one role component of the lifecycle supervisor, which
  composes custodian, oracle, generation-closure, and restore routes. The
  custodian-side `tools/prepare_boolean_procedure_cycle_seed_archive.py` builds
  the archive from a separately frozen source-acquisition cohort. It verifies
  that cohort's signed close and runner responses, rebuilds target-validated
  procedures using acquisition and qualification rows only, and publishes an
  immutable private source archive owned by the custodian, readable by the
  sealed trust group, and non-writable (`0440`). The archive writer's default
  private-file mode is not the cycle boundary policy; the cycle publisher sets
  the sealed group and read-only mode before the library projection is built.
  A different, disjoint strategy-seed cohort
  is then closed against the resulting archive digest; its receipt supplies
  history but does not build or replace the archive. These preparation helpers
  have fixture coverage. A private exploratory cycle executed these routes on
  Dec. 25 using in-memory supervisor corrections; it is not a confirmatory
  result.
  The oracle packet process now has a `policy_attestation` request for
  policies whose history mode is `none` or `ordinary_exposure`. It checks the
  policy against the frozen cohort's exact arm, generation, and task before
  signing, so the custodian never needs the oracle private key. The endpoint
  rejects static or cumulative history policies: those require oracle-side
  replay of protected, independently scored strategy-seed evidence, and a
  caller-supplied selection record is not enough. Source-seed routes are bound
  to the source freeze; confirmatory seed and target routes are bound to the
  final source-archive digest. Neither route is a lifecycle supervisor or an
  experiment result.
  `tools/boolean_procedure_cycle_strategy_policy.py` validates the exact
  history prefix and strategy revisions and builds the answer-free receipt.
  The runner applies the policy's signed strategy order to its candidate
  search. The policy receipt binds the task, static-seed or exact closed-
  generation history roster, selected strategy, and fixed source-archive
  digest; changing it across restart is rejected. A separate `seed_bootstrap`
  policy binds no-history source acquisition to a seed-design digest, task
  index, and fixed strategy priority. It contains no history and does not
  establish that any source outcome was independently scored; only the
  existing scorer and evidence-verification path can establish that. Seed
  bootstrap policies must be used under the separately frozen source protocol,
  not substituted for confirmatory history-selected policies. The arm process does not
  open history records or independently score the selection. An oracle-owned
  Ed25519 attestation must certify a policy assembled from the existing
  selector's reverified inventory.
  History-policy requests may batch the frozen target tasks for one arm and
  generation. The oracle checks every task against the private roster, groups
  policies by task-profile digest, and independently rebuilds each protected
  history selection once per distinct profile in that batch. It then signs a
  separate policy binding for every task. The batch never accepts a
  caller-supplied selection or policy proof. Shared oracle process cost is
  charged once to the arm's aggregate, while acquisition, qualification, and
  held-out scoring remain per-task. This avoids replaying an identical,
  immutable selection six times when the frozen tasks share one profile.
  Batches are bounded by the frozen maximum target tasks per generation.

  For a library arm, the runner reads only the provisioned, custodian-owned
  answer-free projection at
  `source-archive/cycle-library-candidates.json`, checks its bound source
  archive digest and OS ownership/modes, and presents matching typed source
  programs as unqualified target candidates. The custodian creates this
  projection from the privately held qualified archive with
  `tools/prepare_boolean_procedure_cycle_library_inventory.py`; it omits
  source qualification receipts and validation rows. The target scorer must
  still qualify each proposal on disjoint target
  acquisition and qualification evidence. Cross-family source entries remain
  transfer hypotheses; metadata matching is not applicability. A missing,
  mismatched, or empty projection fails closed. The private source archive and
  projection remain outside Git. The complete supervisor is implemented in
  `tools/cognition_cycle_lifecycle_supervisor.py`; the Dec. 25 exploratory
  cycle exercised it with in-memory corrections, so the cycle labels describe
  an executed exploratory treatment but not a confirmatory result. The runner
  reports source skill identity and digest, and its state counts archive
  candidates scanned and proposed.
  The selector's current minimum is two independently verified outcome
  records for each of its three strategy IDs before it estimates a strategy.
  Static and cumulative arms must use the same pre-generation seed inventory
  and the same frozen profile scope for each target generation, bound to the
  source-archive digest and strategy revisions. Later target generations admit
  only seed profiles at lower composition depths, and cumulative selection
  additionally admits prior closed outcomes from those profiles. A new
  confirmatory cycle requires a fresh protocol, implementation pins, and
  independently scored seed set; the private exploratory artifacts are not
  substituted. Account for seed acquisition, scoring, profile-scoped history
  construction, selection, and rechecks in lifecycle costs.
  `close_boolean_procedure_cycle_generation` supplies a scorer-side batch
  barrier: it requires exact responses for every condition and task, checks
  all candidates with qualification-only scoring first, and invokes final
  held-out scoring only after the complete matched generation qualifies. It
  returns answer-free score bindings and a close digest. The oracle wrapper's
  generation-close v2 receipt also binds each condition/task's exact task
  profile, signed strategy policy, runner search counters, and independently
  signed final score. Its verifier checks those bindings and continues to
  accept legacy v1 receipts, which do not carry strategy-work evidence. This
  supplies the signed per-task evidence used by oracle-side cumulative replay.
  For a cumulative-history policy, the oracle rechecks the seed close and the
  exact contiguous list of prior generation closes, derives outcome records
  only from the same cumulative arm, replays the selector and its recorded
  selection-work count, and signs the policy only when its selected strategy
  and selection digest match. Static-history
  arms remain bound to the seed close. Legacy v1 generation receipts remain
  verifiable but cannot enter cumulative replay because they lack strategy
  outcomes. The wrapper still does not launch isolated processes, persist the
  aggregate receipt, or enforce the OS boundary; those remain supervisor
  responsibilities.
  `tools/prepare_cognition_cycle_cohort.py` builds two fresh matched task
  instances at each of three typed-program depths and runs the answer-free
  roster audit before any release. For text tasks, the custodian also
  exhaustively checks all shorter candidates in the frozen
  `sentientos.text_candidate_grammar:tokens-v1`: constants come from tokens in
  acquisition and qualification inputs; candidates use reverse, prefix,
  suffix, literal replacement, or token-conditional replacement, followed by
  contains/starts/ends or character-length parity. This proves minimum depth
  only over the finite labeled acquisition and qualification rows under that
  declared grammar. It does not establish global semantic minimality or use
  held-out labels to qualify targets. The generator now deliberately varies
  token adjacency and composes independent conditions so the prior reverse /
  contains and direct-token shortcuts are rejected. Conditional-rewrite
  targets use the learner's supported empty-replacement form; a focused
  regression enumerates the actual search grammar and checks that each
  generated target is representable and fits its acquisition examples. It
  assigns separator patterns with a fixed total character length at
  composition depths 2 and 3, preventing one-stage length-modulo predicates
  from separating visible labels that depend on token adjacency. After
  acquisition and qualification examples are fixed, the custodian selects
  eight sealed held-out inputs from a bounded token-order pool. The selector
  partitions candidate programs that fit the visible examples and balances
  four positive and four negative reference outputs; it returns inputs only,
  while the scorer retains the labels. This strengthens evaluation only within
  the declared learner grammar and does not establish semantic minimality.
  Focused regressions check target representability, one-stage shortcut
  rejection, and held-out candidate partitioning. Preparation returns the
  private task plan in memory;
  a real plan must be created only after all runner, scorer, selector, archive,
  and reducer digests are frozen and must be stored in the existing sealed
  domain readable only by the custodian and independent scorer.
  `prepare_cycle_seed_cohort` supplies two distinct 18-task rosters in the
  staged workflow. The source-acquisition roster is frozen first and used only
  to build the procedure archive. After that archive is closed, a fresh,
  disjoint strategy-history seed roster is frozen with the target cohort and
  bound to the final archive digest. Each seed roster has six tasks at each of
  three typed-program depths, with each of the three strategy priorities
  assigned twice within each depth by randomized order. The custodian checks
  that source, strategy-seed, and target tasks have no overlapping task
  digests, recurrence contexts, or input strings. Preparation alone releases
  no learner inputs and produces no acquisition outcomes or independent score
  receipts. Oracle policy
  attestations derive each task profile from the frozen task's family, input
  type, operator sequence, and composition depth; they reject a caller-supplied
  profile that does not match. Random context, input values, and private
  program parameters are excluded from that profile, so matched tasks share a
  profile without exposing task answers.
  `close_boolean_procedure_cycle_seed_cohort` supplies the reference-side
  batch barrier for both stages. The source close verifies all 18
  task/policy bindings, independently qualifies every candidate before scoring
  held-out rows, and supports the archive builder. A separate strategy-seed
  close produces the signed history receipt after the archive digest is
  established. Only that second receipt can enter strategy selection.
  The oracle packet's `history_policy_attestation` route reopens a protected
  seed-close receipt by basename, verifies its close and per-task score
  signatures against the frozen seed roster, derives the history records from
  those bindings, reruns the existing selector, and signs only an exactly
  replayed static-seed policy. Static history binds only to the seed receipt
  and is valid for each frozen target generation; cumulative history also
  binds the exact contiguous prefix of closed target generations. Caller-
  supplied history records are not accepted. This route is currently covered by fixture tests; it does
  not create a real seed receipt, populate the qualified archive, provide
  lifecycle accounting, or establish a developmental result. Cumulative
  generation-close replay remains a separate prerequisite.
  `tools/prepare_cognition_cycle_frozen_cohorts.py` has separate source and
  confirmatory preparation paths. The source path pins the source roster,
  protocol, scorer, key identity, and full implementation file set before
  acquisition. The confirmatory path verifies the signed source close and
  immutable archive, generates the strategy-seed and target rosters, binds the
  archive and close digests, audits cross-stage non-overlap, and publishes
  answer-bearing files only inside the sealed private directory. Both paths
  refuse to overwrite differing artifacts. The lifecycle supervisor now
  sequences these paths and records their measured costs.
  `cognition_cycle_lifecycle_supervisor.py` now sequences source acquisition,
  archive creation, strategy-seed acquisition, matched target generations,
  restart checkpoints, and signed close barriers through the fixed child
  processes launched by `cognition_cycle_runner_process.py`. A CPU pilot found
  supervisor edge cases in roster-count validation, nested cost aggregation,
  non-cumulative policy routing, generation-close key envelopes, and replay
  when only process measurements vary. Focused fixes and regressions are
  required before a clean, newly pinned cycle; the exploratory pilot does not
  establish generalizable learning or model improvement.
  The source-stage close bridge writes the fixed names
  `source-seed-close.json` and `source-seed-close.result.json`; the oracle CLI
  and process adapter now allow those exact names alongside ordinary
  `cycle-score-*.json` packets, and reject other names.
- Use an automated supervisor only as the trusted router between those
  identities; it must not place sealed files in any runner-readable directory
  or include answer material in runner arguments, environment, logs, or output.
- Bind each per-task receipt bundle to the exact strategy, archive, context,
  event trace, execution measurement, scorer receipt, and implementation
  revision.
- Keep private keys, raw receipts, frozen rosters, answer material, and
  machine-specific paths outside Git.
- Treat the Boolean/integer procedure PRs and any unverified historical source
  pins as explicit prerequisites; resolve them through their existing review
  and custody gates.
- Preserve blocked cohorts unchanged. Continue unrelated preparation and
  integration work instead of weakening the blockers or repeatedly rerunning
  their audits.

### Status after the Dec. 25 lifecycle execution

The lifecycle supervisor is now implemented in
`tools/cognition_cycle_lifecycle_supervisor.py` and was integrated through
PRs [#4015](https://github.com/Zombinator85/SentientOS/pull/4015) and
[#4016](https://github.com/Zombinator85/SentientOS/pull/4016). A private
CPU-only exploratory cycle completed the source, seed, and three target
generation lifecycle and produced independently scored close receipts. That
execution used in-memory corrections for supervisor defects and used an older
target-profile-only history scope. Because the target operator sequence and
composition depth change by generation, later cumulative selections did not
use prior-generation outcomes. The run does not establish a cumulative
selection benefit.

PR #4017 corrected the observed supervisor defects. This branch changes the
profile-scoped selector path: static and cumulative conditions share the same
frozen lower-depth seed-profile scope, and cumulative selection adds verified
prior-generation outcomes from those profiles. The target and future profiles
are excluded from later-generation selector input; generation zero uses its
exact-profile seed. Static policy construction now passes the target generation
into selector replay, and revision mappings are normalized to the protocol's
fixed strategy order so serialized oracle requests reproduce the same choice.
Cross-profile transfer remains an
empirical hypothesis, so new cohorts must bind the corrected implementation
and report profile-level costs and negative-transfer controls. Keep all
private cohort, key, answer, receipt, and machine-specific evidence outside
Git; do not reuse the exploratory cohort as confirmatory evidence.

The saved three-generation typed-sequence run is summarized in
[cumulative acquisition transfer v1 evidence](cumulative_acquisition_transfer_v1_evidence.md).
Its signed closes and policy attestations verify, but its freeze pins an older
implementation and cannot confirm the corrected selector. The result is
retained as historical diagnostic evidence; confirmation requires a fresh
cohort frozen after the corrected selector is integrated.

A fresh target cohort was run after the corrected implementation reached
`main`, using independently verified external typed-sequence source evidence.
The [v2 transfer report](cumulative_acquisition_transfer_v2_evidence.md)
records validated signed closes, full target-process costs, and selection
changes. Cumulative history changed later choices but did not improve
qualification or held-out accuracy over static history. Historical source
acquisition costs remain incomplete for that external archive. A separate
[fresh-source text-procedure report](cumulative_acquisition_fresh_text_v1_evidence.md)
records a complete three-generation run with a newly acquired source archive.
It also found no cumulative efficiency or accuracy benefit: outcome history
changed every generation-1 strategy choice and increased candidate work, then
matched static choices in generation 2. This confirms fresh-source execution
for the text-procedure family; a qualified text-to-text source route remains
unestablished for typed-sequence targets.

A separate saved 60-target typed-sequence archive-composition screen is
summarized in the [report6 composition screen](typed_sequence_report6_composition_screen.md).
Its target-stage archive counts were lower than the no-history finite-grammar
arm, but every archive-backed trial had a runner/context-filter inventory
mismatch and the sham did not pass the exact-target gate. It does not
establish a causal or full-lifecycle benefit.

## Decision rule

Evidence for developmental improvement requires the cumulative system to
acquire at least one later, harder procedure with fewer total lifecycle
resources than the matched exposure and procedure-reuse controls, while
meeting the same qualification and fresh held-out accuracy criteria. The
result must persist across restart, survive correction without unrelated
forgetting, and show no unmitigated negative transfer. A null or negative
result remains a useful outcome. Until these conditions are independently
verified, SentientOS's broader cognition goal remains open.
