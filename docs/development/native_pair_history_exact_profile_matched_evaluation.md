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
