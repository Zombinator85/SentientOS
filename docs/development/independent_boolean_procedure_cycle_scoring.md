# Independent scoring for Boolean procedure cycles

`tools/score_boolean_procedure_cycle_independent.py` is a reference scorer for
private, frozen Boolean procedure task plans. It computes task outputs in its
own bounded interpreter and does not import the SentientOS procedure runtime,
archive, search, acquisition runner, or model code. It supports the integer,
text, and sequence-text Boolean operators in the experimental operator PRs,
plus typed `boolean_not` composition.

## Custody boundary

Task plans contain the hidden reference program and a random 256-bit custody
nonce. Keep plans and nonces in the private scorer domain. The
`boolean_procedure_task_digest` function creates a nonce-bound commitment for
the runner's response packet. The
`release_boolean_procedure_acquisition_examples` function returns only rows
marked `acquisition`; qualification and held-out answer values are never
returned by it. The scorer returns per-probe commitments and outcome classes,
not the program, inputs, predictions, or answer values.

`release_boolean_procedure_scoring_probes` returns qualification and held-out
probe inputs without the reference program or expected outputs. A custodian can
deliver those probes and the task commitment to an acquisition runner, then
send its response packet to a separate scorer process.

`score_boolean_procedure_cycle_qualification` is the per-candidate feedback
path during acquisition. It evaluates only acquisition and qualification rows,
returns no held-out counts or probe commitments, and marks the held-out block
unevaluated. The full `score_boolean_procedure_cycle_program` API remains a
combined fixture and final-scoring interface; a live supervisor must not route
its held-out fields to a runner before generation closure. The supervisor must
invoke final held-out scoring only after every arm in that generation is
closed.
Qualification-only scores use the same Ed25519 attestation interface as final
scores; verification binds the exact qualification score digest, task, response,
protocol, and scorer implementation without adding held-out data to the signed
receipt.

`close_boolean_procedure_cycle_generation` is the scorer-side batch barrier.
It requires a response for every frozen task in every condition, performs a
qualification-only pass over the complete generation, and refuses closure if
any candidate fails. Only after every candidate qualifies does it call the
final program scorer and return an answer-free generation-close digest with
per-condition score bindings. This API does not launch processes, persist
receipts, sign the aggregate close digest, or enforce filesystem isolation; the
supervisor must provide those controls and separately attest individual scores.

The separate `tools/search_boolean_procedure_cycle_candidates.py` proposal
engine consumes only `release_boolean_procedure_acquisition_examples` output.
It never imports this scorer or reads task plans. The qualification API is the
feedback boundary; a trusted supervisor is still needed to launch isolated
runner/oracle processes and withhold final held-out scoring until closure.

`tools/run_boolean_procedure_cycle_acquisition.py` provides the arm-side
acquisition state transition. It keeps the strategy order and protocol/scorer
pins fixed, proposes one support-fitting candidate at a time, accepts only an
Ed25519-attested qualification-only receipt bound to that exact candidate,
and excludes failed candidates before retry. A qualified program is retained
in an atomically written per-task state file. On POSIX the runner checks that
its parent directory is owned by the current UID with mode `0700` and its
state file is owned by that UID with mode `0600`; reload rechecks task, arm,
release, protocol, scorer, and key identities. The helper does not launch a
process, provision UIDs, route oracle feedback, choose history policies, or
close a generation. Its command entry point accepts one custodian request from
the current arm's provisioned inbox and publishes an answer-free response to
that arm's response directory. It derives the arm from the Unix account,
checks request ownership and mode, and refuses strategy or search-budget
changes after state exists. A supervisor must still isolate the runner from
private plans and scorer credentials, provide verified history policy, route
qualification-only receipts, and close each generation. The current tests and
disposable WSL runner-UID check cover state continuity and binding only; they
do not establish a complete cycle.

`tools/score_boolean_procedure_cycle_packets.py` adds the oracle-side packet
handler for the provisioned WSL layout. It runs under `sentient-oracle`, reads
the frozen cohort and freeze record from the custodian-only directory, and
accepts only custodian-owned request files. Runner responses are read from the
arm-specific response directory with their expected UID, group, and mode; the
JSON reader opens without following a final symlink and validates the opened
file descriptor before parsing. The oracle signing key is provisioned once
with `--initialize-key`; `--show-key` prints only its public identity.

