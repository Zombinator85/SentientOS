# Provisional affine skill composition

`sentientos.affine_skill_composition` provides bounded, deterministic
hypothesis generation for composing retained integer-affine procedures. It
can enumerate ordered pairs and select a relation when the supplied feedback
distinguishes exactly one candidate.

The returned candidates are provisional. The module does not acquire or
persist skills, confer authority, mark a procedure production-eligible, or
verify the provenance of its inputs. Callers remain responsible for loading
and checking retained records, transfer protocols, and evaluator-feedback
receipts. Cross-context composition requires an explicit protocol supplied by
the caller.

The focused tests check validation, composition order, single-label
disambiguation, and ambiguity handling with synthetic examples. They establish
software behavior only; they are not evidence of model learning, durable
retention, or transfer efficacy.
