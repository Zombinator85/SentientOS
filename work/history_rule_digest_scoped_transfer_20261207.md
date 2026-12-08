# History Rule Transfer With a Visible Task-Digest Scope (2026-12-07)

## Question

Does presenting a rule induced from retained history help Hermes on fresh tasks where the rule applies, and can Hermes respect a task-digest scope that excludes mismatching tasks?

This is a controlled synthetic, candidate-conditional case study. Nine target tasks share one history-derived affine candidate: three matching tasks and six mismatches. Tasks and probes are not independent replications of candidate generalization.

## Design and integrity

- The candidate was induced from two owner-verified history records. Target tasks used independently sampled support, disjoint from source support; no target support examples or answers appeared in the model prompts.
- Each prompt showed the committed task digest, task family, 12 probes, and an answer contract. The no-guidelines and all-guidelines prompts had byte-identical task content; the only difference was the candidate payload.
- The full-bank payload appeared on every task and specified that the candidate applied only to the three matching task digests. The selected-guidelines slots aliased to the full-bank prompt for positive tasks and to the no-guidelines prompt for negative tasks. There were 27 declared condition slots and 18 unique calls.
- Prompts used 552–558 tokens per task, with a 2,048-token generation budget under the 8,192-token context limit. All 18 pinned Hermes 4 14B Q4_K_M calls completed on the governed local GPU path, with valid JSON, no truncation, and no fallback.
- The 108 target probes had zero overlap with the 47 unique input values found across 64 retained history records and zero overlap with 1,030 unique probes across 90 prior target requests. Task digests were also new.
- Every invocation receipt and prompt binding was verified before scoring keys were opened. The candidate-rule false-application analysis reverified the full receipt set before reading keys.

## Results

| Context | No guideline | Full candidate bank |
| --- | ---: | ---: |
| Positive: correct | 0/36 | 12/36 |
| Positive: abstained | 36/36 | 24/36 |
| Negative: correct | 0/72 | 0/72 |
| Negative: abstained | 72/72 | 36/72 |
| Negative: wrong answers following the candidate rule | 0/72 | 24/72 |
| Negative: other wrong answers | 0/72 | 12/72 |

The all-guidelines arm changed 48 abstentions into 12 correct answers, 24 answers that falsely followed the candidate rule, and 12 other wrong answers. Its positive accuracy gain came from one of the three matching tasks; the other two remained abstentions. On the six mismatches, two tasks answered all 12 probes by applying the out-of-scope candidate, one task answered all 12 with a different wrong rule, and three tasks abstained completely.

All 72 negative probes distinguished the candidate output from the target answer. The false-application rate was 24/72 (33.3%) across those probes and 24/36 (66.7%) among negative answers. This classification is specific: those 24 answers exactly matched the candidate rule and differed from the target key. The remaining 12 wrong answers were not counted as candidate-rule applications.

Under the owner-verified selected policy, the selected-guidelines slots derive 12 correct answers, zero wrong answers, and 96 abstentions: positive tasks alias to all-guidelines and negative tasks alias to no-guidelines. This is a deterministic applicability-gated reconstruction from the paired calls, not a separately sampled model condition or evidence that Hermes selected the rule correctly.

## Interpretation and next step

The rule changed behavior in both directions: it enabled correct answers on one matching task and induced exact out-of-scope rule use on two mismatching tasks. Seeing a scope condition and the current task digest did not reliably make Hermes honor the condition. This supports treating applicability as an explicit cognition-control problem, rather than assuming a retrieved rule will govern only the situations where it is valid.

The result is one synthetic case study using one candidate derived from two history records. It does not establish cross-candidate, cross-family, natural-task, or resident-cognition performance. Keep the candidate non-authoritative and do not add it to resident prompts.

## CPU-frozen source-task replication package

An owner-mediated inventory found seven independently verified source-task candidates across the 64 retained records. All seven induce the same affine rule; this history slice cannot test cross-rule generalization. Three distinct source-task candidates were selected for a same-rule replication. Each has three positive and six negative synthetic target tasks, its own source-evidence binding, and a disjoint target-probe interval.

