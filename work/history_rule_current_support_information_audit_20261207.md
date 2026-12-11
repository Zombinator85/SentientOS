# History rule transfer: support and information audit

**Status:** source-level audit. At the time of the original review, no private
cohort, source record, scoring key, model output, or WSL history had been opened.

## Finding

The current candidate-conditioned transfer design cannot establish that
retained history adds answer information beyond the current target support.
The target builder creates four correct support pairs for each task. Under the
declared integer-affine hypothesis class, two distinct correct pairs identify
the mapping exactly, and the other pairs check consistency. A competent
current-task-only host can therefore derive the answer rule without history.

The model prompt does not contain these support pairs. It contains the task
digest, task family, probes, and output contract; the treatment adds a
history-derived rule and its digest scope. The prompt comparison can measure
whether the rule improves Hermes as an answer interface. It does not by
itself measure whether retained experience improves the complete SentientOS
system over a current-support-only policy.

The prompt preparer now has an optional support-matched profile. With
`--include-current-support`, both conditions receive the same owner-verified
support rows and task data; only the selected history rule differs. The
prompt-freeze verifier checks exact support equality. This compares rule
scaffolding against the same evidence for Hermes, but remains an interface
study because the support already determines the rule.

## Information flow

| Stage | Observed inputs and code path | Registry or target-oracle access | Assessment |
|---|---|---|---|
| Historical evidence | `HistorySupportEvidenceOwner` reloads admitted records, source runs, score support, and invocation receipts. `_induce_bounded_rule` fits evaluator-correct historical rows within the bounded DSL. | The history induction code consults the fixed-family registry to admit a family, but fits parameters from historical examples. | Candidate derivation is evidence-based; not an independent family-discovery result. |
| Source candidate check during applicability | `certify_history_rule_applicability` verifies the source candidate and checks its parameters against `FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS` for the source family. | The registered `rootless_integer_affine_transfer_wide_range_v7` mapping is `(2, 1)`. | The static source-family prior is an additional check and must be disclosed. It is not a lookup of the generic target family's parameters. |
| Target support ownership | `verify_cohort` reads each private support oracle to check that public support labels were issued correctly. It returns receipt status and digests, not the target mapping. | Reads target support-oracle parameters; does not open the held-out scoring key. | This validates support provenance. It is distinct from target selection using a registered target mapping. |
| Target applicability | `_compatible_rules(AFFINE_FAMILY, support)` induces the target rule from public support rows. The target family is `integer_affine_prediction`, not a fixed-mapping registry family. | No target mapping registry lookup in this selection step. | Applicability is support-driven, but current support itself identifies the rule. |
| Target construction | The builder makes three positive mappings equal to the induced source rule, six mappings from a fixed negative roster, and four support examples per task. | The builder intentionally uses the source candidate to create positive targets. | Candidate-conditional synthetic transfer, not a blind or prospective sample of natural matches. |
| Hermes prompt | `prepare_history_rule_transfer_prompts_v7.py` includes task digest, family, probes, and output contract. The selected arm adds the candidate rule and matching task digests. | Target support rows and scoring keys are omitted. | A rule-interface comparison with unequal complete-system evidence; name it accordingly. |
| Final scoring | Private scoring keys are separate from prompts and opened by the scoring stage. | No scoring key was read and no scoring was performed. A later support-only diagnostic used public requests only. | No model-behavior result follows from this audit or diagnostic. |

### Cross-check against the 2026-12-07 cognition review

The review's two requested CPU checks align with this audit: the existing
support-only solver already establishes that the legacy nine-task cohort is
fully identifiable from current evidence, and the source path can be traced
without treating target support validation as target answer selection.

For the current history-bank adapter, source owners and source candidates are
reverified per binding. `certify_history_rule_applicability` checks a fixed
registry mapping only for the **source** family; its target induction calls
`_compatible_rules(AFFINE_FAMILY, target_support)` directly. The target family
is the generic affine family, and its task digest is used to bind the public
request to the cohort row, not to retrieve a mapping. `verify_cohort` does
read private support-owner artifacts to validate the public support labels;
that validation is separate from the subsequent support-only rule induction.
Thus the source path shows no target mapping-registry lookup in applicability,
while the complete custody pipeline is not accurately described as reading
only public data.

The attempted multi-store routing audit rederived its source candidates, then
stopped when target support verification rejected the frozen cohort's builder
fingerprint. The fingerprint is not in the verifier's explicit legacy set. A
preserved builder file was located in the WSL source-checkouts directory, but
its SHA-256 is `42e87f8f38d669aee70779dce10b8ab145e52a780d81faac9ccffbf72cb646be`,
which does not match the cohort manifest's `10345a20dc2ebcfc3420f2bf808a61921212a6f64270117d41db332442836242`.
The fetched Git refs also contain no matching builder source blob. No
compatibility exception was added. The bank-routing result therefore remains
unverified; this failure does not invalidate the already recorded legacy
support-only baseline or establish a model result.

## Supported claim and next decision

The current four-pair support design allows a no-history bounded affine
solver to infer each target rule from current evidence. Thus the planned
Hermes comparison can answer whether explicit retrieved prose helps Hermes
when Hermes is not shown that support, but cannot establish memory's
incremental value to the complete system under equal current evidence.

