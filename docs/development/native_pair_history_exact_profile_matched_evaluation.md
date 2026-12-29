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

History did **not** change the selected strategy from the declared default on any task. The selected pair matched the target on 2/4 history-on tasks; the other two were counted as negative-transfer tasks. In the history-withheld arm, the exhaustive search found a qualifying target candidate for all four tasks.

Thus the bank and pre-enumeration route were available, and they reduced the observed pair and candidate-example search counts. But this run provides no evidence that earlier outcomes changed the choice or improved acquisition. The history-on arm qualified fewer tasks. The held-out results are conditional on qualification and do not erase the two qualification failures.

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

This is a small, single-profile, four-task negative-transfer result. It is not evidence of durable learning, improved acquisition efficiency, or general transfer. It does show why counting only reduced search work would be misleading: the history-on arm spent less candidate-example work and qualified only half as many tasks.

The immediate follow-up should diagnose the selector’s unchanged default choice and the two mismatched pairs before increasing the roster or expanding composition. Keep history-on and history-withheld inventories and qualification gates matched, and account for history-bank creation and scoring costs. A future result should report selector decisions and negative transfer alongside candidate work and end-to-end costs.

No GPU, CUDA, or model inference was used.
