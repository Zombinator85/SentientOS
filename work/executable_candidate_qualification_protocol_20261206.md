# Executable candidate qualification protocol (2026-12-06)

## Purpose and evidence boundary

The first executable developmental candidate scored 12/12 on one fresh
modular-residue block. That establishes exact-block deterministic execution
after provenance checks. It does not establish that an induction method
learned the rule, that the candidate survives adversarial support, or that its
applicability gate safely controls reuse.

This protocol specifies the next CPU-only contract qualification before any
new model comparison or resident integration. Use hand-authored public toy
requests with synthetic digests. Do not open a target key, reuse a consumed
held-out block, call Hermes, or describe protocol conformance as cognitive
improvement. Record case inputs and aggregate decisions; keep any future
held-out answers separate for the independent scorer.

Applicability requires the answer-free request that supplied the support rows.
It recomputes the unique candidate from that request before returning `PASS`,
`FAIL`, or `UNKNOWN`; an unkeyed self-digest alone is not accepted as
candidate provenance. The execution wrapper uses the same verified request
and applicability path before evaluating the rule. Exact-scope probe vectors
must be lists or tuples of exact integers; booleans and byte strings do not
satisfy the input contract. Recomputing proves consistency with the supplied
request, not who supplied it; callers must bind the request to the frozen
preparation or lineage receipt before treating `PASS` as provenance evidence.
The existing 14-case qualification receipt predates this provenance check and
does not qualify the current source revision; this change has not yet been
requalified.

## Frozen challenge matrix

| Case | Public construction | Required result | What it establishes |
|---|---|---|---|
| Unique fit | Affine support rows `(0, 7)`, `(1, 10)`, and `(2, 13)`; probe set `[3, 4]` | Candidate emitted with preliminary-fit status; exact task and probe set return `PASS` | Deterministic contract path only |
| Underdetermined modular support | Modular rows `(0, 0)` and `(15, 0)` | `ambiguous_within_declared_dsl`; no executable candidate; retain all compatible rules and their digest | The inducer does not silently choose among rules that fit support |
| Disagreement witness | Compare the modulus-3 and modulus-5 hypotheses from the ambiguous case over the predeclared domain `0..15` | Return the first differing input and both predictions; mark `oracle_consulted: false` | The hypotheses are distinguishable, not which one is true |
| Inconsistent support | Affine rows `(0, 0)`, `(1, 1)`, and `(2, 3)` | `no_rule_in_declared_dsl_fits_support`; no candidate | The inducer does not force a fit within its grammar |
| New task, same family | Reuse a unique-fit candidate with a different nonempty task digest | Applicability `UNKNOWN`; execution withheld | Family identity alone does not establish reuse |
| Wrong family | Reuse that candidate under another registered family | Applicability `FAIL`; execution withheld | The family boundary is enforced |
| Changed probe scope | Keep family and task digest, alter or extend the probe set | Applicability `FAIL`; execution withheld | The candidate cannot execute outside its bound probe scope |
| Boolean count masquerading as integer | One probe with descriptor `probe_count: true` | Request rejected before induction | JSON booleans cannot satisfy integer count fields |
| Request with private/authority fields | Add a forbidden answer-key field, set a privacy/authority flag to anything other than explicit `false`, or mark included probe inputs as absent | Request rejected before induction | The public-request contract rejects private or authoritative input and checks probe disclosure |

The ambiguity example is intentionally non-identifying: both modulus 3 and
modulus 5 map the two supplied inputs to zero, while other moduli in the
registered range may also fit. On the fixed witness domain, compare the
explicit modulus-3 and modulus-5 hypotheses; the first disagreement must be
reported without consulting a target oracle. Do not interpret the witness as
evidence favoring either hypothesis.

## Reporting and stop conditions

Report each expected/observed decision, candidate presence, applicability
decision, execution-withheld status, and oracle-access flag. Do not report
answer-key values or claim prediction accuracy for these contract-only cases.
Any mismatch is a qualification failure: stop before model evaluation or
integration and preserve the failing inputs and output for correction lineage.

Passing this matrix qualifies only the deterministic request, ambiguity,
witness, and scope-gate behaviors. It does not qualify truth, counterexample
resilience, cross-task transfer, utility, retention, or resident authority.
Those claims require fresh independently scored tasks, including a wrong-rule
trap with a separately held target oracle and at least one task family outside
the candidate's source family. The target oracle remains sealed until the
independent scorer verifies the frozen candidate and run receipt.

## CPU qualification result

