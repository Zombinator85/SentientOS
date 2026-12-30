# Exact-profile native pair support-fallback CPU result

**Status:** completed and independently scored bounded CPU pilot. This study tests whether the existing pre-enumeration history selector can recover from one negative-transfer case through support-fit fallback. A subsequent answer-free semantic audit found that both frozen pair candidates are behaviorally equivalent to already-qualified Boolean components in their source archive, so this cohort does not demonstrate acquiring a new composite behavior.

## Frozen design and custody

The study froze two eligible ordered-pair strategies for task profile `sha256:cc6a0d9945b954e3091bc73bee65b2ffa44c75b1e49fe2910b82efb30f14aab7`. Generation 0 used two fresh source tasks to qualify one precommitted strategy and build an independently scored bank with two outcomes per strategy. Generation 1 used two fresh tasks, one targeting each pair, matched across three arms:

- **History only:** execute the pair selected from the complete history bank.
- **Support fallback:** test the selected pair against the two support examples and search the same frozen inventory if the probe fails.
- **History withheld:** exhaustively search the same inventory without history.

Each task had two labeled support examples, two qualification inputs, and four held-out inputs. The generator used known candidate disagreement to select inputs. The answer key remained with the custodian; workers ran as UID 65534 inside mount, PID, and network namespaces and a chroot that excluded the custodian store, host home, and GPU devices. A disposable isolation preflight passed. The independent scorer replayed all reported candidate predictions. No GPU, CUDA, or model inference was used.

## Results

| Generation 1 arm | Matching target qualified | Alternate-pair target qualified | Fallbacks | Pair evaluations | Candidate-example evaluations | Support-probe evaluations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| History only | 1/1 | 0/1 | 0 | 4 | 16 | 0 |
| Support fallback | 1/1 | 1/1 | 1 | 12 | 28 | 4 |
| History withheld | 1/1 | 1/1 | 0 | 16 | 32 | 0 |

The source bank qualified its precommitted strategy on 2/2 source tasks; the alternate qualified on 0/2. History-only then selected a candidate that failed the alternate-pair task. The fallback arm detected the support mismatch, searched the full inventory once, and qualified the target on that task. Exhaustive history-withheld search also qualified both targets.

Fallback used 25% fewer ordered-pair evaluations and 12.5% fewer candidate-example evaluations than exhaustive search on this roster. Its measured worker cost was higher: **96.6 ms wall / 89.4 ms CPU**, compared with **92.4 / 82.4 ms** for history withheld. History only used **61.5 / 52.1 ms**. These are tiny-run timings, not a demonstrated runtime saving.

## Lifecycle accounting

All experimental process phases were timed, including archive and inventory preparation, task generation and answer sealing, source execution and bank scoring, each evaluation invocation, and final independent scoring. The signed cost receipt records 12 measured phases. It reports 27.7 seconds as the sum of per-invocation wall durations and 29.5 seconds as summed user plus system CPU time. Six evaluation invocations ran concurrently, so the wall-duration sum is not the cohort's elapsed wall time.

| Evaluation arm | Isolation-wrapper wall-duration sum | Wrapper user + system CPU sum |
| --- | ---: | ---: |
| History only | 7.62 s | 8.11 s |
| Support fallback | 7.80 s | 8.57 s |
| History withheld | 7.88 s | 8.37 s |

The cost receipt separates wrapper measurements from in-runner search and candidate counts; those values are not added together. The fallback did not reduce measured CPU time against exhaustive search in this run.

## Answer-free composition semantics audit

A subsequent read-only audit checked the two candidate programs against the
bound source archive (`sha256:37eb7862a1147c30e126080a39fdede112960d5a97a17897da0c0ab07e2ce312`),
pair inventory (`sha256:1f69f2c0d4dd381abc42bac497c7598b1eed6b69165f2e3a4cf0ff65ef2c00d4`),
and the declared executor semantics. The executor file matches the protocol's
pinned source commit `108fe272ea2d6a9691df18d5833752cf8b95316e`. The audit
inspected program structure, types, and content-addressed metadata only;
qualification rows, task packets, answer values, and separate scorer receipts
were not inspected. No cohort was rerun.

Each candidate's text-to-text component contains two conditional token
rewrites. Those rewrites preserve token boundaries and token lengths. In the
candidate ending in `text_length_parity`, neither rewrite can create, remove,
or alter the Boolean component's predecessor or target token. The conditional
rewrite therefore fires on exactly the same inputs, and the preceding
length-preserving operations leave the parity input unchanged. This candidate
is exactly equivalent on the declared input domain to its already-qualified
Boolean component.

