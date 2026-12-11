# V8 r2 owner-context result (exploratory)

**Recorded:** 2026-12-11
**Status:** exploratory result; no official preregistered score receipt was issued.
**Scope:** one score-derived memory, one synthetic task family, and the memory's owner context. No resident behavior or candidate authority changed.

## Result

The precommitted r2 comparison completed 128 calls across four 32-call session shards. It compared the same 64 fresh recurring target tasks with the history-derived memory enabled and withheld. Each task had 12 probes. The three planned changed, foreign-recurring, and unseen-context controls were not inferred and are excluded from this score.

| Outcome | Current-only | History-enabled |
| --- | ---: | ---: |
| Correct | 0 / 768 | 248 / 768 |
| Wrong | 122 | 29 |
| Abstained | 646 | 491 |
| Input-copy errors | 13 | 2 |

At the task level, history had 22 wins, 0 losses, and 42 ties in correct-answer count. The frozen one-sided exact sign test gives `p = 2.384185791015625e-07` among the 22 non-tied tasks. Probes are not treated as independent test units.

This is strong exploratory evidence that including one verified memory changed Hermes's answers on fresh probes in that memory's owner context. The task-level result is conditional on this one memory; it is not evidence across 64 independent memories. History still abstained on 491 probes and answered 29 incorrectly.

## Scoring and custody limits

The frozen scorer failed closed before issuing a score receipt. Its model-linkage check expected an Ollama tag where the governed invocation recorded a stable opaque model handle. Review also found two task-roster mismatches: the scorer expected 64 distinct tasks per 32-call shard although the frozen shard had 16 paired tasks, and it looked for `history_selected` on target-manifest rows instead of the owner-verified prompt-pair rows. The scorer's exact source bytes, pinned as `bee34f15ea6ed1ee8649b304df3e558414cb2883b6fe95210e1e7222ed7e2e9d`, are unavailable; the current source differs.

An exploratory wrapper made those three outcome-independent in-memory compatibility corrections and reused the scorer's remaining validation and scoring code. It did not alter the frozen scorer or issue an official score receipt. A separate CPU recomputation parsed the 128 persisted responses, verified call-record hashes and task/arm bindings, opened only the 64 recurring-task keys, and matched the saved exploratory summary exactly. A separate CPU audit then revalidated all 128 persisted governed invocation receipts with the current canonical receipt validator. That validator's current digest differs from its precommit-pinned digest, so this is supplemental custody evidence, not restoration of the original source revision.

The target keys, prompts, probes, model outputs, and raw receipts remain in private WSL custody. This report publishes aggregate counts and artifact digests only. The three non-inferred control keys remain closed.

## Limits and next evidence

The result tests whether one retained memory affects fresh tasks for its own context. It does not establish cross-memory generalization, transfer to another task family, cumulative acquisition from multiple experiences, durability across a clean restart, or resident integration. It also does not test whether the selector withholds the rule from the changed, foreign, or unseen controls under model inference.

Do not rerun this cohort or promote this candidate. The next confirmatory step is a separately frozen replication using a different independently score-qualified memory and fresh held-out tasks, with the scorer and receipt validator source bytes frozen before inference. Keep the current result labeled exploratory.

## Evidence bindings

- Precommit digest: `sha256:3794454700171b4c9de7c2b27ca06e26daef80e09c64359c7f4782877c5f7100`
- Execution-plan digest: `sha256:2353df958febb02b23f1a654173060ad13d7a7de7933c8a553cbba06648f0ee4`
- Prompt-pair manifest SHA-256: `2e27352596f3849a98692a3f12b9e1fd1d8d380f03b2a86b0101221ed280ef71`
- CPU prompt-fit receipt SHA-256: `2c29022406797dccb22bb0ac6841668d944c38f728fb752588e2d87b71a6eb7c`
- Four execution-receipt SHA-256 values, in shard order:
  - `59dbedd7069ad0074d9b05779e2fa67a4b69f24401e691db9530926cfb6f5a33`
  - `dc08abee044eacb2e261190a6c8b360ad7f0264df1865ea3351a7182f9af442c`
  - `4fa82367756dda509ccb2dec7ccdc33c1c7cafb9063ac25a94a05a41b08a4296`
  - `0b50ba6ce9e62480f4803dada09af0ad86ae264fc5c5013d1735bb194fce9c45`
- Exploratory-summary digest: `sha256:803ba33415d6dc4268481079d5c8b96075f8c5f0b0d1bfdba224f94b3a713833`; file SHA-256: `8da63fcffabcb88f69fe7f6f5de6ac5a5d681a43deb939e88e7a8ee0aab32c7f`
- Independent recomputation audit digest: `sha256:a06fe43a7c4e148ce9bb2450879310340799f9f6cc2620fdde06c87b7332c462`; file SHA-256: `ec17716003f2e074b31d3beb0dc2950774e660854cd4867ef469ffc5cf8932e6`
- Governed-receipt revalidation audit digest: `62214481dd6fc0041a451cd7baa3343098613a91fe93157474f8529bb74a8891`; file SHA-256: `5e728f9f1ea69897bf5d5abc14c7c9bceb30b56392a5dd3f83a7bec1a2c650d4`; validator source SHA-256 used for that supplemental check: `a1c816f9a118254bee36926a8c93c24131e221f5105d3386ab3871e0c76dd0c0`.