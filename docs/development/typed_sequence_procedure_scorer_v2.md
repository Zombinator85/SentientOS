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
only; qualification and held-out rows are used only to test the resulting
candidates inside the custodian. Its answer-free audit records role counts,
candidate counts, fitting operation shapes, and target digest-match count; it
does not record expected values. The audit evaluates held-out answers inside
the custodian process, so it must run only on the trusted side of a real freeze.
History task profiles count recursive operation cost, including the text
program embedded in `sequence_map_text`, so cost-3 and cost-4 generations do
not collapse to one profile just because their outer operation lists match.

Existing v1 text tasks remain unchanged. The sequence grammar audit and
candidate search are finite and bounded; fixture tests do not establish
general semantic minimality, successful cohort acquisition, transfer,
retention, or cumulative learning. The cohort-preparation test uses synthetic
qualified source procedures. A local metadata audit found a previously
qualified source archive with both one-operation and two-operation
conditional-rewrite procedures; it was not used to generate a real cohort. A
real pilot still needs confirmation that the established lifecycle and
signed packet/cost path accept this v2 roster, and a frozen disjoint cohort.
The lifecycle reducer now reloads and audits all checkpoint-referenced child
cost receipts, binds that answer-free report to the checkpoint digest, and
reports its limited scope. Oracle close receipts still do not validate a
complete lifecycle-cost inventory, so this does not enable a full-cost claim.
No real typed cohort has been created or run.
