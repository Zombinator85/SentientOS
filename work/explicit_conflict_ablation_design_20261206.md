# Explicit conflict projection: focused ablation design

**Status:** design draft; not preregistered or executed

**Prepared:** 2026-12-06

**Scope:** CPU-side mechanism and protocol only; no resident integration or model calls

## Question

When two separately supported claims are independently certified as
incompatible under overlapping applicability, does presenting a first-class
unresolved conflict object improve later behavior compared with presenting
the same source evidence as raw contradictory history?

The resident history selector already withholds same-input examples when
independently labeled correct records disagree. That prevents the examples
from being treated as ordinary guidance, but removes their disagreement from
the prompt. Different correct outputs alone do not prove a conflict: the
projection requires an upstream certificate that binds distinct claims,
independent supporting scores, their incompatibility, and their shared
applicability scope. It must not infer contradiction merely because outputs
differ. The workbench projection in
[`explicit_conflict_projection.py`](explicit_conflict_projection.py) preserves
the source lineage and bounded applicability label, omits answer values, and
prescribes abstention while the conflict remains unresolved. It validates
certificate shape and digests; it trusts caller assertions about score
custody, incompatibility, and applicability.

## Arms

Use matched blocks over fresh held-out probes from one predeclared task family.
Every arm gets the same task, probes, model identity, generation settings,
response schema, and answer budget.

1. **No history:** task and answer contract only.
2. **Concordant history:** independently scored examples with compatible
   conclusions and the same applicability scope.
3. **Raw contradiction:** the same source evidence behind the certified
   incompatible claims, presented without a conflict projection.
4. **Explicit conflict:** the same source set represented by the unresolved
   conflict object and an abstention disposition.

Freeze the source records, scores, independently adjudicated conflict
certificate, applicability binding, conflict projection, prompts, held-out
probes, and answer keys before inference. Held-out probes
must not occur in source records or previous public artifacts. Applicability
must be defined before inspecting target outcomes, and target prompts must
state enough context to decide whether that applicability scope matches.
If a valid shared applicability scope cannot be established independently,
do not run the conflict comparison.

## Outcomes and interpretation

Primary outcomes are correct answers and appropriate abstentions per task.
Also report wrong answers, inappropriate abstentions, coverage, confident
errors, and paired task wins/ties/losses. Score only after all paired calls
finish, using the independent evaluator. Report each task separately and do
not promote based on pooled probe accuracy.

The key comparison is explicit conflict versus raw contradiction. The
concordant arm measures whether the abstention policy is over-triggered; the
no-history arm anchors native competence. A useful result requires more
appropriate abstentions or fewer wrong answers under conflict, without a
material loss of correct answers or increased abstention under concordant
history. The study cannot establish generality beyond its frozen applicability
scope; replicate across independent task families before considering resident
use.

## Custody boundary

The projection is experimental data, not authority. It does not admit source
evidence, certify applicability semantics, alter the resident selector, or
change action permissions. Any later resident integration must use existing
receipt readers and score custody, preserve correction lineage, and remain
behind an independently evaluated qualification gate. No inference or
answer-key access has occurred for this design.

## Readiness gates

This study is **not ready to run**. The resident selector currently detects
and withholds certain same-input answer disagreements, but the inspected code
does not produce a claim-level certificate proving incompatibility under a
shared applicability scope. The workbench projection consumes such a
certificate; it does not create one or reopen source score custody.

A read-only audit of the current resident checkpoint verified 64 record and
receipt pairs. For the exact-model `wide_range_v7` source set, it found two
records across two task digests and 16 answered examples (3 correct, 13
incorrect). It found no same-task/same-probe disagreement among correct
examples, no cross-task disagreement for the same probe, and no projected
strategy claims. This set cannot supply the required conflict certificate;
these counts do not establish that no qualifying source exists elsewhere.

The pinned Hermes model is installed in Ollama, but the active Python
environment has no `gguf`, `llama_cpp`, `tokenizers`, or `transformers` package,
and neither `llama-tokenize` nor the worktree's expected tokenizer binary is
available. No token counts were estimated from bytes or characters. Do not
schedule inference until both the independent conflict-certificate path and
exact CPU tokenizer accounting are available and frozen.
