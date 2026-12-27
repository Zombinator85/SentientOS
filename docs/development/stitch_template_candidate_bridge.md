# Stitch procedure-template candidate bridge

This CPU-only helper carries one narrowly observed Stitch abstraction shape
into SentientOS's existing candidate and qualification path. It accepts a
one-operation `text_replace_after_token` template with string slots for
`preceding_token` and `replacement`, plus a fixed `target_token`. It does not
run Stitch or make the abstraction a qualified skill.

The caller supplies the template's source-archive and abstraction digest
references. Candidate values come from the existing digest-checked acquisition
release; the helper derives vocabulary from acquisition inputs only and
rejects packets with extra qualification or held-out fields. Each proposal
retains task, release, template, abstraction, and source-archive digests. The
proposal is marked `unqualified`; source qualification is never inherited.

For text-to-Boolean tasks, the candidate is the text rewrite followed by an
existing text predicate. For sequence-to-Boolean tasks, the text-to-text
rewrite is wrapped in the explicit `sequence_map_text_template` operation and
followed by an existing Boolean sequence predicate. The operation carries
template, abstraction, and source-archive digests; the independent scorer
accepts it only when its source archive matches the task's bound archive. The
direct text-instance verifier rejects sequence-task rebinding. The wrapper is
explicit in the candidate program and does not inherit source-skill
qualification. The scorer validates digest shape and archive equality; it
does not establish that the referenced archive contains the template or
independently verify the template's extraction from Stitch output. That
provenance must be checked separately before a confirmatory run.

Proposals use the existing deterministic interpreter and candidate response
schema. The ordinary independent qualification scorer remains the authority
for target qualification. Qualification scoring does not inspect held-out
answers. Both search functions record candidate and candidate-example
evaluation counts so a later matched experiment can charge full proposal cost.

This bridge is not yet wired into the three-generation lifecycle. Fixture
tests establish packet validation, input-only vocabulary derivation, candidate
construction, cost accounting, and rejection of an underdetermined candidate
by the existing qualification gate. They do not establish transfer, improved
competence, cumulative learning, or reduced real acquisition cost. Any
confirmatory comparison requires a frozen fresh cohort with primitive-only,
retained-procedure, and Stitch-template arms, and independent held-out scoring.
