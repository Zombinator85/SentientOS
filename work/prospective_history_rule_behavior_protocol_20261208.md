# Prospective history-rule behavior protocol

## Why a new protocol is needed

The completed seven-task comparison produced no correct answers in either arm. It cannot establish whether history helps: target tasks already contained the affine derivation and correct examples, while the guideline required an exact task digest that was not visible to Hermes. The positive context therefore offered no new rule information, and the model could not evaluate the guideline's stated identity condition.

Do not reuse the exposed prompts or probes. Do not rerun that cohort.

## Research question

When a non-authoritative rule candidate is retrieved from prior scored experience, does showing it to resident cognition improve correct answers on a task where it applies, while avoiding false application where its applicability condition fails?

## Freeze order

1. Freeze the candidate extraction code, exact source-history receipts, candidate bank, task family, prompt renderer, output contract, and scoring procedure.
2. Generate and commit the complete target task roster and probes before response inference. Keep target keys in a distinct private owner.
3. Use a deterministic, recorded generator to make at least three candidate-matching positive tasks and six independently mapped mismatch tasks. The generator may construct positive controls from the frozen candidate bank, but the report must label that as controlled synthetic transfer rather than blind natural-history generalization.
4. Bind target support verification and source/target disjointness before prompt preparation. Do not expose answer keys or correct outputs to candidate induction, retrieval, prompt construction, or model calls.
5. Freeze prompts and exact token counts before inference. Reverify source and target owners, prompt digests, condition aliases, tokenizer identity, and call roster.

Declare the estimand before cohort construction. A cohort built around one source candidate is a candidate-conditional case study; multiple contexts or probes for that rule do not count as independent candidate replications. Any claim about the mechanism across learned rules requires multiple independently derived candidates and must report candidate-level outcomes as well as task-level outcomes. Do not pool probes as independent replications, or treat tasks sharing one candidate as independent evidence about cross-candidate generalization.

### Blind-builder lock for the next cohort

The next cohort must prevent human target selection after anyone inspects the
source rule. Before opening the source candidate, freeze and hash the target
builder, its seed commitment, the allowed task and probe ranges, the mismatch
mapping procedure, the positive and negative task counts, and the abort
conditions. The source owner may then pass the sealed candidate directly to
that deterministic builder. The builder may construct the registered positive
controls from its rule and independently generate the mismatch tasks, but it
must not display the rule to the experiment operator or permit manual edits to
the generated mappings. If it cannot create the complete roster under the
frozen constraints, abort without changing the seed or task plan.

Commit the complete task roster, probe sets, task digests, prompt-independent
answer-key digests, and scoring plan before prompt preparation or inference.
Keep answer keys with their private owner. This blocks discretionary
post-candidate task selection, but it remains controlled synthetic,
candidate-conditional transfer because the positive task mappings are
constructed from the candidate. It does not establish blind natural-history
generalization. `freeze_history_rule_transfer_precommit.py` now creates the
private precommit, and `prepare_history_rule_transfer_cohort.py` requires it,
verifies the pinned builder and implementation fingerprints, and delays
writing the source candidate artifact until after target tasks are generated.
The precommit also binds the Python implementation, version, build, and host
platform used by the seeded sampler.
The model-visible task digest is salted with an independent 256-bit OS-random
nonce stored only in the private task key. Never derive that nonce from the
published sampling seed, mapping, task index, or other public metadata; that
would make the low-entropy mapping enumerable from the digest. The seed
reproduces sampling, while the frozen private artifacts preserve the exact
task commitments.
The independent prompt-freeze verifier checks that task nonces are unique and
that no nonce appears in a model-visible prompt; it reports both checks in the
private audit receipt without reading scoring keys.
The precommit's ordering claim is still an unauthenticated operator assertion:
its digest proves integrity, not that it predates source inspection. Do not
describe a result as preregistered or blinded unless that digest was
independently timestamped or witnessed before source resolution. The cohort
builder also pins one expected candidate digest, so it aborts on any other
source candidate rather than allowing manual remapping.

