# Native ordered-pair selector preflight for the e888 target profile

## Result

A bounded CPU preflight confirmed exact eligible ordered-pair history coverage for the e888 target inventory.

The target inventory contains four ordered-pair strategy revisions. A previously scored bank from a distinct history profile has two independently recorded outcomes for each of those same four revisions, with the same source archive. The selector accepted those records for the target profile and made a pre-enumeration choice.

With the history records available, selection scanned eight outcomes, chose one pair strategy, and searched a reduced set (two candidate results; four ordered-pair evaluations). With history withheld, the selector used its documented fallback and exhaustively searched the matched target inventory (four candidate results; nine ordered-pair evaluations). Both arms used the same archive and target inventory. Selector work was 12 units with history and zero without; inventory construction was nine units in both arms.

This demonstrates that retained outcomes can change the pre-enumeration choice for this exact target inventory. The work-unit and candidate counts describe selector/search mechanics only. They do not establish a lifecycle cost saving or better target-task performance.

## Profile boundary

A separate e888-profile source bank was generated and independently scored: eight outcome records across the same four pair revisions, two records per revision. Its signed score receipt, evidence bundle, and post-score audit verified.

That bank declares e888 for both history and evaluation profiles. The selector correctly rejects it as history for an e888 target because its same-profile guard is active. The selector preflight therefore used the earlier independently scored bank whose history profile is distinct from e888. The earlier bank's pair inventory digest differs because it was constructed for another profile, but its complete ordered-pair revision map exactly matches the e888 inventory and its source archive digest is identical.

No target task was generated, qualified, or held out in this preflight. No claim is made that the selected pair is more accurate, that acquired procedures transferred to new tasks, or that developmental learning improved.

## Evidence bindings

The signed receipts and private task materials remain in the local experiment custody. This report publishes only their digests and answer-free aggregate results.

- Target protocol: `sha256:e3bd7381a2aa66407a38b6a29621f802ab7e3c6a640538626bbc5687965e2fd2`
- Target freeze: `sha256:4256c6eb6be2800cdc0900ac6a5dea339b0afc92b853e42ac25d2bbd266e1b1c`
- Exact-profile score receipt: `sha256:716c84435f765734cddb8673d68ab9b551a1c748eb4d2306a862eecf516ef0fb`
- Exact-profile evidence bundle: `sha256:adf64f059c5d2a157ebb936633a6ca612f866a4272eb5d0ac83f8764068d0eab`
- Exact-profile post-score audit: `sha256:124743839df1535b5251d95b98b4078dc19c4d0eab2e9aadebd63a44a1b31da6`
- Disjoint-profile source protocol: `sha256:df78ce18dc65d3b87236b754a9c0295fa941ce723a8b516b2c8467707d8fcb95`
- Disjoint-profile source freeze: `sha256:a05d939b4ae0a5c8966894db40e7202b1ef8d6caa0facfe348b140040e44433c`
- Disjoint-profile score receipt: `sha256:e1385f19a3938af9ee651d41e8b38fc8611f4b7c6f12bcdec0d55ae92d2636f7`
- Disjoint-profile evidence bundle: `sha256:92e7879e8e6227955a5f83c1d9144ea94c15e343ad194cd968b712e547b6de74`
- Selector preflight: `sha256:64b6a706eec46d4d2cae2236122b3f76ed87b8640a2428e12a8f1688810935f7`

The selector preflight was run against SentientOS `d12beb14e76510a8b009b87880fedb67c2317557`. Signatures and canonical digests for the referenced score artifacts and selector receipt verified. No task inputs, answer values, private keys, runner responses, raw receipts, or machine-specific paths are included here.

## Next experiment

The prerequisite is satisfied: the target inventory has complete, profile-disjoint outcome coverage for all four eligible ordered pairs. The next trial should freeze matched history-on and history-withheld arms against that same inventory and a fresh disjoint target roster, then independently score qualification and held-out behavior. It should charge selector and fallback work, candidate search, qualification, and the full lifecycle to each arm. The selector preflight above is not a substitute for that trial.
