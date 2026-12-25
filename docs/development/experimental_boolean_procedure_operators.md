# Experimental Boolean Procedure Operators

`sentientos.experimental_procedural_skill` supports a bounded `boolean` output type for experimental deterministic procedures. Boolean values are validated with strict Python boolean typing; integers such as `0` and `1` do not pass as booleans.

The text input operators are:

- `text_contains_literal`, `text_starts_with_literal`, and `text_ends_with_literal`, each with a required nonempty `value` of at most 256 characters.
- `text_length_parity`, with `parity` set to integer `0` for even length or `1` for odd length.

The integer input operators use constants within `[-1,000,000, 1,000,000]`:

- `integer_equals`, with a bounded integer `value`.
- `integer_greater_than`, with a bounded integer `value` and strict `>` semantics.
- `integer_multiple_of`, with a positive `divisor` in `[1, 1,000,000]`; it returns `true` when `value % divisor == 0`, including for zero and negative inputs.
- `integer_in_closed_range`, with bounded integer `minimum` and `maximum` and inclusive endpoints. The minimum cannot exceed the maximum.

The `sequence_text` input operators are:

- `sequence_contains_literal`, `sequence_first_contains_literal`, and `sequence_last_contains_literal`, each with a required nonempty `value` of at most 256 characters. First and last return `false` for an empty sequence.
- `sequence_length_parity`, with the same `0` even and `1` odd convention.

`boolean_not` accepts and returns a boolean. It can be used inside provisional candidate compositions. The current procedure validator requires two distinct held-out inputs in addition to an acquisition input, so a procedure whose input domain is only the two boolean values cannot currently receive a target-validated qualification receipt. Boolean-output procedures with text or sequence inputs use the existing held-out qualification path.

These operators provide deterministic candidates and executable procedures for controlled experiments. Adding them does not qualify any procedure, change resident memory, or establish learning or transfer.
