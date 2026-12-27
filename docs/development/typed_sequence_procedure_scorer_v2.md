# Typed sequence procedure scorer v2

The independent Boolean procedure-cycle scorer accepts the v1 task schema and
now has a v2 task shape for typed sequence composition. V2 binds the task to a
procedure-archive digest and a sorted allowlist of source skill digests. A
`sequence_map_text` operation is valid only when its source digest appears in
that allowlist, and its embedded text program must match its declared digest.
The scorer independently executes map, join, reverse, and left-rotation
operations when checking candidate programs.

The model-free candidate search also accepts sequence-valued acquisition
examples. Its finite grammar covers sequence predicates, join plus text
predicates, reversal and rotation, and allowlisted map compositions using
qualified one-operation conditional replacement or two-operation conditional
replacement compositions. The latter can be a conditional replacement
followed by a suffix or by another conditional replacement. The existing
acquisition runner can route a sequence library arm through this search and
binds the selected source skill and library inventory digest in its pending
record.

The allowlist is a task commitment, not proof that a source procedure was
qualified. The trusted task-freezing boundary must inspect the referenced
archive, verify source qualification and archive integrity, then bind the
archive digest and source skill digests into the sealed v2 task. The scorer
does not access private archives and does not establish that custody step by
itself. `bind_sequence_task_to_verified_procedure_archive` implements this
custodian-side step: it takes an explicit eligible source-skill ID set,
verifies each member in the procedure archive, and checks that each embedded
map operation exactly matches its referenced qualified text-to-text skill
before it emits the v2 binding. The sealed allowlist can therefore cover all
source skills available to candidate search, while the hidden target program
uses only the source procedure that generated it.

The custodian-side `prepare_sequence_cycle_cohort` now creates a three-
generation, two-task-per-generation v2 fixture roster. Its generations have
recursive program costs 2, 3, and 4. Before returning a roster, it runs the
same bounded candidate grammar over every private acquisition, qualification,
and held-out probe and requires the complete target behavior to have exactly
one fitting program. Candidate construction receives acquisition examples
only. Qualification and held-out rows are used only to test the resulting
candidates inside the custodian. A separate minimum-depth check uses
acquisition and qualification labels, but excludes held-out labels; it records
the minimum fitting cost in the declared finite grammar and requires the
intended program to attain that minimum. The v2 answer-free audit records role
counts, candidate counts, fitting operation shapes, and target depth evidence;
it does not record expected values. The full-roster uniqueness audit evaluates
held-out answers inside the custodian process, so it must run only on the
trusted side of a real freeze.
History task profiles count recursive operation cost, including the text
program embedded in `sequence_map_text`, so cost-3 and cost-4 generations do
not collapse to one profile just because their outer operation lists match.

Existing v1 text tasks remain unchanged. The existing lifecycle can now bind
the selected target family into its protocol digest and route the typed
sequence family through the custodian freeze boundary. The custodian verifies
the closed source archive, generates the sequence roster, and runs the
cross-stage task, recurrence-context, and typed-input overlap audit before
freezing. Focused fixture tests cover this routing and freeze-boundary
validation; they do not create or freeze an experiment cohort.

The sequence grammar audit and candidate search are finite and bounded. Its
minimum-depth claim is limited to acquisition and qualification examples under
the declared sequence grammar; it is not global semantic minimality. Fixture
tests do not establish successful cohort acquisition, transfer, retention, or
cumulative learning. The cohort-preparation test uses synthetic qualified
source procedures.

A real isolated CPU lifecycle attempt completed source acquisition, independent
scoring, and source-archive publication, then failed before confirmatory cohort
freeze. The 18-candidate archive projection contained no one-operation
`text_replace_after_token` candidate and no two-operation conditional rewrite
candidate, which the sequence-family generator requires. No typed target or
strategy-seed cohort was frozen, and no typed response or target score exists.
The attempt exposed a type mismatch in the current lifecycle: its source-stage
cohort produces text-to-Boolean procedures, while `sequence_map_text` requires
qualified text-to-text procedures.

A separate, previously completed CPU acquisition archive has passed the
current procedure-archive verifier and is bound to its prior run results. Its
answer-free text-to-text projection contains 8 one-operation and 8
two-operation conditional-rewrite candidates. The prior run receipt reports no
CUDA, model inference, answer-key opening, or held-out access. The archive is
marked `production_eligible: false`; its procedures remain candidates and
would need fresh target acquisition and qualification. The current lifecycle
cannot consume this archive because it requires a source archive and close
receipt from the same protocol. No external-retained-library import mode is
implemented yet. The earlier local metadata audit therefore did not establish
a usable source for a real typed cycle.

A custodian-side in-memory prefreeze check against the preserved archive has
since succeeded for six provisional tasks across three generations. All six
passed the declared-grammar uniqueness audit and the independent visible-label
minimum-depth replay. The first task required enumeration of 4,161 candidates,
so the prefreeze limit and independent certificate validator now share an
8,192-candidate ceiling instead of rejecting it at 4,096. The provisional
roster was not written or frozen, and no acquisition, qualification response,
or held-out score was produced. This shows that the saved archive can support
the current task generator; it does not establish lifecycle import, transfer,
retention, cumulative benefit, or complete source cost accounting.

The complete typed lifecycle and full cost accounting remain unverified.
Historical source-acquisition labels are recorded in the prior run, but its
saved evidence does not contain process-time or resource-cost receipts that
could be reconciled with a new lifecycle. The lifecycle reducer reloads
checkpoint-referenced child cost receipts and compares them with the receipts
observed by its custodian, oracle, and runner request methods. This detects a
returned child receipt that was omitted from checkpoint accumulation. It is
not yet a protocol-derived expected-call inventory, and it does not account
for supervisor, preflight, or other setup overhead. Oracle close receipts do
not validate complete lifecycle costs.

The typed fixture now includes a second, independently implemented minimum-
depth replay in the reference scorer. It validates the answer-free qualified
library inventory against the task's archive digest and source-skill allowlist,
then enumerates the pinned typed-sequence grammar without calling the
runner-facing candidate generator. It evaluates acquisition and qualification
labels only and binds the resulting certificate into the answer-free
prefreeze audit and roster depth status. A candidate-count bound fails closed.
This closes the fixture's same-generator depth-check gap. It does not establish
semantic novelty: the fixture still has two tasks per generation, one family
ID across generations, and generation-zero predicates that overlap prior text
families. The v5 freeze now stores the answer-free per-task certificates and
the oracle recomputes them from the frozen roster and qualified source archive
before processing typed-sequence requests. This verifies lifecycle reload and
archive binding but does not authorize a real typed cohort: task-family
novelty and full lifecycle cost inventory remain open.