For a system-level memory study, compare history-enabled against a support-only
CPU policy on the same target requests and probes. Record support identifiability
as unique, ambiguous, conflicting, or outside the declared DSL, then compare
task-level answers and cost. If support already identifies every mapping,
reframe the task as an interface or support-efficiency study. To test
historical contribution itself, use a prospective context contract in which
history is legitimately needed, specify how context identifies a recurring
regime, and include changed, ambiguous, and no-match cases. A sparse anchor
that cannot rule out an unseen mapping is not enough to infer that the true
rule must be in the remembered bank.

`run_history_rule_support_only_cpu_baseline.py` now freezes exact bounded
affine answers from the public current-task requests alone. It does not read
the cohort manifest, historical candidates, mapping registries, support
oracles, or target scoring keys; its answer receipt is written with private
permissions. It treats the request's `evaluator_correct` labels as claims and
does not independently validate them. It was run as a support-sufficiency
diagnostic on the legacy `history-rule-transfer-cohort-20261207-v4` cohort:
all 9 tasks had four distinct support inputs, all 9 induced a unique bounded
affine candidate, and the CPU policy produced answers for all 108 probes.
This receipt is not a scored outcome, and the cohort lacks the newer precommit
binding needed for prospective transfer claims. The private receipt has
baseline digest
`sha256:c48f1eedcb2b6ad638e49ae207524ee4d1fd7ff1d000d924d528641e56585443`
and file SHA-256
`4cdb055625fafd95bca322aefedbbb8bd5fa3e9542e62dd1f64fb1a4ab0ae39b`.
Its request gate now requires exactly 12 distinct integer probes per task and
rejects any overlap between support inputs and probes, including cases where
support is too sparse for rule induction. It also checks the public request
schema and digest before classifying conflicting or underdetermined support,
so those branches cannot bypass answer-key and private-field rejection.

This deterministic CPU policy is a support-sufficiency and competence
baseline, not a matched Hermes control: it uses exact bounded induction and
execution, and does not incur model-token or inference cost. Compare it with
the historical executor only as a whole-system policy if both arms use the
same execution interface and resource accounting. For a Hermes treatment
effect, give the model arms equal current evidence and settings; report the
CPU policy separately as a capability ceiling and information check.

### CPU baselines on the frozen multisource cohorts

The support-only baseline was also run on the three frozen multisource target
cohorts. It read only their public high-scale target requests and wrote
owner-only receipts; it did not read cohort manifests, source candidates,
registries, support-owner keys, or target scoring keys. Each of the 27 tasks
had four support rows, produced a unique bounded affine fit, and yielded 12
exact CPU answers. These are 324 probe positions across 27 tasks, not 324
independent learning trials. The work verifies support sufficiency, not a
memory treatment effect or answer accuracy against held-out truth.

| Cohort | Tasks with unique support fit | Probes | Private baseline digest |
|---|---:|---:|---|
| Multisource 01 | 9/9 | 108 | `sha256:735671a5965ba0cb08e181da07fb263bf0c939294645297a5061152ed1934bae` |
| Multisource 02 | 9/9 | 108 | `sha256:5e7cb21086968266a074ea13e68c74ddaed4b1661cb66a38028f460947ab1058` |
| Multisource 03 | 9/9 | 108 | `sha256:6850b6f8b8e7b389b74159f2a3761bcec7c3c9c410a1daefed38e6e99841de03` |

Each baseline receipt was independently re-digested, checked for mode `0600`,
and cross-bound to the exact nine public request files and task digests. The
baseline itself treats `evaluator_correct` as a claim. A separate narrow audit,
`work/audit_affine_support_labels_untrusted_builder.py`, then revalidated the
27 support-owner receipts and independently recomputed all 108 support
answers from their support-only oracles. Its private aggregate receipt has
digest
`sha256:16ed56f51da4e4f13b9ceea562567c761ff290f381b987719fec0748a8b72076`
and mode `0600`. It opened no held-out scoring keys or outputs. It explicitly
does not attest the target builder: all three builder hashes remain outside
the accepted source allowlist. Since the current evidence uniquely identifies
every task's bounded rule, a history-versus-no-history comparison on these
cohorts can measure rule presentation or selector behavior, but cannot
establish incremental answer information from memory under equal
complete-system evidence.

### Workspace follow-up

WSL command execution is now available. The v4 cohort's manifest has no
precommit binding, so it remains a legacy cohort and does not satisfy the
newer freeze contract. The support-only baseline was therefore run inside WSL
as a narrowly labeled diagnostic, not as a prospective transfer result. It
read the nine public target requests and wrote its answer receipt with mode
`0600` under the private cognition workspace. It read no cohort manifest,
historical candidate, mapping registry, support oracle, or scoring key. No
model inference, scoring, resident integration, or GPU work occurred. A future
prospective cohort still needs an eligible precommit and independent owner
verification before its baseline can support a transfer comparison.

## Source locations

- `work/prepare_history_rule_transfer_cohort.py`: target map roster and support
  generation.
- `work/verified_history_support_evidence.py`: historical evidence reload and
  bounded rule induction.
- `work/verified_guideline_applicability.py`: source registry check and
  support-derived target applicability.
- `work/executable_developmental_candidate.py`: bounded affine fitting from
  public request support.
- `work/prepare_history_rule_transfer_prompts_v7.py`: model-visible prompt
  contents and candidate payload.
- `sentientos/objective_task_family_registry.py`: registered fixed-family
  mappings, including the v7 source family.
