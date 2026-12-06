---
name: fermi-lat-agent
description: Run a Fermi-LAT analysis of ONE gamma-ray burst (or other transient) end to end — data check, time-resolved unbinned likelihood, photon probabilities, flux decay fits, report with figures and summary.json. Use when asked to analyse LAT data for a burst, to compare a LAT light curve with a published or by-hand one, or when another agent sends an AgenticLAT request.json.
---

# Skill: Fermi LAT Agent — LAT analysis of one event

**Purpose:** turn a request (burst, T0, position, FT1/FT2 files, time windows) into a checked LAT light curve,
photon list and decay fit. **Audience:** an AI agent (Claude Code, Codex) or a host agent calling the CLI.
**Time required:** ~1 min to prepare; ~35 s per window, run 4–6 windows in parallel. **Reusable:** any LAT
transient with FT1/FT2 on disk. One event per run; loop over events yourself for a sample.

The run is autonomous (no human gates). It stops by itself on a refusal (exit 2) or a failure (exit 1).

## Inputs (request.json; relative paths resolve against the request's folder)
```yaml
event:    {name: "GRB 260226A", t0_met: 793795080.0, ra_deg: 41.93, dec_deg: 7.73, position_source: "GCN ...",
           trigger_met: 793795080.958}             # timing origin (onset, duration): the GBM TRIGTIME; else t0_met
data:     {ft1: path or [paths], ft2: path, ft2_fine: path}   # on disk; time-partitioned FT1 files are fine;
                                                  # ft2_fine = 1-s pointing file; never download without OK
analysis:
  irf_key: p8_transient020e                 # GtBurst key -> P8R3_TRANSIENT020E_V3
  roi_deg: 12, zmax_deg: 100, emin_mev: 100, emax_mev: 100000
  ts_detect: 10                             # below: 95% UL with index -2 (2nd LAT GRB catalogue)
  diffuse: galactic_fixed                   # LAT catalogues: Galactic at 1, isotropic fitted | free | fixed | isotropic_prior
  exposure: direct                          # direct FT2 integration | cube (gtltcube)
  roicut: true                              # false = limb mode (photon zenith cut, same cut in the cube; needs exposure cube)
  catalog_xml: path to a 4FGL XML
  windows: auto                             # or [{name: BB1, t0: 16.80, t1: 24.06}, ...] in s from event.t0_met
  binning: {span: [0, 2500], scheme: log_merge, min_photons: auto}   # auto: 3/5/10 photons with P>0.9 per bin
  # scheme bblocks: astropy bayesian_blocks(fitness='events', p0: 1e-3) on bb_input: event_file (default) = all events
  #   of data.ft1, all event classes, cut as the PI's s01h (good time, E >= 100 MeV, span) and to roi_deg;
  #   analysis_class = the selected analysis-class events; p_min_photons = photons with P > p_min
evolution: {t0_met: ..., t0_source: "...", flux_kind: photon}  # optional decay T0 (else event T0); photon | energy
reference: {table: reference.ecsv, label: "..."}       # optional; columns name,t0,t1,TS,index,index_err,flux,flux_err
```

## Outputs (all under --out DIR)
`check_data.json`, `prepare/`, `fits/<window>.json` (+ work folders), `report/lightcurve.ecsv`,
`report/comparison.ecsv`, `report/figA_lightcurve.*`, `report/fig_agent_vs_reference.*`, `report/photons.ecsv`,
`report/figB_photons.*`, `report/evolution.json`, `report/figC_decay.*`, `prepare/binning.json`,
`report/spectral_models.ecsv`, `report/timing.json`, `report/localization.json`, `report/issues.md`, and
`summary.json` (the contract response: run_status, per-step exit codes, products with sha256, headline numbers,
warnings, issues).
`run_status` is `running` mid-chain, then `complete` or `partial` (a failed optional step, a failed parent or
light-curve window, a window without an upper limit); `refused` or `failed` in the minimal summary of a run that
stopped early. Report a partial run as partial, naming the failed steps from `stages`. A window with no exposure (no
good time, e.g. after the ROI reached the zenith limit) is set aside, flagged `no_exposure` in the light curve with no
flux or limit, and listed in the issues; the run still completes.

## Issue report (read it after every run)
`summary.json` `issues` and `report/issues.md` list each issue: step, window or product, attempts (optimisers or tools
with return codes), error, how it was handled, `needs_PI_action` and a one-line request. Refusals carry the reason and
a suggested fix; unreliable localization radii, upper-limit fallbacks to the Bayesian value and an isotropic
normalisation at a bound in the null fit are listed too (the last two as handled, informative).
When the run is partial, refused or failed, or any issue has `needs_PI_action` true: send `report/issues.md` to the user
(or the `issues_<UTC>.md` the run names) and ask for feedback on each request before going further. Results that do not
depend on the issues may still be reported, labelled with the run status. Do not work around an issue yourself.

