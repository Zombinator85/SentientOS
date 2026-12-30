# Source-metered exact-profile native pair cycle: CPU pilot result

**Status:** completed and independently scored. This is a bounded history-guided selection result in one fixed, exact-profile four-pair library. It does not establish broad transfer, model learning, or general improvement in acquisition.

## Design

The pilot held the procedure archive, four ordered-pair strategies, exact task profile, and task schedule fixed across three matched arms:

- **Static history** reused the same signed eight-record source bank in each generation and used support-fit fallback.
- **Cumulative history** began with that bank, then appended independently scored outcomes from its own earlier generations.
- **History withheld** received a signed empty history inventory and searched the same fixed library.

The independently scored source bank had two outcomes for each ordered pair. Its profile digest exactly matched the target profile. Source generation excluded 1,032 prior public input values; the frozen target roster excluded 1,048 after adding the source bank's 16 inputs. It contained 12 fresh matched tasks, four per generation, each with two support, two qualification, and four held-out inputs. The 96 target inputs were disjoint from prior public inputs and from one another.

A disposable rootless user, mount, PID, and network namespace preflight passed before source-bank and target execution. Workers lacked `/home`, custodian files, and GPU device nodes. Independent scoring and history extension ran outside the worker boundary. No model inference, CUDA, or GPU was used.

- Protocol digest: `sha256:a73479ebe90ca9699559cbedf441dbb58ed95168f4d4288be69bfb13e747a932`
- Freeze digest: `sha256:91a83f925cbf4d59c432fb749565ba45baf80ccaae8067456e7dfe0828933403`
- Roster digest: `sha256:5bc1e4f35c7b29a24416b72319febe9f1d07686415989d47666f3e560e632a9a`
- Signed reducer summary digest: `sha256:9613b789ccee07f9c105cf737affecefcf0df40d8873a1fdbf75e017e92e482c`
- Signed cost and selection audit digest: `sha256:1d70db922d98cfafc41d29ce05a21284980e592bf353ddc9e797754e2b00a298`

The summary and audit addendum are accompanied by their custodian signatures and public verification key. All source, roster, generation, cumulative-history, reducer, and addendum signatures were rechecked. Task packets, answer values, private keys, and raw worker responses remain outside the repository.

## Scored outcomes

All three arms qualified **12/12 tasks** and scored **48/48 held-out items** across the three generations.

| Generation | Arm | Target selected before fallback | Fallback tasks | Pair evaluations | Candidate example evaluations |
| --- | --- | ---: | ---: | ---: | ---: |
| 0 | Static history | 0/4 | 4/4 | 20 | 128 |
| 0 | Cumulative history | 0/4 | 4/4 | 20 | 128 |
| 0 | History withheld | 0/4 | 0/4 | 16 | 128 |
| 1 | Static history | 0/4 | 4/4 | 20 | 128 |
| 1 | Cumulative history | 4/4 | 0/4 | 16 | 32 |
| 1 | History withheld | 0/4 | 0/4 | 16 | 128 |
| 2 | Static history | 0/4 | 4/4 | 20 | 128 |
| 2 | Cumulative history | 4/4 | 0/4 | 16 | 32 |
| 2 | History withheld | 0/4 | 0/4 | 16 | 128 |

In Generation 0, static and cumulative history selected the same strategy. After Generation 0 outcomes were independently scored and retained, cumulative history selected the target on all four Generation 1 tasks and all four Generation 2 tasks. Static history selected the target on none. The cumulative and static selectors therefore differed on **4/4 matched tasks in each later generation**. Cumulative history grew from 8 seed records to 24, 28, then 32 records.

Across all generations, cumulative history evaluated 192 candidate examples versus 384 in each comparison arm. Its Generation 1 and 2 candidate-example work was 64 versus 256 for static history or history withheld. Cumulative history scanned 240 prior records, static history scanned 96, and history withheld scanned none. The cumulative arm used support fallback on all four Generation 0 tasks and none in later generations; static history used it on all 12 tasks. All arms still qualified every target.

This demonstrates that retained, independently scored same-profile outcomes changed later strategy selection and reduced candidate evaluation work for this fixed library. It did not improve held-out accuracy in this pilot because all arms were perfect, and the controls retained ways to recover through support-fit fallback or exhaustive search.

The fixed pair inventory is the same small integer-affine library audited in the earlier result. Under the declared primitive grammar, each ordered-pair candidate is equivalent to one allowed primitive operation across the input domain. This cycle measures selection among known pair candidates; it does not show acquisition of an irreducible multi-operation procedure.

## Lifecycle cost

| Arm | Accounted CPU seconds | Accounted wall seconds |
| --- | ---: | ---: |
| Cumulative history | 3.763 | 3.267 |
| Static history | 3.760 | 3.237 |
| History withheld | 3.732 | 3.219 |

The cumulative arm's accounted three-generation CPU total was about 0.1% higher than static history and 0.8% higher than history withheld. Its wall total was about 0.9% and 1.5% higher, respectively. The selection and candidate-work reductions did not produce a net lifecycle saving in this small cohort. Cumulative totals include the cost of extending history after each generation.

Signed source-stage receipts provide measured task-generation, two runner-launch, scoring, and score-signing components totaling 2.026 CPU seconds and 1.740 wall seconds. The frozen reducer labels historical seed-bank creation cost unavailable, but those component receipts are present. They do not give a complete source-bank lifecycle total because orchestration and some signing overhead are not separately measured. Primitive procedure and archive acquisition costs are unavailable, so full-lifetime cost remains unmeasured.

## Limits and next question

This is one fixed four-pair library, one exact task profile, and one precommitted target strategy with four tasks per generation. It does not test cross-profile transfer, library growth, irreducible multi-operation skills, correction, negative transfer in a different source-target relation, or whether experience reduces the cost of acquiring new procedures. The result does not establish learning by Hermes or recursive improvement.

The next useful test should address a concrete missing dimension, such as a fresh independently qualified library with a distinct task profile, while preserving matched histories and full source and target lifecycle accounting. This result does not justify widening the grammar or increasing search budgets.
