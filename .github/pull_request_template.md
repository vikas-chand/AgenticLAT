## Summary

Describe the user-visible or scientific behaviour this pull request changes.

## Kind of change

- [ ] Extension only (`extensions/<name>/`, copied from `extensions/_template`); nothing in `src/agenticlat`, a check
      or a default changes.
- [ ] An extension (or another analysis) moves into the engine (`src/agenticlat`).
- [ ] Engine fix, tests or documentation.

## Method defaults and checks

- [ ] No method default changed (background treatment, exposure, binning, reference time T0, thresholds).
- [ ] A changed default links the issue that discussed it first, and the reason is documented.
- [ ] No check is weakened, bypassed or removed (request refusals, input and identity checks, the products that
      `verify` binds).

## Tests and validation

- [ ] Tests added under `tests/`, runnable without the Fermitools where possible.
- [ ] The full suite passes: `PYTHONPATH=src python -m unittest discover -s tests`.
- [ ] Moving into the engine: one validation, either agreement with a published result (citation, numbers and
      tolerance) or a simulation that recovers known inputs.
- [ ] Every number added to `summary.json` comes from a file the run writes and that `verify` binds.
- [ ] Every new output key has an entry in `docs/PLUGIN_CONTRACT.md`; the skill is updated if agents must use it.

## Review

- [ ] Changes to the likelihood, exposure or detection logic: a second review is requested.

## Data and artifacts

- [ ] No data, run outputs, credentials, local paths or unpublished results are committed.
