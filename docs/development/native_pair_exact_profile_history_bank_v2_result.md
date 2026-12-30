# Exact-profile ordered-pair history bank: bounded CPU result

**Status:** completed, signed two-pair bank and matched selector pilot. This closes exact-profile history coverage for the two frozen pair revisions below. It does not establish general transfer, negative-transfer protection, full lifecycle savings, or durable learning.

## Question and scope

The profile-scheduled source-preparation path binds `double-conditional-modulo3` to task-profile digest `sha256:cc6a0d9945b954e3091bc73bee65b2ffa44c75b1e49fe2910b82efb30f14aab7`. Earlier saved banks did not bind scored ordered-pair outcomes to that exact profile and pair inventory.

This CPU-only pilot froze a two-strategy ordered-pair inventory with that exact profile and two cross-context transfer bindings. It used four previously qualified source procedures from the verified text-to-text and text-to-Boolean archives. The archive and pair inventory stayed fixed between source scoring and evaluation.

Before task generation, the protocol fixed one non-default strategy as the target. The custodian generated inputs by executing the two known candidates and retained expected outputs privately. The runner received two labeled support examples and unlabeled qualification and held-out inputs. The same two fresh evaluation packets went to history-on and history-withheld.

The worker ran under UID 65534 with capabilities cleared, in mount, PID, and network namespaces and a chroot that excluded the custodian store, home tree, and GPU paths. A separate custodian scorer held the answer key, independently replayed every reported candidate prediction, scored qualification and held-out results, and signed the history bundle and public summary. No GPU, CUDA, or model inference was used.

## Results

| Stage | History condition | Qualified target | Alternate qualified | Ordered-pair evaluations | Candidate-example evaluations |
| --- | --- | ---: | ---: | ---: | ---: |
| Source bank, 2 tasks | Exhaustive, no history | 2/2 | 0/2 | 16 total | 32 total |
| Fresh evaluation, 2 matched tasks | History-on | 2/2 | Not evaluated | 4 total | 16 total |
| Fresh evaluation, 2 matched tasks | History-withheld | 2/2 in exhaustive set | 0/2 | 16 total | 32 total |

Each task had two support examples, two qualification inputs, and four held-out inputs. The source bank contains two independently scored observations for each of the two pair revisions. Those outcomes caused history-on to select the precommitted target away from the frozen default on both evaluation tasks.

The history-on arm used two ordered-pair evaluations and one candidate per task. The withheld arm used eight pair evaluations and both candidates per task. That is a 75% reduction in pair evaluations and a 50% reduction in candidate-example evaluations for this tiny selector stage. The exhaustive arm still contained the same correct candidate, so this pilot found no accuracy advantage.

Measured runner-process time for the two evaluation tasks was 33.7 ms wall and 27.8 ms CPU with history, versus 46.6 ms wall and 41.2 ms CPU with history withheld. These process timers exclude task generation, worker setup and launch, independent scoring, and original bank creation. Full lifecycle cost is unavailable.

## Interpretation and limits

This result supersedes the earlier source-coverage finding only for the exact two-pair inventory and profile bound here. It does not cover other ordered pairs or authorize relabeling prior banks for this profile.

The target schedule and candidate functions were known to the custodian before tasks were generated, and the task generator retained inputs where the candidates disagreed. The study therefore validates the signed bank and selector wiring under a deliberately controlled target schedule. It is not autonomous source selection or a broad transfer test. Both evaluation tasks targeted the history-selected pair, so negative transfer and support-fit fallback were not evaluated. No new procedure was acquired and the archive did not grow.

The next native comparison should use the existing support-fit fallback on fresh tasks that include both the history-matching and nonmatching pair. It should count the selected-pair support probe and any exhaustive fallback, measure task-generation and bank-creation costs, and retain the same independent qualification and held-out gates.

## Public evidence bindings

- Protocol freeze: `sha256:80d7e9d80e180c78c0c5db0e72dbb02e1784d5b5c1f5332ef6ebe89a6408ae3b`
- Roster: `sha256:37d06cc8799e44b069a4f2500fe06e468073161569905f274937d0b2ad1b8504`
- Procedure archive: `sha256:a30b3fb6fbcfa0a420c1d637fcc877ff5c99dd7491e73b3a2a73f62a923cbf91`
- Pair inventory: `sha256:d91854f369650cda97458eb9e0cc2c58f56b9435070a5b3d93cd222a3fd24e0a`
- Source score receipt: `sha256:87683c74729dce4f2ec64751eb099ffd01b002e856db7cfe3ecf671844c2df0c`
- Final score receipt: `sha256:7550c702a20d706dd5caa596a7410a8f843e0865b2b738714ec6614c2b8e7f0f`
- Custody audit: `sha256:7d14e8c53c6519d3448bc279153988c4a21f31ba248bdbbef2e1348bcf96bdad`
- Signed public summary: `sha256:2efdf11cd98ecaf9600a59eaf9bb0d9d84224aa378eab2149c6690eb3a46331a`

The public summary, detached Ed25519 signature, and public key are in [`evidence/native_pair_exact_profile_history_bank_v2.json`](evidence/native_pair_exact_profile_history_bank_v2.json), [`evidence/native_pair_exact_profile_history_bank_v2.sig`](evidence/native_pair_exact_profile_history_bank_v2.sig), and [`evidence/native_pair_exact_profile_history_bank_v2.pub`](evidence/native_pair_exact_profile_history_bank_v2.pub). Task inputs, answer values, raw runner responses, scorer receipts, and private keys remain outside the repository.
