# AgenticLAT host-agent contract

## Invocation and lifecycle

A host calls the repository launcher as a **subprocess**, without importing
AgenticLAT. Each request describes one event and each run has its own output
directory. From the repository root:

```sh
bin/agenticlat run --request examples/GRB260226A/request_auto.json \
  --out runs/host_example --jobs 4
```

For a Python host, `repo` is its configured repository directory:

```python
import json
import subprocess
from pathlib import Path

result = subprocess.run(
    ["bin/agenticlat", "run", "--request",
     "examples/GRB260226A/request_auto.json", "--out", "runs/host_example",
     "--jobs", "4"],
    cwd=repo, text=True, capture_output=True,
)
if result.returncode != 0:
    raise RuntimeError((result.returncode, result.stdout, result.stderr))
summary = json.loads((Path(repo) / "runs/host_example/summary.json").read_text())
```

The launcher activates the conda environment and configures fermitools. Calling
the environment's Python interpreter alone does not replace this setup. The
installed console script dispatches directly to `agenticlat.cli:main` and does
not activate conda. `AGENTICLAT_ENV` selects the environment (default `threeML`);
`CONDA_SH` selects the conda initialization script when discovery is insufficient.

`run` chains `check-data → prepare → INT fit (automatic mode) → bin → fit →
spectra → report → photons → evolution → timing → localize → report`. It has no
human approval gates, including when the request contains `gate: "human"`.
Each stage stops the chain on a nonzero return. Use a fresh output directory
when changing requests; preparation and fit identities bind existing products
to the request, the resolved settings, the input files hashed by check-data
(FT1, FT2, catalogue, diffuse templates), the package code and the Fermitools
packages (`check_data.json` field `software`). Do not rewrite a completed run
to bypass identity checks.

| Exit code | Meaning |
| --- | --- |
| 0 | The command completed successfully; inspect product status and warnings. |
| 1 | Failure, including an incomplete report. Preserve logs and partial products. |
| 2 | Refusal, such as an invalid request, data mismatch or preparation identity mismatch; also CLI usage errors. |

These are the analysis interface's normal codes. Uncaught errors and legacy
string-valued `SystemExit` refusals can surface as code 1; retain diagnostics
instead of classifying solely from text. The separate legacy `present` command
returns 3 for awaiting approval; it is not part of `run`. `approve` and `status`
are auxiliary gate-record commands. Never treat a pre-existing summary as proof
that the latest process succeeded.

Step-specific flags are `--jobs` (integer, default 4: `fit`, `bin`, `spectra`,
`localize`, `run`; currently unused by standalone `localize`), `--window`
(`fit`, `spectra`, `localize`; accepted but unused by `run`), `--emin-loc`
(number, default 200 MeV: `localize`, `run`), and `--t0-met` / `--t0-source`
(`evolution`, `timing`, `run`). The latter override the request's decay/timing
origin without moving the event-relative analysis windows.

## Request fields

The source of truth is [`request.py`](../src/agenticlat/request.py).
[`request.schema.json`](../schemas/request.schema.json) is a draft-07 typed
input schema. Schema defaults are annotations: the loader inserts defaults.
Unknown fields are retained. The loader also accepts some numeric coercions;
hosts should send the types below. Neither schema validation nor loading checks
that input files exist; `check-data` performs the data checks.

Paths may be absolute or relative; relative paths are resolved against the
request's directory, including catalogue and reference paths. Public requests
should use relative paths. FT1 strings normalize to lists. The loader adds
`_path` and `_sha256` internally; hosts do not need to supply them.

| Field | Type | Required/default and meaning |
| --- | --- | --- |
| `event` | object | Required; one event. |
| `event.name` | string | Required; event label. |
| `event.t0_met` | number | Required; event time origin in mission elapsed seconds. |
| `event.ra_deg`, `event.dec_deg` | number | Required; source coordinates in degrees. |
| `event.err_deg` | number | Optional metadata; no loader default. |
| `event.position_source` | string | Optional position provenance; no loader default. |
| `data` | object | Required. |
| `data.ft1` | string or array of strings | Required; local event FITS files. |
| `data.ft2` | string | Required; local spacecraft FITS file. |
| `analysis` | object | Supply explicit windows or an automatic binning span. Omitting this object leaves the default automatic mode without its required span. |
| `reference` | object | Optional; comparison table and label. |
| `reference.table` | string or null | Optional ECSV path; null/absent means no reference. |
| `reference.label` | string | Optional reference label. |
| `evolution` | object or null | Optional; passed through by the loader. |
| `evolution.t0_met` | number | Consumer default: event T0. Decay origin only; timing uses `event.trigger_met`, else `event.t0_met`. |
| `evolution.t0_source` | string | Consumer default: event-T0 description when equal, otherwise `not stated`. |
| `gate` | string | Loader default `human`; `human`/`auto` are legacy conventions, not a loader-validated enum. Does not gate `run`. |
| `note` | string | Optional metadata, retained. |

