# LATENT: A Fermi-LAT AI Agent for Transient Events

[arXiv link] Vikas Chand et al.

Read the paper for the analysis contract, the design of the agent, the methods and the validation against earlier
analyses, a published light curve and the LAT GRB catalogue.

**LATENT lets an AI coding agent, such as Claude Code or Codex, run a complete *Fermi* Large Area Telescope (LAT)
likelihood analysis of one transient from its event and spacecraft files: light curve, photon probabilities,
spectral curvature, flux decay, onset, duration and position, with every product bound to its inputs by checksums.
Gamma-ray bursts (GRBs) are the demonstration. To install, tell the assistant "[repository URL] install this". To
use, open the LATENT folder and ask, e.g., "Analyze GRB 260226A".**

A Python engine built on the Fermitools does the standard analysis; skill files distilled from the LAT GRB
catalogues guide the judgment calls; executable checks refuse inconsistent requests. The method lives in the
repository, not in the model, so any agent that can read files and run shell commands can drive it. One run
analyses one event; for a sample, run once per event.

LATENT is an independent tool. It is not a product of NASA, the *Fermi* Science Support Center or the *Fermi*-LAT
Collaboration. The Python package and the command keep the name `agenticlat`.

## Get started

### Install and use with an AI coding assistant

Open the folder that will contain the LATENT checkout in a local Claude Code or Codex session and send

```text
[repository URL] install this
```

The assistant clones the repository, or uses an existing checkout, and runs `bash install.sh`. The installer checks
for conda and zsh and verifies the conda environment with the Fermitools; if the environment is missing, it states
the download size and asks before creating it. It then runs the offline unit tests and a self-check of the
launcher, and reports what is missing. It downloads no LAT data.

After installation, open the LATENT folder and ask, for example,

```text
Analyze GRB 130427A from its trigger time and position
```

The agent then follows `AGENTS.md` and the skill [`skills/fermi-lat-agent/SKILL.md`](skills/fermi-lat-agent/SKILL.md):

1. It writes a request JSON for the burst: its name, trigger time (mission elapsed time, MET), position and their
   sources, the paths of the LAT event (FT1) and spacecraft (FT2) files and of the 4FGL catalogue XML, and a time
   span for automatic binning. The trigger time and position come from you (for example from the GCN circular) or
   from an existing request; [`examples/`](examples) holds requests for GRB 260226A and GRB 130427A.
2. It needs the data on disk: LATENT analyses local files, and `run` downloads nothing. If files are missing, the
   agent names each file, its source (the FSSC LAT data server or HEASARC; see
   [data attribution](docs/data_attribution.md)) and its size, and downloads only after your OK.
3. It runs `bin/agenticlat run --request REQ.json --out runs/<EVENT> --jobs <N>`. The chain runs without further
   questions; a refusal (exit 2: the request must change) or a failure (exit 1) stops it by itself.
4. It reports from `runs/<EVENT>/summary.json`, naming the file behind each number, after checking with
   `bin/agenticlat verify` that the products are unchanged. A Stop hook enforces this in Claude Code
   (`.claude/settings.json`) and Codex (`.codex/hooks.json`) once you trust it with `/hooks`.

The agent asks before changing a method default (background treatment, exposure, binning, reference time T0). An
analysis the engine does not do becomes an extension, whose results are labelled "unreviewed extension". To invoke
the skill by name, use `/fermi-lat-agent` in Claude Code or `$fermi-lat-agent` in Codex. Host agents and pipelines
call the command line as a subprocess; see the [plugin contract](docs/PLUGIN_CONTRACT.md).

### More details about installation

LATENT `1.0.0` is the version described in the paper. It runs on macOS and Linux, the platforms of the Fermitools.
The paper's analyses ran on macOS in the conda environment listed in
[`environment/threeML-explicit-osx-64.txt`](environment/README.md) (Fermitools 2.2.0, Python 3.9; osx-64 packages,
which run under Rosetta 2 on Apple Silicon); runs on a Linux cluster used Fermitools 2.5.1. You need conda, zsh (the launcher is a zsh script)
and git. To install from a terminal, run

```bash
git clone [repository URL] LATENT
cd LATENT
bash install.sh              # verify the environment; create it if missing (asks first)
bash install.sh --check      # verify only; change nothing
bash install.sh --env NAME   # another environment than threeML; then export AGENTICLAT_ENV=NAME
```

