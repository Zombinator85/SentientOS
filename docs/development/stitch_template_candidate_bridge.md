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

## Program interchange status

`tools/stitch_program_interchange.py` provides a bounded serializer for a
nonempty SentientOS JSON operation list using Stitch's parenthesized term
surface syntax. It encodes JSON scalars as opaque ASCII terminals and arrays
and objects as explicit constructors, then decodes the source expression and
checks a canonical program digest. Packet construction and verification use a
digest-checked procedure archive and require the skill digest to identify a
member. The packet explicitly withholds qualification authority.

`run_stitch_program_abstraction_search` accepts only these source-program
packets, not task examples or answers. It records Stitch's definitions,
rewritten source terms, cost summary, and process/wall time. It expands every
rewrite and fails closed unless the result exactly matches the source packet.
The runner does not receive the private archive; archive membership is checked
separately by the custodian-side verifier.

`tools/stitch_program_candidate_search.py` converts an actually used
abstraction into a typed program template by binding each slot against the
source programs that Stitch rewrote. It carries source skill/archive digests,
slot types, and use count, but not source slot values. The target search fills
text slots from the new task's acquisition-input vocabulary and tests
resulting programs on released support labels only. Fixed finite candidate
pools are used for scalar non-text slots; unsupported structures fail closed.
Results remain unqualified and record candidate and candidate-example
evaluations.

The interchange was first exercised against the pinned `stitch_core` 0.1.29
Linux wheel with three synthetic fixture procedures. Stitch found one
two-argument abstraction, and all three rewrites expanded back to their exact
source programs. That fixture check did not measure acquisition benefit or
transfer.

The local tests establish that the serializer preserves supported JSON
program values, the runner contract accounts for Stitch outputs, and malformed
or over-budget terms fail closed. The actual Stitch call verified an
abstraction over qualified archive members and exact expansion on that
synthetic fixture set. It does not establish whether discovered abstractions
transfer, compose usefully, or reduce acquisition cost. A fresh matched
experiment must compare primitive-only, retained-procedure, and Stitch search
while charging discovery, translation, and qualification costs. Every target
still needs ordinary independent qualification; no source qualification
transfers to the candidate.

The source-only output from that fixture run was also passed through the
typed-template extractor: it produced one unqualified template from the
synthetic source procedures. This validated extraction against an actual
Stitch definition, not target qualification or transfer.

In a separate synthetic support-only smoke check, the extracted template
proposed `text_contains_literal("w")` from three labeled examples in nine
candidate/example evaluations. The proposal remained unqualified. A deliberately
underconstrained support set also admitted a spurious literal that appeared
only in the positive example, confirming that support fit alone is not a
qualification result.

The candidate search adapter is not yet wired into the three-generation
lifecycle's fixed strategy policy. A versioned protocol and runner integration
are still required before a confirmatory cycle can use this arm.

## Treatment generation close boundary

The oracle now exposes a separate `treatment_generation_close` request for the
three matched procedure treatments. It verifies each task-bound treatment
binding and runner response, requires the same task roster and source archive
across all arms, and completes qualification scoring for the full generation
before evaluating held-out inputs. It emits qualification and held-out score
attestations bound to each treatment assignment. Candidates that fail
qualification keep their qualification result and receive no held-out score.
The pre-existing seven-condition `generation_close` action is unchanged.

Focused CPU tests exercise the close API and oracle request dispatch, including
the all-responses-present barrier. They use generated fixtures and do not
establish treatment transfer or acquisition-cost benefit. The lifecycle
coordinator does not yet assemble these treatment requests across generations
or feed closed outcomes into later treatment selection, so the developmental
cycle remains unexecuted.

## Text-to-Boolean treatment runner compatibility

The bounded treatment proposal path now accepts answer-free text-to-Boolean
acquisition releases. Its retained-procedure arm verifies a text-to-Boolean
inventory and tries those exact source-qualified programs before its primitive
search. Its Stitch arm accepts a matching text-to-Boolean template. Each
proposal remains unqualified; the independent target scorer retains authority.
Focused fixture tests cover both paths and their type binding.

This closes a runner-level type mismatch only. The treatment proposal path is
still not called by the three-generation lifecycle coordinator, so the change
does not constitute a cumulative comparison or establish transfer. A fresh,
matched, independently scored cycle and full lifecycle cost accounting remain
necessary.

The isolated treatment runner now accepts the separate
`stitch_text_rewrite_template:v1` packet as well as the executable-program
template packet. It dispatches text tasks to the text candidate search and
sequence tasks to the existing typed text-mapper search. Both paths bind the
template digest and source archive to the scorer-attested treatment binding,
and every target candidate remains unqualified until ordinary independent
qualification. Search-budget exhaustion is recorded as an abstention, scored
without held-out access, and stops that task's treatment loop. This closes the
runner schema mismatch; it does not wire treatment generation orchestration
into the whole-cycle coordinator or demonstrate transfer.

The custodian now has a `publish_stitch_templates` action and a fixed CPU
entrypoint that runs the pinned `stitch-core` 0.1.29 runtime over typed,
qualified source-program packets. It exact-checks source round trips and
atomically publishes an answer-free, digest-bound template inventory in the
private custodian area. On restart it re-verifies and reuses the archive-bound
inventory instead of rerunning Stitch. The inventory can preserve zero
extracted templates as a null result. The optional `.[stitch]` dependency
pins the runtime without adding it to the default SentientOS installation.

