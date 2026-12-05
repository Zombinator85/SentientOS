# Formal Specification + Model Checking Wing

This directory contains bounded Python state-space checkers, JSON model configurations, and non-executable design notes for selected SentientOS control surfaces. The `.tla` files are not TLC inputs; the executable checker is `sentientos/formal_verification.py`.

## Included models

- `runtime_governor`
- `audit_reanchor`
- `federated_governance`
- `pulse_trust_epoch`

## Runbook

```bash
python -m sentientos.ops verify formal
python -m sentientos.ops verify formal --json
python -m sentientos.ops verify formal --spec runtime_governor
python scripts/formal_check.py --repo-root . --json
```

Artifacts are written to `glow/formal/`:

- `formal_check_summary.json`
- `formal_check_manifest.json`

The executable checks are bounded for deterministic CI/dev execution and complement (do not replace) runtime simulation and baseline federation suites. A manifest hashes the model inputs and design notes; it does not claim that TLC or another TLA+ engine checked them.
