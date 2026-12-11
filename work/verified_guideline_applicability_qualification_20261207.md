# Verified Guideline Applicability Qualification (2026-12-07)

## Scope

This CPU-only synthetic qualification checks that certificate decisions fail closed on uncertainty and altered evidence. It uses only hand-built public support requests and bounded affine/modular rule sources. It reads no cohort fixtures, answer keys, target outcomes, resident state, or model outputs.

## Results

All **11/11** cases passed:

- Independently supported affine and modular rules selected exactly one matching source guideline.
- A different unique rule, ambiguous modular support, conflicting affine support, and an out-of-range affine rule selected none.
- A support row marked evaluator-incorrect and a one-row insufficient support request were rejected before selection.
- Mutations to selected guideline IDs, support digest, and execution-authority posture were rejected by certificate recomputation.

## Demonstrated trust boundary

A separate synthetic known-limitation case deliberately marked false support claims as evaluator-correct. The certificate selected the matching source rule, and its target-local candidate got **0/2** answers correct against the hidden mapping. This is expected: the certificate proves that the rule matches the supplied claims, not that an evaluator actually authenticated those claims. The current workbench request binds the support bytes and the boolean labels, but has no evaluator identity or source-score receipt field.

This qualifies only the declared bounded synthetic input contract. It does not establish robustness to arbitrary corruption, inaccurate evaluator labels, unseen task families, or malicious model output. Real-data use must bind support labels to trusted evaluator provenance; the resident history path already carries source score digests, but that lineage has not been connected to this workbench certificate. The deployment posture remains non-authoritative: no resident integration or model inference was used.

## Provenance

- Qualification JSON: `work/verified_guideline_applicability_qualification_20261207_v3.json`
- Qualification digest: `sha256:4cb7ac93d878abc8e63007b20fdb516e14fe73320e26b308d02e530fd26e4fc8`
- Bound implementation SHA-256 values are recorded in the JSON artifact for the qualification script, certificate verifier, candidate DSL, guideline selector, and shared digest implementation.
