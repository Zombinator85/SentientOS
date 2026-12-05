(* Non-executable design note for RuntimeGovernor arbitration. The authoritative bounded checker invokes
   evaluate_runtime_arbitration, the pure decision function used by the live
   RuntimeGovernor, then checks ordered precedence and recovery admission.
   This file is not a TLA+ module and is not evaluated by TLC.

   Bounded dimensions: pressure band, request scope, total contention,
   low-priority contention, federated contention, critical-storm state,
   and the configured action profiles. Whole-posture composition and its
   audit, feedback, trust-epoch, and fairness dimensions are outside scope.
*)
