# Sequential Qualified Procedure Chain v2: Saved Result

This note summarizes a completed, privately held experiment using a fixed integer-affine procedure family. It records saved evidence that was checked for integrity; it does not report a new reproduction or a newly run cohort.

## Protocol in brief

The experiment used 13 sequential stages: one initial acquisition and 12 extensions. At each extension, the treatment arm could use records of earlier successful acquisitions; the control arm had no access to that history. Each stage archived its qualified procedure, and the next stage reused the preceding procedure. Stage boundaries included fresh process restarts. Held-out probes were independently scored after each stage.

The initial procedure family and source tasks were experimenter-specified. The experiment therefore measures cumulative procedure reuse and acquisition-feedback efficiency within that bounded family. It does not test autonomous source discovery.

## Saved results

- Both arms were exact on all 6 initial held-out probes.
- Across the 12 extensions, both arms were exact on all 72 held-out probes.
- Across all 13 stages, each arm was exact on 78 of 78 held-out probes.
- The history-enabled arm used 12 evaluator feedback labels across the extensions; the no-history control used 24. Including the initial stage, the totals were 13 and 26 labels.
- All 13 archive checkpoints and 65 recorded process identities were checked. Every stage boundary was marked as a fresh process restart, and each extension referenced the preceding archived procedure.

These counts describe the saved experiment's recorded outcomes. The feedback-label comparison excludes the cost of source acquisition, history creation and selection, verification, and qualification. It is not a full lifecycle cost comparison.

## Evidence handling

The original independent scoring audit read the sealed answer key to score held-out predictions. A separate read-only integration pass then checked the saved evidence without reopening that key. It passed 19 of 19 answer-free integrity checks covering recorded digests, cohort and stage bindings, pinned implementation revisions, checkpoint chains, process logs, and agreement between saved stage scores and the audit summary. Neither pass reran source attempts or executed model inference. Integrity validation of saved evidence is not independent reproduction of the experiment.

## Limits

This result is limited to the experimenter-defined integer-affine procedure family and its saved tasks. It does not establish general learning, autonomous task selection, model-weight learning, or broad transfer. The experiment made no resident or canonical memory writeback; its private archived procedures are not evidence of production memory behavior. The result does not establish that SentientOS's full acquisition process became more efficient once all setup, selection, verification, and qualification costs are counted.

The result is evidence of cumulative retention and reuse under the specified protocol. The broader cognition goal remains open.

## Public evidence digests

- Protocol: `d516678bcc9a7834f5adb4825bd23b03bec633af0a420b17b1818c40c41ef257`
- Freeze: `853cf912d014162139ce4f7a3634b8eda239b86680587b96ac38d009c9ff1d40`
- Execution freeze: `fab409ddc4616e8eb986033f5ed914e5a613bc9052c01fe4aa5030c80a6d5217`
- Independent audit: `453df5592bbb2c1ec14688606603c650be6fdd0259be24c52ae9fd07d5bd0221`
