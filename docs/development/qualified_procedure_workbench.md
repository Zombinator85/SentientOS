# Qualified procedure workbench

The workbench explores executable procedure composition and evidence-gated
reuse outside the resident cognition path. It can compose qualified source
procedures under fixed depth and syntax bounds, rank candidate sources from
verified outcomes, require separate target qualification, and persist a new
archive through exclusive creation. Archive-to-archive generation replays
source selection and composition before accepting a qualified result.

The search can use an already qualified composition as a source for another
bounded ordered composition. For exact integer-affine procedures, equivalent
behavior is evaluated once while each distinct source lineage remains
available for selection and qualification. The selection digest binds the
chosen lineage; equivalence does not combine or transfer its evidence. Search
records report semantic candidates, lineage candidates, candidate-example
executions, and primitive-rule executions separately.

Its cost records keep evaluator feedback, candidate-pair evaluations,
candidate-example evaluations, source-candidate row visits, history records
scanned, permission-inventory receipt verifications, selector work units,
external evidence-receipt verifier callbacks, candidate-example executions,
primitive-rule executions, and qualification examples as separate units.
Source-candidate row visits count the inventory guard, inventory digest,
eligibility, search replay, candidate lookup, and archive-membership passes
represented by each record. Receipt callbacks count one unit per external
verifier invocation, including selection and mandatory replay checks; they do
not measure the time or other resources consumed inside a verifier.
Permission-inventory checks in history-guided selection are a named subtype of
receipt callbacks, so those dimensions overlap and must not be added as unique
callback counts. Generation-chain records separately bind acquisition feedback
labels already represented by the starting archive; they do not fold those
labels into new-generation target feedback counts or imply that other
seed-stage lifecycle costs are known. These measurements are not combined into
a whole-lifecycle efficiency score. A future paired acquisition study can
report them alongside qualification and held-out validation without collapsing
them into a single score.

The experiment-only acquisition-strategy selector can also seal compact
per-strategy estimates from an independently verified prior selection. The
summary binds the source selection, history inventory, strategy revisions,
procedure archive, and an explicitly excluded target profile. Later selection
reuses the same ranking rule while counting summary reads, source-history
scans, source receipt checks, and consolidation work separately. It contains
no task answers or procedure bodies. A raw-versus-consolidated history study
must count the one-time source and consolidation costs; this adapter does not
itself establish a competence benefit.

The focused tests use fixture evidence verifiers. They exercise validation,
ranking, composition limits, archive integrity, and process restart behavior;
they do not establish private custodian receipt custody or real-world learning.
The workbench does not write resident memory and does not claim durable or
general cognition.
