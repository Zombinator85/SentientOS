# Novel related operator profile preflight

## Status

This change adds bounded cohort-preparation and protocol-binding support for two
related text procedure profiles. It is implementation and fixture validation
only. No acquisition run, procedure qualification, independent score, or
developmental improvement is reported.

## Profiles

- `conditional-modulo3`: one conditional rewrite followed by a modulo-3
  terminal predicate.
- `double-conditional-modulo3`: two conditional rewrites followed by a
  modulo-3 terminal predicate.

The generator derives balanced predicate classes from each task's rewrite
structure. The schedule is frozen into the cycle protocol and roster, and the
independent scorer checks the declared operator profile and minimum grammar
depth.

## Validation

Focused CPU tests checked that profile candidates are searchable, profile
classes are balanced, minimum-depth audits accept the generated candidates,
rosters bind the schedule, the lifecycle protocol binds it, and the custodian
validates and forwards it. These tests use fixtures and do not establish
acquisition efficacy.

## Evidence boundary

A future experiment must freeze its cohort and implementation pins before
running acquisition. It must independently score qualification and held-out
performance, preserve matched controls, and account for complete lifecycle
costs. This preflight change is not evidence that SentientOS learned a new
procedure or improved its acquisition process.