## Model-visible task identity

Every prompt must include the committed target task digest as a visible field. A candidate's applicability condition must use that same digest, so Hermes can compare the two directly. Record whether the digest comparison itself succeeded separately from answer accuracy.

The task prompt should provide the task family, probe inputs, and output contract without stating the hidden mapping or enough examples to derive it. Applicability support and correct outputs stay with their evidence owners. Where a task requires a verified support assertion, expose only the bounded owner-attested claim necessary for the task, never target answer values.

## Conditions

For every task, freeze matched prompts for:

- `no_guidelines`: task identity, task request, and probes only.
- `all_guidelines`: the full candidate bank, including applicability conditions.
- `selected_guidelines`: only the owner-verified applicable candidate, or an empty set when none applies.

Condition differences must be limited to the guideline payload. Use identical generation settings, output schema, seed, model artifact, and task evidence. Preserve prompt aliases when two conditions are byte-identical. Keep the candidate non-authoritative and prohibit candidate execution or resident integration.

With three positive and six mismatch tasks, freeze all three condition names for each task before aliasing. On each positive task, `no_guidelines`, `all_guidelines`, and `selected_guidelines` are separate condition slots; alias only if the final serialized prompt bytes are identical. On each mismatch task, `selected_guidelines` is the empty set and must alias `no_guidelines` when their serialized prompts are byte-identical; `all_guidelines` remains a separate prompt containing the candidate bank. The planned roster is 27 condition slots. If the six negative selected/no-guideline pairs alias and no positive arms alias, this yields 21 unique model calls; further byte-identical aliases reduce that count. Report both counts and verify every alias digest.

For this retrieval comparison, the selected guideline payload contains only the
bounded rule statement and its task-specific applicability scope. Do not add an
arithmetic-check, recompute, anti-copy, inverse-check, or example payload to
any condition. The base task instruction and answer contract must be byte-
identical across arms. A separate study may test an answer-check factor after
the retrieval effect is isolated.

## Current-support baseline and claim boundary

The current target builder gives every target four distinct correct support
pairs; two identify an integer-affine rule under the declared contract. Its
three positive target mappings are constructed from the historical candidate.
Therefore a no-history exact CPU solver can infer and execute each target rule
from current support alone. The target support is intentionally omitted from
Hermes prompts, so a prompt-only result measures the benefit of an explicit
rule interface to Hermes, not the incremental value of memory to the complete
system. Freeze and score the support-only CPU baseline alongside any model
comparison. A system-level memory claim requires a prospective task contract
where current support does not already provide the same capability, with
explicit uncertainty for changed, ambiguous, and no-match contexts.

The prompt preparer also supports a matched-support interface profile.
`--include-current-support` adds the exact same owner-verified support rows to
both conditions, leaving the retrieved rule as the only substantive prompt
difference. The prompt-freeze verifier binds those rows to the public target
request. This profile tests whether explicit rule scaffolding helps Hermes
with the same current evidence; it remains an interface study because the
support already determines the mapping.

The answer runner and scorer accept only the two declared history-transfer
profiles, require the support-inclusion flag to agree with the profile name,
and bind that flag to the independent freeze audit. Unknown fresh profiles
fail closed instead of bypassing novelty, freeze, and source-owner checks.
Changing these implementations invalidates older source fingerprints; freeze
a new preregistration and prompt package before using the updated path.

`run_history_rule_support_only_cpu_baseline.py` reads only the public target
requests and freezes exact answers from unique bounded fits. It does not read
the cohort manifest, historical candidate files, fixed-mapping registry
values, support oracles, or scoring keys. Its private answer receipt is a
baseline output, not resident memory and not a model prompt source.
It trusts the request's `evaluator_correct` labels; independent support-owner
receipt verification remains a separate gate and is not performed by this
baseline.
This deterministic CPU result is a support-sufficiency/competence control,
not a matched Hermes arm: it has different inference and token costs. Report
it separately unless both whole-system policies use the same executor and
resource accounting. A Hermes treatment comparison still requires equal
current evidence, prompt contract, model, and generation settings across its
arms.

