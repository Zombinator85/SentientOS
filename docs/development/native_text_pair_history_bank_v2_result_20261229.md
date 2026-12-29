# Native text pair-history bank v2: bounded score result

## Scope

This report records a small CPU-only bank-building run for the native typed text-to-text composition selector. It tests whether a frozen set of four ordered pair identities can be distinguished and independently qualified under two disjoint generated task rosters. It does not test history-guided selection, subsequent acquisition, cumulative learning, or amortized value.

Three previously qualified one-operation procedures from distinct recurrence contexts were bound into one fixed source archive. Two explicit context-transfer protocols admitted four ordered pair identities. These protocols are prospective transfer hypotheses; they do not claim that the pairs had prior transfer evidence.

The two generated tasks each used two labeled support examples, two qualification inputs, and four held-out inputs. Their input rosters were disjoint. The generator selected one of the two preflight behavior classes once, then used that same class for both tasks.

## Independently scored outcomes

The custodian scorer verified eight outcome records: two observations for each of four ordered pair identities.

- Both pair identities in the selected behavior class fit support (2/2), qualified (2/2), and scored 4/4 held-out outputs on each task.
- Both pair identities in the other behavior class failed support on each task and received no qualification or held-out score.
- The two qualifying identities are behavior-equivalent within this preflight surface. The outcome does not show that the system discovered the target class from an unfamiliar task or that stored history helped choose it.

The two failed identities are valid negative outcomes for this bank. They are not evidence of negative transfer in an acquisition ablation because no history-on versus history-withheld acquisition comparison ran.

## Recorded work and process cost

The native search examined nine ordered source combinations per task and returned the four frozen pair candidates: 18 ordered-combination search units and eight candidate-task evaluations overall.

For every candidate on every task, the runner applied the candidate to two support, two qualification, and four held-out inputs. That is 32 support/qualification candidate applications and 32 held-out candidate applications across the run. The held-out applications are listed separately; the scorer only issued a held-out score after support and qualification passed.

Runner process receipts sum to 45,655,175 ns CPU time and 44,742,158 ns wall time across the two tasks. Peak resident memory was 23,773,184 bytes for the larger task. These are runner-process measurements only. They exclude task and key generation, custodian scoring and auditing, and later selector or acquisition work; they are not full lifecycle costs.

## Custody and verification

The learner runner operated in rootless user, mount, PID, and network namespaces inside a copied chroot. A disposable canary check confirmed that the runner could not see the private canary or home directory. The public task packets contained support labels and unlabeled qualification and held-out inputs; the answer key and signing key were absent from the runner tree.

The signed protocol, task roster, score receipt, and history bundle verified. The separate receipt audit verified all eight outcome records and two observations per ordered pair. No model inference, CUDA, or GPU was used.

## Evidence bindings

- Source archive: `sha256:567296ba479008fad905e15fd3e108dcf8396a2cc07d5ec4141f9f64db5bbcc2`
- Pair inventory: `sha256:43237b8ef88ef92f1577d02881591084b5fc36a23d5d76ea99640c9c3ca88538`
- Protocol: `sha256:df78ce18dc65d3b87236b754a9c0295fa941ce723a8b516b2c8467707d8fcb95`
- Freeze: `sha256:a05d939b4ae0a5c8966894db40e7202b1ef8d6caa0facfe348b140040e44433c`
- Score receipt: `sha256:e1385f19a3938af9ee651d41e8b38fc8611f4b7c6f12bcdec0d55ae92d2636f7`
- History bundle: `sha256:92e7879e8e6227955a5f83c1d9144ea94c15e343ad194cd968b712e547b6de74`
- Independent receipt audit: `sha256:43ff8763f3a71dde4367d44b5b04b81b1a26a98d668a73777d3905e689511ca0`

Private answers, generated input strings, raw runner responses, signing material, and machine-specific paths are not part of this repository report.

## Next experiment

The next test should use this exact pair inventory as the eligible inventory in matched history-on and history-withheld arms on fresh tasks. Keep source archive, grammar, candidate budget, qualification gate, held-out gate, and task roster matched. Account separately for bank construction, selector and fallback work, candidate applications, held-out scoring, and full lifecycle costs. Report nulls and failures. Do not treat this bank alone as cumulative learning or evidence that history improves acquisition.
