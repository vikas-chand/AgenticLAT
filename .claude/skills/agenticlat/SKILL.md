---
name: agenticlat
description: Run a Fermi-LAT analysis of ONE gamma-ray burst (or other transient) end to end — data check, time-resolved unbinned likelihood, photon probabilities, flux decay fits, report with figures and summary.json. Use when asked to analyse LAT data for a burst, to compare a LAT light curve with a published or by-hand one, or when another agent sends an AgenticLAT request.json.
---

# Skill: AgenticLAT — LAT analysis of one event

**Purpose:** turn a request (burst, T0, position, FT1/FT2 files, time windows) into a checked LAT light curve,
photon list and decay fit. **Audience:** an AI agent (Claude Code, Codex) or a host agent calling the CLI.
**Time required:** ~1 min to prepare; ~35 s per window, run 4–6 windows in parallel. **Reusable:** any LAT
transient with FT1/FT2 on disk. One event per run; loop over events yourself for a sample.

The run is autonomous (no human gates). It stops by itself on a refusal (exit 2) or a failure (exit 1).

## Inputs (request.json; relative paths resolve against the request's folder)
```yaml
event:    {name: "GRB 260226A", t0_met: 793795080.0, ra_deg: 41.93, dec_deg: 7.73, position_source: "GCN ..."}
data:     {ft1: path, ft2: path}            # on disk; never download without the user's OK
analysis:
  irf_key: p8_transient020e                 # GtBurst key -> P8R3_TRANSIENT020E_V3
  roi_deg: 12, zmax_deg: 100, emin_mev: 100, emax_mev: 100000
  ts_detect: 25                             # below: 95% UL with index -2
  diffuse: free                             # free | fixed (galactic + isotropic norms at 1)
  catalog_xml: path to a 4FGL XML
  windows: [{name: BB1, t0: 16.80, t1: 24.06}, ...]   # s from event.t0_met
evolution: {t0_met: ..., t0_source: "..."}  # optional decay T0 (else event T0)
reference: {table: reference.ecsv, label: "..."}       # optional; columns name,t0,t1,TS,index,index_err,flux,flux_err
```

## Outputs (all under --out DIR)
`check_data.json`, `prepare/`, `fits/<window>.json` (+ work folders), `report/lightcurve.ecsv`,
`report/comparison.ecsv`, `report/figA_lightcurve.*`, `report/fig_agent_vs_reference.*`, `report/photons.ecsv`,
`report/figB_photons.*`, `report/evolution.json`, `report/figC_decay.*`, and `summary.json` (the contract
response: status, products with sha256, headline numbers, warnings).

## One command
```bash
bin/agenticlat run --request REQ.json --out runs/EVENT --jobs 6 [--t0-met MET --t0-source "..."]
```
`bin/agenticlat` activates the conda env (fermitools need an *activated* env: a bare interpreter aborts on
`import pyLikelihood`). Exit codes: 0 ok, 1 failed, 2 refused.

## Phase 1 — data check (`check-data`)
Files exist; event class, ROI, energy range and time span of FT1; FT2 cadence and coverage; T0 against the file
TRIGTIME; the analysis ROI must lie wholly inside the file ROI.
VERIFY: `python -c "import json;d=json.load(open('runs/EVENT/check_data.json'));print(d['status']);[print(f) for f in d['findings'] if f['level']!='ok']"`

## Phase 2 — preparation (`prepare`)
gtselect + gtmktime (quality, ROI-zenith), field sources frozen from the catalogue, per-window counts and good time.
Refuses unless Phase 1 passed for this exact request.
VERIFY: recount events per window from `prepare/selected_gti.fits` (end point inclusive) and compare with the printed N.

## Phase 3 — likelihood per window (`fit`)
gtburst LATData chain, PowerLaw2 source, diffuse + frozen field, TS, fluxes, 95% UL below ts_detect, gtsrcprob with
an assert that the GRB column exists. Never overwrites a finished window.
VERIFY: every `fits/*.json` has status ok; with a reference, `report/comparison.ecsv` TS and flux ratios near 1.

## Phase 4 — photons (`photons`)
Per-photon P(GRB) from each window's model; highest-energy and first photons with P > 0.9; Fig B.
VERIFY: sum of P(GRB) over photons ≈ sum of Npred(GRB) over windows (both in `report/`).

## Phase 5 — decay (`evolution`)
PL and BPL fitted from the peak window on, models averaged over each window, AIC choice, T0 stated, T0 scan; Fig C.
VERIFY: `python -c "import json;d=json.load(open('runs/EVENT/report/evolution.json'));print(d['T0_decay_MET'],d['T0_decay_source'],d['preferred'])"`

## Quality checklist
- [ ] check-data status ok; warnings read (short windows, T0 differences)
- [ ] all windows fitted; indices fixed or at a fit limit are flagged in Fig A, not reported as measurements
- [ ] T0 for the decay stated (GBM trigger unless the user says otherwise) and the T0 scan shown
- [ ] one plotted point re-derived from `fits/<window>.json`
- [ ] summary.json status ok and its products' sha256 match the files

## Common pitfalls
- **Partly overlapping ROI cones** abort gtexpmap (`RoiCuts::sortCuts`): use the FT1 ROI centre as the position.
- **Background normalisations:** both LAT GRB catalogues fix the Galactic normalisation at 1 and fit the isotropic one
  (2013ApJS..209...11A Sect. 3.2; 2019ApJ...878...52A) — `diffuse: galactic_fixed`. Fixing the isotropic too raises
  TS by tens of percent but barely changes flux or index (tested on four bursts, 26 Nov).
- **Windows shorter than one 30-s FT2 row** get exposure from a fraction of a row; prefer a 1-s pointing file if available.
- **T0:** the FT1 TRIGTIME can be a rounded value (GRB 260226A: 793795080.0 vs GBM 793795080.958).
- **Windows from Bayesian blocks** end exactly on a photon: count end points inclusively.
- **gtburst may freeze the index** at -2 for windows with a handful of photons.
- **Downloads:** the FSSC data server may be down; use data on disk and ask before any download.

## Hand-off
`summary.json` is the response a host agent reads (see the plugin contract). Light curves feed population work
(loop over events) or afterglow modelling.
