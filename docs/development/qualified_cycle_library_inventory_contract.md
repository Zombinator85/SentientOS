# Qualified procedure-cycle library inventories

This note documents the local archive and inventory implementation. It is an
implementation contract, not an experiment report or a claim that cumulative
procedure learning has been demonstrated.

## Archive projection

`tools/prepare_boolean_procedure_cycle_treatment_archive.py` builds a
custodian-side archive projection from a completed treatment close. It verifies
the close receipt, per-task treatment bindings, qualification attestations,
held-out score attestations, and the referenced runner responses before
reconstructing target-validated procedure entries. Its archive-extension helper
preserves prior procedure records and evidence digests while appending new
qualified entries. Acquisition proposals alone are not sufficient to enter the
archive.

The library inventory builder can filter a verified archive to an exact sorted
source-skill allowlist. This allows a seed-only inventory and a cumulative
inventory to derive from the same archive digest while presenting different
candidate sets. Each inventory retains its source archive binding and has its
own inventory digest.

`build_cycle_procedure_inventory_pair` verifies that the cumulative archive
retains the seed procedures and archive lineage, then creates both inventories
against the cumulative archive digest. It returns an answer-free receipt that
binds the seed and cumulative archive digests, each inventory digest, and both
candidate ID sets. The static inventory includes only type-compatible seed
procedure IDs; the cumulative inventory includes all type-compatible entries
in the extended archive. If a generation adds no qualified procedures, it
returns a valid matched pair with zero candidate growth rather than failing
closed. This makes both positive and null growth outcomes comparable under a
shared close binding. The helper does not run a generation loop, publish
inventories to isolated runner directories, or demonstrate that cumulative
procedures reduce later acquisition cost.

`build_cycle_cumulative_generation_material` composes the verified projection,
archive extension, and inventory-pair operations for one generation. It
requires the prior cumulative archive to descend from the frozen seed, binds
the generation index and intermediate digests in one material receipt, and
returns the exact next archive plus its static and cumulative inventories.
Chaining this helper across closed generations preserves the same seed-only
control while the cumulative inventory grows. It is a custodian-side
preparation primitive; the current lifecycle does not yet publish these
generation-specific inventories to runners or feed them into later acquisition.
If a fully verified generation close yields no qualified procedure, the helper
keeps the prior archive unchanged and returns a zero-growth pair and receipt.

## Arm isolation and policy binding

The three library arms use separate custodian-owned inventory directories:
`lib-none`, `lib-static`, and `lib-cum`. Each directory is readable by its
corresponding runner's existing `sc-in-*` group. The runner loads the inventory
for its own arm and checks the archive digest before using candidates.

Strategy-policy schema v2 adds `library_inventory_digest`. A v2 policy is valid
only for a library arm and requires a well-formed digest. The signed policy
therefore binds not only the archive, task, generation, and strategy order, but
also the exact inventory supplied to that arm. The runner rejects a loaded
inventory whose digest differs from the policy. Schema v1 remains accepted for
existing policies and is emitted when no inventory digest is supplied.

The supervisor loads each library arm's sealed inventory before building that
arm's target policies. The independent policy attestation covers the complete
policy packet, including the v2 inventory digest.

## Validation boundary

Focused CPU tests cover archive construction and rejection cases, inventory
allowlists, v1/v2 policy verification, digest mismatch rejection, and lifecycle
policy creation for all three library arms. These tests do not establish
filesystem isolation on a provisioned WSL host. The disposable OS preflight
must verify that each runner can read only its own inventory directory before
real execution.

The current lifecycle still does not grow the archive between generations.
This code therefore does not demonstrate a cumulative procedure-learning loop,
reduced later acquisition cost, or transferable developmental improvement. A
fresh protocol and lifecycle change must bind each generation's archive growth
to independently closed qualification evidence and retain the static-history
control before such claims can be tested.
