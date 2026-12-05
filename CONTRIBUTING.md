# Contributing to the Fermi LAT Agent

## Extensions first
New analyses start as extensions (`extensions/README.md`): their own folder, run on verified runs with
`bin/agenticlat ext`, results labelled "unreviewed extension". Anyone (or any agent session) can write one; nothing in
the engine changes.

## From extension to engine: a pull request
A pull request that moves an extension (or any change) into `src/agenticlat` needs:
1. Tests (`tests/`), runnable without the Fermitools where possible; the full suite passes.
2. One validation: agreement with a published result (cite it; give the numbers and the tolerance) or a simulation
   that recovers known inputs.
3. An entry in `docs/PLUGIN_CONTRACT.md` for every new output key, and the skill updated if agents must use it.
4. No change to a method default (background, exposure, binning, T0, thresholds) without an issue discussing it
   first; defaults follow the LAT catalogues unless a reason is documented.
5. Every number it adds to `summary.json` comes from a file the run writes and that `verify` binds.
6. No data, credentials, local paths or unpublished results in the pull request.

A maintainer reviews the code and the validation; a second review for changes to the likelihood, exposure or
detection logic. Merged code gets the normal checks; its results become products.