Do not combine rule retrieval with an answer-check instruction in this first successor. That would confound access to the rule with the effect of the check. Test answer-check wording in a separate matched follow-up after a retrieval effect is established.

## Outcomes

Primary positive-context measure: correct answers per probe under `selected_guidelines` versus `no_guidelines`.

Primary negative-context measure: candidate-rule false-application rate under `all_guidelines` versus the empty-set `selected_guidelines`/`no_guidelines` control. For each mismatch probe, count a false application only when the model's non-null answer equals the output prescribed by a frozen candidate and differs from the target answer key. At task level, report the proportion of non-null answers matching a candidate output on probes where that output differs from the key, plus whether the complete non-null response vector follows a candidate rule. Do not label every answered probe, copied input, or generally wrong answer as false application; report copies, wrong noncandidate answers, and abstentions separately.

Also report abstentions, answered-only accuracy, paired fixes and breaks, task-level wins/ties/losses, selector precision/recall, output-contract failures, and latency. Treat tasks, not individual probes, as the independent experimental units within a candidate; treat independently derived candidates as the units for cross-candidate generalization. Do not use aggregate probe counts as if every probe were an independent replication.

## Release gate

Open target scoring keys only after every model receipt, prompt binding, and roster entry has independently verified. Publish only aggregate experimental results and protocol/source fingerprints. Keep private answer keys, raw task outputs, and unblinded vectors outside resident-retrieval sources. A positive result supports only this bounded synthetic mechanism; it does not authorize candidate execution, memory writeback, or resident prompt changes.

## Current status

This file is a design specification; no inference has been run under it. Three separate multisource target packages were already frozen before this protocol was written: `history-rule-transfer-prompts-multisource-01-v3-20261207`, `-02-v3-20261207`, and `-03-v3-20261207`. Their own answer preregistrations were frozen before inference, and all three remain unrun.

A CPU-only crosswalk against the design found nine tasks per package (three candidate-matching positives and six mismatches), 27 declared condition slots, 18 unique calls, and nine selected-condition aliases. Independent prompt-freeze audits reverified each source owner and found zero overlap with the retained-history and prior-cohort probe inventories. All prompt files expose the committed task digest, contain no target support examples or answer-check/reminder phrases, and fit the 8,192-token context with the 2,048-token generation reserve. The audit confirms identical task content within matched condition pairs, with token parity enforced; the candidate payload is the substantive treatment. Runner preflight passed without network contact, inference, or run-directory creation. The package digests and token ranges are recorded in the [history-rule transfer report](history_rule_digest_scoped_transfer_20261207.md).

These are protocol-aligned exploratory replications, not a cohort registered by this document. They predate the blind-builder lock above and do not satisfy its source-rule concealment requirement. Their three source candidates all encode the same affine rule, so they test repeatability across source records, not generalization across rules. No answer keys or target outcomes were read during this crosswalk. Behavior remains unmeasured; the packages remain unrun.

The later v2-v4 response-prompt studies in [the results report](../artifacts/experiments/history-rule-transfer-20261207-selector-gated/RESULTS.md) were exploratory and did not execute this protocol. Their selected-rule prompts included a generic arithmetic-check note, so their treatment effects cannot be attributed to rule retrieval alone. Do not pool them with the multisource v3 packages or with any future protocol-compliant cohort.

A separate receipt-bound copy-error feedback comparison further supports keeping the first successor free of answer-level reminders. On the same two positive task digests, rule-only guidance answered all 12 probes correctly, while a reminder grounded in a prior copied-input failure led to 12 copies on each task; the third positive task abstained in both arms. See the [copy-error feedback study](history_rule_copy_error_feedback_study_20261207.md). This is one synthetic cohort, not evidence that feedback methods generally fail, but it shows that adding a natural-language correction factor can reverse the retrieval result. Keep such checks for a later, separately frozen factor study and report copied answers independently from other errors.
