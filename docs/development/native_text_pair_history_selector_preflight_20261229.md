# Native pair-history selector use: answer-free preflight

## Scope

This CPU-only preflight replayed the existing bounded composition selector against the signed pair-history bank documented in [the v2 bank result](native_text_pair_history_bank_v2_result_20261229.md). It generated no tasks and accessed no answer values or held-out answers. It tests selector wiring and bounded search behavior only.

The history-on and history-withheld passes used the same source archive, four-pair inventory, context protocols, and candidate budget. History-on used the eight signed outcome records from the bank. History-withheld supplied an empty-history inventory and took the existing exhaustive fallback.

## Observed selector behavior

History-on selected `pair_5025dc330bd42a4ad4a00e11cccbc19b8cb36d5463108ffc45cf63234296ed41`. Its stored estimate had two qualified outcomes from two observations. The selector scanned eight records, built four strategy estimates, and reported 12 selection work units.

The bounded search then enumerated four ordered-pair combinations from the two source procedures in the selected pair. It returned two candidates and retained one exact selected candidate.

History-withheld scanned no history and fell back to exhaustive search over the same inventory. It returned four candidates and evaluated nine ordered-pair combinations. It reported zero history-selection work units. Both passes reported nine inventory work units.

This confirms that the saved bank changes the pre-enumeration selection path. The four-versus-nine search count is not a net cost saving: history verification and estimate construction add work, and the preflight ran no fresh target task. It does not show better qualification, held-out transfer, negative-transfer frequency, or reduced lifecycle cost.

## Evidence interface correction

The bank's signed bundle labels its inventory reference `verified_history_inventory`; the existing selector requires `frozen_strategy_outcome_inventory`. The preflight therefore used a separately signed, answer-free adapter that binds the original score receipt and history bundle to the selector's expected inventory contract. The adapter does not alter the signed score receipt, bundle, task roster, or frozen cohort. Any confirmatory comparison must include this adapter and its cost in the frozen protocol.

## Evidence bindings

- Bank score receipt: `sha256:e1385f19a3938af9ee651d41e8b38fc8611f4b7c6f12bcdec0d55ae92d2636f7`
- Bank history bundle: `sha256:92e7879e8e6227955a5f83c1d9144ea94c15e343ad194cd968b712e547b6de74`
- Selector inventory adapter: `sha256:2c47a0b0765e001fa697e9647a5a28fdc1dd9173eded770612bd70ad009979ae`
- Signed answer-free selector preflight: `sha256:3b4019ee7a0ca18ddeb85d2ac439dd32adedec3dec80c3c5b026a06def40901f`
- History-on search plan: `sha256:803b317ecc381825d2cfd893df89ec80c2f26396d70d71e792771b8cc34066e9`
- History-withheld search plan: `sha256:5d41be9eb3d31c4723293dae6d212b94e76726dfd1d4e53c14831f5272dca0ff`

The adapter and preflight signatures verified against the study's custodian public key. The selector replay reverified all eight outcome records. No private key material, task strings, answer values, or raw runner responses are included in this report.
