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

Before freezing, the custodian compares fresh program views with preserved
sealed bundles. Direct target and source modulo predicates use residues absent
from that inventory, and literal-bearing negative-control source tasks receive
fresh markers whose candidate procedures are included in the shared archive. The
answer-free overlap audit still rejects exact matches and pairs that its
witness search cannot distinguish. This keeps a new cohort's procedures
distinct without exposing preserved task inputs or answers.

Runner identities receive candidate procedures, acquisition inputs, the
selected query policy, and signed one-bit feedback. They do not receive the
private task roster, reference programs, qualification answers, or held-out
answers. The supervisor requires a process-cost receipt for every child
runner, feedback, selector, and close request. Receipts remain scoped to the
source policy or target arm and generation.

The coordinator reloads each root-owned process-cost receipt and checks its
role, arm, request name, payload digest, unique receipt reference, and complete
source/task/selector/close scope. Its answer-free audit reports costs by source
policy, generation and target arm, with generation-close overhead separate.
This validates child-process accounting; the oracle close schema still sets
`complete_process_costs_validated` to false, so the signed score packet does
not attest that accounting. Reducer tests use synthetic receipts and do not
establish experimental benefit. Run a fresh frozen cohort only after this
implementation is reviewed and integrated, with no GPU, CUDA, or model
inference.

If an isolated child process fails, the supervisor records a separate
root-owned receipt bound to the role, request name, and payload digest. It
stores the exit status, bounded timing data, and hashes of child output, plus
an error token only when the final stderr line matches a narrow allowlist.
Raw stdout and stderr are never saved. A later attempt with the same request
is stopped when a failure receipt exists, so the lifecycle cannot silently
replay a failed action without accounting for it. Failure receipts are not
successful process-cost receipts; a run with a failed child remains incomplete
and must not be reported as a completed lifecycle.
