# Fermi LAT Agent

The Fermi LAT Agent is a harness for AI coding agents: a skill, tools and one command that run a Fermi-LAT analysis
of **one transient event per run**. Any agent that can read files and run shell commands can drive it — Claude Code,
Codex, Gemini-based agents and others. The method lives in the repository, not in the model.

The autonomous chain checks local data, prepares events, builds time bins, fits the light curve and spectra, computes
photon probabilities, decay and timing, localizes the source, and writes a report with a machine-readable
`summary.json`. Failures or refusals stop the chain; there are no human gates in `run`.

- **Agents:** start from [`AGENTS.md`](AGENTS.md). The procedure is the skill
  [`skills/fermi-lat-agent/SKILL.md`](skills/fermi-lat-agent/SKILL.md), linked for Claude Code (`/fermi-lat-agent`,
  `.claude/skills/`) and Codex (`.agents/skills/`).
- **Host agents and pipelines:** call the CLI as a subprocess; see the [plugin contract](docs/PLUGIN_CONTRACT.md).

The Fermi LAT Agent is an independent tool. It is not a product of NASA, the Fermi Science Support Center or the
Fermi-LAT Collaboration. The Python package and command are still named `agenticlat`.

## Installation

Use a conda environment containing **fermitools, GtBurst and threeML**, together
with NumPy, Astropy, SciPy and Matplotlib. The default environment name is
`threeML`. From the repository root, optional editable installation is:

```sh
conda activate threeML
python -m pip install --no-index --no-deps --no-build-isolation -e .
```

This command assumes the dependencies and setuptools are already available.
Fermitools and threeML are supplied through conda, not the Python package's
dependency list. The repository launcher works without editable installation.

**Use `bin/agenticlat` for analysis.** It activates the conda environment and sets
the Fermi/CALDB variables, Python path and process limits. Set `AGENTICLAT_ENV`
to select another environment and `CONDA_SH` if the launcher cannot find your
conda initialization script. The installed `agenticlat` console script calls
the CLI directly; it does not perform that activation or environment setup.

## Quickstart

Supply the input files named in the example under `data/GRB260226A/` and place
the catalogue XML at `data/catalog/gll_psc_v32.xml`. Files or local symlinks both
work. `data/` and `runs/` are git-ignored and are not distributed with the source.
The published-bin example shares the `data/GRB260226A/` inputs.

```sh
bin/agenticlat run \
  --request examples/GRB260226A/request_auto.json \
  --out runs/GRB260226A_quickstart \
  --jobs 4
```

Choose a fresh output directory. Relative input paths resolve against the
request file's directory, not the shell's current directory. `run` uses local
files and does not download data. Example variants deliberately retain their
original energy bands, windows and detection thresholds; they need not match
the defaults below. See the [request schema](schemas/request.schema.json).