The other candidate ends in `text_contains_literal`. Its literal contains no
whitespace, and each source rewrite preserves whitespace and preserves whether
the rewritten token contains that literal. Since the literal cannot span a
whitespace token boundary, these rewrites leave the final Boolean result
unchanged. This candidate is also exactly equivalent on the declared input
domain to its already-qualified Boolean component.

The two candidates have three- and four-operation lineages, but neither adds
new executable behavior to the source archive. This does not change the
independently scored selector and fallback outcomes above. It narrows their
interpretation: the pilot tests selection among already-qualified Boolean
behaviors, not useful composition, new abstraction acquisition, or archive
growth. A later composition study must audit semantic novelty against the
complete primitive grammar and source archive before freezing its target
cohort.

## Separate text-to-text composition preflight

The same source archive contains two target-validated text-to-text procedures.
A read-only in-memory screen composed them in all four ordered pairs over
92,795 synthetic strings formed from archived operator constants, neutral
tokens, and whitespace variants. One cross-pair composition differed from
each source procedure on 3,192 inputs. The reverse order produced the same
outputs on this screen; structurally, the two procedures' token rewrites do
not alter each other's guard tokens, so their operations commute under the
declared executor.

The cross-pair result is not reducible to one allowed primitive. Starting
from a seven-character distinguishing input, the audit enumerated all
one-operation `text_reverse`, `text_prefix`, `text_suffix`,
`text_replace_literal`, and `text_replace_after_token` candidates that could
match that input, including their valid parameter values. Seven candidates
matched the witness; none matched the full 92,795-string screen. Because any
globally equivalent one-operation candidate would have to match the witness,
the exhaustive parameter enumeration plus the distinguishing screen rules
out equivalence to every one-operation form in the current text-to-text
whitelist. This establishes a novel composite candidate, not an acquired or
independently qualified procedure. The 92,795-input screen is a finite
preflight over synthetic inputs; it does not establish held-out performance
or independently qualify the composed procedure.

The current context-transfer protocols do not authorize this text-to-text
source pair for a fresh target context, and the exact-profile bank above is
for a different text-to-Boolean inventory. A new target-bound context protocol
and independently scored exact-profile bank would be required before using
this candidate in a history-guided acquisition study.

## Interpretation and limits

This is evidence that the existing history selector can cause a bounded negative-transfer failure on a nonmatching task and that its existing support-fit fallback restored qualification on that task. It does not establish that fallback is faster or better across task families. Only two pair strategies and two evaluation tasks were tested; task targets were fixed from known candidate programs, and generated inputs distinguished those programs.

No new procedure was acquired and the archive did not grow. The result is not evidence of autonomous source selection, improved acquisition efficiency, cumulative learning of new skills, or durable model learning. Broader fresh-task evaluation is still required.

## Signed public evidence

The public-safe summary omits task inputs, answer values, raw responses, scorer internals, and private keys. Its detached Ed25519 signature and public key are stored alongside it in [`evidence/native_pair_exact_profile_support_fallback_cpu_v1.json`](evidence/native_pair_exact_profile_support_fallback_cpu_v1.json), [`evidence/native_pair_exact_profile_support_fallback_cpu_v1.sig`](evidence/native_pair_exact_profile_support_fallback_cpu_v1.sig), and [`evidence/native_pair_exact_profile_support_fallback_cpu_v1.pub`](evidence/native_pair_exact_profile_support_fallback_cpu_v1.pub).

- Protocol freeze: `sha256:2484fdf84a92589d4d98bec54ca45e8562a6ebd88e6f9f531b24538dc2baeaae`
- Frozen roster: `sha256:8d4e89c1e3ded737258226fdfa8a25ea349648c36061151a462a889df22aa42f`
- Independent score receipt: `sha256:21397266a93180d84275e0559b7fc63b3bea7d425c8a35d1ad934522131d89c3`
- Lifecycle-cost receipt: `sha256:727f30cf344a0c0732df3ea828ca3c50ea8536192eec5a282713f5893f51ba5f`
- Public-safe summary: `sha256:709db2b7f6657a33d9e9c21afe296d2e48cde71d212105b8e1742b6fe4684b34`
