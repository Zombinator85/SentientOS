# Native failure-conflict no-op check preflight

## Motivation

The independently scored failure-conflict pilot pruned 5,606 candidate
programs while using more CPU and wall time than primitive search. Its public
report attributes the extra work to explanation checks and partial operator
applications, but the signed per-task cost receipt is not available in this
checkout for finer attribution.

The current conflict check applies a later text rewrite to the witnessed
intermediate string, allocates the rewritten result, and compares it with the
input. A conflict is sound only if the existing interpreter says the rewrite
leaves that exact string unchanged. The preflight asks whether the same exact
decision can be made without building a new string for the two common text
rewrite operations.

## Disposable measurement

The preflight used 160 synthetic text inputs and 82 rewrite operations,
forming 13,120 operator/input pairs. The current interpreter check and the
direct no-op check agreed on every pair. Twelve alternating-order trials
measured median process CPU at 125.00 ms for the interpreter check and
93.75 ms for the direct check, a 25% reduction for this synthetic microtask.

The direct check recognizes an empty text suffix and scans token boundaries
for an applicable `text_replace_after_token` whose replacement would change
the matched token. Other operations use the existing interpreter fallback.
This preserves the exact no-op criterion and does not generalize a failure
across states.

## Limits and next gate

This is a disposable implementation preflight, not an independently scored
acquisition experiment. It measures neither candidate search nor full
lifecycle cost and does not establish lower acquisition cost or preserved
held-out performance. A fresh matched CPU cohort must compare the updated
failure-conflict arm with primitive search under the same frozen tasks,
budgets, qualification, and held-out gates before claiming an experimental
saving. Keep the old cohort and its evidence unchanged.

No model inference, CUDA, or GPU was used.
