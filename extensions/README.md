# Extensions: unreviewed analyses on top of a verified run

The engine (`src/agenticlat`) does what its contract says and refuses the rest. A request it does not support can
become an **extension**, written by the user or by the agent, without touching the engine or its checks.

## Rules
1. An extension lives in its own folder `extensions/<name>/` (lower case, digits, `_`), copied from `_template/`:
   `extension.json`, `run.py` (`def main(run, out, args) -> dict`), `README.md`, `test_<name>.py`.
2. It reads a finished run only through `run.path(...)` / `run.json(...)` (each input is hashed) and writes only into
   `out` (`<run>/extensions/<name>/`). It never edits `src/agenticlat`, a check, a request default or a core product.
3. Run it with `bin/agenticlat ext <name> --out <run> [-- args]`. The run must verify first (products bound, run
   complete). Afterwards every core product is re-hashed (a change fails the extension) and the framework writes
   `manifest.json`: hashes of the extension's code, the inputs it read and its outputs, labelled
   "unreviewed extension". `bin/agenticlat verify --out <run>` reports each extension as BOUND, DRIFTED,
   CODE_CHANGED or FAILED.
4. Results of an extension are labelled as such wherever they are reported: they are not validated products.
5. An existing result folder is never overwritten (copy the run, or remove that folder deliberately).

## Becoming part of the engine
Through a reviewed pull request (see `CONTRIBUTING.md`): tests, one validation against a published result or a
simulation, an entry in `docs/PLUGIN_CONTRACT.md`, and no change to a default without discussion. Once merged into
the engine it gets the normal checks and its results become products.

## Example
`high_energy_photons`: photons above an energy with P(GRB) above a threshold, from the run's photon table.
`bin/agenticlat ext high_energy_photons --out runs/<event> -- --emin 1000 --pmin 0.9`
