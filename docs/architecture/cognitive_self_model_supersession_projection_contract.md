# Cognitive self-model supersession in bounded prompts

## Finding

Question-relevant self-model retrieval recognizes explicit supersession links. In `sentientos/longitudinal_self_model.py`, `_rank_self_model_projection_claims` equalizes relevance across claims linked by `supersedes` and `superseded_by`, so a query can retrieve either generation of a claim. The projection then emits bounded claim records without those links. `_select_self_model_projection_claims` preserves contradiction groups as atomic units, but has no corresponding rule for supersession lineages.

The resident prompt builder in `sentientos/resident_developmental_cognition.py` can further shorten a projection to fit the inference input budget. It preserves contradiction groups and emits digest-bound omission receipts for them, but it may retain one end of a supersession chain while omitting the other. The prompt then has no explicit statement that the retained record is a successor or predecessor, and its omission receipt cannot distinguish that loss from an unrelated claim omission.

This is an evidence continuity gap at the projection boundary. It does not change the durable reconciliation, and it does not establish that a model has made an incorrect inference. It means a bounded prompt may lose revision context that retrieval deliberately ranked together.

## Contract to implement

1. Keep durable claim records as the source of lineage. Build lineage components only from explicit `supersedes` / `superseded_by` references among eligible claims with the same `claim_key`; require reciprocal links whenever both endpoints are present. Preserve references to unavailable endpoints as opaque IDs, without reconstructing their content. Do not infer lineage from matching values, recency, or lexical similarity.
2. Add a deterministic, digest-bound lineage description to the cognitive self-model projection. It must identify each component's ordered claim IDs and semantic digests, state the ordering rule, and represent isolated claims consistently. Preserve existing projection semantics for consumers that do not request the new contract; version the projection schema when the serialized meaning changes.
3. Make projection claim-limit selection atomic for both contradiction groups and supersession components. If a complete component cannot fit, omit the whole component and record a typed omission group with a reason and digest. Do not overload `omitted_conflict_groups` with lineage data.
4. Make the resident prompt budget selector atomic for both group types. Emit separate, typed, digest-bound omission lists and validate that every omitted group matches the available claim IDs and digests, has no overlap or duplicate membership, and is wholly omitted. Reject a selection that splits a component.
5. Carry the new projection and prompt-selection fields through experiment serializers, recovery records, and receipt verification. Existing frozen experiment protocols and their digests must remain readable without rewriting their historical payloads; new protocols bind the new schema explicitly.

## Implementation sequence

1. Specify a shared lineage-component builder and strict validators, including malformed references, branching successors, cycles, duplicate membership, and claims filtered by predicate.
2. Version and extend `CognitiveSelfModelProjection`; include lineage metadata in its semantic digest and in question-relevant experiment projection keys.
3. Extend projection selection and omitted-component receipts, keeping contradiction and supersession categories distinct.
4. Extend resident prompt selection, its digest schema, observation recovery, and request evidence so budget truncation cannot sever a lineage silently.
5. Update only forward-looking fixtures and protocol builders. Preserve frozen experiment artifacts byte-for-byte.
6. Add focused tests for deterministic component ordering, projection-limit omission, prompt-budget omission, tampered digests, invalid lineage, and legacy protocol loading. Then run the focused cognition tests and report fixture correctness separately from model-performance claims.

## Current implementation state

Projection schema v4 added a digest-bound lineage manifest. It records linked components in explicit-edge topological order with claim-ID tie-breaking, orders manifest groups by their ordered claim IDs, marks ordinary isolated claims and claims whose only links point outside the eligible projection, and binds every entry to the selected claim semantic digests. Projection schema v5 adds individual ID-and-digest omission receipts for claims excluded by the projection cap outside linked components and contradictions; those groups keep their typed group receipts. Prompt-selection schemas v4/v5 carry the manifest through budget selection and recovery validation, with v5 also binding the projection-level individual omissions. The evidence-revision, model-replacement, embodied-consequence, and resident-prompt consumers validate v3 omission receipts and v4/v5 manifests; schema-aware serializers retain v2-v4 digest shapes and reject non-default metadata those versions could not bind. Matched-history recovery recognizes historical projection serialization shapes without weakening projection digests. Conflict and lineage receipts may overlap because they describe distinct relationships; singleton receipts must remain disjoint from both. The shared pure helper in `sentientos/self_model_lineage.py` validates reciprocal links, cycles, and typed lineage omission digests. Prompt instructions treat the manifest as structural metadata, distinguish source inventory from prompt-included claims, and forbid inferring truth, recency, priority, or missing endpoint content. Compilation, module imports, and `git diff --check` pass; focused behavioral tests have not been run.

Python compilation and `git diff --check` passed. The focused tests, protocol replay, and any model inference have not been run, so this remains implementation work rather than verified behavior. Legacy projection schema v2 remains accepted by the evidence-revision protocol adapter; frozen experiment artifacts have not been rewritten.

## Acceptance conditions

- A claim and its explicitly linked successor are either both visible in a bounded projection/prompt or both represented in a typed omission receipt.
- Receipts bind the exact IDs, semantic digests, omission reason, and source projection digest.
- Contradiction groups and supersession components retain separate schemas and validation rules.
- Legacy frozen protocols continue to validate without modification.
- No prompt or receipt promotes a historical claim to current truth or gains authority from lineage metadata.
- CPU fixture tests establish serialization and validator behavior only; Hermes or other model effects require a separately authorized inference run.

## Scope boundary

This contract covers lineage preservation through self-model projection and prompt selection. It does not change reconciliation, decide which claim is true, alter retrieval ranking, or claim an improvement in model answers. GPU inference is not needed to implement or verify the contract's deterministic behavior.