The installer verifies an existing environment and never modifies it; rerunning it is safe. It creates a missing
environment from the explicit package list on macOS, and with the Fermitools installation command
(`conda create --name NAME -c conda-forge -c fermi fermitools`) on Linux.

| Item | Size | Source |
| --- | --- | --- |
| Conda environment, macOS (explicit list, 264 packages) | about 3.1 GB to download, about 6 GB on disk; the largest packages are xspec-modelsonly (2.3 GB) and fermitools-data (0.5 GB, with the diffuse templates) | conda-forge, fermi and xspecmodels channels |
| Conda environment, Linux | not measured; fermitools-data alone is 0.5 GB | conda-forge and fermi channels |
| 4FGL-DR4 catalogue, XML | 12.7 MB | FSSC |
| LAT data per burst | event and 30-s spacecraft files (15° radius, at least 10 ks): 1.3 MB in the median, up to 9.7 MB; a 1-s spacecraft cut: 1.5 MB in the median, up to 9.8 MB (about 160 catalogue bursts) | FSSC LAT data server, HEASARC |

The engine uses the Fermitools (pyLikelihood, GtBurst) with NumPy, SciPy, Astropy and Matplotlib; when jsonschema
is installed, every request is also checked against [`schemas/request.schema.json`](schemas/request.schema.json).
The default environment name `threeML` is historical: the paper's environment also held threeML 2.5.0, which the
engine does not import.

**Use `bin/agenticlat` for analysis.** It activates the conda environment and sets the Fermitools and CALDB
variables, the Python path and the process limits. `AGENTICLAT_ENV` selects another environment and `CONDA_SH` the
conda initialization script when the launcher cannot find it. An editable installation
(`python -m pip install --no-index --no-deps --no-build-isolation -e .` inside the environment) is optional; its
`agenticlat` console script calls the command line directly and does not do this setup.

See the [terminal examples](docs/quickstart.md), the [data attribution](docs/data_attribution.md) and the
[environment notes](environment/README.md).

## Citation

Vikas Chand et al., *LATENT: A Fermi-LAT AI Agent for Transient Events*, [arXiv link].

If you use LATENT in a publication, please cite this paper, together with the Fermitools (2019ascl.soft05011F) and
Astropy (2022ApJ...935..167A) on which it is built.

## What analyses can I run?

One transient per run, which the LAT sees as a point source at a fixed position, from LAT event and spacecraft files
on disk, with LAT data alone:

- **Time-resolved light curve.** Unbinned likelihood in each window: TS, photon and energy flux, photon index, and
  95% upper limits below TS 10. The windows are formed automatically from photons with source probability
  P > 0.9, or you give them.
- **Photon probabilities.** The probability of each photon to come from the burst; the first and the highest-energy
  photons with P > 0.9.
- **LAT detection claim.** Established only with TS ≥ 25 and at least three photons with P > 0.9 in one window
  fixed before the fit.
- **Spectral curvature.** A power law against a power law with an exponential cutoff and a broken power law,
  reported as a model preference (ΔAIC > 2), not a detection.
- **Flux decay.** A power law and a broken power law from the peak on, fitted with summed profile likelihoods,
  with a scan of the assumed T0.
- **Onset, duration and position.** The first photon with P > 0.9, T05 and T95 from the cumulative probabilities,
  and a localization with statistical radii.
- **Soft-spectrum screen.** A flag for a sustained soft LAT spectrum, with a trials-corrected p-value.
- **Comparison with a reference light curve.** A published or earlier analysis, window by window.
- **Benchmark against the LAT GRB catalogue.** Requests in the catalogue's own windows, batch runs and a population
  comparison.

| Setting | Choices |
| --- | --- |
| Windows | automatic (`log_merge`, `photons` or `bblocks` scheme) or explicit |
| Background | Galactic template fixed and isotropic free (default, as gtburst); both free; both fixed; isotropic with a 15% prior |
| Exposure | direct integration of the spacecraft file (default) or a livetime cube |
| Bursts near the Earth limb | limb mode: a photon zenith cut instead of the good-time cut on the ROI |
| Event class, ROI, energy range, detection threshold | set in the request |

