# Context-Bound History Information-Flow Audit — 2026-12-07

## Scope

CPU-only source trace and later deterministic replay of the frozen context-bound affine source, applicability, execution, and scoring paths, prompted by the Cognition Review dated 2026-12-07. The first trace found that the applicability owner checked private target rules against context labels. A selection-scoped owner mode now omits that check and avoids reading target support-oracle keys; final scoring retains the private check after pair replay. No inference or GPU workload was used.

## Findings

| Stage | Inputs observed in the inspected path | Finding |
|---|---|---|
| Historical source scoring and candidate audit | Source roster and commitment key, frozen source plans, source run directories and receipts, source score artifacts | The source candidate auditor verifies source slots and reconstructs positive examples from source score evidence. It compares the fitted source candidate with the source roster's private mapping for source-side qualification/reporting. This is historical/source evaluation, not target selection. |
| Bounded rule induction | Owner-verified historical examples and source task family | The history rule inducer uses `FIXED_OBJECTIVE_TASK_FAMILY_MAPPINGS` membership to choose an allowed rule family; it does not retrieve a mapping value in that induction step. |
| Source candidate verification | Reverified history packet and, for context-bound candidates, frozen source cohort plan, roster, and key | The source context verifier checks that the induced source rule agrees with the source task represented by the source plans. This is source-side qualification. The frozen source-binding bridge takes no target cohort or target key. |
| Target applicability | Public support-free target request, target cohort manifest and support-owner receipt, shared source context roster/key, source candidate and source context receipt | The selection-scoped audit validates the public request and support-free receipt, then authenticates context ID/status against the shared roster. It does not open target support-oracle or held-out scoring-key files and does not compare private target rules with recurring/changed/unseen labels. The target task digest and support-key file digest remain receipt-bound identifiers. |
| Answer execution | Reverified applicability certificate, selected candidate, bounded target probes | The paired CPU executor replays the current-only solver and applies a history rule only after selection. It does not receive the target scoring key or held-out answers. |
| Final scoring | Frozen pair receipt, source/target owner bindings, baseline, target support-owner keys, then held-out scoring keys and expected outputs | After replaying every pair and applicability decision, the scorer runs the full owner audit, which checks private target rules against the declared context conditions. It opens held-out scoring keys and reads expected outputs only after those checks. |

The registered fixed mappings are keyed by older `rootless_integer_affine_transfer_*` task-family IDs. The frozen context-bound source and target family is `integer_affine_prediction`, the generic affine family. In `certify_history_rule_applicability`, the registry lookup is explicitly against `source_family`; for this cohort that lookup returns no fixed mapping. Target applicability does not look up target coefficients in the registry.

## Interpretation and limits

The revised selection path reads no target support-oracle or scoring-key file. It uses the public target context ID/status, the support-free request, the support-owner receipt, and the shared source context roster. The full owner audit still consults private target rules, but only in the scoring stage after the complete frozen decision roster has been replay-verified. The earlier path did use that private rule check before selection; its receipts do not validate the revised path.

The context-owner helper also reads the shared source roster key and parses the
full source roster, whose records contain source multiplier/offset values. In
selection mode it uses the keyed context IDs and pair association; it does not
compare those source values with target rules or context-condition labels.
Those source values are part of the retained source evidence, so the boundary
is specifically protection of target rules and held-out outcomes, not a claim
that selection code is unaware of all historical mapping data.

The support-free treatment intentionally uses target context ID/status to decide whether a historically acquired rule applies. The current-task-only policy must receive the same context fields. The revised path allows false admissions to reach post-decision scoring; the evaluator then checks them against private target rules. The context roster and owner implementation remain trusted components, and this static trace is not independent proof of their behavior.

The earlier CPU preflight remains historical evidence: 54 frozen tasks, zero target support rows, a support-only baseline that abstains on all probes, and a legacy history bank without recurrence-context bindings. Its paired replay used the earlier audit path and is not a receipt for the revised selector. The v7 replay below closes the revised-path runtime gap for this legacy bank. The separate frozen context-bound source cohort remains unexecuted under the current GPU pause. No behavioral benefit is established.

