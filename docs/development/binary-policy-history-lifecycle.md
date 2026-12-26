# Binary policy history lifecycle

`tools/binary_policy_history_lifecycle.py` coordinates the existing sealed
binary-policy baseline. Its protocol plan fixes the paired source policies,
three generations, four matched target arms, candidate depth schedule, and
oracle-signed binary feedback. The baseline freeze includes the coordinator
in its implementation file digests.

The trusted supervisor runs the disposable OS boundary preflight, obtains the
oracle's public identity, and asks the custodian to create or reuse a matching
freeze. A conflicting private freeze is rejected by the custodian. The
supervisor then acquires the paired source roster, asks the oracle to close
and independently score it, and selects each target policy from the declared
history condition. Every target generation is closed by the oracle, which
replays policy selection and recursively verifies cumulative history.

Runner identities receive candidate procedures, acquisition inputs, the
selected query policy, and signed one-bit feedback. They do not receive the
private task roster, reference programs, qualification answers, or held-out
answers. The supervisor requires a process-cost receipt for every child
runner, feedback, selector, and close request. Receipts remain scoped to the
source policy or target arm and generation.

The current coordinator records those child receipts, but the oracle close
schema still sets `complete_process_costs_validated` to false. The process
cost ledger is therefore not yet an independently validated full-lifecycle
reducer, and this code does not establish an experimental benefit. The
synthetic tests verify routing, history-prefix construction, signed feedback
use, and receipt presence only. A fresh frozen cohort should run only after
this code is reviewed and integrated, with no GPU, CUDA, or model inference.
