# Cognition cycle observability and cost decomposition

This note separates live operational visibility from experimental evidence. It is a design requirement for future runs; it does not reinterpret or modify an active frozen cohort.

## Current observability limits

The lifecycle checkpoint is an answer-free record, but it is stored at private/lifecycle-checkpoint.json with root-only ownership and mode. The supervisor advances its stage list after a full lifecycle stage completes. It does not expose the current generation, arm, or number of targets completed within an arm.

Child process-cost receipts bind role, arm, request name, payload digest, wall time, CPU time, peak memory, and output digests. They do not record per-process read/write byte counts, and they do not split process initialization, serialization, search, or output handling into separate timings. The top-level lifecycle supervisor process is not represented as an arm-attributed child receipt.

A supervisor's /proc/<pid>/io counters are useful for diagnosing host-side activity, but they are not arm-attributed measurements. Logical reads (rchar) and physical storage reads (read_bytes) are distinct. Neither identifies an experimental stage, proves target completion, nor establishes a cost difference between arms.

## Implemented public progress channel

The lifecycle supervisor now publishes one atomic, answer-free snapshot beside each run, outside the sealed checkpoint and receipt directories. Its allowlist contains only:

- run identifier;
- status (running, completed, or failed);
- generation index and fixed arm name;
- completed target-attempt count and target count for that arm;
- elapsed seconds and update time;
- last successful stage transition.

Do not publish task identifiers or digests, candidates, responses, scores, keys, receipt digests, raw child output, private paths, or detailed exceptions. Mark the snapshot operational-only and authority: false. Write it atomically with permissions that allow read access while preserving root-only write access. It is a best-effort operational snapshot, not crash-durable evidence. The read-only watcher should poll this small file and print only changes or completion, rather than repeatedly interpreting process counters. Run it as python3 -m tools.show_cognition_cycle_public_progress --run-id RUN_ID --watch. A caught lifecycle error publishes `failed` without an exception token or other sensitive detail, and the watcher exits nonzero. A stale-snapshot warning means only that the file stopped changing; abrupt process termination can still leave a stale `running` snapshot.

Progress updates must not be mixed into signed evidence, independent scoring packets, or the lifecycle cost ledger. The supervisor publishes at lifecycle start, arm start, after each resolved target attempt, generation close, lifecycle completion, and handled failure. A disposable WSL-native temporary-directory microbenchmark measured 1,000 successive atomic publications at 0.279 seconds wall and 0.275 seconds process CPU; this is only a writer microbenchmark, not the run filesystem or a lifecycle-cost result. The snapshot timestamp is sampled before its atomic write, so use an external wall-clock measurement through process exit to include full end-to-end overhead. Keep that measurement separate from arm-attributed child receipts. A completed target attempt can end in qualification or an allowed search-exhaustion result. A progress snapshot is not proof that a target qualified or that a generation scored; only the independent close receipt establishes those facts.

## Cost questions to answer after closure

Report three views side by side:

1. Algorithmic work: candidate evaluations, operator applications, cache reuse, history scans, selection work, and fallback work, by arm and generation.
2. Measured process cost: the existing receipt-bound CPU, summed child wall time, and peak memory, by role, arm, and request class. Label summed child wall time separately from end-to-end elapsed time.
3. End-to-end behavior: elapsed time from the frozen lifecycle start through independent close, including process launch and filesystem effects. Do not subtract infrastructure cost to manufacture a break-even result.

Storage and initialization decomposition is not available from current receipts. Add it only in a separately pinned future protocol, with per-child byte counts and explicit timing boundaries for launch/setup, input loading/validation, retrieval/selection, execution, qualification, serialization, and close. Keep parent-supervisor cost distinct from child-arm cost. Report raw infrastructure totals alongside treatment/control contrasts, since cumulative archive handling may itself grow with experience.

## Environment for future cohorts

Use a WSL-native checkout for future runs to avoid the repeated Windows-mount p9_client_rpc waits observed during the current run. Pin and record the exact repository commit and implementation digests before freezing the next cohort. Keep all matched arms within one environment and treat a native-filesystem run as a new measurement context; do not compare its wall times directly with a Windows-mounted run as if the environments were identical.

This instrumentation is not retroactive: the existing frozen run remains unchanged, and its v1 snapshot cannot record a failed status. Do not infer its stage from I/O counters or rerun it to add instrumentation. When its independent close arrives, reconcile existing receipts and report the observability gaps explicitly.

## V6 custodian setup source-path microprofile

The V6 receipt audit measured the custodian cohort-freeze process at 80.92 CPU seconds and 77.983 seconds of process wall time. The receipts do not split that process internally. A disposable, in-memory reproduction of its roster-construction workload tested whether task generation itself could explain the observed setup cost.

The reproduction used the V6 target schedule (12 tasks, depths 1, 2, 3, and 3 in each generation) and the normal 18-task seed schedule (six tasks at each depth). It used the same implementation files as the V6 pin: at commit `a22589e148f9e40a02178262312838330b5397b5`, `tools/prepare_cognition_cycle_cohort.py` has blob `3eca365b6faae0037ac7c7c9944a0820eabe5b88` and `tools/prepare_cognition_cycle_frozen_cohorts.py` has blob `5138ff12625c5f04ade39978704a5bb9748d9dd5`; both blobs match current `main`.

| In-memory construction | Tasks | CPU | Wall |
| --- | ---: | ---: | ---: |
| Target roster, depths 1/2/3/3 per generation | 12 | 38.527 s | 36.321 s |
| Seed roster, six tasks per depth | 18 | 40.822 s | 38.495 s |
| Combined | 30 | 79.349 s | 74.816 s |

The two construction calls together account for 98.1% of the V6 custodian process's measured CPU and 95.9% of its process wall time. These are separate disposable generations, not the frozen V6 tasks. They did not write or sign a cohort. Synthetic task programs and computed target outputs remained in memory; no task program or output was printed or written, and no frozen answer-bearing artifact was opened. This close timing match is strong evidence that roster construction explains most of the setup cost, but it is not a direct stage attribution of the V6 receipt.

Function-level timing identifies discriminative held-out input selection as the main measured work: the depth-three selector consumed 36.271 CPU seconds in the target roster and 36.498 CPU seconds in the seed roster. The selector enumerates fitting candidate programs and their predictions over a bounded input pool to choose held-out examples. Minimum-depth auditing of one disposable depth-three task took about 23 milliseconds, so that audit does not explain the multi-second per-task cost.

This resolves a useful part of the infrastructure question: the large setup cost is reproducible inside the in-memory task-generation path, without WSL storage work. It remains a shared cohort-design cost and must stay in full lifecycle accounting. It must not be assigned to one arm or subtracted from the experiment. The run still lacks direct per-stage receipt attribution and per-arm filesystem measurements. Any optimization of held-out selection must preserve its declared candidate grammar, balanced target labels, and held-out separation, then be evaluated as a new pinned cohort design.