An analysis outside this list can be written as an extension (see [Extensions](#extensions-unreviewed-analyses)).

## Examples from the paper

- **GRB 130427A: from the trigger time and position.** The request names the trigger time and position of the LAT
  GRB catalogue (FERMILGRB), the event file and the 1-s spacecraft file, the span of the event file (0–42 ks), and no
  windows ([`examples/GRB130427A/request_auto.json`](examples/GRB130427A/request_auto.json)).
- **GRB 260226A: a sustained soft spectrum found automatically.** The soft-spectrum screen, which runs on every
  burst, flagged a sustained soft LAT spectrum; the screen was developed on this burst, so this is not an
  independent test. The decay index depends on the assumed T0, and the preference for spectral curvature is weak
  ([`examples/GRB260226A/request_auto.json`](examples/GRB260226A/request_auto.json)).
- **Comparison with Banerjee et al. (2026).** In the 14 bins, energy band, event class and T0 of their Table S1
  ([arXiv:2607.26129](https://arxiv.org/abs/2607.26129)), the fluxes match with a median ratio of 1.06 and the
  photon indices agree within 0.4σ; TS is lower, and their fits fixed the isotropic background that LATENT fits
  ([`examples/Banerjee2026_GRB260226A/request.json`](examples/Banerjee2026_GRB260226A/request.json)).
- **Ten bursts of the second LAT GRB catalogue.** In the catalogue's windows and event class, the photon fluxes
  match the catalogue's and the indices agree; TS is lower, an offset that follows the background treatment.
  `catalog-requests`, `batch` and `catalog-compare` repeat this for any catalogue burst
  ([terminal examples](docs/quickstart.md#8-benchmark-against-the-lat-grb-catalogue)).

## Steps

Every analysis step uses `bin/agenticlat STEP --request REQ.json --out DIR`.
`run` executes this order:

| Step | Action |
| --- | --- |
| `check-data` | Check files, event class, energy and time coverage, ROI containment, trigger metadata and spacecraft cadence. |
| `prepare` | Select events and good-time intervals; freeze field-source catalogue parameters; prepare the window table. |
| `fit` on `INT` | For automatic windows, fit the requested integrated span first. |
| `bin` | Fit time-local parent windows, obtain source probabilities, and form automatic bins; explicit windows pass through. |
| `fit` | Fit each light-curve window with unbinned likelihood and compute limits where needed. |
| `spectra` | Compare eligible windows with cutoff and broken spectral power laws. |
| `report` | Write the light curve and optional reference comparison. |
| `photons` | Collect per-window source probabilities and headline photons. |
| `evolution` | Fit window-averaged temporal power laws after the peak and scan the time origin. |
| `timing` | Estimate onset and probability-weighted duration, including effective-area correction. |
| `localize` | Maximize positional TS and estimate statistical radii. |
| `report` | Refresh the summary with all available products. |

`fit`, `bin` and `spectra` accept `--jobs`; `fit`, `spectra` and `localize`
accept `--window`. `evolution`, `timing` and `run` accept `--t0-met` and
`--t0-source`. `localize` and `run` accept `--emin-loc`.

Relative input paths resolve against the request file's directory. Changing a request, including rewriting its
paths, changes its SHA256: prepared runs are bound to their original request and refuse a changed one, so use a new
output directory instead of modifying a completed run. Example variants deliberately retain their original energy
bands, windows and detection thresholds; they need not match the defaults below.

## Defaults and sources

The implementation defaults are in [request.py](src/agenticlat/request.py),
[binning.py](src/agenticlat/binning.py) and the individual step modules. The
repository skill attributes the catalogue conventions to the
[first LAT GRB catalogue, 2013ApJS..209...11A](https://ui.adsabs.harvard.edu/abs/2013ApJS..209...11A/abstract)
and the
[second LAT GRB catalogue, 2019ApJ...878...52A](https://ui.adsabs.harvard.edu/abs/2019ApJ...878...52A/abstract).

| Setting | Default and provenance |
| --- | --- |
| Event selection | `p8_transient020e` → `P8R3_TRANSIENT020E_V3`; ROI 12 degrees, zenith limit 100 degrees, 100–100000 MeV, event type 3. Repository defaults. |
| Detection and limits | `ts_detect=10`; below it, a 95% upper limit with photon index −2: the Fermitools profile likelihood (`UpperLimits.UpperLimit.compute`, −2ΔlnL = 2.71, background refitted), the Fermitools Bayesian limit beside it. Second-catalogue convention cited in the skill. |
| Diffuse components | `diffuse=galactic_fixed`: Galactic normalization fixed at 1, isotropic normalization fitted. Both catalogues; the skill cites section 3.2 of the first. `free` fits both; `fixed` fixes both. |
| Automatic windows | `windows=auto` requires `binning.span`. `log_merge` (default) merges a logarithmic grid until each bin contains at least N photons with source probability >0.9. The second catalogue motivates probability-based merging. `bblocks`: Bayesian blocks from `astropy.stats.bayesian_blocks(fitness='events', p0)`, by default on all events of the request's event file, all event classes (good time, E >= 100 MeV, span, analysis ROI) with `p0=1e-3` (`binning.p0`, `binning.bb_input`), as the Bayesian-block windows of the earlier GRB 260226A analysis, whose edges it reproduces. |
| Bin tuning | Grid density 20 per decade; time-local parents 2 per decade. Automatic N is 3 below 100 selected photons, 5 below 300, otherwise 10. These are implementation choices; an explicit positive N is retained. `photons` and `bblocks` are the alternative schemes. |
| Decay | Event T0 unless overridden; fit window averages from the peak onward. At least 3 detected windows for a decay fit (second-catalogue convention); at least 6 for a BPL. Prefer BPL for AIC(PL) − AIC(BPL) >2. The latter thresholds are implementation rules. |
| Spectral alternatives | Refit windows with TS ≥25 and at least 15 predicted source counts (N_pred). Prefer curvature only with an AIC improvement >2 and no parameter at a fit limit. Implementation rules. |
| Timing | First photon with probability >0.9 after the selected T0; T05/T95 from cumulative probability weights, also corrected using per-window effective area. This adapts the first catalogue's section 3.3.2 procedure. T95 is flagged as a lower limit if the final window is detected. |
| Localization | Fermitools gtfindsrc (position and its 68% radius, scaled to 90 and 95%); where the TS drop at the request position contradicts a paraboloid, the 90% contour (ΔTS = 4.605) of a Fermitools gttsmap map; a map capped by the stock gttsmap test-source flux limit (bright windows) is replaced by the PI's earlier profile_grid.run_map (native pyLikelihood, same grid). Minimum energy 200 MeV; statistical radii only. The skill notes bias near 100 MeV; [localize.py](src/agenticlat/localize.py) cites [2012ApJS..203....4A](https://ui.adsabs.harvard.edu/abs/2012ApJS..203....4A/abstract). |

Automatic binning uses **parent-window probabilities** in the current code;
the skill's integrated-probability description predates that change. Temporal
PL/BPL models describe flux decay; spectral PL/PLEC/BPL models describe energy
spectra. Their parameters serve different purposes.

## Outputs

All products live under the chosen output directory:

| Path | Contents |
| --- | --- |
| `check_data.json` | Input checks, findings and file hashes. |
| `prepare/` | Selected FITS events, frozen catalogue, window tables, preparation summary, and automatic parent/bin records where applicable. |
| `fits/`, `logs/` | Per-window JSON results, likelihood work files and subprocess logs. |
| `report/lightcurve.ecsv` | Fluxes, indices, TS, limits, counts and warnings. |
| `report/comparison.ecsv` | Reference matches, ratios and error-normalized differences, when a reference is supplied. |
| `report/photons.ecsv`, `report/photons_summary.json` | Photon times, energies, source probabilities and selected headline photons. |
| `report/evolution.json`, `report/spectral_models.ecsv` | Temporal model fits and spectral model comparison. |
| `report/timing.json`, `report/localization.json` | Timing estimates and positional fit with statistical radii. |
| `report/issues.md` | The issue report, also `summary.json` `issues`: each failed or set-aside step or window with the optimisers or tools tried, how it was handled, and a request to the PI where a decision is needed; refusals with the reason and a suggested fix. |
| `report/figA_lightcurve.*`, `report/figB_photons.*`, `report/figC_decay.*`, `report/fig_agent_vs_reference.*` | PNG/PDF figures when their inputs are available. |
| `summary.json` | Host response: status, product hashes, headline results, comparison and warnings. |
| `assembled_report/` | Made afterwards by `bin/agenticlat assemble-report --out DIR`: the event report that presents every product of the run (record with the source of every value, presentation figures, LaTeX, draft PDF), the independent Codex stamp (`stamp/round<N>/stamp.json`, `STAMP.md`), the call records, and, with 0 FAIL, the signed `LATENT_report_<event>.pdf`. See `docs/report.md`. |

Check the process exit code as well as `summary.json`: a report can exist before
later steps finish. An insufficient decay sample is recorded without a decay
fit. Fixed or bound-limited spectral indices must not be treated as ordinary
measurements. `bin/agenticlat assemble-report --out DIR` turns a finished, verified run into the full event report,
stamped by a second AI platform before release ([docs/report.md](docs/report.md)); `scripts/report_card.py` makes a
short HTML (and PDF) card with a `verify` stamp; see the [terminal examples](docs/quickstart.md#6-a-short-report).

## Extensions (unreviewed analyses)

A request the engine does not support never changes the engine: it can become an extension in `extensions/<name>/`
(template in `extensions/_template`), run with `bin/agenticlat ext <name> --out <run> [-- args]` on a verified run.
Its results carry an "unreviewed extension" label and a hash manifest that `verify` checks. Good extensions join the
engine through a reviewed pull request with tests, one validation and no change to a check; see
`extensions/README.md`, `CONTRIBUTING.md` and the [pull request template](.github/pull_request_template.md).

## Validation

The offline regression suite uses stdlib `unittest`, without importing
fermitools or running likelihood fits (`bash install.sh --check` runs it too):

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest discover -s tests -v
```

It covers request defaults and refusals, relative paths, photon-bin membership
and ties, independent analytic PL/BPL injections, timing quantiles, spectrum
replacement, approval-product drift, angular separation and CLI dispatch.
Example schema checks run if `jsonschema` is installed and otherwise skip. The tests need no LAT data.

The following are **saved-run comparisons** from the runs behind the paper (engine commit ef404e1; every folder passes
`verify`), not newly repeated fits. Ratios are LATENT/reference, rounded from the named `summary.json` fields
`comparison.median_TS_ratio`, `median_flux_ratio` and `max_abs_index_diff_sigma`; n is the number of windows behind each
statistic (flux only over windows detected in both analyses; index only where it was fitted freely and not at a limit).

| Reference case | TS ratio (n) | Flux ratio (n) | Largest index difference / combined error (n) | Source |
| --- | ---: | ---: | ---: | --- |
| GRB 260226A, by-hand Bayesian-block bins, agent defaults | 0.9939 (9) | 1.0069 (9) | 0.2386 (9) | `runs/v8/GRB260226A_bb` |
| GRB 260226A, bins of Banerjee et al. (2026) | 0.8872 (14) | 1.0623 (14) | 0.3682 (12) | `runs/v8/Banerjee_bins` |
| GRB 180720B, LAT GRB catalog windows | 0.7111 (3) | 0.9889 (3) | 0.1129 (3) | `runs/v8/bn180720598_catalog` |
| GRB 190114C, LAT GRB catalog windows, limb mode | 0.7410 (3) | 0.9929 (3) | 0.4640 (3) | `runs/v8/bn190114873_catalog_limb` |
| Ten LAT GRB catalog bursts (pilot), 28 windows | 0.8115 (28) | 1.0058 (27) | see `catalog_windows.ecsv` | `runs/pilot_v8/compare/catalog_summary.json` |
<!-- GRB 130427A row after the v10 reruns -->

The published-bin reference identifies
[Banerjee et al. (2026), arXiv:2607.26129, Table S1](https://arxiv.org/abs/2607.26129)
in `examples/Banerjee2026_GRB260226A/reference.ecsv`. Exposure: direct FT2 integration by default; runs with 1-s
pointing over long spans use the livetime cube built from the 1-s rows (it agrees with direct integration within 1%
there). Against the LAT GRB catalog the TS differs more than the flux and index do; TS moves toward the catalog values
when the isotropic normalisation is constrained (`TS_bkg_constrained`; see the skill's pitfalls).
These comparisons share photons with their references, so combined errors are not an independent
validation statistic. Saved runs are local, git-ignored evidence; reference
tables retain their provenance metadata.
