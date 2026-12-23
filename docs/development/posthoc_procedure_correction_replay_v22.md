# Post-hoc procedure correction replay

This note records a deterministic, post-hoc correction replay over qualified procedure projections from a prior synthetic v22 acquisition cohort. It is a mechanism check, not a frozen correction experiment or an independent held-out evaluation.

## Replay

The saved audit assembled learner-safe procedure projections from the v22 treatment qualification records. It applied an explicitly supplied text-prefix correction to one Generation 4 procedure, used one correction example and two disjoint qualification examples, then checked the corrected target, its obsolete version, and an unrelated procedure.

The correction receipt invalidated two dependent Generation 5/6 projections and preserved 15 unrelated projections. The corrected candidate passed 12/12 audit-generated deterministic cases, the superseded rule passed 0/12, and the unrelated procedure passed 12/12. These cases were checked against the reference executor; they were not sealed answers or independently scored novel tasks.

The revised archive and receipts were written with the typed file-persistence API. A fresh process reloaded the serialized artifacts, reverified correction lineage, and reproduced the same counts. The API reports no resident-memory write. This establishes serialization and process-boundary verification for the experiment-scoped artifact; it does not establish resident-memory persistence across a SentientOS restart.

## Evidence binding

The saved audit digest is `sha256:01bb00b2ccbaf6d52c4faf2ea84599c4395857b6236206871becf97dec5d212b`. The separate-process verification digest is `sha256:2237101ec79334136d69851ae48bc486d8570e72ce4ff02fc08e3fc82bdfd0b2`.

A fresh CPU-only verification of the saved file-persistence summary and its private derived artifacts reproduced the separate-process verification digest and the 12/0/12 counts. It did not open the cohort's sealed answer key or rerun the acquisition cohort.

The v22 frozen implementation pin for `experimental_procedural_skill_archive.py` remains unresolved: the available current implementation has a different digest from the frozen pin. This replay therefore does not establish implementation-level reproduction of v22 acquisition.

## Scope

The correction was explicitly supplied by the experimenter. This replay does not measure autonomous correction, independent generalization, lower acquisition cost, durable resident learning, or transfer to a new task family. The underlying v22 cohort and its score are unchanged by this post-hoc replay.
