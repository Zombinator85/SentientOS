# Qualified procedure workbench

The workbench explores executable procedure composition and evidence-gated
reuse outside the resident cognition path. It can compose qualified source
procedures under fixed depth and syntax bounds, rank candidate sources from
verified outcomes, require separate target qualification, and persist a new
archive through exclusive creation. Archive-to-archive generation replays
source selection and composition before accepting a qualified result.

Its cost records keep evaluator feedback, source-candidate row visits,
external evidence-receipt verifier calls, candidate-example executions,
primitive-rule executions, and qualification examples as separate units.
Source-candidate row visits count the inventory guard, inventory digest,
eligibility, search replay, candidate lookup, and archive-membership passes
represented by each record. Evidence-receipt rechecks count one unit per
external verifier callback, including selection and mandatory replay checks;
they do not measure the time or other resources consumed inside a verifier.
Permission-inventory checks in history-guided selection are also reported as a
named subtype of receipt checks, so those two dimensions overlap and should
not be added together as unique callback counts.
These measurements are not combined into a whole-lifecycle efficiency score.
Generation-chain records separately bind the total acquisition feedback labels
already represented by the starting archive. They do not fold this starting
archive total into the new-generation target feedback count. This captures
seed acquisition labels without implying that other seed-stage lifecycle costs
are known or complete.

The focused tests use fixture evidence verifiers. They exercise validation,
ranking, composition limits, archive integrity, and process restart behavior;
they do not establish private custodian receipt custody or real-world learning.
The workbench does not write resident memory and does not claim durable or
general cognition.