## Questions to the PI (Ask-PI; campaign steps)
Before any question goes to the PI (writing a request, reading an issue report), search the record first: this skill,
then the lessons catalogue `notes/CAT231_LESSONS.md` and the PI's dated decisions, then the whole corpus
(`python3 scripts/ask_pi_log.py search --step request "<question>"`). An answer on the record is applied and cited,
never asked; only a miss (or the remainder of a partial answer) goes to him, as a derived proposal where one can be
made. Log every intended question, hit or miss (`python3 scripts/ask_pi_log.py log ...`). An issue item with
`needs_PI_action` is still sent (above), with what the record says, logged with `--sent-by-rule`. Protocol:
`.claude/agents/ask-pi.md`. The run itself has no human gates; this concerns the agent's own questions.

## One command
```bash
bin/agenticlat run --request REQ.json --out runs/EVENT --jobs 6 [--t0-met MET --t0-source "..."]
```
`bin/agenticlat` activates the conda env (fermitools need an *activated* env: a bare interpreter aborts on
`import pyLikelihood`). Exit codes: 0 ok (read `run_status`: complete or partial), 1 failed, 2 refused.
Required steps (check-data, prepare, bin, fit, report) stop the run on failure, with an issue report; a light-curve
window that fails with all three optimisers is set aside and the run goes on, partial. Optional steps (spectra,
photons, evolution, timing, soft, localize) are recorded in `stages` and the run goes on. `--t0-met` on `run` sets the decay
origin only. A cached result whose identity (package code, Fermitools packages, request, resolved settings, input files
including the diffuse templates, window, events) differs is refused,
never reused: use a new --out folder.

## Phase 1 — data check (`check-data`)
Files exist; event class, ROI, energy range and time span of FT1; FT2 cadence and coverage; T0 against the file
TRIGTIME; the analysis ROI must lie wholly inside the file ROI.
VERIFY: `python -c "import json;d=json.load(open('runs/EVENT/check_data.json'));print(d['status']);[print(f) for f in d['findings'] if f['level']!='ok']"`

## Phase 2 — preparation (`prepare`)
gtselect + gtmktime (quality, ROI-zenith), field sources frozen from the catalogue, per-window counts and good time.
Refuses unless Phase 1 passed for this exact request.
VERIFY: recount events per window from `prepare/selected_gti.fits` (end point inclusive) and compare with the printed N.

## Phase 2b — automatic bins (`bin`, when windows = auto)
The whole span (window INT) is fitted first; photons with P(GRB) > 0.9 define the bins: log grid merged until
each bin has >= N of them (2nd catalogue), or a bin every N (`scheme: photons`). N = 3/5/10, or auto by count.
VERIFY: `python -c "import json;b=json.load(open('runs/EVENT/prepare/binning.json'));print(b['n_min_used'],len(b['windows']),min(w['n_P_gt_pmin_INT'] for w in b['windows']))"` (minimum >= N)

## Phase 3 — likelihood per window (`fit`)
gtburst LATData chain, PowerLaw2 source, diffuse + frozen field, TS, fluxes, 95% UL below ts_detect, gtsrcprob with
an assert that the GRB column exists. Never overwrites a finished window.
- Fits use Minuit, as gtburst does. A fit counts as converged only with return code 0. If Minuit fails, the fit restarts
  from the same values with NewMinuit, then with DRMNFB followed by NewMinuit. `optimizer` in `fits/<window>.json`
  names the step that converged; the summary lists every fit that needed a fallback.
- The model without the GRB (the null fit behind TS) is refitted the same way; `null_fit` records its convergence.
- Two TS per window. `TS`: isotropic normalisation free within the gtburst bounds [0.1, 10]; detections and upper
  limits use it. `TS_bkg_constrained`: both models refitted with a Gaussian prior (mean 1, sigma 0.15) on the isotropic
  template normalisation. This follows the 1st LAT GRB catalog only loosely: the catalog puts its 15% prior on the
  BKGE background estimate, which the public Fermitools lack. `detection_depends_on_background` marks windows where the two disagree about
  TS >= ts_detect.
VERIFY: every `fits/*.json` has status ok; with a reference, `report/comparison.ecsv` TS and flux ratios near 1.

## Phase 4 — photons (`photons`)
Per-photon P(GRB) from each window's model; highest-energy and first photons with P > 0.9; Fig B.
VERIFY: sum of P(GRB) over photons ≈ sum of Npred(GRB) over windows (both in `report/`).

## Phase 3b — spectral models (`spectra`)
Windows with TS >= 25 and N >= 15 are refitted with a PL x exponential cutoff and a broken PL; a model with a
parameter at a fit limit is never preferred (a 15-photon "cutoff" at the band edge is not a cutoff).
VERIFY: `report/spectral_models.ecsv` — any preferred curvature has finite errors and no limit flags.