The public matrix is executed by
[`qualify_executable_developmental_candidate.py`](qualify_executable_developmental_candidate.py).
The original 14-case receipt and its corrected 14-case successor remain
preserved as historical records. A fresh CPU-only run on 2026-12-07 passed all
15 current cases, including the `probe_count: true` boundary mutation. Its
authoritative source-bound receipt is
[`executable_candidate_qualification_20261207.json`](executable_candidate_qualification_20261207.json),
with qualification digest
`sha256:5fdf2504e0da351d296ff747b8c55f536cb2bc538185c1f5c35d18b5af7ab2d4`
and implementation digest
`sha256:fc08504ea95a3527cbcdc16c5300f063f22101922544c722eae601591439857a`.
It records 15/15 passed cases, the exact implementation and runner roster,
and no target-fixture access, answer-key access, model inference, candidate
authority, execution authority, or resident integration. The oracle-free
witness still returns input 3, where the modulus-3 and modulus-5 hypotheses
predict 0 and 3 respectively.

This closes the stale-receipt gap for the listed deterministic request,
ambiguity, witness, and scope-gate behaviors. It does not establish that
synthetic cases predict behavior on held-out tasks, that the candidate is
counterexample-resilient, or that a learned candidate improves cognition.

## Candidate lifecycle boundary

The current executable candidate is a preliminary, exact-task workbench
artifact. Its `termination_conditions` field names `counterexample_recorded`,
but the workbench has no persisted candidate lifecycle, counterexample-event
consumer, or runtime retirement transition. Treat that entry as descriptive
intent only; it is not an implemented safeguard. The independent scorer can
show that a pre-inference candidate was wrong, but it does not currently
invalidate a stored candidate through a correction-lineage event.

Do not present lifecycle retirement as implemented or connect it to resident
retrieval. Before candidate persistence or reuse is considered, define and
qualify an evaluator-issued, candidate-bound counterexample receipt and an
append-only correction event that makes the prior candidate ineligible while
preserving its provenance. A private experimental implementation now exists,
including a workbench execution wrapper that checks the event chain before
execution; its synthetic lineage-consumer behavior is qualified below, but it
is not wired into resident retrieval. The v18 and v20 affine candidates now have two
separate 12/12 exact-block scores. That still does not establish utility in
resident cognition, broad transfer, or counterexample resilience, so
utility-based retirement remains premature until those claims are measured
and the lifecycle event has an actual consumer.

### Counterexample receipt and exact-candidate retirement workbench

The target evaluator now emits a separate, value-free
`executable_candidate_counterexample_receipt:v1` only when its pre-inference
candidate misses at least one probe after the target score has verified the
complete model-call receipt roster and records
`answer_key_opened_after_receipt_verification: true`. The receipt constructor
requires this explicit scoring-order attestation before it emits a
counterexample receipt. The receipt binds the candidate and
preparation receipt, answer digest, request/task, candidate score, target score,
and run digests; it records only aggregate correct/incorrect counts. A perfect
candidate produces no counterexample receipt. Historical scores are not
rewritten or backfilled.

The receipt construction now lives in a deterministic helper called by the
target scorer and by the synthetic qualification fixture. The existing
2026-12-07 17-case qualification receipt predates that source change, so its
source digest does not qualify the current helper. No replacement qualification
has been run; end-to-end scorer issuance remains unqualified.

[`candidate_correction_lineage.py`](candidate_correction_lineage.py) rechecks
that receipt against the private held-out plan, frozen candidate, run receipt,
and receipt-bound score before appending a create-only correction event. Its
private event chain binds sequence, previous event, exact candidate digest, and
the value-free evaluator receipt. It detects content edits, missing interior
events, and partial writes, but cannot detect deletion of the newest tail event
without an external head anchor. The eligibility reader returns `FAIL` for
that exact candidate after retirement; otherwise it rechecks the candidate's
existing exact-task applicability. It does not generalize retirement to other
candidates or tasks.

The workbench now serializes event append and candidate execution with a
nonblocking process-shared advisory lock on the local filesystem. Execution
holds the lock from the eligibility read through the bounded deterministic
call; a competing append or execution fails closed while that lock is held.
This closes the check/use race for cooperating local callers, but is not a
distributed lock, host-independent guarantee, or resident safeguard. It relies
on Linux `flock` semantics; platforms without `fcntl` fail closed, and network
filesystems that do not honor advisory locks are outside this guarantee. The
synthetic qualification covers an eligibility operation failing closed while
another process holds the lock, plus rejection of a partial event file. It does
not separately qualify competing append/execution operations, process-crash
recovery, distributed use, or resident safeguards.

