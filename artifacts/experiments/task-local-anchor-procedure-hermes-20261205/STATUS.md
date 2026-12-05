# Task-local anchor procedure Hermes comparison

This experiment asks whether a concrete arithmetic procedure helps Hermes use
verified current-task examples. It follows the v6 result, where the general
anchor prompt produced both correct and wrong answers and the inferred
relation was correct in only 3 of 18 treatment tasks.

The paired arms receive the same three historical examples, the same verified
current-task anchors, the same 12 query inputs, response schema, model, and
generation settings. The treatment adds one explicit procedure: calculate an
integer slope from two distinct anchors, calculate the intercept, verify the
relation against every anchor, then calculate and check each target answer.
This isolates the procedure instruction from the presence of anchors.

The new synthetic task inputs and query range are disjoint from v6. Stable,
detected-shift, and anchor-invisible-shift conditions remain separate. The
anchor-invisible condition is expected to expose the limit of any method that
only sees anchors outside the changed query region.

The source implementation is under development. No v7 plan has been frozen,
no model calls have been made, and no outcome is available yet. The cohort is
one-shot, has no retry or replacement, and cannot affect resident cognition or
runtime authority. The host's Ollama API currently reports version 0.12.9;
this run will bind to that observed version. The v6 plan used a different
runtime version, so cross-cohort outcome differences cannot be attributed only
to the prompt change. Private task keys and raw receipts must remain outside
the repository.
