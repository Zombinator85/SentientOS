# Cognition research adaptation note — 2026-12-11

## Decision

Continue with SentientOS's existing evidence and history owners. Reuse research
mechanisms as hypotheses and comparison arms; do not import another agent
framework or treat a larger memory store as learning. Preserve immutable
experience records. Refine a separate, versioned eligibility projection for
what can guide a later task, and measure whether that guidance changes correct
answers on disjoint tasks.

## Evidence from research

- **AutoGuide** generates conditional guidelines from prior experience and
  selects them for the current state. Its useful mechanism is contextual
  applicability, not an unqualified global instruction. The existing research
  owners `work/experience_induction_guideline_selection.py` and
  `work/verified_guideline_applicability.py` already represent these ideas as
  answer-free, non-authoritative experimental contracts. The NeurIPS paper
  describes the method; this note does not reuse its source code.
- **PlugMem** separates episodic, semantic, and procedural knowledge and
  organizes retrieval around knowledge units. Its repository declares
  Apache-2.0. SentientOS already distinguishes scored episodes, descriptive
  evidence, and prescriptive candidates; the transferable idea is keeping
  those roles separate, not adopting PlugMem's runtime. [Paper](https://arxiv.org/abs/2603.03296),
  [repository and license](https://github.com/TIMAN-group/PlugMem).
- **ReMe** combines success/failure distillation, context-adaptive reuse, and
  utility-based refinement. Those mechanisms motivate selective promotion and
  maintenance, but the paper's benchmark results do not establish effects in
  SentientOS. The official repository currently declares Apache-2.0;
  integration is unnecessary for adapting the ideas.
  [Paper](https://aclanthology.org/2026.findings-acl.829/),
  [repository license](https://github.com/agentscope-ai/ReMe/blob/main/LICENSE).
- **HoMe** adds a directly relevant method for improving the memory harness
  itself: trace failures through construction, maintenance, retrieval, and
  answering; keep each harness candidate versioned; smoke-test it before a
  formal evaluation; and reuse prior memory state only when construction is
  equivalent. Its search gates structural changes before prompt-only tuning.
  On its two memory benchmarks, HoMe improved the BEAM score from 0.650 to
  0.704 and reduced average query tokens from 101.8K to 60.4K. On
  LongMemEval-S, the score change from 0.888 to 0.916 was not statistically
  significant; category-level regressions also remained. These results support
  testing the method, not assuming its gains transfer to SentientOS.
  [Paper](https://arxiv.org/abs/2611.34624),
  [implementation in ReMe](https://github.com/agentscope-ai/ReMe).
- **Experience-following evidence** reports that similar retrieved inputs can
  induce similar outputs, allowing both useful examples and mistakes to
  propagate. SentientOS's measured input-copy errors are a direct reason to
  keep copy rate and answer correctness separate when scoring memory effects.
  [ACL 2026 study](https://aclanthology.org/2026.acl-long.27/).
- **Memory filtering evidence** finds that false deletion can be more damaging
  than false retention in its tested synthetic setting, while bad labels can
  still steer generation. This supports preserving historical records and
  changing only a new, evidence-bound retrieval projection. It does not
  establish a universal retention policy.
  [REALM 2026 study](https://aclanthology.org/2026.realm-1.16/).

### Boundary for ReMe-style utility

ReMe tracks retrieval frequency `f` and utility `u`; `u` increases when a
recalled experience is associated with a successful task, and its reported
deletion rule applies only after `f >= 5` when `u/f <= 0.5`. This is a useful
pool-maintenance heuristic, but that counter alone does not identify which of
several recalled memories caused a success. SentientOS should not turn
co-occurrence into a truth or deletion decision. Keep source evidence
immutable; treat recall and outcome counts as descriptive exposure; and let a
separate, versioned retrieval-eligibility projection change only when
receipt-verified matched inclusion/withholding evidence supports the change.
Score correctness, wrong answers, abstentions, and input-copy errors
separately, and qualify the estimate by task family and applicability
context. The paper's `5` and `0.5` thresholds are benchmark choices, not
SentientOS defaults. [ReMe utility definition and thresholds](https://aclanthology.org/2026.findings-acl.829/).

## Existing SentientOS mechanisms

- `sentientos.resident_developmental_cognition` validates task-family examples
  against recorded deterministic scores, ranks favorable/comparable evidence
  above wrong or abstained examples, tracks overlapping probes, and exposes
  matched retrieval and lesson-evidence prompt projections.
- `work.experience_induction_guideline_selection` freezes answer-free
  candidate banks and verifies that a selector returns only offered IDs.
- `work.verified_guideline_applicability` revalidates source candidates and
  withholds ambiguous, unsupported, changed-context, or non-unique matches.
  Its generic `certify_applicability` path re-induces the target rule from
  public target support and therefore cannot establish target-support-free
  transfer.
- A separate `certify_history_rule_applicability` path does support an empty
  target-support list, but only when the source and target owners attest the
  same stable recurrence context and shared private roster. The bank projection
  can select a uniquely matching source rule under that contract. This is a
  useful narrow experiment path, not an open-ended contextual selector or
  evidence of resident integration. The broader evaluation must freeze its
  applicability decision from pre-existing context evidence before held-out
  outcomes exist.
- Existing V8 and successor reports show that supplied history can change
  answers on fresh synthetic probes. They also report copying and abstention
  failures. They do not show that a lesson was admitted into resident
  cognition and then changed later behavior after target-specific support was
  removed.

## Next empirical question

The next learning claim needs a disjoint held-out task whose rule is absent
from its prompt and whose input probes do not overlap source episodes. Bind
the retained, independently scored source evidence and its exact implementation
bytes before target generation. Compare the same resident system with:

1. no retained lesson;
2. raw source episodes;
3. an evidence-derived, context-qualified prescriptive lesson; and
4. a matched contradictory or non-applicable lesson control.

Score correct answers, wrong answers, abstentions, and copied inputs
separately at the task unit. Preserve the source records in every arm; vary
only the eligibility projection and delivered content. A positive result must
be attributable to the retained experience, survive a restart or equivalent
state reload, and transfer to disjoint tasks. A selector choosing the right ID,
a prompt changing, or a deterministic rule fitting target support is not by
itself evidence of cumulative learning. Cumulative evidence additionally needs
sequential rounds: admit only lessons justified by earlier completed scores,
then test the updated bank on a new disjoint cohort and compare its effect with
the unchanged earlier bank and a no-retained-lesson condition. Previously
scored cohorts become source evidence only after their held-out role is closed;
future cohorts remain uncontaminated.

Exact source-byte capture remains a prerequisite for the next frozen study.
The standalone capture helper drafted during this review was removed because no
active study runner called it and its behavior had not been validated. Add
capture and final-precommit verification inside the versioned pre-target
coordinator when a real cohort is ready; the coordinator must enforce that
verification before it creates targets or scoring keys.

## Sequential-evaluation refinement — 2026-12-12

Recent continual-agent evaluations sharpen the sequential requirement above.
AgentCL distinguishes dependent streams, where later tasks have known reusable
knowledge, from independent held-out tasks, and finds that conventional streams
with unknown dependencies can obscure whether memory designs help. MemoryArena
likewise evaluates acquisition and later action inside interdependent
multi-session tasks, rather than treating recall and task solving as separate
capabilities. A 2026 arXiv preprint on sequential memory reuse reports that
abstract procedural memories can transfer more reliably than detailed
trajectories, while negative transfer can disproportionately hurt difficult
cases. These findings motivate evaluation choices; they are not evidence about
SentientOS.
[AgentCL](https://arxiv.org/abs/2606.02461),
[MemoryArena](https://proceedings.mlr.press/v306/he26am.html), and
[When Continual Learning Moves to Memory](https://arxiv.org/abs/2604.27003).

For the next sequential SentientOS study, preregister task relations before
seeing target outcomes: (a) dependent tasks with an explicitly shared rule,
(b) unrelated held-out tasks, and, only when justified, (c) contexts where
applicability is uncertain. At each wave, preserve the prior bank, admit only
experience justified by the independently completed score from the preceding
wave, then compare the updated bank against that frozen prior bank and an
empty-memory arm on the same new tasks. After intervening waves, revisit a
small frozen subset of earlier tasks to measure forgetting and interference.
Report by preregistered task and difficulty blocks, separating correct answers,
wrong answers, abstentions, invalid outputs, and input-copy errors. This
isolates the marginal value of each admitted wave and exposes harmful retrieval
alongside forward transfer.

Use HoMe's diagnosis as an evaluation aid, not as permission to optimize on
held-out outcomes. For each failure, preserve a trace from the scored source
episode through retention, applicability decision, selected memory, prompt
projection, and answer. Classify the first point where the evidence was lost
or misused before proposing a harness change. Explore structural changes on a
development cohort; keep the final transfer cohort hidden from candidate
selection. A saved memory state may be reused across candidates only when
their construction paths are byte-identical and the state digest matches.

The current 64-task strategy-inclusion cohort is useful for its frozen
same-context inclusion question, but it does not implement this sequence: its
history bank stays fixed and no task result is admitted between waves. Keep that
cohort unchanged. Treat sequential acquisition and the independent-task test as
a later study, and preserve the separate provenance and evidence-custody gates
already required above.