This is a local experimental workbench, not resident lifecycle or authority.
The hash chain detects accidental or partial edits but is not a signature and
cannot prevent its owner from rewriting the private store. No counterexample
receipt exists in the current perfect-score v20 run, and this path is not
consumed by resident retrieval. The execution wrapper is a concrete workbench
consumer only. Synthetic qualification below does not establish real scorer
issuance of counterexample receipts, a trusted external head anchor, or resident
lifecycle behavior. A resident consumer still requires separate design and
qualification.

The synthetic qualification matrix uses evaluator-shaped artifacts generated
inside a private temporary directory. Those artifacts are not issued by the
target scorer and contain no held-out task or answer key. The matrix is:

| Case | Expected result |
|---|---|
| Synthetic counterexample receipt is correctly bound | The lineage consumer verifies candidate, preparation, task/request, run and score digests plus aggregate counts; it contains no answer values or vectors |
| Receipt digest or any candidate/run/score/task binding is changed | Event append rejects before writing |
| Valid counterexample receipt is consumed | Exactly one create-only event is appended; matching candidate eligibility becomes `FAIL`; wrapper withholds execution |
| A different candidate digest is checked | It is not retired by the first candidate's event; its own applicability gate still runs |
| Same receipt is consumed twice | Second append rejects without changing the ledger |
| Eligibility check starts while another lineage operation holds the lock | The competing operation fails closed before reading eligibility |
| Event content is edited, events are reordered, an interior event is removed, or a sequence is missing | Chain reader fails closed |
| Event sequence is encoded as JSON `true` instead of integer `1` | Chain reader rejects the event; booleans do not satisfy integer sequence fields |
| Receipt/event contains an extra field or answer material | Chain reader rejects the schema |

The 2026-12-07 CPU-only run passed all 17 cases. Its source-bound report is
[`candidate_correction_lineage_qualification_20261207.json`](candidate_correction_lineage_qualification_20261207.json),
qualification digest
`sha256:1a9780a6fe2515173297be4e4180a2ace2fe1068f8b1d89321b7393932237cf6`,
implementation digest
`sha256:6b4424e338b033eb22ccc919ea03824dc94a28e3a5aa0a578b7caabd00cee340`.
It records synthetic artifacts only, no target-fixture or answer-key access,
no inference, no GPU use, no authority, and no resident integration. The run
qualifies receipt rebinding and event-consumer behavior; it does not prove the
target scorer emits valid receipts or that candidate retirement improves
cognition. Deleting the last event cannot be detected by this private hash
chain alone; preserve that limitation unless a future independent head anchor
is added.

A separate source inspection confirms that `score()` constructs the receipt
only after validating the complete target-call roster and scoring the frozen
candidate, and only when its correct count is below its probe count. This is a
code-path review, not an execution-level qualification of the real issuer.

## Pre-inference candidate comparison path

The candidate preparation/scoring adapter now accepts both registered
families: integer affine prediction and modular residue. For a fresh affine
block, it can derive and verify a bounded candidate from the two task-specific
positive support rows before key access. The ten-arm target evaluator can
optionally require that candidate with `--require-executable-candidate`; it
copies the private candidate, request, and preparation receipt into the frozen
record, binds their digests into the run preregistration and every invocation
receipt, and scores the deterministic candidate only after model receipts are
verified. The candidate's answer values do not enter Hermes's prompts, so this
adds a same-block deterministic comparator, not a treatment that teaches
Hermes to follow the candidate. Unlike the five source-method candidates,
this comparator is intentionally not target-free: it reads the two verified
support rows and the probe inputs for the exact target task, but never the
held-out answer key. The freeze records this evidence posture explicitly.

This path completed its first fresh affine comparison on target v20. The
candidate was prepared before inference, required by the freeze, bound into
the run preregistration and invocation receipts, and scored only after the
model receipts were verified. The candidate scored 12/12 while all ten
Hermes prompt arms scored 0/12. Run digest:
`66a86c98c7b8a0e2c6d8fc0276c31613f20918ff19bc5752f90ad230145ab16d`;
candidate score digest:
`c6bd255f3151c6f69b626e8cb107f6d4723d35c1b0741b09ba56eb0d636d3349`.
This qualifies one exact-block comparator and its receipt chain. It does not
show that Hermes followed the candidate, establish transfer beyond this affine
task family, or qualify resident use. The consumed v19 block cannot serve as
the replication because no candidate was bound to its run before inference.
