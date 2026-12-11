# V8 context-bound history r9 result

Date: 2026-12-11

## Question and design

This frozen synthetic evaluation asked whether presenting one retained rule changes Hermes's answers on fresh probes, compared with a current-only prompt. The cohort contains 64 task blocks, each with 12 fresh probes per condition (768 probe answers per condition; 1,536 total). The same model and response contract were used in both conditions. There were 128 calls in four sequential 32-call shards. Three prepared control tasks were not inferred or scored.

The result concerns prompt-conditioned use of history within one synthetic task family and one owner context. It is not a cross-memory or natural-task evaluation.

## Results

- History-enabled condition: 497/768 correct (64.7%), 216 abstentions, 552 answered, and 55 wrong answers. The 55 wrong answers comprise 24 input copies and 31 other errors.
- Current-only condition: 0/768 correct, 756 abstentions, and 12 answers; all 12 answers were wrong, and none copied its input.
- At the task-block level, history won on 44 of 64 blocks, lost on 0, and tied on 20. The preregistered one-sided exact sign test gives p = 5.684341886080802e-14 at alpha = 0.025. The unit is the task block; this does not support inference across candidate rules or memory populations.
- All 64 history-enabled outputs stated the correct inferred relation. However, 20 blocks still had zero correct probe answers. The other blocks had 12/12 correct on 34 blocks, 11/12 on 5, 9/12 on 3, 5/12 on 1, and 2/12 on 1.
- Input-copy errors occurred on two task blocks. Correctly stating the inferred relation therefore did not guarantee applying it to the probes.

## Interpretation and limits

In this cohort, providing the retained rule substantially changed answers and improved probe accuracy over the current-only condition. The result also shows a marked application gap: the model sometimes reported the correct relation but failed to use it consistently on the associated probes.

This does not establish that SentientOS resident cognition retrieved or retained the rule, that the effect survives restart, transfers across memories or task families, improves natural tasks, or constitutes cumulative learning. The tested rule was supplied in the prompt. The cognition goal remains open.

## Execution and custody

The pinned model was `hf.co/bartowski/NousResearch_Hermes-4-14B-GGUF:Q4_K_M`, run with Ollama 0.40.21 and 40 GPU layers. The frozen response contract v3 parsed all 128 responses. The scorer validated all 128 persisted invocation receipts before opening the 64 scoring keys. Four sequential shards each completed 32/32 planned calls without retry. No target prompts, raw answers, or keys are included here; those remain in private WSL custody.

The scored record reports `candidate_authority=false`, `resident_integration=false`, and `cross_memory_generalization_claimed=false`.

## Provenance

- Frozen r9 plan preflight receipt semantic digest: `sha256:4741b11ff7a3f77be717f4ea80a2573abacb30acfc8dc7e0ed7a61b899e06726`
- Target cohort manifest: `sha256:6c89c6ddf1cf133b1c44fee6be302463e68363476ab6a1b6457db4b190bd8760`
- Prompt-pair manifest: `sha256:ff821e0f7532f54b072995c5151e84e7ffc001340c4c11d89d394074a5ff71d0`
- Prompt-fit record: `sha256:8d729cdd7c3df3305e7de96f32e3d43c20730eda1cc532f693d63b9b4e48bc82`
- Execution plan: `sha256:30125a08383bda723f7749082f01c04f81fcb677ededd5c025b032fffbce3f48`
- Precommit digest: `fec0ec1c81fdfc50a4b7cfee990d1d521ef1a93fb781f484a4c5836d999838f2`
- Score receipt semantic digest: `sha256:5bcbdd75a1bfd227aea5c4f89edda57d826486778a0293bef6049e35b1fde478`
- Score receipt raw-file SHA-256: `94bcc3e753f619e5d3d9f29fb5459b1e4784a71b838f4487e1b0ca15203111c2`
- Shard execution receipt semantic digests:
  - `ee70b0d0ecb97b126a5dead4cab4ed2b7632194258c2faab634bb5b6c794b1e5`
  - `a0ee7890106017c9d323cdd3625b5df0a2949498fac80e893dd22b26f7445c40`
  - `95fa66fd30ab5d861772596d3583527f6879a515e1fe1981a32c58c486041175`
  - `035b7e93d05230b8c1702be54143dc7261c6536a6fc900a7cf3c45c1b158272b`

## Follow-up

A successor experiment intended to test executable transfer must bind the exact raw score-file SHA-256 in its precommit and verify that anchor before generating any held-out target. This report does not claim that the current successor issuer enforces that ordering.
