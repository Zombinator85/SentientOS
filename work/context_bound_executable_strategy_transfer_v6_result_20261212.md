# Context-bound strategy transfer replication V6 result — 2026-12-12

## Result

V6 replicated a strong effect of presenting the owner-verified retained lesson
on 64 fresh recurring tasks in its matching context. Each condition had 12
probes per task (768 probe answers per condition; 1,536 total). The three
prepared mismatch controls were not inferred.

| Measure | Current only | History enabled |
| --- | ---: | ---: |
| Correct | 0 / 768 | 566 / 768 |
| Wrong | 2 / 768 | 166 / 768 |
| Abstained | 766 / 768 | 36 / 768 |
| Answered | 2 / 768 | 732 / 768 |
| Wrong input copies | 2 | 49 |

At the preregistered task-block unit, history won on 53 of 64 tasks, lost on
none, and tied on 11. The one-sided exact sign test gives `p = 1.1102230246251565e-16`
(53 non-tied pairs; alpha 0.025). Probe answers are not treated as independent
units. The history-enabled arm answered 732 probes and got 566 correct (77.3%);
it also produced 166 wrong answers, including 49 input copies. Current-only
answered twice and copied the input incorrectly both times.

## Interpretation and limits

This is a successful source-custodied replication that retained history can
govern Hermes's answers on fresh, disjoint inputs in one verified recurrence
context. The effect is large, while the history-enabled arm's 166 wrong answers
show that retrieval does not ensure reliable application.

The result is conditional on one synthetic task family, one verified lesson,
one owner context, and the pinned Hermes model/runtime. It does not establish
cross-memory or cross-context transfer, natural-task improvement, cumulative
acquisition across rounds, persistence after the history is removed, or
resident integration. The three mismatch controls were generated but not
inferred. No candidate authority or production authority was granted. The
broader SentientOS cognition goal remains open.

## Scoring and custody

The frozen cohort completed 128/128 calls in four sequential 32-call sessions,
with no retries. Before scoring, all four execution receipts and their 128
persisted invocation receipts were validated. The scorer opened the recurring
task answer keys only after receipt validation. An initial call to the legacy
V8 scorer stopped before key access because it compared the governed opaque
model handle with the display tag. The source-pinned corrected scorer instead
bound the handle observed in the first invocation and required it to remain
constant across the complete cohort; it also checked the pinned active model
identity and model content digest. Its implementation hash was already in the
pre-target source manifest. The failed scorer attempt created no score output
and made no model calls.

The WSL receipt directories were mode 755, which the scorer correctly rejected.
They were changed to mode 700; the receipt files and contents were not edited.
The corrected scorer then completed successfully. A separate arithmetic
recheck reproduced the 53/0/11 task outcomes and exact sign-test probability.

### Execution chronology relative to the V7 report

The earlier V7 protocol report records V6's state when V7 was frozen:
the original V6 target pairs had been generated, but its first prompt-fit
attempt failed with `cpu_vocab_identity_worker_source_mismatch`; no model call,
target-key read, or target-output read had occurred. That report's statement
that V6 was then unscored is accurate for that checkpoint. V7 used the
separate `[510001, 540001)` range and did not reuse V6 probes.

V6 later resumed the same already-generated 67-task cohort after the fit
identity discrepancy was resolved. The V6 audit code validated the live
CPU-only tokenizer worker from the clean
`v8-transfer-cpu-fit` checkout at `8fee657e61119e08518eb9e23465dd8101aa8d75`.
The worker file in that checkout had raw SHA-256
`6cd4c142ef39f79f225fe84a50be20a746bb5d90f02a76d2259b3e33c2f1d5d2`; the
Windows-line-ending copy in the V6 source snapshot had raw SHA-256
`da91995438fbd6c023a106350cc8cb20340f200bb986bf20e20cc3fa9dc06a8c`. Their
LF-normalized contents were identical. The fit receipt binds both raw hashes,
the external checkout identity and clean state, the runtime snapshot and
lock, one CPU thread, zero GPU layers, and no inference or scoring-key access.
This was a resumed preflight for the original V6 cohort, not a new target
generation. The cohort then made its first and only 128 model calls in four
32-call sessions without retries.

After scoring, the repository's read-only privilege lint found that the
dispatcher filename requires the repository's standard privilege banner. The
published dispatcher now carries that banner and the expected docstring order;
no executable logic changed. Its exact pre-run bytes remain in the
hash-bound V6 source archive: executed SHA-256
`a5a06a31c925ef4654a7bc76b85180d59bfebfa52b8c2445fbd769ec5859fcf1`.
The published wrapper SHA-256 after this header-only cleanup is
`c3366ff376baf31587d6005a9540fb9a4c81ea8beca08dbd4aef70bfdb28cc14`.

- Model: `hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M`, Ollama
  0.40.21, 40 GPU layers.
- V6 execution-plan digest:
  `sha256:9ae1c8bf25c2b96e6a99e7819929ccdbc09c23511801af0401f3ef55d04d738d`
- Target precommit digest:
  `sha256:a6cb5887d2ef8efd2a72bae50d7c11e31c2487e19d8e170b10a8a64d50bf4390`
- V6 coordinator source archive SHA-256:
  `4e562f966b2778a6e01918a69e4cb8cd7077283981243f7ffab076c15fc8738b`
- Inner V8 target-preparation source archive SHA-256:
  `3fecc3081ec7d037abd3bae940483cee0c6b2ad5f9899787fe63ddb454d5e7c1`
- Corrected scorer source SHA-256 (also pinned in the source manifest):
  `4b7c135f0ee005410a8f47ace73b6b8a5ee41cc36f48ee28b917d664c4faa104`
- Prompt-pair manifest digest:
  `sha256:2b12e40f4739456c27fe4bf83a5f5ece882f9d4cbb9577379f9af3e6ef6ca7db`
- Prompt-fit receipt digest:
  `sha256:1853ffedec8194aa0aab2c4d150e7f23a24f7eff9931610730601ce76e3b0c89`
- Score receipt digest:
  `sha256:5c2d9ed1116d5536a83a1e224f2b14ea943fc424fcd0f7d05133b48e46493415`
- Score receipt raw-file SHA-256:
  `5e3ae7f4b1bbff8f645edf94a9a358412c3ac067afa3e6e767c040711d7bf2df`
- Shard execution receipt digests:
  - `2a719e110b2579d60d3caad9933c2aaa088cd4c362d901a96d5309786532eb96`
  - `0ff05941439cf42fb4ab81d3a2b2d811048e437f514ddb981e2bd16dfecb5798`
  - `66806ecffe8b4f2d6a5a48976a93882b4de286d2bdec7a41062309061d3769ed`
  - `b03a98036443de495c12f99b5fa3c58379204464e65f93b1f6bcfa01fb6b5353`

Private prompts, target probes, answer keys, raw answers, and full score data
remain in WSL custody. This report publishes aggregate synthetic results and
provenance only.
