# Native exact-profile pair history: matched CPU evaluation

This report records the independently scored follow-up to the exact-profile history-bank and selector preflight in [PR #4141](https://github.com/Zombinator85/SentientOS/pull/4141). The preflight established that the bank could be selected at the exact task-profile scope. This separate evaluation tested whether using that bank improved qualification on four fresh target tasks.

## Frozen bindings and custody

- Protocol digest: `sha256:d76ccc9dd5e550cb810f20feb85fa0ccfae1a77743dbc5e5d4ac211743f3c406`
- Evaluation roster digest: `sha256:4e534e34566590b6bbc21e9b3f8881fdc933fa31392e0608275ea61587b0b712`
- Independently signed score receipt digest: `sha256:434e55f9df9e4f04363606f2dbfec201c113aac7b6cab45234f32b9c2f47e9aa`
- Independently signed audit digest: `sha256:52f4eeb5f32882e33fcb97182e5270d02c4bf378aefcf00f73decb8db38150b2`

The four evaluation tasks used the same declared profile as the two history tasks, and the same four target tasks were run in both arms. The execution order was frozen before the runs. Learners ran under the existing namespace isolation as UID 65534; the sealed answer key was unavailable to them. Public task packets omitted answer values. The independent auditor verified the signed freezes, score and response digests, task matching, worker receipts, and aggregates without opening the answer key.

## Results

| Arm | Target qualification | Held-out score after qualification | Ordered pairs evaluated | Candidate-example evaluations | Selector work units |
| --- | ---: | ---: | ---: | ---: | ---: |
| Exact-profile history on | 2/4 | 8/8 across the two qualified tasks | 4 | 32 | 48 |
| History withheld | 4/4 | 16/16 | 16 | 128 | 0 |

History did **not** change the chosen strategy ID from the declared default on any task. The history data were not a no-op, though: the signed source-bank receipt contains two observations per pair. The default pair qualified on 2/2 source tasks; each of the other three pairs qualified on 0/2. All four pairs had the same recorded source costs (two pair evaluations, eight candidate-example evaluations, and four feedback labels). The selector ranks qualification rate first, so these outcomes made the default pair the unique empirical winner. The `history_selection_changed_from_default: false` aggregate means the chosen ID did not switch away from the default; it does not mean the selector ignored or lacked outcome evidence.

On the fresh target tasks, the selected pair matched the target on 2/4 history-on tasks; the other two were counted as negative-transfer tasks. In the history-withheld arm, exhaustive search found a qualifying target candidate for all four tasks. The bank and pre-enumeration route were available and reduced observed pair and candidate-example search counts, while the history-on arm qualified fewer tasks. Held-out results are conditional on qualification and do not erase the two qualification failures.

## Post-hoc support-only diagnostic

The saved worker responses also contain predictions for the authorized support examples. Rechecking those predictions against the support labels, without using qualification or held-out answers, found exactly one support-fitting candidate among the four exhaustive candidates for each target task. The history-selected candidate fit support on two tasks and missed on two; on both misses, the exhaustive arm had one unique support-fitting pair. The existing `search_compositions_with_support_fit_fallback` path would therefore trigger exhaustive fallback for those two tasks. Its behavior is fixture-tested in [`test_history_guided_bounded_composition.py`](../../tests/test_history_guided_bounded_composition.py). No fallback treatment runner was executed in the frozen experiment.

### Retrospective support-fallback projection

After the frozen run, a custodian replay applied the existing support-fit decision rule to the saved history-on selection and the history-withheld arm's already-recorded exhaustive candidate predictions. It retained the history-selected candidate when that candidate fit support, and otherwise selected the unique exhaustive candidate whose support predictions matched the support labels. Qualification and held-out labels were used only to score the resulting selections.

The projected result qualified 4/4 tasks and scored 16/16 held-out items after qualification, compared with 2/4 qualified and 8/8 held-out for history-only selection. The signed projection receipt is bound to the protocol and roster above; its digest is `sha256:9ae592f5602aaa94e26cd2e02f923d10b2b6ecdc4f8b5a0995dd2c6ae23f717f`.

The custodian replay matched both response arms to each frozen task and checked all saved support-fit flags against the support labels before scoring the projection.

This is a retrospective projection from saved predictions, not an executed fallback arm or an independently randomized confirmatory result. It reuses candidate predictions from the history-withheld exhaustive arm, so it does not measure fallback search, acquisition, or lifecycle costs. It is a reason to test the fallback in a fresh matched cohort, not evidence of general transfer or lifecycle improvement.

The frozen input pool contained 53 unused inputs before this cohort; its six task packets consumed 48, leaving five. Another four-task target roster needs 32 disjoint inputs before adding any new source-history tasks. A follow-up therefore needs a newly frozen disjoint input pool and, if its domain changes, a matching new profile and independently scored history bank.

## Recorded process costs

These are the instrumented worker costs, not complete end-to-end lifecycle costs. Wall times below are sums over worker processes, not elapsed experiment duration.

| Work | Processes | CPU time | Summed wall time | Maximum process memory |
| --- | ---: | ---: | ---: | ---: |
| History-bank worker creation | 2 | 3,466,210 ns | 3,120,542 ns | 24,035,328 bytes |
| History-on target workers | 4 | 10,212,803 ns | 21,596,450 ns | 24,006,656 bytes |
| History-on bank plus target workers | 6 | 13,679,013 ns | 24,716,992 ns | 24,035,328 bytes |
| History-withheld target workers | 4 | 10,811,547 ns | 22,523,954 ns | 23,859,200 bytes |

The shared evaluation scorer process was measured coarsely at 0.02 seconds wall time, 0.02 seconds user time, 0 seconds system time, and 16,480 KiB maximum RSS. It is not attributed separately to either arm. These measurements omit task generation, protocol and freeze preparation, isolation setup, process startup and receipt construction where not included in worker receipts, history-bank custodian scoring/signing, and source archive or procedure-acquisition costs. Therefore this result does not establish a lifecycle-cost saving.

## Interpretation and next diagnostic

This is a small, single-profile, four-task negative-transfer result. It is not evidence of durable learning, improved acquisition efficiency, or general transfer. It shows that history-based ranking can confirm the default from prior source outcomes while that same pair transfers to only half of these fresh targets. Counting only reduced search work would miss that loss in qualification.

The next useful experiment should compare three matched arms on fresh tasks: history-guided selection alone, the existing support-fit fallback, and history-withheld exhaustive search. Freeze a disjoint task pool and exact-profile bank first. Keep inventories, budgets, qualification gates, and scoring identical; count bank creation, support probes, fallback search, scoring, and later acquisition costs. Report whether history changes the selected ID separately from whether it changes ranking, and include negative transfer and end-to-end costs.

No GPU, CUDA, or model inference was used.

## Fresh three-arm follow-up

This new cohort executes the previously proposed support-fallback comparison on a fresh disjoint input roster. It uses the same signed source archive, exact-profile ordered-pair inventory, and independently scored history bank as the earlier cohort. Before target generation, the custodian verified both history-bundle signatures and confirmed that each of the four eligible ordered pairs had at least two signed outcomes with matching revision and task-profile bindings. The protocol and runner/scorer implementation digests were frozen before generating four new matched tasks. Their 32 support, qualification, and held-out inputs were disjoint from the prior public task packets.

The three arms received the same task packets:

- **History-only:** use complete pair history to select one pair, with no support-fit fallback.
- **Support-fallback:** use the same history, probe the selected pair on support examples, and exhaustively search the same inventory when the probe fails.
- **History-withheld:** receive a signed empty-history bundle and exhaustively search the inventory.

All arms used the same qualification and held-out gates. The maximum per-search pair budget was 9; support-fallback allowed up to 18 total pair evaluations per task to pay for a fallback search. A rootless canary exercised all three code paths, including a constructed support mismatch, and the isolated response scorer passed on four disposable matched canary tasks before the protocol freeze.

| Arm | Target candidate found | Qualified | Held-out after qualification | Fallback tasks | Ordered-pair evaluations | Candidate-example evaluations | Worker wall time | Worker CPU time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| History-only | 2/4 | 2/4 | 8/8 | 0 | 4 | 32 | 19.533 ms | 9.970 ms |
| Support-fallback | 4/4 | 4/4 | 16/16 | 2/4 | 12 | 80 | 21.403 ms | 12.367 ms |
| History-withheld | 4/4 | 4/4 | 16/16 | 0 | 16 | 128 | 19.057 ms | 10.307 ms |

The two tasks targeted by the history-selected pair qualified in the history-only arm; the two targeting another eligible pair did not. This is negative transfer from applying a single selected pair across the broader target roster. Support-fit fallback recovered both missed tasks and matched the history-withheld arm's qualification and held-out results. It used 25% fewer ordered-pair evaluations and 37.5% fewer candidate-example evaluations than exhaustive search, while adding eight support-probe executions. In these short CPU runs, fallback did not reduce measured worker time: its summed wall and CPU times were higher than history-withheld. The search-count reduction therefore did not produce a measured latency or CPU saving here.

## Cost scope

Costs are reported at the component level to avoid treating the reused bank as free or claiming an all-in lifecycle reduction.

| Component | Measured cost |
| --- | ---: |
| Fresh roster generation and signing | 16.535 ms wall; 11.870 ms Python CPU; 5.700 ms signing-child CPU |
| Rootless wrapper and namespace setup | 3.438 s history-only; 3.418 s support-fallback; 3.418 s history-withheld |
| Independent score process | 6.455 ms wall; 3.925 ms CPU |
| Reused history-bank workers, from its signed source receipt | 3.121 ms summed wall; 3.466 ms CPU; 24.0 MB maximum process memory |

The new runner also recorded worker process cost per task and arm, and the scorer receipt reports selector work, inventory work, support probes, fallback search, and candidate evaluations. The source bank's preserved signed receipt covers two history tasks and eight pair outcomes. It does not record the historical task-generation or independent-scorer process costs. Procedure/archive acquisition costs also predate this cohort. Those missing upstream costs remain unavailable, so this result does not establish complete all-in lifecycle savings.

The runner executed inside user, mount, PID, and network namespaces with a chroot containing only the pinned runner, source archive, inventory, signed history bundle, and public task packet. It did not receive the private answer key or custodian signing key. All 12 responses reported that private material and held-out answers were unavailable; a separate custodian scorer then used the sealed answer key outside the worker boundary. A second process independently recomputed all three arm aggregates from the saved responses and sealed answers. Both score and audit receipts were signed; answer values and raw predictions remain outside Git.

- Protocol digest: `sha256:255570ed77d7bfd950c6bc1532678dd1caf66a18cc1e0dde5057683f1a627eac`
- Score receipt digest: `sha256:7c6d563da217b2c291cc38f908ba830fdfc5a1d91f0139c464ede91ff3d82300`
- Independent score-audit file digest: `sha256:813d5f5081f86c333659e762e98f677c0a674fff619b5d98008f67e2882102bd`

This is a four-task, one-profile CPU pilot of history-guided composition and a deterministic support fallback. It did not add the new target outcomes to strategy history or run a later acquisition generation. It does not establish cumulative developmental learning, autonomous source selection, general transfer, or model improvement. No GPU, CUDA, or model inference was used.

The result supports retaining support-fit fallback as a candidate policy for a larger native composition study: it recovered negative-transfer cases without reducing qualification, while its measured CPU cost remained slightly higher in this run. The next experiment should test whether those costs amortize as the retained procedure library and fresh task roster grow, and should keep bank creation, runner setup, and later acquisition costs in the same ledger.

## Fresh related-profile static versus cumulative history

A second frozen comparison used the same finite ordered-pair archive and a target profile whose integer input range was 1,000,001 to 1,030,000. The range is disjoint from the prior Gen1 declared range and the 232 prior public input values in the saved task packets. The four matched target tasks shared support, qualification, and held-out inputs across all three conditions.

The static condition received the original eight signed outcomes. The cumulative condition received those eight plus 16 independently scored Gen1 outcomes, for 24 records across the same four eligible ordered pairs. The withheld condition received a signed empty history. All conditions used the same archive, pair inventory, qualification gate, and per-search budget. Static and cumulative selection both chose the same pair.

The protocol references a signed selector-preflight receipt, but its recorded target-profile digest (`sha256:ad2c10709324197787425c6bb97d8dd89a9d498efb3585a7b17782bdb70cad0c`) and pair-inventory digest (`sha256:aa2e9d8657e84b67578fe203bffeac5e76eb9c53db63429cfdb57bb9e58150f3`) differ from the final frozen protocol's target profile (`sha256:df3fd2881a0973bb13bf08d2e0a59047508b78c370e3d654836fc16ddcdf2059`) and pair inventory (`sha256:22b36345d983f1236fbb63a340c6e15e6b8f6a17d9826a24bf92d14b72397bbb`). Therefore, that receipt does not establish exact-scope preflight coverage before target generation. The signed static and cumulative bundle adapters bind their 8 and 24 records to the final inventory and its four strategy revisions; this supports the recorded run-time bank binding, while leaving the pre-run preflight claim unverified. This scope discrepancy limits the preflight evidence and does not change the separately signed scoring results.

### Retrospective exact-scope selector replay

After the scored run, a CPU-only replay used the current-main inventory builder and selector with the final target profile, source archive, and signed history bundles. The inventory rebuilt to the final protocol's exact four-pair digest. The seed-bank receipt and Gen1 receipt referenced by the bundles both verified against the published custodian key; the signed custodian attestation binds eight seed records and 16 independently scored Gen1 matches. The static bundle supplied two records per pair, and the cumulative bundle supplied six per pair. Canonical digests and signatures for the protocol freeze, roster, target score receipt, history bundles, and post-score audit also verified. No answers or worker responses were opened.

| Replay condition | Records scanned | Complete coverage | Search mode | Candidates | Pair evaluations | Selector work units | Selected pair |
| --- | ---: | --- | --- | ---: | ---: | ---: | --- |
| Static history | 8 | Yes | History-guided | 1 | 1 | 12 | Default pair |
| Cumulative history | 24 | Yes | History-guided | 1 | 1 | 28 | Default pair |
| History withheld | 0 | No | Exhaustive | 4 | 4 | 0 | None |

Both history arms therefore replay the same choice on the exact final inventory, while the withheld arm enumerates all four pairs. This is a retrospective selector replay over the signed records, not a pre-run preflight and not a new independent scoring pass. It confirms the saved run-time selector and bank bindings without repairing the original preflight timing or changing any scored outcome.

| Condition | Target candidate found | Qualified | Held-out after qualification | Ordered pairs evaluated | Selector work units | Candidate-example evaluations | Worker wall time | Worker CPU time | Isolation wrapper wall time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Static history | 2/4 | 2/4 | 8/8 | 4 | 48 | 32 | 19.836 ms | 10.766 ms | 3.622 s |
| Cumulative history | 2/4 | 2/4 | 8/8 | 4 | 112 | 32 | 22.638 ms | 13.455 ms | 3.621 s |
| History withheld | 4/4 | 4/4 | 16/16 | 16 | 0 | 128 | 21.121 ms | 12.274 ms | 3.717 s |

Both history conditions chose the declared default pair, as they had in the preflight. Cumulative history did not improve target acquisition over the static bank. Neither history condition found the two alternative-pair targets; exhaustive search found and qualified both. Held-out scores are conditional on qualification. This is a bounded negative-transfer result for a selector that commits to one pair, not evidence that the retained procedures or history are generally harmful.

The cumulative selector also did more history work than the static selector (112 versus 48 work units across four tasks) without changing its choice or outcomes. Search-count savings did not produce lower measured worker time here. This result motivates testing a support-fit fallback on a fresh related-profile cohort; this three-condition comparison did not evaluate fallback.

### Measured lifecycle components

| Component | Measured cost |
| --- | ---: |
| Target-profile inventory and three history-bundle adapters | 28.511 ms wall; 11.486 ms CPU |
| Fresh matched task generation and roster signing | 49.166 ms wall; 50.487 ms Python CPU; 2.978 ms signing-child CPU |
| Independent score process | 9.497 ms wall; 4.899 ms CPU |
| Isolation wrapper, static history | 3.622 s summed wall; 4.443 s child CPU |
| Isolation wrapper, cumulative history | 3.621 s summed wall; 4.430 s child CPU |
| Isolation wrapper, history withheld | 3.717 s summed wall; 4.540 s child CPU |

The wrapper and child-process measurements include runtime setup and overlap with the worker's own process measurements; they are reported separately and are not added together. The derived history-bank adaptation cost is measured, but the historical task-generation and independent-scoring costs for creating the source banks are not fully present in their saved signed receipts. No all-in lifecycle saving is claimed. The first post-run scoring attempt also stopped during receipt assembly because it expected a single bank digest; the metadata-only scoring correction used the same saved responses and sealed answers, and no runner was repeated.

### Evidence bindings

- Protocol digest: sha256:4d5c8025f68cd51e4698073678d750e6622e3062326fa7092f355725cd0d9416
- Protocol freeze digest: sha256:6fc8f45cf5eacbe0f22ba33eddf611d6405e0997ead7332da0f47114d77d1bbf
- Selector and isolation preflight receipt digest: sha256:dbb03e4b8787302c3d71bd4db77c325890299104d22027ff896de7ce0ac90be5
- Matched roster digest: sha256:4a0c6255474b288f6baa51fdb198fedaa0befdad4ab1187d34a6e67c0595d14a
- Independently scored receipt digest: sha256:46e269d97412474f69499c6c8051dead1b007c55c06d8bd7abae988843a79b94
- Post-score audit digest: sha256:4f0fdb3aa843608db62a4cb6fa337dcb7146e0a8a3eef649e6eee271da0fc23e
- Scorer correction note digest: sha256:376490e26c242ac3fdcf65aa0bc1dd6983bd5e787d322b05670bc24cf2f94b28

Only aggregate outcomes and digests are published. The private key, answer key, task inputs, raw worker responses, and custody files remain outside Git. This four-task CPU pilot is descriptive; the history records were reused from earlier scored work, so the pilot does not demonstrate new acquisition, recursive improvement, or cumulative learning. No GPU, CUDA, or model inference was used.


## Fresh related-profile support-fallback evaluation

A follow-up tested the existing support-fit fallback on a new matched input roster in the same related target profile. It reused the signed cumulative bank from the preceding comparison: 24 independently scored outcomes, six for each of the four exact eligible ordered-pair IDs. The pair revisions match the frozen inventory. Both history arms received the same bank; the withheld arm received a signed empty bundle.

The four tasks used 32 new support, qualification, and held-out inputs. They were disjoint from 296 prior public input values. The archive, inventory, profile, qualification gate, and task packets were matched across arms. The task roster was generated only after the protocol and implementation digests were frozen.

| Arm | Target found | Qualified | Held-out after qualification | Fallback tasks | Ordered-pair evaluations | Candidate-example evaluations | Support-probe evaluations | Worker wall time | Worker CPU time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| History-only | 2/4 | 2/4 | 8/8 | 0 | 4 | 32 | 0 | 25.678 ms | 14.904 ms |
| Support-fallback | 4/4 | 4/4 | 16/16 | 2/4 | 12 | 80 | 8 | 28.976 ms | 18.378 ms |
| History-withheld | 4/4 | 4/4 | 16/16 | 0 | 16 | 128 | 0 | 23.194 ms | 12.046 ms |

History-only repeated the bounded negative-transfer pattern: its selected pair qualified the two matching targets and missed the two alternative-pair targets. Support-fit fallback detected both support mismatches, searched the same inventory, and recovered both targets. It matched exhaustive search on qualification and held-out results while using 25% fewer ordered-pair evaluations and 37.5% fewer candidate-example evaluations. The fallback arm used more measured worker wall time and CPU time than history-withheld. Search-count savings did not produce a measured latency or CPU saving in this cohort.

The rootless worker boundary received only pinned code, the archive, inventory, signed history bundle, and answer-free task packet. The sealed answer key remained outside the boundary. An independent scorer processed all 12 responses after the runs; a second process recomputed the target qualification and held-out aggregates from the saved responses and sealed key.

### Measured costs and limits

| Shared component | Measured cost |
| --- | ---: |
| Fresh task generation and roster signing | 59.412 ms wall; 61.745 ms Python CPU; 3.341 ms signing-child CPU |
| Independent scoring | 8.731 ms wall; 6.314 ms CPU |

Per-arm worker time above is reported separately from the wrapper and child-process costs. Wrapper wall time was 4.232 s for history-only, 4.186 s for support-fallback, and 4.147 s for history-withheld. Child-process CPU was 5.222 s, 5.143 s, and 5.118 s respectively. These include runtime and namespace setup and overlap the worker measurements; they are not added together.

The experiment reused the previously scored bank. Its creation cost is not fully available: historical source-task generation and independent scoring were not recorded in the preserved source receipts. No all-in lifecycle total or saving is claimed. This is fresh-input transfer among previously qualified procedures, not acquisition of a new procedure, recursive learning, or evidence of general transfer.

Evidence bindings:

- Protocol digest: sha256:5db24b21df774414cefbdd935a0913f975f830f77d8b7a6356b7f3e0719f25dd
- Protocol freeze digest: sha256:0f2d82ce1237783c810c9bcc52da41b8cb6faf4b1fbb691bc4bcbc20b590fefa
- Target roster digest: sha256:934b70f2879ae0bb49e1b6e2742816ca724687dd66acaa469e3c6ba80ea695e1
- Independently scored receipt digest: sha256:a035189734994972f7c5a8f0ced0e5d7a3a0c87b01a4f0fa72ccf7fed7f6a8e4
- Post-score audit digest: sha256:fe51122f722319d8d56db04936504588d3fd858bc6b5d6af1eb7dc5fefbb806f

The answer key, private key, target inputs, raw responses, and process-cost receipts remain outside Git. No GPU, CUDA, or model inference was used.

## Exact bounded grammar complexity audit

To check that depth two was not only the stored sequence length, an answer-free exhaustive audit evaluated the two one-step source procedures and all four ordered compositions admitted by the frozen archive. Using the run-pinned composition and executor modules, which match both the recorded implementation commit and current `main`, it compared all six programs over the 30,000 integer inputs in the declared target domain, 1,000,001 through 1,030,000.

All six programs were pairwise distinct over that domain. Each ordered composition differed from both source procedures on every domain input. Each target selected from this inventory therefore has minimum composition depth two within this frozen grammar and finite domain. This does not establish complexity under a broader integer-program grammar or outside the declared domain.

The audit did not open task rosters or answer keys and did not modify either scored cohort. Its answer-free receipt digest is `sha256:5e7d2ca4e9b9897cf5589861b632274ea45c2b8344d66867e4c3fd4c0d629d3d`. This validates the bounded composition baseline; it does not add evidence of acquisition or learning.
