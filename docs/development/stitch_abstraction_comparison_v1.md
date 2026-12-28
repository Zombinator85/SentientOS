# Stitch abstraction transfer comparison v1

**Status:** protocol design in progress. No cohort is frozen and no target
experiment has run. This comparison does not claim cumulative developmental
improvement.

The initial sequence-to-Boolean target proposal is superseded before freeze.
The preserved source audit found no qualified sequence-compatible Stitch
template. The fresh comparison will use text-to-Boolean targets, matching the
existing qualified source archive and its two independently round-trip-checked
templates. The target roster must still be fresh, answer-free audited, and
independently scored.

## Question

On fresh, matched text-to-Boolean tasks, does an abstraction that Stitch
discovers from the same independently qualified source-procedure bank improve
acquisition over primitive-only search or direct retained-procedure search,
after charging for abstraction discovery and all candidate work?

The preserved [cumulative acquisition v5 evidence](cumulative_acquisition_v5_evidence.md)
already records two-generation qualified-procedure reuse and extension with
lower candidate-filtering work at matched competence. It does not test Stitch
abstractions, outcome-guided selection, or full lifecycle cost. This is the
first test of the Stitch abstraction representation; a positive result would
motivate a follow-up that adds discovered abstractions to cumulative
acquisition. A null result, a non-transferable abstraction, or a cost increase
at matched competence must remain visible and should prevent lifecycle
expansion based on this result.

## Matched treatments

All treatments receive the same frozen task rows, support examples,
qualification inputs, held-out inputs, candidate budget, fixed acquisition
implementation, and independent scorer. All treatments use the same source
qualification receipts and source archive digest.

| Treatment | Search material available to the target runner |
| --- | --- |
| Primitive | Existing text candidate grammar only |
| Retained procedures | Primitive grammar plus the qualified source procedures |
| Stitch abstraction | Primitive grammar plus typed templates extracted from Stitch abstractions over the same source procedures |

Only the Stitch custodian path receives Stitch definitions and extraction
metadata. The acquisition runner receives only the selected validated
template packet, authorized support release, and target identity. No treatment receives
qualification or held-out answers.

## Roster and source bank

Use six matched text-to-Boolean target tasks: two tasks at each independently
certified minimum candidate-grammar depth 1, 2, and 3. Put one depth in each
of the three existing generations using a frozen schedule of `(1, 2, 3)` and
two tasks per generation. The exact roster must be generated after the
implementation and protocol digests are frozen. Bind task identity,
family, recurrence context, operation grammar, support/qualification/held-out
input digests, and complete finite-grammar minimum-depth certificates. Keep
all target tasks fresh and disjoint from every preserved bundle by the
answer-free overlap auditor. The three treatment arms receive the same six
task digests and same private task bytes.

Reuse the sealed 18-member qualified text-to-Boolean source archive and its
published two-template inventory. Before target freeze, the custodian and
independent verifier must revalidate archive membership, source qualification
receipts, stable recurrence-context IDs, exact Stitch round trips, inventory
digests, and template use counts. The source archive and target roster must
pass the answer-free disjointness audit. If any binding or receipt is
unavailable, do not freeze the target cohort. Preserve the source archive and
inventory; do not rerun their source attempts.

The currently published inventory has two templates. Freeze one template for
the Stitch arm using a source-only rule: highest verified source-use count,
then lexicographically smallest template digest for ties. Bind its exact
template and archive digests to every Stitch task. Target outcomes cannot
change template selection. This rule matches the current per-task runner,
which accepts one template packet per binding. Any move to multi-template
search requires a protocol revision and a new implementation freeze.

The reused archive's complete source-acquisition lifecycle cost is not
available as a public aggregate. Report target comparison costs as incremental
from the verified archive and template inventory unless the custodian can
reconcile every required source receipt before freeze. Do not claim full
abstraction payback when source or setup costs are missing.

The six-task size and depth schedule are a proposed smallest meaningful pilot
roster, not an authorization to freeze or a claim of statistical power. The
exact target generator, `(1, 2, 3)` depth schedule, probe counts, candidate
limits, template selection, and scoring tolerances must be pinned before the
freeze; they cannot be changed in response to outcomes. The existing text
cohort builder and independent minimum-depth auditor must verify the exact
schedule on the frozen roster.

## Acquisition and scoring

Each target runner gets a new process and exactly one treatment's authorized
search material. It may read only that task's support release and its assigned
source procedure or Stitch-template packet. It may not read the source archive
receipt keys, task plan, qualification labels, held-out labels, another
treatment's state, or oracle process memory.

