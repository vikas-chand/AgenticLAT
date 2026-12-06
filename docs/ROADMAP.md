# Roadmap

Planned work after the version described in the paper, in the order the PI set (5 Dec 2026).

## 1. LAT systematics and engine robustness (before any population run)
- Systematic uncertainties per run: effective-area bracketing as recommended by the LAT team, the background treatment
  (both free, both fixed, a prior on the isotropic template), T0 and binning, spacecraft-file cadence.
- Energy dispersion in the likelihood, and an option to analyse standard LAT events below 100 MeV (they reach 30 MeV; the
  public Galactic model starts at 50 MeV).
- A warning when the good time ends at a limb crossing, suggesting the limb option.
- Revalidation on the ten-burst pilot.

## 2. The fast-component afterglow search (paper 2)
- The LATENT screen on all bursts of the LAT GRB catalogue (data downloaded): a change in the temporal decay index and a
  soft or curved LAT spectrum; a test for a second temporal break.
- Joint analyses of the flagged bursts with LLE data where available, and with GBM data from a planned GBM agent, as
  Banerjee et al. (2026) did for GRB 260226A.
- Calibration simulations for the curvature and break preferences (cluster).

## 3. Evaluation and governance
- Human scoring of the agent behaviour pilot; repeated passes per host for a reliability estimate.
- Repository governance for outside contributions (pull-request review, protection against automated contributions).

## Before the public release (checklist)
- Vendored tools of the PI's Two_Breaks harness used by the literature step (PI, 6 Dec 2026): `ads_sweep.py` and
  `gcn_identity.py` are byte copies in `scripts/vendor/two_breaks/` (copied 6 Dec 2026; source and MD5 in each header,
  checked by `tests/test_literature.py`; no string of `notes/release_forbidden.txt`). At release: compare the MD5s with
  the PI's current copies, settle their attribution and licence, and add the literature step's files
  (`skills/latent-literature/`, `scripts/literature_collect.py`, `scripts/vendor/`, `schemas/literature_*.schema.json`)
  to the approved file list of the public repository.

- v1.1: the engine's run figures (src/agenticlat/style.py, report.py) move to the standard PlotHelper style
  (src/latent_plot, the PI's plot_style.py) used by the paper and the event reports; it changes the engine code hash,
  so it waits until after the v1.0.0 paper runs (PI, 6 Dec 2026).