Analysis defaults, directly from `request.DEFAULTS`:

| Field under `analysis` | Type | Default / behavior |
| --- | --- | --- |
| `irf_key` | string | `p8_transient020e` (GtBurst IRF key). |
| `roi_deg` | number | 12.0. |
| `zmax_deg` | number | 100.0. |
| `emin_mev`, `emax_mev` | number | 100.0, 100000.0. |
| `evtype` | integer | 3. |
| `ts_detect` | number | 10.0; lower TS gives an upper limit: the Fermitools profile likelihood (`UpperLimits.UpperLimit.compute`, -2 Delta lnL = 2.71 for 95%, index fixed at `ul_index`, other free parameters refitted) in `photon_flux_ul`, `UL_method`; the Fermitools Bayesian limit (`UpperLimits.bayesianUL`, `IntegralUpperLimit.calc_int` without events) in `photon_flux_ul_bayes`. If the profile limit fails, `photon_flux_ul` holds the Bayesian value and `UL_method` says so. |
| `ts_merge` | number | 9.0; retained setting, currently not used by the automatic binning implementation. |
| `ul_cl` | number | 0.95. |
| `ul_index` | number | −2.0, using `dN/dE ∝ E**index`. |
| `galactic` | string | `free`; allowed `free` or `none`. `none` removes the Galactic template; normalization freedom is controlled by `diffuse`. |
| `diffuse` | string | `galactic_fixed`; allowed `free`, `fixed`, `galactic_fixed`, `isotropic_prior` (Galactic fixed, isotropic template with a 15% Gaussian prior; after the 1st LAT GRB catalog, which puts the prior on its BKGE background estimate, not on the template). |
| `exposure` | string | `direct`; allowed `direct` (default) or `cube` (gtltcube livetime cube); `direct` means (point-source exposure by direct FT2 integration, `expCube=None`). |
| `windows` | `"auto"`, null, or nonempty array | `auto`; null also selects automatic mode. Explicit entries are `{name?, t0, t1}` or `[t0, t1]`. |
| `binning` | object or null | null in `DEFAULTS`; automatic mode fills `BINNING` defaults and requires a span. Ignored in explicit-window mode. |
| `catalog_xml` | string or null | null; optional field-source XML. |
| `catalog_radius_deg` | number or null | null becomes `roi_deg + 5.0`. |
| `gti_filter` | string | `(DATA_QUAL>0)&&(LAT_CONFIG==1)&&(IN_SAA!=T)&&(LIVETIME>0)`. |
| `roicut` | boolean | true. |
| `ft2_margin_s` | number | 300.0. |

Window times are seconds from `event.t0_met`. Names omitted from explicit
entries become `w01`, `w02`, etc. The loader rejects empty lists, repeated names
and intervals with `t1 <= t0`. It does not enforce contiguity or non-overlap of
explicit windows. Automatic mode creates an `INT` window spanning the requested
range and sets the internal `analysis.auto_binning` flag. `bin` later writes
the actual light-curve windows to the output directory.

