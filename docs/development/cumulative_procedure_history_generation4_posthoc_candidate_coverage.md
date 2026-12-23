# Generation 4 post-run candidate-coverage analysis

## Status and question

This is a CPU-only post-hoc exploratory analysis of the completed generation-4
paired acquisition score. It asks whether the zero/zero outcome came from a
candidate-coverage gap or from the selector choosing a candidate that did not
match the qualification observations. It was not preregistered and does not
change the original score.

## Evidence and method

The analysis is bound to the existing generation-4 protocol, freeze,
evaluation run, and independent score:

- Protocol: `sha256:6f6d81449f21b151a9deb78fd68a6a72bee4238972dd256f9a717d5df914b22d`
- Freeze: `sha256:ede42d292d837c3f74ab9e0fc3150bb6958fe6cf1fe7a7ab57e3ec2a714c4324`
- Evaluation run: `sha256:70f775fddc01c2d6ab86aaef7f10d238ae13de93b9c49aa3d18f221e298d8a08`
- Independent evaluation score: `sha256:cb9eb309ba2bfc6d9b38935f9b6acf58f63026202b46781061879d027944ddb3`
- Post-hoc aggregate audit: `sha256:777e6cb9b63b8cd02926780524ec0ed5bb02aef64bfc20fe2ea0044f6f28568c`

The audit reverified the frozen implementation pins and evaluation-feedback
key digest. It decoded that key only after the original run and score were
complete, then replayed the frozen candidate search for the 15 evaluation
tasks. It compared candidates against each task's disclosed support output
and two qualification outputs. It did not decode the held-out or target key,
emit task identifiers or answer values, rerun acquisition attempts, or change
the primary score. Saved held-out totals below are copied from the original
independent score.

## Result

Across 15 evaluation tasks, the frozen search replay performed 91,260 ordered
pair evaluations and produced 59,780 candidates matching the single support
observation. Between 3,844 and 5,964 support-matching candidates remained per
task.

For every task, 184 candidate lineages also matched both qualification
observations. Those lineages represented one semantic behavior per task under
the frozen equivalence function, or 2,760 matching lineages across the cohort.
However, neither arm selected one of those qualification-compatible
candidates: history-enabled selection missed available coverage on 15/15
tasks, and history-withheld selection also missed on 15/15.

The original independent score remains unchanged: each arm qualified 0/15
tasks and scored 0/180 held-out outputs (0/360 combined). The candidate pool
contained qualification-compatible behavior, but both selection policies
chose candidates that failed qualification. This analysis does not
show that the unselected candidates would pass held-out evaluation or transfer
to any new context. The treatment did not outperform the no-history control.

## Interpretation limits

This is an unplanned counterfactual analysis of the sealed qualification
feedback, not a confirmatory result. Candidate agreement with two qualification
observations is not independent held-out success. No alternative candidate
was evaluated against the held-out key, and the aggregate does not diagnose
why history failed to rank a compatible candidate above other support fits.
The finding points to selection as the immediate failure mode in this cohort;
it does not establish durable learning, lower lifecycle cost, transfer, or
general cognition.

The source-procedure transfer score remains a separate prerequisite and is
not treated as generation-4 acquisition evidence here. No Hermes inference,
CUDA, GPU, resident writeback, or cohort rerun was performed.