Qualification requests return a signed qualification-only receipt. A
generation-close request must name every task in all seven arms and provide
each task's signed strategy-policy binding. The handler invokes the existing
all-candidates qualification barrier before it emits signed held-out score
packets and a signed close receipt. Requests bind the cohort digest, protocol,
scorer implementation digest, and oracle key identity to the freeze record.
This is packet and scoring plumbing: it does not create the cohort or freeze,
run arm processes, route feedback into runner inboxes, or supervise the
three-generation lifecycle. Those missing controls must be implemented and
preflighted before running a real cohort.

`audit_boolean_procedure_cycle_roster` checks three or more sequential
generations, exact task-roster matching across conditions, input disjointness
across distinct tasks, and no repeated reference program or recurrence
context across generations. The legacy schedule also requires strictly
increasing program depth. The typed-sequence balanced schedule accepts six
tasks per generation only when independently verified minimum-depth
certificates establish exactly two tasks at each depth 2, 3, and 4 in every
generation. Its report contains task commitments and depth/count summaries
only. The audit binds a pre-roster cycle-design digest to avoid a circular
protocol hash. The custodian then includes the report digest in the final
frozen protocol and preserves the private roster; the audit does not create
custody or authenticate who froze the roster.

Balanced sequence rosters carry the frozen certificate map through later
supervisor and oracle roster checks; those checks cannot infer minimum depth
from nominal program length. Strategy bootstrap remains bound to the two
depth-two query profiles in generation zero. An exact seed profile is used
when present; a deeper generation-zero target with no exact seed profile uses
only strictly lower-depth seed profiles, and that scope is bound into the
signed selection and replay. Deeper targets in that generation are still
acquired, qualified, and scored in their assigned arms; they do not expand the
initial seed cohort.

For later generations, history scope is bounded by completed earlier stages,
not by requiring a different abstract task profile. The profile deliberately
omits concrete inputs, recurrence contexts, and private program parameters;
therefore a prior outcome with the same reusable task shape may guide a fresh
task. The roster audit separately requires distinct concrete tasks, programs,
inputs, and recurrence contexts across generations. Static history remains
seed-only, while cumulative history may additionally include completed prior
target generations. The selected profile scope is included in the signed
history selection. When the exact target profile is already in the authorized
scope and has at least two verified outcomes for every strategy revision, the
selector narrows to that exact profile. If any strategy is under-observed, it
keeps the broader authorized scope instead of silently comparing an
incomplete strategy set. This is a selection policy; it does not establish
that exact-profile history improves acquisition or transfers to another
profile.

Each task must declare distinct acquisition, qualification, and held-out
inputs. The scorer checks disjointness within that task. The roster audit
checks non-overlap across tasks and generations before any answers are
available. An optional Ed25519
attestation binds the protocol, scorer implementation, task, response, and
score digests using a scorer-process-owned signing callback. Signature
verification proves those bytes were signed by the key in the frozen scorer
identity; it does not prove independent custody by itself. This module does
not create or custody a cohort or measure learning efficiency.

## Evidence boundary

Tests use public fixtures and verify interpreter and response-contract
behavior only. Green tests do not establish independent custody, qualification,
transfer, retention, cumulative learning, or developmental improvement. A real
cycle still needs frozen source and target rosters, a separate scorer process,
implementation digests, receipt verification, matched controls, restart and
correction checks, and complete lifecycle cost accounting.

## Separate run namespaces

The cycle tools keep the original `/var/lib/sentient-cycle` layout when
`SENTIENT_CYCLE_RUN_ID` is unset. A lowercase run ID selects
`/var/lib/sentient-cycle/runs/<run-id>` for the private roster, score packets,
runner state, and process receipts. Invalid IDs fail closed. The process
adapter passes only the validated run ID through its otherwise-cleared child
environment, so every role resolves the same run-specific directories.

Provision a new namespace additively, then run the disposable OS preflight in
that namespace before freezing a cohort. Provisioning refuses to reuse a run
directory with unexpected ownership or modes. Use a fresh run ID for a new
protocol; never move, rename, or reuse an existing cohort's namespace.
The namespace keeps the configured run's private roster, score packets,
responses, and learner state on separate paths while preserving the existing
per-arm UID, group, and permission checks. The run ID is a path selector, not
a new OS identity or a substitute for the OS preflight.
