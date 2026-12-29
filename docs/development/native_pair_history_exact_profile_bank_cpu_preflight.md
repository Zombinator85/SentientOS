# Exact-profile ordered-pair history bank: CPU preflight

## Scope

This report records a fresh, independently scored history bank and an answer-free selector preflight for the native ordered-pair composition selector. The frozen four-pair inventory and procedure archive were reused; no source acquisition attempt was rerun. The new bank binds its history tasks to the same task-profile digest as the eligible pair inventory and the sealed evaluation tasks.

This is a bank-coverage and selector-wiring result. The four evaluation tasks remain sealed and have not been executed. The result does not establish improved acquisition, transfer, cumulative learning, or lower lifecycle cost.

## Frozen cohort

The protocol froze before generation and binds:

- Protocol: `sha256:d76ccc9dd5e550cb810f20feb85fa0ccfae1a77743dbc5e5d4ac211743f3c406`
- Procedure archive: `sha256:388cd2f16fc45e18ab319e1c24f1698835e5ba6b383bf168bb9c307217badad1`
- Eligible ordered-pair inventory: `sha256:7ab898ffc1315f9c220363b26fb8276edc8616823d391cb00d26737fbd5a754e`
- Exact task profile: `sha256:d6659dbfbd8d6c9c63cfc2366ad9b7aaace3f9f55631d057e10d7797bc135471`
- Task roster: `sha256:c045dfb9632c0a0f6088a2d5c77392f18441435236f2348beadb58665868cae3`

The roster contains two history tasks and four fresh evaluation tasks. All six use the exact same profile. Their 48 support, qualification, and held-out inputs are pairwise disjoint and drawn from inputs not present in 24 previously frozen answer-free task packets. Each task has two support examples, two qualification inputs, and four held-out inputs. Public task packets contain no answer values.

## Custody and scoring

A disposable canary ran the learner worker as UID 65534 inside mount, PID, and network namespaces. The worker could not read a private canary key. The two history workers then ran under the same boundary; both receipts state that custodian key access was blocked, and their response digests revalidated.

Only the two history task packets, source archive, pair inventory, and runner code were exposed to those workers. The four evaluation packets and private answer key were outside their filesystem access. The independent custodian scorer then used the private key and scored qualification and held-out results. A separate post-score audit rechecked the signed protocol, task roster, response digests, eight outcome records, exact profile, archive, and pair inventory without opening the answer key.

The score receipt contains eight independently scored pair outcomes: two observations for each of the four eligible ordered pairs. The signed history bundle contains the permitted outcome records without answer values. No held-out answer values were copied into the bundle.

## Selector preflight

Using only the frozen archive, inventory, and signed history bundle, the exact-profile history arm entered `history_guided_pair`, had complete coverage for all four pair strategies, and reduced pre-enumeration search to one pair candidate. The history-withheld arm entered `exhaustive_without_complete_history` and retained all four candidates.

The history arm performed one ordered-pair evaluation and 12 history-selection work units. The withheld arm performed four ordered-pair evaluations and no history-selection work. This confirms that the exact-profile bank reaches the existing selector. It does not establish that selection improves qualification or held-out performance on the sealed evaluation tasks.

## Recorded process cost and limits

The two history-worker processes recorded 3.466 ms total CPU time, 3.121 ms summed wall time, and a maximum recorded process peak of 24,035,328 bytes. These are learner-worker measurements only.

Task generation, source archive acquisition, custodian scoring, signing and verification, and isolation setup were not fully instrumented as process costs. The four evaluation tasks have not run. No lifecycle saving or acquisition-efficiency claim is made.

## Evidence boundary

The prior pair bank's source outcomes were bound to a different task profile, so it could not establish exact-profile eligibility for this inventory. This new bank closes that specific coverage gap and validates selector wiring under the exact profile.

The next confirmatory step is a matched history-on versus history-withheld run on the four sealed tasks, with identical archive, eligible inventory, tasks, qualification and held-out gates. The bank creation cost must be included in treatment lifecycle accounting; the missing setup measurements above must be instrumented or explicitly reported as unavailable. Preserve the existing private receipts, keys, and frozen tasks.

No model inference, CUDA, or GPU was used.
