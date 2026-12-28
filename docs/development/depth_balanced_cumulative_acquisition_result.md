# Depth-balanced cumulative acquisition result

## Frozen design and evidence

Run `depth-balanced-20270113-v1` used protocol digest
`sha256:36ee3eaa4db4d48aa2811b8ea1f080ad0752603652e895dd03d022adf704f9ea`.
The target schedule was `[2, 2, 2]`: two fresh target tasks in each of three
generations, all at verified minimum depth 2 in the declared text grammar.
The answer-free roster audit verified six unique tasks, matched arm rosters,
fresh inputs and contexts, and no program reuse. Its roster digest is
`sha256:89622cbcf4bed256c154c08a02a74cb05f5a5f5b146b3d6e4f455d1764909ca8`.

The disposable OS boundary preflight passed. The source, seed, and three target
generation close signatures verified against the bound protocol, scorer, and
oracle identity. All 24 target strategy-policy attestations also verified.
The signed close digests are:

- Source: `sha256:a68548c34e1a58ad42d4e65a20e78327a105f8f79fde8c53c2d57a1eb4cf8ac7`
- Seed: `sha256:592c897f6d76d4d0bcac0f8b62b89ffdb3093cf88cc067db85b4f9b0e4afbae0`
- Generation 0: `sha256:537166b219ff784e24376ca55919ac1542d91e5a98260633def0cd39dd9b5576`
- Generation 1: `sha256:101891ef5d7dd65e9b3f367decb8c77e3e8d04430fad2dd6890583af0d074b3e`
- Generation 2: `sha256:2fb333d090f8080132e1f06d77b66d2df290edfb06605a440cfc052e4ed0c0a0`

The manifest set `gpu` and `model_inference` to false. No prompt, answer,
private key, receipt body, or machine path is included here.

## Scores and acquisition costs

Every condition qualified both tasks in each generation and scored 6/6 on
held-out probes. This is a ceiling result on a small cohort, so it does not
show an accuracy advantage or rule out negative transfer on harder tasks.

Each table cell gives candidate evaluations and accumulated CPU seconds for
the arm's policy selection, acquisition, and qualification processes. It
excludes shared generation-close work and the common source and seed stages.
The full generation-stage totals below include shared closing and scoring work.

| Arm | Generation 0 | Generation 1 | Generation 2 |
| --- | ---: | ---: | ---: |
| No library, no history | 1,133 / 9.46 s | 322 / 1.91 s | 322 / 2.44 s |
| Library, no history | 1,115 / 27.03 s | 320 / 21.96 s | 320 / 26.53 s |
| No library, static history | 24 / 1.67 s | 322 / 1.74 s | 24 / 1.99 s |
| Library, static history | 24 / 21.37 s | 320 / 23.99 s | 24 / 25.99 s |
| No library, cumulative history | 24 / 1.65 s | 24 / 2.32 s | 24 / 2.74 s |
| Library, cumulative history | 24 / 21.07 s | 24 / 27.16 s | 24 / 26.74 s |
| Ordinary exposure | 1,133 / 9.30 s | 322 / 2.47 s | 322 / 2.39 s |

In generation 1, cumulative history selected `double_conditional_rewrite` for
both tasks and had two closed-history sources per task. Static history selected
`text_literal_predicate` and had one seed source per task. The cumulative arm
used 24 candidate evaluations versus 322 without a library and 320 with a
library, about 92.5% fewer than the matched static and no-history arms. This
shows earlier outcomes changed strategy selection on fresh tasks of the same
verified depth and profile.

The saved selection did not pay for its own cost in this pilot. Generation 1
CPU cost was 2.32 s cumulative versus 1.74 s static without a library, and
27.16 s versus 23.99 s with a library. In generation 2 both history conditions
selected `double_conditional_rewrite`; cumulative used three closed-history
sources per task versus one for static, but both performed 24 candidate
evaluations and cumulative CPU cost remained slightly higher. Across all three
generations, cumulative history used 72 candidate evaluations versus 370 for
static without a library, and 72 versus 368 with a library. Total measured CPU
cost was 6.71 s versus 5.40 s without a library, and 74.97 s versus 71.35 s
with a library.

| Lifecycle stage | CPU time | Summed child wall time | Process receipts |
| --- | ---: | ---: | ---: |
| Source preparation, acquisition, and archive | 33.71 s | 56.57 s | 155 |
| Strategy-history seed | 24.74 s | 41.77 s | 109 |
| Generation 0, including close | 91.92 s | 167.25 s | 514 |
| Generation 1, including close | 81.99 s | 149.08 s | 391 |
| Generation 2, including close | 89.29 s | 161.80 s | 391 |
| Confirmatory cohort preparation | 1.58 s | 1.97 s | 1 |

The lifecycle ledger contains 1,561 process receipts; all references were
present, hash-bound, and reconciled with the checkpoint totals, with no missing
receipts, extras, or digest mismatches. The total was 323.23 s CPU and 578.45 s
summed child wall time. The existing receipt audit reports its reconciliation
as complete while leaving `complete_process_costs_validated` false; the figures
above are therefore reported as reconciled process measurements, not as a
stronger independent validation of the host's timing instrumentation.

## Interpretation

This pilot establishes a narrow same-profile selection effect: closed earlier
outcomes changed the selected search strategy and reduced candidate-search
work on later depth-2 tasks. It does not establish an end-to-end acquisition
cost improvement, transfer across task families, model learning, or durable
general competence. The next experiment should reduce or amortize selection
cost and measure transfer on fresh, structurally distinct tasks while retaining
the same matched controls and signed custody.