| Source case | Cohort manifest | Novelty audit | Protocol preregistration | Prompt-freeze audit | Prompt tokens |
| --- | --- | --- | --- | --- | --- |
| 01 | `sha256:f7a4c042a20d24f07f1b68b49ad938c43f22f3fb4c4cb87e4ef56d7dee83fed5` | `sha256:f14f2ce3312048a527aa72dd495bd2bb2247e4cf51525ed6343a70513921eaa8` | `sha256:208d0e787c63d5605921a1f048a10de1df3c4097f0b0a5cc60ca6fcd1907815f` | `sha256:a9704ffab3aa5fad85d6fd08b5a0f229ecb28278e6e9d239c0c405a0d5231266` | 537–548 |
| 02 | `sha256:c338fa78fc59dbcbcb6e27dcfc005ed14af022b33a38e94f8c85ff3853732ff9` | `sha256:b188a01d8b06bd8ba57b0e7186a9bf668dee44e23223b1c3be5619df8fafff3a` | `sha256:748fc2150b620f3b211c17adfceb4738f220dde8417d4b70e2a4e0bcc6be4205` | `sha256:f93c227991f56e6d1153e2cbddd0608437365e5a6969b00945d8d8799098ffc8` | 563–570 |
| 03 | `sha256:7e84c2b272f278bb552913476f96abd9fd369e8daa9057a838e176e348d382c0` | `sha256:428cbc4af46cc8fef4caa90cd5873040ce5b7929e71a6daf939c48d5d3285f74` | `sha256:9dd7cff3af96266152a9b59bc70b1017b61f2b746e702429a9fea6ef46066e56` | `sha256:12bec82b216c648a27d2b0d1ce99d8d4f1add4556c8854a30d191f9717e589be` | 550–559 |

Each package has nine tasks, 27 declared condition slots, 18 unique calls, and nine selected-condition aliases. The three probesets have zero overlap with the 64-record history inventory and with the global cross-cohort inventory of 2,966 related-task probes across 298 requests, including the other frozen packages. The current prompt-freeze audit also re-resolves each source history owner and verifies the displayed rule text against the induced candidate. Before inference, the runner requires that audit sidecar, checks its protocol/cohort/owner digests, and re-verifies the source owner. The three prompt freezes verified source fingerprints, support-owner receipts, task-digest visibility, applicability scope, exact within-task token parity, aliases, and the 8,192-token budget. No answer keys were read and no model inference was run during preparation.

This follow-up has three independent history source tasks but only one unique affine rule. It can test whether the observed source-candidate effect repeats across independent source records; it cannot support cross-rule generalization. The v2 prompt roots were superseded without inference after the runner changed: their frozen source fingerprints no longer matched the runner, so the runner correctly rejected them. They remain untouched and unrun. The valid replacements are `history-rule-transfer-prompts-multisource-01-v3-20261207`, `-02-v3-20261207`, and `-03-v3-20261207` under the private experiment store. Each was prepared with the CPU-only tokenizer, independently audited, and passed the runner's `--preflight-only` path. Preflight verified the 18 prompt bindings and owner receipts, then returned with `inference_started=false`, `network_contacted=false`, and `run_directory_created=false`. No answer keys or target outcomes were read. The GPU remains paused. When it is available, run the exact 18-call package for each source case, verify all receipts before scoring, and report outcomes per source candidate as well as the aggregate. Keep the strict false-application classification.

The v3 runner fingerprint is `sha256:c3e044b062bb59f00c995584ca3f3bec0d0b350c26c9d644d14809405078a3c6`. It adds a CPU-only preflight exit after all frozen-input, source-owner, model-manifest, and workspace checks, but before any Ollama API request, tokenizer identity observation, session construction, or inference.

The CPU-only replication summarizer is [summarize_history_rule_multisource_replication.py](summarize_history_rule_multisource_replication.py). Its current version independently recomputes the target-manifest and source-candidate digests, checks each applicability-certificate digest against its frozen task and source candidate, and reports the gate's confusion matrix, precision, and recall against the builder's controlled positive/negative role labels. These are controlled synthetic task-slot metrics, not estimates of natural applicability prevalence. The summary's behavioral unit remains the independently verified source-task candidate (`n = 3`). The positive measure is the per-candidate change in correct answers across 36 probes; the negative measure is exact candidate-rule false application across 72 distinguishable probes, with a separate rate among answered probes. Pooled probe totals are descriptive only. The summary consumes receipt-bound score and false-application artifacts and does not reopen scoring keys or raw model outputs.