## Phase 5 — decay (`evolution`)
PL and BPL from the peak window on, AIC choice, T0 stated, T0 scan; Fig C. Main result (`profile_fit` in
evolution.json, `decay` in summary.json): the sum of each window's profile likelihood of the photon flux, upper-limit
windows included, each window's prediction weighted by the exposure within the window (gtexposure per pointing-file
row, effective area weighted with the window's fitted index; the likelihood itself already folds the exposure into
each window's flux for a source constant in the window). Errors are likelihood-ratio intervals (Delta S = 1),
asymmetric where the profiles are. Beside it, for the catalogue comparison: chi2 on the flux points with the model
averaged over good time (`decay.chi2_fit`). Quote the late index with its statistical error AND its T0-scan range
(`decay.T0_scan_range`). Energy flux (`evolution.flux_kind`): chi2 only. `adequacy` (chi2, dof, nominal p) is separate
from the AIC preference and is descriptive only: a preferred model can still fit poorly.
VERIFY: `python -c "import json;d=json.load(open('runs/EVENT/report/evolution.json'));print(d['T0_decay_MET'],d['T0_decay_source'],d['preferred'],d['adequacy'])"`

## Phase 6 — timing (`timing`) and position (`localize`)
Onset = first photon with P > 0.9 after the timing origin (event.trigger_met = GBM TRIGTIME, else event T0; never the decay origin;
independent of the decay T0), with the catalogue uncertainty (t2 - t1)/2 and the window whose model gave that photon
its P: the onset depends on the binning, so report the window with it. LAT T05/T95/T90 from the P-weighted (and effective-area corrected) cumulative
distribution: related to, not the same as, the 1st-catalogue estimator; errors are conditional on the analysed
windows. T95 is a lower limit while the last window is a detection. Weak sources give 'unavailable', not a crash.
Position: Fermitools gtfindsrc with photons > 200 MeV (bias near 100 MeV); radius = gtfindsrc's, or the gttsmap 90% contour
where the parabolic check fails. A bright window caps the stock gttsmap test source; its map is then replaced by the
PI's profile_grid.run_map (native pyLikelihood TS map, same grid; `radius_source` "profile_grid (PI's earlier code)").
`radius_reliable: false` means do not quote it (an issue asks the PI). Statistical radii only.
VERIFY: `python -c "import json;l=json.load(open('runs/EVENT/report/localization.json'));print(l['offset_from_request_deg'],l['stat_radii_deg']['0.9'])"` (offset vs r90)

## Phase 6b — soft component (`soft`)
After the peak, a window of >= 40 s over consecutive bins, starting and ending on a measured index, with measured bins
covering >= half of it: flag the burst if the weighted mean photon index is <= -3 and >= 2 sigma softer than -2.5
(GRB 260226A-like long, soft LAT emission; typical extended emission has an index near -2). `flagged` is true, false,
or null (= not tested; never count it as a negative). The 2-sigma score is local: quote `trials.p_value` (Monte Carlo
over the measured indices at -2.5, correcting for the many overlapping spans) and never the local score as a
significance. A retrieval flag, not proof of a second component; GRB 260226A was used to develop it, so it is not an
independent test case.
VERIFY: `python -c "import json;d=json.load(open('runs/EVENT/report/soft_component.json'));print(d['status'],d['flagged'])"`

## Benchmark against the LAT GRB catalog (many events)
`bin/agenticlat catalog-requests --catalog fermilgrb.csv --data-root DATA --out runs/bench/requests` writes, per burst,
the catalog's own windows (GBM, LAT, BEST; the catalog's event class; limb mode above zenith 88 deg) and an automatic
request; `bin/agenticlat batch runs/bench/requests/*.json --out-root runs/bench` runs them (finished runs are skipped);
`bin/agenticlat catalog-compare --runs runs/bench --catalog fermilgrb.csv --out runs/bench/compare` tabulates agent vs
catalog and writes NARRATIVE.md per run. On a cluster: hpc/ scripts, one burst per array task — only through the
channel the user names, never on a login node.

## Requests outside the engine: extensions
If the user asks for an analysis the engine does not do, say so, then offer an extension (do not edit
`src/agenticlat`, a check or a default to make it fit). Copy `extensions/_template` to `extensions/<name>/`, write
`run.py` (`main(run, out, args)`: read inputs only through `run.path` / `run.json`, write only into `out`), a README
and a test; run `bin/agenticlat ext <name> --out <run> [-- args]` on a verified, complete run. The framework writes the
manifest (hashes of code, inputs, outputs). In the answer, label every number from it "unreviewed extension". The
path into the engine is a pull request with tests and a validation (`CONTRIBUTING.md`).