## Reproducibility references

- Source candidate audit: `work/audit_variable_mapping_history_candidates.py`
- History rule induction and source-context verification: `work/verified_history_support_evidence.py`
- Target applicability and paired execution: `work/verified_guideline_applicability.py`
- Target cohort-pair runner and post-replay scorer: `work/run_context_bound_history_cpu_pair_roster.py`, `work/score_context_bound_history_cpu_pair_roster.py`
- Frozen source binding: `work/context_bound_history_source_binding_freeze_20261207.json`
- CPU baseline and applicability result: `work/context_bound_history_cpu_preflight_20261207.md`
- Cohort plan: `artifacts/experiments/variable_mapping_source_execution_schedule_20261207.json` (private source artifacts remain in their existing custody location)

The source trace above was static. The runtime follow-up below is a separate
CPU-only replay and score; no tests, model inference, or GPU workload were run.

## V7 CPU replay and scoring

After the source hashes were frozen in score protocol v7, the revised runner
replayed all 54 tasks and 648 probes with the legacy one-candidate bank. Its
private answer-vector receipt is
`context-bound-target-cohort-20261207-v2-legacy-bank-cpu-pairs-runner-v2.json`,
mode `0600`, result digest
`sha256:fc120c97f123bd97dd58c1b3568f08f72fe58b3f81cd18c30dea74dbd82c828d`.
The runner opened no target scoring key or held-out output. It selected the
candidate on 0/18 recurring tasks, 0/18 changed tasks, and 0/18 unseen tasks.

The scorer reproduced the complete frozen roster before opening target
scoring keys. Its private score is
`context-bound-target-cohort-20261207-v2-legacy-bank-cpu-pairs-score-v2.json`,
mode `0600`, score digest
`sha256:f2b943e5c8a205c500ef4543b3dc912cffba553e49504074b559e5010476d1f4`.
Both policies abstained on all 648 probes. Applicability disposition was
correct on 18/18 changed and 18/18 unseen tasks, but 0/18 recurring tasks: the
legacy source candidate lacks a recurrence-context binding. This is a
false-negative/coverage failure, not a false admission or answer-quality gain.
The gate should remain strict; the next useful input is a qualified
context-bound source candidate. The precommitted source cohort intended to
produce one remains unexecuted while GPU inference is paused.

## Final implementation fingerprint

Score freeze v7 records the final source hashes after the audit-field rename and
explicitly records that selection reads a support-owner receipt while leaving
the support-oracle key unopened. It supersedes v6 by file digest. The freeze is
a pre-outcome protocol record: the replay and score had not yet happened when
it was written. The v7 runner and scorer were subsequently executed; the
receipt-bound outcomes are recorded above. No model inference or test suite was
run for this CPU replay.

### Scoring arithmetic cross-check

The pre-outcome scorer now has a second arithmetic path: it recovers slope and
offset from two distinct keyed inputs and outputs, compares them with the
committed parameters, then checks every output against the recovered relation.
This addresses the specific common-mode risk that cohort generation and scoring
both use the same direct formula. The new protocol is bound by score freeze v4.

### Selection-scoped owner correction

The first information-flow trace found that private target rule checks happened
before selection. The selection-only owner path now validates support-free public
requests, owner receipts, and context identity without opening target support-
oracle files. The full target-rule condition check is deferred until after pair
replay. This implementation change was source-inspected before the revised
replay; the v7 execution and result are recorded above.

### Revised selection path and scoring order

The selection-time owner audit now takes a public-context-only branch for the
frozen support-free targets. That branch verifies the public request, its
support-free receipt, and context ID/status against the shared source roster;
it does not read each target support-oracle or scoring-key file. The applicability
certificate now authenticates the target context through this roster receipt.
The scorer uses this same selection-only audit when replaying frozen decisions.
Only after every pair matches does it run the full owner audit that compares
private target rules with the context-condition labels, then open held-out
scoring keys. Score freeze v6 bound the revised design; v7 corrected its final
source fingerprints. The earlier receipts were generated under the earlier
information boundary and are superseded for this path by the v7 replay and score
recorded above.
