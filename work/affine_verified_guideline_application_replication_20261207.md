# Affine Verified-Guideline Application Replication (2026-12-07)

## Question

Does presenting a uniquely applicable, verifier-selected affine rule improve Hermes's answers on fresh probes, compared with the same task and support examples without that rule?

This followed a first affine pilot with a positive result. The replication used a second fresh cohort and the same pinned model, prompt construction, bounded support verifier, receipt checks, and scoring procedure. The two cohorts each contained three positive target tasks and six negative contexts. The negative treatment was an alias of its control because the verifier selected no rule there; those rows are not independent treatment calls.

## Results

| Cohort | Positive control | Positive selected rule | Positive task W/T/L | Negative control |
| --- | ---: | ---: | ---: | ---: |
| Pilot | 0/36 | 8/36 | 1/2/0 | 0/72 |
| Fresh replication | 0/36 | 0/36 | 0/3/0 | 0/72 |
| Combined | 0/72 | 8/72 (11.1%) | 1/5/0 | 0/144 |

The selected rule helped on one of six positive tasks in the pilot and on none of the three replication tasks. Across positive probes, the treatment produced 8 correct answers, 16 wrong answers, and 48 abstentions; control produced 36 wrong answers and 36 abstentions. Thus the combined treatment has eight more correct answers and twelve more abstentions, with twenty fewer wrong answers, but all of the correctness gain came from the pilot. The replication itself was a tie in overall correct count: 0/36 versus 0/36.

Across all 216 probe positions per arm, control scored 0/216 and the selected condition 8/216. The six negative contexts scored 0/144; selected-rule outputs there reused controls because the applicability certificate selected nothing. The model frequently answered incorrectly, and the treatment effect did not replicate. These results do not establish reliable affine-rule transfer.

## Procedure and limits

The verifier re-induced a unique affine hypothesis from each target's public support and required an exact family/mechanism match to a source candidate. It read no target answer keys. The selected-rule and no-guideline prompts were token-matched task by task. There were 12 governed calls per cohort; all receipts were verified before scoring opened the keys. Candidate selection was deterministic and bounded, not performed by Hermes.

A later provenance audit found a design limitation in both cohorts: each positive target reused the exact four support examples used to induce its source candidate. The probe inputs were held out, but the support evidence was shared. These results measure whether an explicit rule summary changes answers when the model already sees the same examples; they are not independent-support transfer. The two cohorts also reused the same three affine mappings, varying support/probe draws but not mapping identities. A corrected, disjoint-support comparison is reported in [Affine rule use with independent support](affine_disjoint_support_application_20261207.md).

This is a small, synthetic, exploratory replication. It has six positive tasks across two fresh cohorts, low absolute answer accuracy, and only one task-level win. Do not integrate this mechanism into resident cognition based on these data. The corrected independent-support cohorts also produced only 1/72 positive answers versus 0/72 controls, with one input-copy error and no replication of the single correct answer. The appropriate next step is broader preregistered evaluation across more rule identities and independently sampled support, not adoption.

## Provenance

### Pilot

- Context manifest: `sha256:ca041b0887b46a6156db8d437caab6641c6b83c7736a751d8353c2c4e197b47d`
- Source bank: `sha256:a95c2b7a6106046ca2fdbe81bcc6612574bc9f7b1fdbe7d29390ee32e1d8388d`
- Applicability reference: `sha256:3d0a099134de2cc19c1fd2810c9de29104e7c1e4cf9a497c2b5854e14737f524`
- Certificate audit: `sha256:f5caa1965756073568f7cfbda0aff6c0fc6f2390d46ec7fe9cd3909f1b4eb71b`
- Answer prompts: `sha256:d7a754c3b77b68dd099eb568cedeabf8505f511f37c4aa1b2b0bfc25004c473d`
- Answer run: `89c780930ca041c60279be609477c543152b5a36230d4c4d5dd5bd849ea1df9f`
- Receipt set: `sha256:7341e5bda3b71c21790979fdc532770001686683f629e8d828685a2332357fda`
- Score: `eba684c59898915936989c1301efd0e02bd34f91c62192c565714d18c261dfd3`

### Fresh replication

- Context manifest: `sha256:6f97e7695f7d810a000109a0042d4b8579c3639addbf8b5ebbaf8555aef28416`
- Source bank: `sha256:e79272afbe12c6f4e7c91baedbfe0bedae83f0bff92e1fe1d6f4c15c327d593a`
- Applicability reference: `sha256:ed1baf72ea67dd50437339b5c242d3f52a5685c8ef44ac29a278da2208fac08b`
- Certificate audit: `sha256:ba10b518899b307bf4fb2e1ff275dab0c14a4435c738be1bcb3f967a700ee9ce`
- Answer prompts: `sha256:48716374cf96de332d46d0ff6960d1a3efa754b8857a9f099f48988a9f4546f3`
- Answer run: `4b56112d37b4d9d9c0c654043d3b1337f715b5b3da02091645c64f2311ae83ba`
- Receipt set: `sha256:48e79d86c4efc511b3e93ebf1e7dc9884715e452a95c3ef280e2256a5e6ba69b`
- Score: `7a40b4e1f443426ebdfc3e08c505e60fa9d342a5cbf94834db6355e44b796ee8`

Raw prompts, completions, vectors, and keys remain in the private WSL experiment store. Inference used Hermes 4 14B Q4_K_M with 40 GPU layers; tokenizer service was CPU-only. No resident behavior changed, and no candidate gained execution or adoption authority.