Changing a request, including rewriting its paths, changes its SHA256. Existing
prepared runs are bound to their original request and refuse a changed request;
use a new output directory instead of modifying a completed run.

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
| Detection and limits | `ts_detect=10`; below it, a 95% upper limit with photon index −2. Second-catalogue convention cited in the skill. |
| Diffuse components | `diffuse=galactic_fixed`: Galactic normalization fixed at 1, isotropic normalization fitted. Both catalogues; the skill cites section 3.2 of the first. `free` fits both; `fixed` fixes both. |
| Automatic windows | `windows=auto` requires `binning.span`. `log_merge` merges a logarithmic grid until each bin contains at least N photons with source probability >0.9. The second catalogue motivates probability-based merging. |
| Bin tuning | Grid density 20 per decade; time-local parents 2 per decade. Automatic N is 3 below 100 selected photons, 5 below 300, otherwise 10. These are implementation choices; an explicit positive N is retained. `photons` is the alternative scheme. |
| Decay | Event T0 unless overridden; fit window averages from the peak onward. At least 3 detected windows for a decay fit (second-catalogue convention); at least 6 for a BPL. Prefer BPL for AIC(PL) − AIC(BPL) >2. The latter thresholds are implementation rules. |
| Spectral alternatives | Refit windows with TS ≥25 and at least 15 predicted source counts (N_pred). Prefer curvature only with an AIC improvement >2 and no parameter at a fit limit. Implementation rules. |
| Timing | First photon with probability >0.9 after the selected T0; T05/T95 from cumulative probability weights, also corrected using per-window effective area. This adapts the first catalogue's section 3.3.2 procedure. T95 is flagged as a lower limit if the final window is detected. |
| Localization | Minimum energy 200 MeV; statistical radii only. The skill notes bias near 100 MeV; [localize.py](src/agenticlat/localize.py) cites [2012ApJS..203....4A](https://ui.adsabs.harvard.edu/abs/2012ApJS..203....4A/abstract). |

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
| `report/figA_lightcurve.*`, `report/figB_photons.*`, `report/figC_decay.*`, `report/fig_agent_vs_reference.*` | PNG/PDF figures when their inputs are available. |
| `summary.json` | Host response: status, product hashes, headline results, comparison and warnings. |

Check the process exit code as well as `summary.json`: a report can exist before
later steps finish. An insufficient decay sample is recorded without a decay
fit. Fixed or bound-limited spectral indices must not be treated as ordinary
measurements.

## Extensions (unreviewed analyses)
A request the engine does not support never changes the engine: it can become an extension in `extensions/<name>/`
(template in `extensions/_template`), run with `bin/agenticlat ext <name> --out <run> [-- args]` on a verified run.
Its results carry an "unreviewed extension" label and a hash manifest that `verify` checks. Good extensions join the
engine through a reviewed pull request; see `extensions/README.md` and `CONTRIBUTING.md`.

## Validation

The offline regression suite uses stdlib `unittest`, without importing
fermitools or running likelihood fits:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src python -m unittest discover -s tests -v
```

It covers request defaults and refusals, relative paths, photon-bin membership
and ties, independent analytic PL/BPL injections, timing quantiles, spectrum
replacement, approval-product drift, angular separation and CLI dispatch.
Example schema checks run if `jsonschema` is installed and otherwise skip; when it
is installed (it is in the Fermitools environment), every request is also checked
against `schemas/request.schema.json` at run time.
The tests do not require the private data symlinks.

The following are **saved-run comparisons**, not newly repeated likelihood
fits. Ratios are AgenticLAT/reference; values are rounded from the named
`summary.json` fields `comparison.n_matched`, `median_TS_ratio`,
`median_flux_ratio` and `max_abs_index_diff_sigma`.

| Reference case | Matched windows | Median TS ratio | Median flux ratio | Largest absolute index difference / combined error | Source file |
| --- | ---: | ---: | ---: | ---: | --- |
| GRB 260226A, by-hand bins, settings of that analysis | 9 | 0.9960 | 1.0014 | 0.0126 | `runs/GRB260226A/summary.json` |
| GRB 260226A, by-hand bins, agent defaults | 9 | 0.9939 | 1.0069 | 0.2386 | `runs/v1/GRB260226A_bb/summary.json` |
| GRB 260226A, published bins | 14 | 0.8872 | 1.0623 | 0.3989 | `runs/v1/Banerjee_bins/summary.json` |
| GRB 261029A, record analysis | 6 | 1.0002 | 1.0016 | 0.0049 | `runs/v1/GRB261029A_lc/summary.json` |
| GRB 180720B, LAT GRB catalog windows | 3 | 0.7111 | 0.9889 | 0.1129 | `runs/bench2/bn180720598_catalog/summary.json` |
| GRB 190114C, LAT GRB catalog windows, limb mode | 3 | 0.7410 | 0.9929 | 0.4640 | `runs/bench2_limb/bn190114873_catalog/summary.json` |

The published-bin reference identifies
[Banerjee et al. (2026), arXiv:2607.26129, Table S1](https://arxiv.org/abs/2607.26129)
in `examples/Banerjee2026_GRB260226A/reference.ecsv`. An earlier GRB 261029A
flux ratio of 0.835 (`runs/GRB261029A`) came from livetime-cube exposure; the
record analysis used direct exposure, the agent's default since 26 Nov (commit
0741c24). Against the LAT GRB catalog the TS differs more than the flux and
index do; TS depends on the background treatment (see the skill's pitfalls).
These comparisons share
photons with their references, so combined errors are not an independent
validation statistic. Saved runs are local, git-ignored evidence; reference
tables retain their provenance metadata. Path cleanup does not regenerate
these results.
