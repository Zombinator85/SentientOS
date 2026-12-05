# Host Resource Observation Runtime

`sentientos.host_resource_runtime` closes the read-only host telemetry loop by composing the existing safe host collectors, host resource telemetry snapshot, pressure governor, and proposal-only policy receipts into one admitted maintenance-cycle runtime.

## Authority and admission

Each production cycle requests `AuthorityClass.OBSERVATION` admission from the control-plane kernel. Non-allow outcomes return without invoking collectors, and the coordinator caches the correlation ID so a duplicate maintenance tick cannot run a second collector epoch.

Observation admission is not execution authority. The runtime records `no_effect_authority`, `host_mutation_performed=false`, and `repository_mutation_performed=false`; fan/PWM writes, process control, service restart, package/driver installation, provider invocation, prompt assembly, privilege execution, and resource actuation remain blocked or deferred.

## Bounded collector epoch

The deterministic plan contains the current collectors from `sentientos.host_collectors` in stable order. The budget sets maximum collector count, per-collector timeout, total deadline, bounded workers, zero retries, and a serialized-result byte limit. The coordinator rejects invalid plans before requesting admission, enforces the result-size limit, and the evaluation validator checks the plan bounds. Exceptions and timeouts are represented as contained telemetry results; late timed-out results are excluded from semantic identity and the sealed epoch. The evaluation validator re-derives required failures, optional failures, and timeout IDs from the exact plan and collector results instead of trusting those diagnostic fields from the epoch.

Required collectors distinguish stale or unavailable telemetry from zero values. Optional unsupported platform collectors are recorded truthfully as unavailable rather than failed host effects.

`collect_nvidia_gpu_observation` is an optional, read-only NVML adapter included
in the default admitted observation plan. On a host with `nvidia-ml-py`
installed (`pip install -e '.[gpu-telemetry]'`) it can report device-wide
utilization, VRAM, temperature, and power, plus collector overhead. Missing
packages, APIs, or invalid samples remain unavailable; the dependency is not
installed automatically or required for startup. The adapter does not collect
per-process GPU utilization, attribute work to the model worker, alter collector
scheduling, or control the GPU.

Install `pip install -e '.[resource-governance]'` to enable the supported
read-only CPU, memory, and NVIDIA GPU telemetry providers together. The
`runtime` extra also supplies `psutil`, and `gpu-telemetry` supplies
`nvidia-ml-py` separately for deployments that select those capabilities
individually. The default CPU and memory collectors take a bounded 100 ms CPU
utilization sample and read system memory utilization when `psutil` is
available. Without it, they retain the standard-library partial observations
and report utilization as unavailable. These measurements describe host-wide
state; they are not attributed to a model process and do not themselves change
scheduling, thread counts, GPU allocation, or other host behavior.

GPU telemetry is marked complete for inference admission only when every
enumerated NVIDIA adapter has both utilization and VRAM utilization samples.
NVML retains the enumerated adapter count even when a device handle cannot be
opened, so a partial multi-adapter observation cannot appear complete because
another adapter returned valid samples. Duplicate or missing adapter indices
also fail completeness for both supported NVIDIA providers. Any valid
per-device samples remain available to the pressure snapshot even when the
completeness check fails.

## Validation, redaction, and identity

Runtime validation checks collector IDs, statuses, serialized size, finite numbers, telemetry-only fields, false-effect fields, nested content, pressure reports, policy decisions, and proposal receipts. Durable artifacts redact hardware addresses, paths, usernames, command lines, environment/credential-looking values, tracebacks, PIDs, and arbitrary file content. Semantic identity ignores timestamps, durations, worker order, roots, PIDs, and artifact locations while binding collector semantics, snapshot posture, pressure labels, policy decision, and receipt IDs.

Pressure thresholds are validated before classification: percentage thresholds must be finite non-boolean numbers in the 0–100 range, thermal thresholds must be finite non-boolean numbers in the supported −100–150 °C range, and an optional network threshold must be finite, non-boolean, and nonnegative. Invalid thresholds fail closed instead of producing pressure labels or proposal receipts.

The direct telemetry snapshot builder treats a single string health or sensor
label as one label rather than iterating its characters. Label collections
must contain nonempty strings; malformed collections are rejected before
classification.

Directly supplied sensor readings and resource counters receive finite/range
checks before classification; malformed measurements produce
`telemetry_incomplete` and are excluded from pressure comparisons. If a network
threshold is selected, both receive and transmit samples must be present before
the report can be nominal.

## Artifacts, World-State, and dashboard

Each admitted cycle atomically persists plan, admission reference, normalized collector results, epoch, resource snapshot, pressure report, policy decision, proposal receipts, compact summary, and deterministic Markdown below the injected external runtime-state root. `sentientosd` passes the exact in-memory evaluation from the maintenance tick into the terminal World-State Board build, so dashboard and board rendering never rerun collectors. The dashboard exposes an authenticated read-only `/api/world-state/host-resource` projection with admission, freshness/status counts, unavailable/invalid collectors, pressure labels, policy posture, proposal receipt IDs, and explicit no-effect posture.
