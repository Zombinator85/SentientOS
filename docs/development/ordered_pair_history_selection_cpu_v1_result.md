# Ordered-pair history selection: fresh CPU pilot

## Status and scope

This is a completed, signed, independently scored CPU pilot of the native
history-guided bounded-composition selector. It tests whether exact ordered
source-pair outcomes can change pre-enumeration selection and what that costs
on four fresh tasks. It is a narrow integer-affine composition result. It does
not establish autonomous source selection, reusable abstraction discovery,
general transfer, model learning, or cumulative improvement of the acquisition
process.

The source archive contains two independently qualified procedures from one
stable recurrence context. Its frozen inventory contains four eligible
ordered pairs, including both source orders and the admissible self-pairs. A
separate history-profile roster scored every pair on two tasks, producing eight
outcomes and exactly two independent observations per pair.

## Frozen comparison

Both evaluation arms used the same source archive, ordered-pair inventory,
fresh task packets, candidate budget, support examples, qualification inputs,
and held-out inputs. The history profile and fresh evaluation profile were
distinct.

The four fresh tasks were generated after the acquisition runner and custodian
scorer were frozen. Two targets used the pair selected from the history bank;
two used a different eligible pair. Inputs were disjoint from the history
tasks. The history-on arm received the signed outcome bank. The history-
withheld arm received a signed empty history inventory and used exhaustive
search.

The learner ran as an unprivileged UID in isolated mount, PID, and network
namespaces. Its repository and released inputs were read-only; the private
answer key was outside its access boundary. Every response confirmed the key
was unavailable. The independent custodian scored qualification and scored
held-out outputs only for candidates that passed qualification. No model
inference, CUDA, or GPU was used.

## Results

| Arm | Candidate set returned | Target candidate passes qualification | Scored held-out outputs | Negative-transfer tasks |
| --- | ---: | ---: | ---: | ---: |
| History-on | 1 per task | 2/4 | 8/8 | 2/4 |
| History-withheld | 4 per task | 4/4 present in the exhaustive set | 16/16 for the target candidates | n/a |

The history bank changed the selected pair from the frozen default. It selected
the correct target pair on the two tasks that used the history-selected pair.
On both tasks targeting another pair, the selected candidate failed the
support and qualification gates. Those are the two observed negative-transfer
cases.

Without history, exhaustive search returned all four candidates on each task.
The independently scored set contained one support-fitting, qualified target
candidate on all four tasks. This shows candidate availability under
exhaustive search; the withheld arm did not make a single post-search choice.
The current pre-enumeration selector has no support-fit fallback after a
complete but task-mismatched history selection.

## Work and lifecycle costs

Candidate-example executions below count support, qualification, and
held-out predictions the learner produced. The custodian scored held-out
answers only after qualification. Ordered-pair evaluations are the actual
search-receipt counts, not the number of returned candidates.

| Stage | Ordered-pair evaluations | Candidate-example executions | Selector work units | Runner wall time | Runner CPU time | Peak memory |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Source acquisition, two procedures | n/a | n/a | n/a | 2.286 ms | 2.305 ms | 17.3 MB |
| History-bank creation, two tasks | 8 | 64 | n/a | 4.376 ms | 4.278 ms | 18.9 MB |
| Fresh evaluation, history-on | 16 | 32 | 48 | 30.509 ms | 15.130 ms | 19.0 MB |
| Fresh evaluation, history-withheld | 16 | 128 | 0 | 26.738 ms | 12.714 ms | 19.0 MB |

The history selector scanned 32 records across the four evaluation tasks,
eight per task, and performed 48 selection work units, twelve per task. Both
arms used 16 ordered-pair evaluations. History reduced candidate-example
executions by 75% at the evaluation stage, from 128 to 32, but did not reduce
ordered-pair search work. Measured evaluation wall and CPU time were higher in
the history-on arm. Including the history-bank runner cost increases the
history-on runner cost further; the bank's setup cost has not amortized on
this four-task cohort.

The process timers begin after Python imports and do not include process
startup. Protocol and task generation, custodian scoring, archive publication,
and pair-inventory construction wall/CPU costs were not captured as runner
process times. These measurements therefore do not form a complete
all-in lifecycle cost. The inventory itself records four inventory work units.

## Corrections and evidence limits

The first aggregate history receipt incorrectly marked held-out answers as
unaccessed. A corrected signed receipt records that the custodian scored
held-out outputs for qualified candidates; answer values remain absent from
the receipt, and held-out scores are absent from the strategy-history records
used by the selector.

The first evaluation aggregate omitted failed candidates' qualification
outputs from its denominator. A corrected signed receipt includes every
candidate qualification output. Both corrections re-scored the saved,
digest-bound responses; no cohort was rerun. One earlier runner setup attempt
failed before candidate execution because the answer-free history bundle was
not readable by the isolated UID. The same frozen task packets were then
released read-only and used for the completed runs.

The saved evidence remains in private custody. Public-safe bindings:

| Binding | SHA-256 digest |
| --- | --- |
| Protocol | sha256:e9c9f88144d7cb3e2bde47de6c68306e4dcd13da335f717ffff7dd3d4e209af6 |
| Source archive | sha256:388cd2f16fc45e18ab319e1c24f1698835e5ba6b383bf168bb9c307217badad1 |
| Ordered-pair inventory | sha256:7ab898ffc1315f9c220363b26fb8276edc8616823d391cb00d26737fbd5a754e |
| History score receipt, corrected | sha256:780e8afe757138dda697e2aedda7182ad17d6e0f7573b248c634df16a6914184 |
| Fresh evaluation roster | sha256:7b16ab9e95478bce89c2708087d5a8155fc616e103e3855f342dade29d71e656 |
| Fresh evaluation score receipt, corrected | sha256:57688d676e7f9d74e6b5251bda0b13d022597958874509d97d225b970ac9e68d |
| Pinned repository tree | b2d89232b9b62ba1a0a216e493cbb2558d38fa70 |

A separate CPU replay of the pinned selector reproduced all eight evaluation
searches, candidate lineages, and 20 candidate prediction sets. It verified
the signed receipts, all eight pair-history outcome records, and all four
fresh packet digests without emitting answers.

## Next experiment

The result justifies testing the existing support-fit gate as a fallback for a
complete but task-mismatched history selection. Freeze the fallback rule and
runner before generating a new disjoint roster. Keep the archive, inventory,
candidate budget, support and qualification gates matched. Measure how often
the selected pair falls back to exhaustive search, whether prior outcomes
still reduce candidate work on matching tasks, and whether fallback restores
the two negative-transfer cases. Count bank creation and selection costs.
This is a bounded policy test, not a grammar expansion or evidence of
recursive learning.

The previous metadata-only coverage audit remains valid for the banks it
examined: those records did not bind exact ordered-pair identities. This
trial supplies exact coverage only for its own four-pair frozen inventory.
