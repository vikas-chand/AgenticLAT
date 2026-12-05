# high_energy_photons
- What it computes: the photons above an energy (default 1 GeV) with P(GRB) above a threshold (default 0.9).
- Inputs: report/photons.ecsv of a finished run.
- Assumptions and limits: P comes from the run's window models; times are from the run's window T0.
- How it was checked: tests/test_extensions.py runs it on a synthetic photon table.
- Status: unreviewed example.
