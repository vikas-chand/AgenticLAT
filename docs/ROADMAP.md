# Roadmap

Planned work after the version described in the paper, in the order the PI set (5 Dec 2026).

## 1. LAT systematics and engine robustness (before any population run)
- Systematic uncertainties per run: effective-area bracketing as recommended by the LAT team, the background treatment
  (both free, both fixed, a prior on the isotropic template), T0 and binning, spacecraft-file cadence.
- Energy dispersion in the likelihood, and an option to analyse standard LAT events below 100 MeV (they reach 30 MeV; the
  public Galactic model starts at 50 MeV).
- Position radii from TS contours where the TS surface is not parabolic (the check in `scripts/localization_consistency.py`
  flags 3 of 28 paper runs).
- A warning when the good time ends at a limb crossing, suggesting the limb option.
- A run with a requested window that has no exposure completes with that window flagged instead of failing the report.
- Bayesian blocks on the photon arrival times as an automatic binning option (the scheme of the PI's earlier
  single-burst analyses; today such windows are supplied in the request).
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
