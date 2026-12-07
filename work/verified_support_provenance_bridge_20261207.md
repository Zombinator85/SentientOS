# Verified Support Provenance Bridge (2026-12-07)

## Decision

Keep `work/verified_guideline_applicability.py` and
`work/executable_developmental_candidate.py` research-only. Their current
certificate binds the target request, support bytes, selected rule, and source
candidate; source-candidate verification also reinduces its rule from the
source request. Neither request establishes that `evaluator_correct: true`
came from a trusted evaluator. A self-consistent false claim on either side
can therefore select a rule. The known-limit qualification demonstrates this
on target support. Adding a score digest string to either request would not
close the gap: hashes bind bytes, but do not authenticate the process that
issued them.

The resident writeback inventory revalidates stored record and admission
receipt consistency. That alone does not reload the original experiment run
and its invocation receipts. The stronger source check currently lives in the
separate `work/audit_retained_history_source_score_lineage.py` audit, which
reloads canonical runs and matches their evaluator score rows to retained
examples. It is specialized to one task family and POSIX private-store custody.
The resident projection `_project_task_family_history_examples` checks
score-bound fields and projection integrity, but those carried fields should
not be mistaken for independent revalidation of the originating run.

The run store now exposes `load_verified_task_family_score_support`. It calls
the existing full `load_run` verifier and projects each condition's score-bound
rows together with the run, task, evaluator, score, and invocation-receipt
identities. It carries a digest of the full model identity and only the small
artifact/configuration fields needed for identity-group comparisons, not the
full runtime identity object. A semantic projection digest lets a later packet
bind these exact bytes; the digest itself is still not an authentication
mechanism. The retained-history audit now consumes this method rather than
reimplementing the run-to-score projection. This removes task-family-specific
projection logic from the audit and gives later adapters a resident-owned
source to consume.

The first research-only adapter is now in
`work/verified_history_support_evidence.py`. Its `HistorySupportEvidenceOwner`
uses `DevelopmentalHistoryStore.load_verified_admitted_records` and
`DevelopmentalExperimentStore.load_verified_task_family_score_support` with
the rootless invocation-receipt verifier to resolve both sources itself. It
builds a compact descriptive packet by matching carried examples to canonical
`history_present` score rows, then reloads both owners and recomputes the packet
when asked to verify it. The score-run resolver rejects symlinked components
inside the private cycle path and requires the resolved run file to remain
inside that cycle. A lower-level callback interface remains available
for controlled composition; callbacks supplied by a caller are still a trust
boundary and are not authenticated by the packet digest. The generic
workbench certificate remains unchanged. A separate
`certify_history_rule_applicability` path now consumes the owner-verified
history candidate and rechecks target support through the synthetic cohort
support-owner audit. It requires a distinct source/target task digest and
disjoint source/target support inputs. It currently supports one source
candidate at a time from either the generic bounded affine family or a
registered fixed-mapping family. For the generic family, the source label does
not carry applicability: only separately verified target support can select
the candidate, and mismatches or ambiguity withhold it. Registered fixed-family
source candidates must also match the registry's mapping. Record discovery
remains specialized to one task family and POSIX private-store custody. The
adapter can bundle multiple same-family source records, reject conflicting
duplicate inputs, and induce a non-executable affine source-rule candidate
from at least three distinct evaluator-correct inputs in a supported affine
family; insufficient support, unsupported families, or rules outside the
bounded DSL are withheld.

The source side's assurance is specific: the canonical experiment store
reloads the run, validates invocation receipts, and recomputes registered
objective scores from the frozen task plan and model outputs. This establishes
score provenance under the local store, verifier code, and deterministic
scorer trust boundary. It is not a cryptographic identity claim about an
independent human evaluator, and it cannot detect a faulty or dishonest task
oracle. The target-side receipt similarly attests only the synthetic builder's
private task definition. Both limitations must remain visible in any transfer
claim.
The candidate digest binds the evidence-packet digest, and a separate
consumption function re-resolves the owner stores before accepting it. The
history certificate remains experimental and non-authoritative. This target
receipt is only a synthetic builder attestation, not a trusted external
evaluator, and no resident behavior or execution path consumes the certificate.