The lifecycle runtime now has a private loader that derives the inventory
filename from the expected source-archive digest, reads it under the sealed
custodian ownership and mode contract, and verifies the inventory digest and
source binding. The three-generation coordinator still does not invoke the
publication action or this loader, and it does not bind a selected template to
target treatment requests. The source-only aggregate audit is still not a
runner input. Coordinator invocation and treatment consumption remain the next
integration dependency; this publication and loading path alone does not
establish transfer or cumulative learning.

## Read-only audit on the qualified source archive

A later custodian-side, CPU-only audit used the existing 18-member qualified
source archive and the checksum-verified `stitch_core` 0.1.29 Linux wheel.
Stitch found one abstraction; all 18 rewritten programs expanded exactly to
their archived source programs. The typed-template extractor produced two
unqualified template candidates, with source-use counts of two and four and
arity three for each. No task answers or held-out answers were accessed, and
no target task was evaluated. The archive and generated source terms remain in
private custody; only this aggregate summary is public.

Stitch's reported source-term cost changed from 67,248 to 30,484 (ratio
2.206). This is a representation cost from Stitch's summary, not a full
computational or acquisition cost: it excludes archive preparation, template
extraction, template validation, target search, scoring, and qualification.
The extracted candidates still need fresh-task transfer and independent
qualification before they can be treated as usable procedures.

The 18-member source bank in that audit is text-to-Boolean. Its two templates
therefore do not directly satisfy the current sequence-to-Boolean treatment
runner's material contract. The separate 16-member text-to-text bank has the
right mapper type for sequence tasks, but the extractor produced no template
from it, even in the bounded parameter sweep below. A confirmatory comparison
must either use a fresh text-to-Boolean target cohort with a matching runner
contract, or obtain a separately qualified sequence-compatible template bank.

## Sealed template inventory publication check

The fixed isolated custodian action was then run against the existing private
18-member text-to-Boolean source archive. The PyPI `stitch-core` 0.1.29
CPython 3.12 manylinux wheel was checked against its published SHA-256
`850d0f29acda59011e25acf3f05060eb51f3aff371a5307838ad53d12e8e8adf` before
use. The action verified exact source round trips and published an answer-free
inventory with source archive digest
`sha256:1241e858383fafd77076a6bf43579f5ef7c6596dd9deabe072ea2a0936393ef8`,
source result digest
`sha256:f8cade05231c36dbe43d2e4d73858b448929e482830aa898c76e18071777153a`,
and inventory digest
`sha256:f081d8e73aa779071456324f66881a2b3608a373dfaee071451d2e8e6c2a8ad8`.
It retained 18/18 exact round trips and two templates. Qualification was not
inherited; no target or held-out answers, model inference, or CUDA were used.

A separate supervisor process loaded the inventory through the sealed
archive-bound loader and verified its digest and permissions. A second fresh
custodian process reported reuse with the identical inventory digest. Both
process-cost receipts are saved in private custody. The initial publication
used 220 ms CPU, 370 ms wall time, and 26,042,368 bytes peak memory; the reuse
check used 90 ms CPU, 217 ms wall time, and 22,544,384 bytes peak memory. These
measurements cover publication and reuse only; they do not include source
acquisition, target search, qualification, or held-out scoring. This verifies
the private source inventory lifecycle, not template transfer or cumulative
learning.

## Follow-up source-only audit on a text-to-text archive

A separate saved 16-member qualified text-to-text archive was audited with
the PyPI `stitch-core` 0.1.29 Linux wheel after verifying its SHA-256 against
the release metadata. At the interchange's original expansion-depth limit of
64, only 8 of 16 source rewrites expanded exactly; the other 8 failed closed
at the depth limit. Raising only that bounded limit to 256, while retaining
the 20,000-node limit, restored exact expansion for all 16 procedures. The
focused regression covers an 80-abstraction chain.

Stitch found one abstraction. Its reported source-term cost changed from
371,664 to 287,632 (ratio 1.292). The typed-template extractor produced zero
templates from this archive. No target task was evaluated, no candidate was
qualified, and no held-out answers were accessed. This is a null result for
template extraction on this source bank; it does not establish transfer or
acquisition-cost benefit. The archive and source programs remain in private
custody.

An exploratory source-only sweep over iterations 1–3 and maximum arity 1–4
also produced exact round trips in all 12 settings and zero typed templates.
The best reported source-term ratio was 2.110 (371,664 to 176,128) at three
iterations and arity four, but the extractor still found no reusable template.
In that setting each discovered abstraction was used at multiple call sites
within every source program where it appeared. At the time of the sweep, the
extractor skipped repeated call sites because it had no call-site binding
representation. This explains the null extraction result; more Stitch search
alone did not solve it. The sweep was exploratory, not a confirmatory target
comparison, and its source-term metric excludes all acquisition and
qualification costs.

## Multi-call-site template representation

New template packets use schema v2, which records call count separately from
abstraction arity and assigns a distinct bounded slot to every argument at
every call site. This preserves source bindings without assuming repeated
calls share parameter values. Exact expansion and source matching remain
required, and over-budget or incomplete slot bindings fail closed. The
verifier continues to accept existing v1 inventories. This changes candidate
representation only: source qualification is not inherited, target candidates
remain unqualified, and the earlier text-to-text sweep stays a null result.
CPU fixture coverage verifies extraction and proposal for a sequence-to-
Boolean fixture with two call sites. It does not establish transfer on the
saved source bank or reduce measured acquisition cost.