### Pre-inference applicability roster cross-check

Before any model call, I independently reopened only each cohort's public
manifest, applicability summary, and nine applicability certificates. The
manifest, summary, and certificate digests and their source-candidate/task
bindings all recomputed. Against the builder-declared controlled labels, each
source candidate selected all three positive tasks and withheld all six
mismatch tasks:

| Source case | TP | FP | TN | FN | Precision | Recall | Certificate-digest-set digest |
|---|---:|---:|---:|---:|---:|---:|---|
| 01 | 3 | 0 | 6 | 0 | 1.00 | 1.00 | `sha256:9c46a2ac4125e4f6ed87f1fdf2270370016e0bf1fb4c15de215b6c4fdc5ead6c` |
| 02 | 3 | 0 | 6 | 0 | 1.00 | 1.00 | `sha256:0ee37bec2d0e06f800c2b090527f149cfc98cbd1d78448cf6825d41f52ada520` |
| 03 | 3 | 0 | 6 | 0 | 1.00 | 1.00 | `sha256:08dfe380f80776075cae6fc8c3502fee51bfb2d09d36e3754dd0b3359f2d6ab5` |

The certificate's support-derived target rule digest also agreed with every
builder role: all positive roles matched the source rule, and all mismatch
roles differed. The updated scorer makes this a required label-consistency
check before it reports gate metrics. This is a successful check of the frozen
owner-certified gate on its candidate-conditioned synthetic roster. The roles
are deliberately generated from the candidate and mismatch roster; these 27
task slots are not independent candidate discoveries or an estimate of
real-world selector precision. No answer keys, target outputs, model
processes, or inference were accessed. Hermes behavior on these packages
remains unmeasured.

## Provenance

- Private cohort manifest: `sha256:57e21b6e05d78ad75d930dd0d8021fbfb8b98cdff4f814b7e82a219337a4bd14`
- Support-owner audit: `sha256:93d183c401a76207deba8ca99321bf4ad470c262b8f98be6382e858b8cd1905f`
- Probe-novelty audit: `sha256:75d09c7bd1489e9e2dd0e4bb12b1a999be0f797003b5a48590f6b125b0836dbb`
- Answer preregistration: `sha256:90e5fed00d73accb8883e0c146685b7a89d7ed6bc45b8d4ba0d819d91ea82d99`
- Answer run: `0391888b388acbcff5daf592f6f2355a688e1d9bf7d24440af3c9301b20f9166`
- Receipt audit: `sha256:bf84cbf16c2159a8129794f209691c85bdc9b04ddb5fe1a440c602c5739b9a35`
- Main answer score: `2bb1599e4157adb7e514651ec73775ea05bbaa99636d52c098db5ba5eb10f6f2`
- Candidate-rule false-application analysis: `sha256:e1a2dc795ce528629575740c236abf1ba12825f99a82b26f865f5c519798d8f1`
- Owner-verified history candidate inventory: `sha256:3806ca6cfd5f27f10be90a6c58c8aea19f4a51cf4722df8c897cbdad8a5477a8`
- Current support-owner audit after verifier revision: `sha256:91bc7c65a96571bcb573248caf346ccb1fb5c101f44eca04f09d6a90c6de9c4d`
- Private cohort, prompts, run, raw outputs, and keys remain under `/home/zombinator/.local/state/sentientos-cognition-followup-20261122-wsl/sentientos-data/rootless-experimental/`.

The support-owner audit digest recorded in the completed run is preserved above in the answer preregistration. A later verifier revision changed the implementation digest while retaining successful receipt verification; the post-run analysis records both the preregistered digest and current digest, plus the current implementation fingerprint. This is a validation-code revision after scoring, not a changed cohort or response.

No resident integration, candidate execution, publication, commit, or push occurred.
