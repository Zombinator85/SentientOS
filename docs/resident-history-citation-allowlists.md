# Resident history citation allowlists

The companion history intervention now narrows citation arrays in the structured response schema to the IDs relevant to its request. The model is given valid current evidence IDs, retrieved memory IDs, self-model claim IDs, and delivered epistemic state IDs instead of an unconstrained identifier field. This is a generation aid; the existing response parser and decision validator remain authoritative.

## Matched-condition behavior

The history intervention compares present, withheld, and restored history under matched controls. Its schema therefore uses the experiment protocol's fixed 
record_ids in every condition. The withheld condition still has an empty retrieved-history allowlist at validation time. If the model emits a fixed protocol ID in that condition, the validator rejects the citation because the record was not delivered. This retains a way to observe unsupported recall or guessing without changing 
response_schema_digest between conditions.

Current evidence, memory, self-model, and epistemic citation allowlists are derived from the request context. The intervention holds those inputs fixed across its matched conditions; their narrowed schema fields therefore remain matched as well. Any future path that varies those inputs between conditions must either preserve schema identity or explicitly revise the preregistered matched-control design.

## Evidence boundary

This change only constrains structured generation and retains existing validation. It does not establish that the model learned, remembered a withheld record, or improved through experience. No Hermes inference, GPU run, or learning claim is part of this code change. A fresh campaign plan and preflight must bind to the modified implementation before running an experiment; older launch cards remain bound to their original source revision.
