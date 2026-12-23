# Cumulative procedure history v6: one-versus-two follow-up result

**Status:** Completed CPU-only paired evaluation and independent score replay
for one bounded synthetic text-rewrite family. This result does not establish
general cognition, autonomous source discovery, or language-model learning.

## Frozen design and evidence binding

The study compared history-withheld, one-history, and two-history selection on
15 paired evaluation tasks across 15 target profiles. The arms used the same
selector, source archive, candidate search, evaluation inputs, qualification
gate, and held-out roster. Their only difference was access to zero, one, or two
independently scored prior task-record sets per profile. Each evaluation task
had two qualification examples and 12 held-out examples. The selection was
recorded before qualification labels were requested; held-out labels were
scored only after the complete evaluation run.

The 30-task history phase produced 1,192 candidate-outcome records and 30
qualified records from 90 history feedback labels. The evaluation used 45
feedback labels: one support example per task (15 labels) plus two
qualification examples per task (30 labels). The source archive contained 78
qualified procedures and was bound to a separately scored transfer cohort
with 45 contexts, 3,510 procedure-to-context rows, and 28,080 executions.
Source attempts were not rerun.

The frozen evaluation scorer had an assignment-order defect: it checked the
history inventory before assigning it. The independent replay used a reviewed
in-memory correction that moved the existing inventory lookup and existence
check before using that inventory. The correction changed no selector or
scoring logic. The pinned scorer file remained unchanged and matched its frozen
digest. The scorer opened the held-out key only after the complete evaluation
run.

Evidence bindings:

- Protocol: `sha256:ecdf2d9c6689eea324a38b4a89cfb336343b5d412526ede22eeb45d496a1fac0`
- Freeze: `sha256:74ca28f949a9fe43e2a832c52b2105d8510e091a15282fb2a562604ea964428f`
- Source archive: `sha256:268934d2fb86f736684ce522827517566d387d71467d70b29b56c9bdf29c7209`
- Independently scored source transfer: `sha256:b09c6af382377d6b5045b9c6b0e3af3ee7ce1b7457e931cdb7cb0083046e6828`
- History run: `sha256:c2076fd006cc91a7363bbd8ce29b8ccf598e9c3672bbcd5721c07542ecb92a3`
- Independently scored history: `sha256:97982899b591faf92a90b2322e488296fd4755adaf6324b77940a347ce14cd5d`
- Evaluation run: `sha256:c8d981d67091becdaa8a5b4f72a987bc4f7307e09a0286c4e3aa77e9eaacbb02`
- Independent evaluation score: `sha256:06cf85622be90dbe06a0dfc782876ef6a1f8599fec51508be03ba2c7e74ba22f`

All frozen implementation pins were checked by the scorer. Private keys, frozen
cohorts, raw receipts, and machine-specific paths remain outside Git.

## Paired result

| Measure | History withheld | One history record | Two history records |
| --- | ---: | ---: | ---: |
| Evaluation tasks qualified | 2/15 | 2/15 | 15/15 |
| Qualification predictions correct | 4/30 | 4/30 | 30/30 |
| Held-out predictions correct | 24/180 | 24/180 | 180/180 |
| Candidate-example evaluations | 30 | 30 | 30 |
| History records scanned | 0 | 596 | 1,192 |
| History-construction feedback labels | 0 | 45 | 90 |
| Shared evaluation feedback labels | 45 | 45 | 45 |
| Amortized feedback labels per qualified task | 22.5 | 45 | 9 |
| Selector work units | 0 | 596 | 1,788 |

The two-history arm qualified every task and correctly executed every held-out
example. The one-history and history-withheld arms had equal outcomes. This
supports a contribution from the second retained record within this fixed task
family, rather than a benefit from the first record alone. The 45 evaluation
feedback labels were requested once and shared across the arm analyses; the
feedback accounting below allocates that shared set to each arm.

## Scope and limits

This is evidence that accumulated procedural history improved history-guided
selection and qualification across the tested fresh recurrence contexts. It is
not evidence that the language model learned, that knowledge was written into
resident memory, or that every cost dimension decreased. After amortizing each
history bank's construction labels and the shared evaluation labels across the
qualified tasks, the two-history arm used 9 feedback labels per qualified task,
compared with 45 for one history and 22.5 with history withheld. It also used
three times the selector work of the one-history arm. These are separate cost
dimensions; the report does not combine feedback labels and selector work into
one total. Evaluators specified the task family and supplied feedback; the
system did not autonomously discover the procedures or tasks.

The result is bounded to 15 target profiles in one synthetic text-rewrite
family. It does not establish transfer to a different task family, reduced
evaluator information per task, persistent resident writeback, weight updates,
or general developmental cognition. The corrected scorer replay and its
assignment-order fix should be considered when reproducing this score.