Every proposed candidate uses the existing program-response packet shape and
goes through the ordinary independent qualification scorer. A failed
qualification excludes that candidate digest and charges the next attempt.
Search exhaustion and budget exhaustion are terminal abstentions and score as
zero qualification and zero held-out accuracy. Malformed packets fail the
generation before held-out scoring.

The treatment-specific WSL entrypoint accepts a closed, attested request
under one of three separate runner identities. It persists pending proposals
in that identity's private learner directory. The root supervisor joins the
runner and oracle through a one-task proposal, qualification, and feedback
loop, recording process-cost receipts for each child call. The oracle checks
the treatment binding and response before signing qualification feedback.
This provides a candidate-to-qualification lifecycle; it does not freeze a
cohort or authorize an experiment, and it does not yet implement cumulative
history selection across generations.

The custodian retains task answers and scoring keys. The independent scorer
verifies the exact frozen cohort, runner packet, candidate digest, treatment
policy, scorer revision, and receipt signatures. It releases only the
authorized qualification feedback to the runner and opens held-out answers
only after the matched treatment roster has resolved every acquisition
attempt.

## Cost and analysis

Record target generation, Stitch execution, source round-trip verification,
template extraction, candidate enumeration and evaluation, runner
startup/restart, qualification, held-out scoring, and lifecycle orchestration.
Use the existing stage-bound process-cost receipt system. Reconcile preserved
source and inventory receipts where available. Report shared source/setup
costs separately and charge Stitch discovery/extraction fully to its
treatment; do not divide shared work arbitrarily among tasks. Missing
historical source costs cannot be treated as zero. If those costs are
unavailable, report only the incremental cost since the bound archive and do
not claim full abstraction payback.

Report per-task and per-depth qualification, held-out exact counts,
abstentions, candidate/example evaluations, feedback labels, child CPU/wall
costs, coordinator CPU/wall/memory, and shared costs. Compare costs only where
qualification and held-out accuracy match. Include paired task differences
and denominators. A candidate that fits support examples is still unqualified;
the smoke check already showed that underconstrained support can admit a
spurious literal.

## Versioned integration boundary

The current cycle runner and signed strategy policy accept the fixed v1
strategy set. Keep that contract and its frozen cohorts unchanged. The v2
protocol must bind a treatment identifier (`primitive`, `retained_procedure`,
or `stitch_abstraction`), the exact search implementation digest, source
archive/template digests, budgets, and cost fields. The existing generic
program-response schema and independent candidate scorer can be reused, as
confirmed by a CPU regression; policy and runner state need a new versioned
binding so a Stitch proposal cannot be mislabeled as a v1 strategy.

`tools/boolean_procedure_cycle_treatment_binding.py` now defines the closed,
answer-free treatment binding packet for the task, protocol, common source
archive identity, search implementation, candidate budget, and treatment's
authorized material digest. Its verifier rejects mismatched treatment/material
pairs and tampering. The protected oracle now signs a binding only after
confirming its task digest belongs to the named generation and arm in the
frozen roster. The supervisor checks the returned packet digest and Ed25519
attestation against the pinned protocol, scorer revision, key ID, task, and
treatment. `tools/run_boolean_procedure_cycle_treatment_runner.py` consumes
the signed binding under the isolated treatment identity, persists pending
proposals in private state, and accepts only score-attested feedback. The
protected oracle scores treatment responses against the named frozen task and
does not evaluate held-out rows. The supervisor exposes a bounded one-task
proposal, scoring, and feedback loop and records process-cost receipts for its
child calls. The search implementation digest covers the candidate dispatcher,
state transitions, process entrypoint, and candidate-search dependencies.

The WSL boundary contract and provisioner now define three additional
dedicated identities for these treatments, with separate inbox, response, and
learner-state directories. Only the retained-procedure identity receives the
qualified procedure-archive group; the Stitch identity receives a template
packet through its own inbox. The default disposable preflight covers these
identities along with existing cycle and history-baseline identities. The
three accounts were provisioned in Ubuntu 24.04 WSL, and the disposable
preflight passed across all 14 identities, including cross-arm input/response/
state denial, oracle-only score and sealed access, network isolation, and
sentinel cleanup. This verifies the OS boundary configuration; it does not
exercise a treatment request through that boundary or authorize a cohort.

Before generating the pilot cohort, use the existing isolated WSL
custodian/oracle/runner boundary for a disposable access preflight. Verify
that each runner cannot read answer material, keys, other treatment state, or
network resources, and that a restarted runner receives only its allowed
history. The current one-task loop is not the frozen three-generation
comparison: the supervisor does not yet accumulate qualified target procedures
or use prior-generation outcomes to select new procedures. Freeze code,
protocol, scorer, archive, grammar, and task generator digests before the
cohort is generated.

No GPU, CUDA, or model inference is part of this comparison.
