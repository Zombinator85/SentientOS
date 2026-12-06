# Experience-driven research adoption note

**Date:** 2026-12-06  
**Scope:** CPU-side method and source-reuse decisions for SentientOS cognition  
**Status:** literature review; no third-party source copied

## Decision

Port the smallest useful cognitive mechanisms into SentientOS's existing
developmental evidence path. Do not adopt an external agent framework or make
its memory store authoritative.

The immediate mechanism remains a typed, applicability-bounded prescription
induced from independently scored successes and failures. Source receipt and
score custody remain with SentientOS; candidate extraction itself does not
establish truth, transfer, or authority.

## Source and license findings

- **AutoGuide:** the NeurIPS paper describes concise conditional guidelines
  extracted from offline experience and selected for the current context.
  The official proceedings record links the paper, but this check did not
  establish a first-party code repository or source license. Reproduce the
  mechanism clean-room unless that provenance is verified.
- **PlugMem:** the official TIMAN-group/PlugMem repository exposes an
  Apache-2.0 license. Its distinction between propositional and prescriptive
  knowledge is relevant, but the license does not make its graph or agent
  integrations a fit for SentientOS's authority and evidence model. No source
  was copied; reuse would require retaining the license and notices.
- **ReasoningBank:** its official research summary describes learning from
  both successful and failed trajectories using an LLM judge. SentientOS
  should retain the success/failure contrast and substitute its independently
  verified evaluator for that judgment.
- **ReMe:** its published lifecycle combines experience distillation,
  context-adaptive reuse, and utility-based refinement. Defer utility-based
  retirement until a candidate has demonstrated value under SentientOS's
  independent held-out scoring; retain correction lineage instead of deleting
  invalidated history.

## SentientOS integration boundary

Reuse representation and induction ideas, not the surrounding frameworks:

1. Keep propositions distinct from prescriptions.
2. Keep applicability predicates explicit and treat extracted predicates as
   unverified until evaluated against a frozen task contract.
3. Distill success/failure contrasts only from receipt-bound, independently
   scored evidence.
4. Measure whether a candidate governs later answers behaviorally; a model's
   report that it understood a rule is diagnostic only.
5. Keep candidate memory non-authoritative until independent held-out
   evaluation qualifies it.

The existing typed-candidate work implements the representation and
contrastive-input boundary. The planned representation ablation remains
unexecuted; this note is not evidence that any imported mechanism improves
Hermes behavior.

The method-packet decoder now rejects a PlugMem-style prescription that omits
all applicability predicates. This is a shape safeguard only: it ensures the
candidate states a scope, but does not establish that the stated predicate is
true or that the prescription improves later behavior. Predicate validation
and resident integration remain future work behind independent evaluation.

## References

- [AutoGuide, NeurIPS 2024 proceedings](https://proceedings.neurips.cc/paper_files/paper/2024/hash/d8efbb5dd415974eb095c3f06bff1f48-Abstract-Conference.html)
- [Official PlugMem repository](https://github.com/TIMAN-group/PlugMem)
- [PlugMem LICENSE](https://github.com/TIMAN-group/PlugMem/blob/main/LICENSE)
- [ReasoningBank overview from Google Research](https://research.google/blog/reasoningbank-enabling-agents-to-learn-from-experience/)
- [ReMe, Findings of ACL 2026](https://aclanthology.org/2026.findings-acl.829.pdf)