## Packet contract and remaining integration

The adapter now provides a narrow boundary after the resident owner has
admitted a record. It resolves verified records and projections, rather than
accepting arbitrary JSON claims, and emits a bounded support-evidence packet.
That packet binds:

- source record ID and record digest;
- source fact ID, run ID and run digest;
- task family and task digest;
- score digest, score schema, evaluator identity and condition ID;
- the exact ordered `(probe_input, observed_answer, evaluator_correct)` rows;
- an explicit historical-only, no-current-truth, no-authority posture.

Applicability certification must bind the evidence object's digest. Before
reuse, the resident owner must independently re-resolve the record and score
and recheck the evidence rows. The candidate verifier must not treat the
evidence digest itself as proof. If the owner cannot revalidate the source, it
must withhold support and applicability selection.

Target-local support requires a distinct issuer boundary. For generated
synthetic tasks, the registered task builder can attest the support rows from
its private task definition, with that attestation kept outside the public
request and bound to the task commitment. For resident or external tasks, use
the task's trusted evaluator receipt. Do not infer target-support truth from a
matching rule or from the source history score.

The current affine cohort builder now emits a separate support-only oracle and
owner receipt per task. `work/audit_affine_support_owner_receipts.py` rebuilds
the public task descriptor, checks every support label against that oracle,
and binds the receipt to the task, request, support digest, builder source, and
cohort plan. It never opens the separate held-out scoring key or returns the
affine coefficients. The answer-cohort preparer, model runner, deterministic
transfer preparation, and transfer scorer consume this audit digest at their
respective boundaries. The receipt is still a controlled synthetic builder
attestation, not an external signature or a trusted resident evaluator; it
does not qualify real-history support for resident cognition.

## Required qualification before resident use

Keep the current self-asserted support requests as an explicitly synthetic,
unauthenticated test mode. Add an authenticated mode only with a verifier
callback owned by the resident history/evaluation boundary. Qualification
should establish that it:

1. accepts genuine support rows after canonical run, score, evaluator and
   record revalidation;
2. rejects a forged evaluator identity, a self-computed score digest, a
   mismatched run or task digest, a changed row, and a row from another
   condition;
3. rejects missing, unknown, abstained or conflicting support for rule
   induction unless the registered rule mechanism explicitly handles it;
4. preserves source/target probe disjointness and never reads target keys during
   candidate preparation;
5. revalidates provenance when a frozen candidate or applicability certificate
   is consumed, not only when it is created;
6. keeps candidate authority, execution authority and resident integration
   false.

Test adversarial cases with synthetic fixtures first. A self-signed fixture is
useful for contract testing but must be reported as synthetic and cannot qualify
the resident verifier. No model call is needed to qualify this trust boundary.

## Evidence and limit

The retained-history score-lineage audit exercises the reusable source
projection for one task family: it loads allowlisted records through the
resident history owner, verifies each durable writeback receipt against the
record's candidate and admission metadata, loads the canonical run, checks task
and run identity, verifies invocation receipts through the run owner, checks
each condition's evaluator and score schema, and matches retained examples to
the verified score rows. The normal writeback inventory does not perform this
complete run-to-example join. The generic workbench functions
`certify_applicability` and `verify_certificate` still accept support rows as
caller-provided claims; they do not re-resolve source or target owners. Their
known-limit case in
`work/verified_guideline_applicability_qualification_20261207.md` is expected
and remains a non-deployment gate. The separate
`certify_history_rule_applicability` path re-resolves retained source evidence
through `HistorySupportEvidenceOwner` and checks target support through the
synthetic cohort builder's receipt audit, including again when its certificate
is consumed. That path remains experimental and affine-only, with synthetic
target evidence; it does not authenticate an external evaluator or feed
resident cognition.

This bridge does not change resident cognition. It defines the interface
needed before experiments can claim that real retained experience, rather
than caller-supplied labels, governs rule selection and candidate induction.