| Field under `analysis.binning` | Type | Default / behavior |
| --- | --- | --- |
| `span` | array of two numbers | null in `BINNING`; required in automatic mode, with stop > start. |
| `scheme` | string | `log_merge`; alternatives `photons` and `bblocks` (Bayesian blocks: `astropy.stats.bayesian_blocks(t, fitness='events', p0)` on the arrival times of `bb_input`; the bins are the blocks, with no merging; `min_photons` and `per_decade` are not used). |
| `min_photons` | positive integer or `"auto"` | `auto`: 3 below 100 selected photons, 5 below 300, else 10. Explicit positive integers are retained. |
| `p_min` | number | 0.9; probability selection is strictly greater than this value. |
| `per_decade` | integer | 20; logarithmic grid density. |
| `p0` | number in (0, 1) | 0.001; `bblocks` false-alarm probability per block edge, as in the PI's GRB 260226A `s01h_lat_bb_parents.py`. |
| `bb_input` | string | `event_file` (default; PI decision 5 Dec 2026): all events of the request's event file(s), all event classes, cut as the PI's `s01h_lat_bb_parents.py` (the good time of the run's gtmktime, E >= 100 MeV, the span) and to the analysis ROI (`roi_deg` around the request position; PI decision 5 Dec 2026, as data-server files are 15° wide); on GRB 260226A these 741 events give the block edges of `examples/GRB260226A/request.json` exactly. `analysis_class` (formerly `all_events`, still accepted): every analysis-class event in the span after gtselect and gtmktime. `p_min_photons`: photons with P > `p_min`, as that analysis's light-curve scripts, which used `p0` 0.01. `prepare/binning.json` keeps the input files, cuts and the edges as bayesian_blocks returned them (`bayesian_blocks.edges_raw`); the outer bin edges are moved 1 ms outwards to keep the first and last photon. |
| `parents_per_decade` | number | 2 in `binning.run`, not `request.BINNING`; retained extension controlling parent-window density. |

Draft-07 cannot compare array endpoints or enforce uniqueness of one property
across array objects. Interval ordering and unique window names therefore
remain loader checks, tested separately. Physical ranges and IRF availability
are not all validated by the loader; consult `check_data.json` findings.

## Response: `summary.json`

These fields are written by [`report.py`](../src/agenticlat/report.py), after
reading fit results and any available optional products. Nonfinite numbers are
serialized as JSON null. Optional sections may be absent; older saved summaries
can predate newer fields.

| Top-level field | Type | Meaning |
| --- | --- | --- |
| `status` | string | `ok` when all expected reported windows are present and none failed; otherwise `incomplete`. This alone does not certify every later analysis step or scientific quality. |
| `made_utc` | string | Report creation timestamp. |
| `event` | string | Event name. |
| `T0_MET` | number | Event/window time origin. |
| `steps_done` | array of strings | Base list `check-data`, `prepare`, `fit`, `report`; adds `photons`, `evolution`, `spectra`, `timing`, `localize` when their report products exist. `bin` is not listed. |
| `products` | array of objects | Each has `path` (string) and `sha256` (string). Lists report products, not every work file. Paths are absolute in current reports. |
| `headline` | object | Fields below. |
| `comparison` | object | Reference label and comparison statistics below; present even without a reference. |
| `warnings` | array of strings | Window-prefixed fit warnings. These are not an aggregation of all data-check findings; read `check_data.json` too. |
| `run_status` | string | `complete`, `partial` (a failed optional step, a failed parent or light-curve window, a window without an upper limit), `running` (mid-chain), or, in the minimal summary of a run that stopped before the report, `refused` (exit 2) or `failed` (exit 1). A window with no exposure is set aside and does not make the run partial. |
| `stages` | object | Exit code per step of `run`. |
| `issues` | array of objects | The issue report (`src/agenticlat/issues.py`), the same as `report/issues.md`. Each entry: `kind`, `step`, `window` (or a count, with `windows`), `product`, `attempts` (optimisers or tools tried, with return codes or exit codes), `error`, `handled` (how the engine handled it, or `not handled: ...`), `needs_PI_action` (boolean) and `request` (a one-line question to the PI when true); a refusal adds `suggested_fix`. Kinds: `refused`, `step_failed`, `window_failed`, `parent_window_failed`, `window_no_exposure` (with the cause when known, e.g. the good time ends at the zenith-limit crossing; needs action only when no window has exposure), `upper_limit_failed`, `upper_limit_fallback`, `null_fit_isotropic_at_bound` (informative), `localization_radius_unreliable`, `localization_map_failed`. |
| `issues_counts`, `issues_file` | object, string | `n_issues`, `n_needs_PI_action`; the path of `report/issues.md` (also a product). A refused or failed run whose folder had no summary gets a minimal summary.json (run_status, stages, issues, the issues file as its one product); a folder that already holds a summary is not touched and the report goes to `issues_<UTC>.md` beside it. |

Headline fields:

| Field | Type | Meaning |
| --- | --- | --- |
| `n_windows`, `n_expected`, `n_detected` | integer | Reported, expected and detected light-curve windows; helpers excluded when light-curve rows exist. |
| `failed` | array of strings | Names of reported windows whose status is not `ok` (windows without exposure excepted). Missing rows are reflected by the expected count. |
| `no_exposure` | array of strings | Windows set aside because they have no good time or no source exposure: status `no_exposure` in `report/lightcurve.ecsv`, no flux, no upper limit; listed in `issues`. |
| `TS_max` | number or null | Maximum TS among successful reported windows. |
| `max_photon_MeV` | number or null | Highest event energy in those windows, without a source-probability cut. |
| `lat_detection` | object | The claim that LAT emission exists, stricter than a light-curve point: `status` `established` (TS >= 25 and >= 3 photons with P > 0.9 in one window fixed before the fit, 2019ApJ...878...52A Sect. 3.3; an operational criterion, not an unconditional 5-sigma claim), `not established` or `not evaluated` (with `reason`); `window` (`analysis.detection_window`, else `INT`), `span_s`, `TS`, `TS_bkg_constrained`, `n_P_gt_0p9`, `depends_on_background` when only `TS` passes. A warning says so when light-curve points pass `ts_detect` but the detection is not established. |
| `first_window_detected` | string or null | First light-curve window with TS >= `ts_detect` in report order (a light-curve point, not the detection claim). |
| `n_detected_bkg_constrained` | integer | Successful windows with `TS_bkg_constrained` >= `ts_detect` (isotropic normalisation with a Gaussian prior, mean 1, sigma 0.15). Detections and upper limits themselves use `TS`. |
| `detection_depends_on_background` | array of strings | Windows where `TS` and `TS_bkg_constrained` disagree about `TS >= ts_detect`. |
| `index_fixed`, `index_at_bound` | array of strings | Detected windows whose photon index is not a measurement: fixed in the fit, or free but at a fit limit. |
| `ts_note` | string | How the background was treated for `TS` and for `TS_bkg_constrained`. |
| `time_integrated` | object or null | Automatic-mode `INT` result: `status`, `TS`, `index`, `index_err`, `photon_flux`, `photon_flux_err`, `energy_flux`, `energy_flux_err`, `n_events`, `Npred`, `span_s`. Individual values may be null. |
| `binning` | object or null | `scheme`, `n_min`, `n_bins`, `n_photons_P_gt_pmin` when the binning record exists; for `bblocks` also `p0`, `bb_input`, `n_bb_input`, and `n_min` is null. |
| `max_energy_photon`, `first_photon_above_100MeV`, `first_photon_above_1GeV` | optional object or null | Probability-selected photons: numeric `t`, `energy_MeV`, `P_GRB`, and string `window`. `t` uses event T0. |
| `decay` | optional object | Main decay result. `method` (`profile likelihood, exposure-weighted` when the fit files hold flux profiles, with within-window weights from gtexposure and likelihood-ratio errors (`*_err_minus`, `*_err_plus` in evolution.json); otherwise `chi2 on flux points (profile fit ...)`), `T0_decay_MET`, `T0_decay_source`, `preferred`, `PL_alpha`, `PL_alpha_err`, `PL_alpha_err_minus`, `PL_alpha_err_plus`, `BPL` (null or `{alpha1, alpha1_err, alpha1_err_minus, alpha1_err_plus, alpha2, alpha2_err, alpha2_err_minus, alpha2_err_plus, t_break, t_break_err_minus, t_break_err_plus}`; an error is null when its interval is open or an inner fit failed), `delta_AIC_PL_minus_BPL`, `converged` (false: do not quote the preferred model; a warning says so; the BPL is preferred only when both fits converged), `n_upper_limit_windows`, `T0_scan_range` (`index`, `min`, `max`, `n_shifts`, `shift_range_s`, `statistical_err`: the T0 sensitivity beside the statistical error, not to be combined into a Gaussian error), `outside_grid` (list of `model window side` where a best model's flux leaves that window's profile grid; a warning says so), `errors_note`, and `chi2_fit` (the same keys for the chi2 fit on flux points, kept for the catalogue comparison). Break time is in seconds from decay T0. Profiles, weights and both T0 scans are in `report/evolution.json` (`profile_fit`, with `weighting_index` per window = the index its profile used, `lower_tails`, `outside_grid`, per-scan-point convergence). Each window's profile (fit files, `flux_profile`) holds 23-24 grid points from F/30 to F + 8 sigma and `d2_at_zero_flux` (the null fit: TS + 2 (neglog_best - profile minimum)); a profile whose minimum is not bracketed, or with more than a quarter of its points failed, is refused. |
| `spectral_models` | optional object | Integer `n_windows`; `preferred_counts` mapping `PL`, `PLEC`, `BPL` to counts; `windows_preferring_curvature` list; `windows_without_valid_baseline` list; `note`. Preferred = Delta AIC > 2, a model preference, not a detection of curvature; `TS_curv_nominal_sigma` in `fits/<window>_spectra.json` is sqrt(TS)-like and uncalibrated. Windows are refitted when TS >= 25 and the predicted source counts `Npred` >= 15. |
| `timing` | optional object | `onset_s` (number/null), `onset_err_s` ((t2 - t1)/2 over the first two photons with P > 0.9, 2019ApJ...878...52A Sect. 3.6; null with one photon), `onset_window` (the window whose model gave the onset photon its P; another binning can move the onset), `T0_source` (string: the command line, event.trigger_met (GBM TRIGTIME) or event.t0_met; never the decay origin), `duration_estimate` (`aeff_corrected`, `counts` or `unavailable`), `T05`, `T95`, `T90` (numbers/null, seconds from timing T0), `T95_is_lower_limit` (boolean). Full origin and errors are in `report/timing.json`. |
| `soft_component` | optional object | `flagged` (true, false or null = not tested), `status`, `p_value_trials` (Monte Carlo over the measured indices at the -2.5 threshold, correcting for the many overlapping spans; conditional on the bins), `false_flag_rate_at_null`, `longest_soft_run`. |
| `localization` | optional object | `window`, `best_ra_deg`, `best_dec_deg`, `stat_radii_deg` (keys `0.68`, `0.9`, `0.95`), `offset_from_request_deg`, `peak_TS`, `radius_source` (`gtfindsrc`, `gttsmap contour` or `profile_grid (PI's earlier code)`), `radius_reliable` (false: parabolic check failed and no valid TS-map contour; a warning and an issue say so). Position from the Fermitools gtfindsrc; radius from gtfindsrc (its 68% paraboloid radius, scaled) unless the parabolic check fails, then from a gttsmap TS map (TS_max - 4.605 for 90%); a gttsmap map capped by the stock test-source flux limit is replaced by the PI's profile_grid.run_map on the same grid (native pyLikelihood, no cap). Details in `report/localization.json` (`gtfindsrc`, `parabolic_check`, `gttsmap`, `profile_grid`). All radii and coordinates are in degrees; radii are statistical only. |

Photon flux is in photons cm^-2 s^-1; energy flux is in erg cm^-2 s^-1. Spectral
indices use the negative-index convention. `T90` is a duration rather than an
absolute timestamp. The generic maximum-energy event and the
probability-selected maximum-energy photon need not be the same event.

`comparison` contains `reference` (string/null), `n_matched` (integer),
`median_TS_ratio`, `median_flux_ratio`, and `max_abs_index_diff_sigma`
(numbers/null). Ratios are agent/reference. Differences use errors added in
quadrature; shared photons mean these errors do not represent independent
analyses. The comparison flux type follows the reference table's `flux_kind`
metadata. No reference produces a zero match count and null statistics.

After a successful process, inspect `status`, window counts, warnings, relevant
optional sections, and product hashes. Detailed numerical products remain in
the ECSV/JSON report files; stdout is a progress log, not the machine contract.


## Extensions (unreviewed; `extensions/README.md`)
`bin/agenticlat ext <name> --out <run> [-- args]` runs `extensions/<name>/run.py` on a run that verifies and is
complete (else exit 2). Outputs go to `<run>/extensions/<name>/`: `result.json` (`label`, `extension`, `result` = the
dict main() returned), any files the extension wrote, and `manifest.json` written by the framework: `label`,
`extension`, `status` (`done`/`failed`), `error`, `made_utc`, `args`, `extension_status` (`unreviewed` until merged),
`code_sha256` (every file of the extension folder), `inputs_sha256` (files of the run it read through `run.path`),
`outputs_sha256`, `run_summary_sha256`. A result folder is never overwritten (exit 2). If a core product changes while
it runs, the extension fails. `verify` lists each extension as BOUND, DRIFTED, CODE_CHANGED or FAILED; extensions do
not change the core run's verify exit code and are never part of `summary.json`.