## Quality checklist
- [ ] check-data status ok; warnings read (short windows, T0 differences)
- [ ] LAT emission claimed only when `headline.lat_detection.status` is `established` (TS >= 25 and >= 3 photons with
      P > 0.9 in one fixed window); light-curve points with TS >= 10 alone do not establish it
- [ ] a preferred curved spectrum is called a preference (Delta AIC > 2), not a detection
- [ ] all windows fitted; indices fixed or at a fit limit are flagged in Fig A, not reported as measurements
- [ ] T0 for the decay stated (GBM trigger unless the user says otherwise) and the T0 scan shown
- [ ] one plotted point re-derived from `fits/<window>.json`
- [ ] summary.json run_status complete (or partial with the failed steps named) and `agenticlat verify` passes
- [ ] report/issues.md read; if the run is not complete or an issue needs the PI's action, it was sent to the user
      and feedback asked for
- [ ] warnings read: failed parent windows, extended template sources in the field, null-fit or bound diagnostics,
      fallback optimisers, windows whose detection depends on the background treatment

## Common pitfalls
- **Partly overlapping ROI cones** abort gtexpmap (`RoiCuts::sortCuts`): use the FT1 ROI centre as the position.
- **Background normalisations follow gtburst** (`diffuse: galactic_fixed`): the Galactic template fixed at 1 (gtburst's
  default `galactic_model='template (fixed norm.)'`) and the isotropic template free within [0.1, 10] with no prior
  (gtburst `'isotr template'`; GtBurst/LikelihoodComponent.py). Both LAT GRB catalogues also fix the Galactic
  normalisation at 1 (2013ApJS..209...11A Sect. 3.2; 2019ApJ...878...52A); 1FLGC fitted its non-public BKGE estimate
  with a ~15% prior for Transient-class data, so the engine reports `TS_bkg_constrained` (prior N(1, 0.15)) beside the
  gtburst TS. Other treatments (`free`, `fixed`, `isotropic_prior`) are options to try, not the default. Fixing the isotropic too raises
  TS by tens of percent but barely changes flux or index (tested on four bursts, 26 Nov).
- **Windows shorter than one 30-s FT2 row** get exposure from a fraction of a row; prefer a 1-s pointing file if available.
- **T0:** the FT1 TRIGTIME can be a rounded value (GRB 260226A: 793795080.0 vs GBM 793795080.958).
- **Windows from Bayesian blocks** end exactly on a photon: count end points inclusively.
- **gtburst may freeze the index** at -2 for windows with a handful of photons.
- **The decay index depends on the binning:** coarse bins over the peak smooth the steep early decay
  (GRB 260226A: alpha1 = 7.6 with Bayesian-block windows, 4.9 with catalogue log bins); alpha2 is robust.
- **Bayesian-block windows start on a photon:** gtselect drops it at the boundary; take onset and duration
  from an automatic run, not from Bayesian-block windows.
- **Downloads:** the FSSC data server may be down; use data on disk and ask before any download.
- **Limb bursts** (source zenith > zmax - ROI): the ROI cut leaves no good time; check-data refuses and names limb mode.
  In limb mode, check the isotropic normalisation: at its upper bound (GRB 190114C: 10) TS and P(GRB) are suspect.
- **Extended 4FGL sources with a spatial template** (22 SpatialMap sources) are not in the sky model; prepare and
  summary.json warn when one lies within the field. Treat such a field as preliminary.
- **TS vs the LAT GRB catalog:** flux and index agree within a few percent, TS does not — it depends on how the
  isotropic background is constrained (free: ~30% lower; 15% prior: ~10% higher). Report it, do not tune to it.
- **TS in windows of seconds depends on the background treatment.** The data do not constrain the isotropic
  normalisation there: the fit with the GRB puts it at the lower bound (0.1), the fit without it at the upper bound
  (10), so TS is set by the bounds (widening them to [0.001, 1000] lowered TS 2-4x on two bursts, 29 Nov). Quote TS for
  short windows together with `TS_bkg_constrained`, and say which one a detection rests on.
- **Near the limb, good-time conventions differ:** GRB 190114C's catalog GBM-window flux is consistent with good time
  ending near 40 s, but a flux ratio cannot prove it; the catalog GTIs are needed.
- **Exposure:** "cube and direct agree with a 1-s pointing file" is a consistency statement, not an absolute accuracy.

## Hand-off
`summary.json` is the response a host agent reads (see the plugin contract). After `bin/agenticlat verify` passes, hand
the run to the **latent-report** skill (`skills/latent-report/SKILL.md`): `bin/agenticlat assemble-report --out <run>`
builds the event report that presents every product, sends it to Codex for the independent stamp, and releases the
PDF only with 0 FAIL; send that PDF to the user. Light curves feed population work (loop over events) or afterglow
modelling.
