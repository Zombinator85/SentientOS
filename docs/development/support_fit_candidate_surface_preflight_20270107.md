# Support-fit composition candidate-surface preflight (2027-01-07)

## Scope

This CPU-only preflight checks whether one-point support profiles with the same integer-to-integer signature share an exact composed candidate lineage while also admitting simpler support-fitting alternatives. It reuses the existing bounded composition search. It does not create strategy-history records, qualify a procedure, prepare or run a cohort, inspect held-out answers, or grant execution authority.

The source script was copied from the local research worktree only after its SHA-256 was checked before and after the copy. It was then run from a clean checkout of merged `main` at `d49b8f86872d078af457eab9e476134aa96e89d2`.

- Source script SHA-256: `d6d25420059e00bf753d66ca088673846d522bb7053ade162f4be6dc87a5a945`.
- Canonical output SHA-256: `77e95e6ba69f1fd4af85e7c26be0e3a148b90e0ef68d7aacc6c37b20ca8b3fc7`.

## Result

The search used ten fixed induced source candidates and eight one-support profiles. Every profile had two support-fitting semantic candidates and three exact lineages. The same two exact target-composition lineages appeared in all eight profiles. A deterministic shortest-program baseline chose a one-node alternative on all eight profiles.

This establishes a candidate-surface opportunity for history to change a pre-enumeration choice. The shortest-program baseline is only a preflight comparison; it is not asserted to be the production selector. No outcome history was supplied or generated, and no target was qualified or scored.

## Evidence boundary

The result does not establish exact ordered-pair history eligibility. The independently scored ordered-pair pilot on `main` binds its history to a different, two-procedure archive and its own four-pair inventory. This preflight starts from induced candidates and does not bind to that archive or inventory. The saved pair bank therefore cannot be credited as coverage for this surface.

A next pilot needs a small frozen roster built from qualified procedures, an independently scored outcome bank bound to that exact roster, and matched history-on/history-withheld evaluation packets. It must keep qualification and held-out scoring outside history, and report bank, selector/fallback, candidate, and full lifecycle costs. This preflight is not acquisition evidence or a claim of cumulative learning.

GPU, CUDA, and model inference were not used.
