# Native failure conflict pilot

This CPU only pilot compares the existing native primitive search with the
bounded `failure_conflict` search on a fresh matched text cohort. Both arms
receive the same released task examples and have no retained procedure library
or strategy history. The failure conflict arm uses the existing execution
semantics, released per candidate feedback, applicability checks, and bounded
partial operator applications.

The custodian freezes three generations of four tasks with depths 1, 2, 3,
and 3 in each generation. Acquisition and held out evaluation remain behind
the existing runner and independent scorer boundary. Private rosters and
answers stay custodian side. The public freeze binds an explicit empty
procedure archive and has no source close stage because this comparison uses
no learned source procedure.

The comparison must report qualification and held out performance alongside
candidate executions, candidate example evaluations, derived explanations,
applicability checks, pruned candidates, partial operator applications,
process costs, and generation close costs. It must not treat pruning alone as
a computational saving. The pilot does not estimate cross task transfer,
query value, recursive improvement, or benefit from a retained explanation
library; those require separate matched experiments.

A positive result requires distinct unevaluated compositions to be removed
under sound applicability conditions, with qualification and held out
performance preserved and lower complete accounted cost. A null or negative
result is a valid outcome. The freeze and this protocol do not report an
experimental result.
