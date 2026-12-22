# Hermes thinking-mode diagnostic result

## Question

In one small matched diagnostic, did enabling Hermes thinking mode coincide
with better exact probe answers when the prompt, model, and generation settings
were otherwise held fixed?

This is a six-task synthetic configuration diagnostic. It does not measure
SentientOS learning or general reasoning ability.

## Matched comparison

The saved protocol used Hermes 4 14B Q4_K_M for six tasks per condition. The
prompt bytes for each matched task were identical between conditions. The
model artifact, JSON output mode, context and generation budgets, temperature,
and `top_p` were also matched. Ollama thinking mode was the sole changed
setting. A CPU-only receipt audit verified the saved call metadata and file
digests; it did not decode prompts or completions or access answer keys.

| Measure | Thinking off | Thinking on |
| --- | ---: | ---: |
| Calls | 6 | 6 |
| Correct probes | 19/36 | 36/36 |
| Tasks with all probes correct | 1/6 | 6/6 |
| Reported relation correct | 6/6 | 6/6 |
| Expected content payload schema valid | 6/6 | 6/6 |
| Calls truncated | 0 | 0 |
| Completion tokens, min–max | 73–80 | 652–808 |
| Generation ceiling | 2,048 | 2,048 |

The independent scorer accepted the expected relation and six predictions
inside each content payload. For thinking-on outputs, a `json` wrapper was
detected around that payload, so the raw outer object did not match the
expected schema. The table's schema row refers to the validated content
payload, not the raw wrapper. This format detail does not change the reported
probe scores.

All twelve calls completed with a `stop` finish reason and no token-limit hit
or truncation. The observed thinking-off errors therefore were not explained
by truncated generations or an uncompleted backend call in this cohort. The
thinking-on condition used substantially more completion tokens.

## Evidence bindings

- Frozen protocol: `sha256:a517116259bc8603bb879edc292d7d92c7dd722a33c27981e14620292b7e1135`
- Independent score: `sha256:fcf69b6af38f1b8ee6eb9682dce5a00bba15cc6532de2c601c8d079ecb1f0149`
- Effective invocation metadata audit: `sha256:543d0840804af1c0a220d13c532a223a8471b36e6ea1ca7aef67663a4bd4f679`

The metadata audit checked the matched prompts, model identity, settings,
completion status, and saved receipt file digests. It emitted no prompt,
completion, or answer-key values. Private receipts, keys, frozen cohort files,
and machine-specific paths remain outside the repository.

## Limits

This result concerns six synthetic tasks from one family and one local model
artifact/runtime configuration. It does not explain every earlier Hermes
failure, establish broad model capability, demonstrate transfer, or show
SentientOS acquiring or retaining knowledge. The observed difference is a
reason to preserve thinking mode as an explicit diagnostic variable in any
future, separately authorized comparison.
