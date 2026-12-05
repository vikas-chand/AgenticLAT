# Changes from draft v6 to draft v7 (5 Dec 2026)

Files (new; v6 unchanged): `paper/LATENT_paper_v7.tex`, `paper/LATENT_supplement_v7.tex`, `paper/figures/v7/` (v8 run
figures, plus the exposure figure copied unchanged from v5), this file, and their build outputs. Both compile cleanly
(pdflatex, bibtex, pdflatex x2): no errors, no undefined references, no overfull boxes.

| Document | Pages |
|---|---|
| Main paper | 22 (references start at the top third of p. 22; about 21.3 pages before them) |
| Supplement | 7 |

Abstract: 250 words (LaTeX removed, `$...$` counted as one word). `[TODO: tag]` (p. 19) is the only red text.

## Numbers from the v8 reruns (commit ef404e1; runs/v8/STATUS.txt)
Every `% src` comment that pointed at a v6 run now points at runs/v8. For each run below, the products were compared
with v6 apart from times, paths and hashes.

| Run | v8 status | What changed in v7 |
|---|---|---|
| GRB260226A_auto | complete, verified; numbers identical to v6 and v7 | src only. New sentence in Sect. 4: on two engine commits that did not touch the likelihood (1be86e0, ef404e1) the run gave identical results to the last printed digit (runs/v7 vs runs/v8: lightcurve.ecsv, evolution.json, soft_component.json, photons_summary.json, spectral_models.ecsv, timing.json, localization.json, INT_spectra.json; `git diff 1be86e0 ef404e1`: no change to likelihood.py or prepare.py). Wall time in Sect. 3.1: 37 min (10:22:13Z to 10:59:30Z; four runs at a time, three fit jobs each). |
| GRB260226A_bb (decay origin at the GBM trigger) | complete, verified | Intro: 9.6 (was 10.0). Sect. 6.2: alpha1 9.63; the sentence on the v6 origin removed. Table 2 row 2: alpha1 9.63 +0.95/-0.85, t_b 31.1 +1.0/-0.8 s, alpha2 1.654 +0.070/-0.084, T0 scan 1.26-1.81 over -11.6 to +20.8 s, chi^2 alpha2 1.604, Delta AIC 226. The fits themselves (comparison with the analysis by hand, spectra BB2 and BB5, soft screen) are identical to v6. |
| Banerjee_bins | complete, verified; identical to v6 | Index statistic now leaves fits at a limit out: Table 4 shows 0.37 (12) (was 0.40 (13)); the note says S1_00 (fixed) and S1_09 (at the limit, 0.40) do not enter; Sect. 7.3 reworded accordingly. Fig. 6 from runs/v8 (legend LATENT). |
| bn180720598_catalog, bn190114873_catalog_limb | complete, verified; identical to v6 | src and the Code column ("v8") only. |
| GRB261029A_lc_matched30s (earlier windows, 30-s file) | complete, verified; comparison identical to v6 | Table 4 row 1 and Sect. 7.1 in black: TS 1.0002 (1.0002-1.371), flux 1.0011 (0.997-1.006) [5], index 0.005 (5); TS 13.7 vs 10.0 and flux ratio 2.06 for the sixth window. Onset 3.00 s with P = 0.993 (Sect. 6.1). |
| GRB261029A_lc (earlier windows, weekly 1-s file) | stopped at the report (exit 1) | Sect. 7.1 (two sentences) and the Table 4 note: the sixth window (63.1-79.4 s) lies after the ROI reached the zenith limit at 57.8 s. Each 30-s row is judged once, so the 30-s file kept the good time open to 73.8 s; with 1-s pointing the window has no exposure. The engine currently stops in that case; a fix that completes such runs with a flag is planned. Not called limb contamination. Sources: both runs' prepare/prepare_summary.json (gtis_relative_s [0, 57.79] and [0, 73.79]); GRB261029A_lc.log (limb warning "source zenith > 90 deg"; "LC26: no exposure"). |
| GRB261029A_auto (default, rapid response) | complete, verified | Sect. 6.1 rewritten: 7.3 min from the data check (10:22:13Z) to the verified summary (10:29:32Z), with three fit jobs while three other paper runs and two pilot runs shared the machine; 15 window fits; livetime-cube exposure on the 1-s rows; INT TS 53.0 (83.1 with the prior), 5 photons with P > 0.9; 71 photons, 8 bins over 6.2-54.5 s, all detected (also under the prior), no index fixed; good time ends at 57.8 s (ROI at the zenith limit); two episodes with flux peaks at 8.7-11.0 s and 30.7-43.4 s; onset 6.18 +- 1.02 s; 2.55 GeV at 43.7 s; T05 8.3 s, T95 >= 50.0 s; position 0.61 deg from the request (TS 8.0 lower there). The default run gives no decay index. Sect. 5.1: 5 and 71 photons. Fig. 2 from runs/v8. Abstract "7 minutes"; Sect. 3.1 and Conclusions 7.3 min. |
| GRB261029A_auto_limb (limb option: zenith cut per photon, same cut in the cube) | complete, verified | Sect. 6.1: 10 bins over 6.2-103.7 s, all detected, TS 59.1; decay from the peak window (37.6-42.0 s) is a PL with alpha = 5.06 +0.84/-0.80 over five windows (too few for a BPL); T0 scan 1.5-6.9 over -18.8 to +33.8 s. The text says that the agent did not choose the limb option by itself (we ran it as a check), and that the earlier 30-s analyses gave a similar index only because the 30-s rows kept the good time open past the limb crossing. 4.82 appears nowhere as a result. Table 7: GRB 261029A row from this run, labelled limb mode (note b). The planned limb-crossing warning is in future work. |
| convergence_GRB260226A_auto.json (script e764b50) | done | Sect. 7.5: even and odd grid points give alpha2 1.606 and 1.637 (full 1.633 +0.078/-0.101), t_b 33.86 and 32.86 s (full 32.85 +2.93/-1.37 s), Delta AIC 194.6 and 199.2 (full 195.2); no model outside a grid. Twenty random starts reach one minimum (S within 0.01, alpha2 equal to seven digits). Stated: converged in grid density, global within the tested starts; the half-grid interval endpoints move by up to 0.03. |
| Upper limits (Sect. 2.3 marker) | from GRB261029A_lc_matched30s, window LC26 | Profile limit 7.7e-4, Bayesian 8.7e-4 ph cm^-2 s^-1 (fits/LC26.json: photon_flux_ul, UL_method, photon_flux_ul_bayes). Table 1 note and App. A updated (profile limit is the default). |

## Other edits requested in this pass
- **Exposure (item 7):** Table 1, App. A, the App. B row and Sect. 5.7 now say that requests with 1-s pointing over long
  spans (the automatic GRB 261029A run, 30 339 rows; the pilot rerun) use the livetime cube built from the 1-s rows
  with gtltcube, because direct integration takes hours per run. With 1-s pointing the cube and direct integration agree
  within 1% (exposure test, cube_1s/direct_1s 0.9908-1.0039). Short windows and the GRB 260226A runs use direct
  integration (no exposure key in their requests). The old NOTE on the engine warning is replaced: since ef404e1 the
  warning is reference-relative.
- **Software statement (item 8):** "The engine uses the Fermitools, including GtBurst, NumPy, SciPy, Astropy and
  Matplotlib". threeML and astromodels are dropped from the dependency sentence (no import in src/, scripts/, bin/ or
  hpc/, checked 5 Dec). 3ML stays among the related tools in the Introduction. NumPy, SciPy and Matplotlib have no bib
  keys and are named without citation.
- **FIGREFRESH:** the three caption sentences about "AgenticLAT" are removed; the v8 legends say LATENT.
- **Figures:** Figs. 2, 3, 4 and 6 and the supplement's Fig. S1 come from the v8 runs (figA, figA, figC,
  fig_agent_vs_reference, figB). Fig. 5 (exposure) is unchanged, because it does not come from a run.
- **Supplement:** the photon figure is from v8; in Table S2 the paper-runs row is now v8 and the last row names the
  convergence check (done) and the pilot rerun (running).

## Review points closed (IDs from notes/REVIEW_TRACKER_v6.md)
| ID | What v7 says | Where |
|---|---|---|
| R2-1.8f | AICc adds 2k(k+1)/(n-k-1); for the 22 windows of GRB 260226A (k = 2, 4) Delta AIC goes from 195.2 to 193.5. `\tbu` sentence: the weaker pilot BPL preferences (Table 7) will be rechecked with AICc in the pilot pass | Sect. 5.3 |
| R3-14, V3-N, R1-20, V3-F14 | On request, referees receive the frozen code, the run folders behind every number (requests, fits, flux profiles, exposure kernels, summary.json with SHA-256 hashes, verify output), the simulation records and the session transcripts of the agent pilot | Software and data availability |
| R1-25 | Dependency sentence without threeML and astromodels | Software and data availability |
| R1-a | The matched GRB 261029A comparison shares the 30-s spacecraft file with the reference, so it cannot test the cadence effect. Exposure-isolating tests (fixed photons and good time, energy-dependent exposure, shifted row boundaries, cube resolution) are future work | Sect. 7.1; Sect. 9 (data paragraph) |
| R1-c, R3-c | N = 3 is the 2FLGC minimum, one photon per free parameter (index, normalisation, isotropic normalisation); 5 and 10 are an untested implementation choice; the adaptive binning has not been tested with injected light curves; injection tests named in future work | Sect. 5.1; Sect. 9 future work |
| R1-d | The break is sharp by construction; a smooth break, not tested, could move t_b and the asymptotic indices | Sect. 5.3 |
| R1-e | Recovery tests of the screen on injected soft spectra are part of the follow-up search | Sect. 9 future work |
| R2-1.6 | A background constrained from a control interval outside the burst was considered and not adopted | Sect. 2.2 |
| R2-1.11c | Localization starts once from the input position, gives statistical radii from the local curvature of TS, has no TS-map contours and no handling near the poles | Sect. 9 (calibration paragraph) |
| R2-1.15 | The end-to-end runs with the Fermitools are the validation cases; there is no separate integration-test suite; run records offered to referees | Sect. 7.6; availability |
| R3-13 | Token and cost records were not kept; the session transcripts are available to referees | Sect. 7.7 |
| R3-Q3 | Upper-limit indices other than -2 not tested (Sect. 2.3); coverage of the likelihood-ratio intervals not tested by simulation (Sects. 5.3, 9); the BPL minimum checked with 20 random starts (Sect. 7.5) | Sects. 2.3, 5.3, 7.5, 9 |
| V3-F2 | Causes of the scorer disagreements, F04 first: Codex did not offer the covered span | Sect. 7.7 |
| V3-S6 | Decay figure replaced by the v8 one: legend says LATENT and is readable at full width; the profile BPL is the thick black line; the residual axis is labelled chi (BPL) | Fig. 4 |
| V3-W3 | Abstract: "its TS is lower (median ratio 0.81), an offset that follows the background treatment"; no claim about the catalogue's own treatment | Abstract |
| V3-W6 | Abstract: "every new point-like LAT transient" | Abstract |
| V3-W7 | "Parent window" glossed at its first use in Sect. 3.3, with a pointer to Sect. 5.1; the legends now say LATENT | Sect. 3.3; Figs. 2, 3, 6 |
| D11 (decision) | Cube exposure with 1-s pointing over long spans | Table 1; Sect. 5.7; Apps. A, B |

Not closed in the paper: the tracker's side finding that README.md:169 still quotes the all-row GRB 261029A flux median
(1.0016) belongs to the README, which this task does not touch.

## \tbu items left
All are pilot numbers, to be set by the pilot rerun (runs/pilot_v8, still running):
- the abstract (1.000, 27 windows, 0.54 sigma, 0.81);
- Sect. 7.4 text and Table 5 (agent values);
- Sect. 8 pilot values (1.05-2.18, 1.44-2.61, -102 to +184 s, null fire rates 0.07%-6.0%, expected flags 0.23);
- Table 7 pilot rows;
- the AICc recheck sentence in Sect. 5.3;
- the Conclusions (1.000, 0.54 sigma).

No non-pilot `\tbu` remains; the GRB 261029A decay is now from the limb-mode check, so no `\tbu` or NOTE is needed for it.

## Numbers I could not trace, or that disagree with the brief
1. **GRB 261029A localization:** v8 gives a 90% radius of 0.063 deg (0.035 deg in the limb run). The TS difference to
   the requested position is 8.0 at 0.61 deg, which implies a radius several times larger (v6 had 0.656 deg). The
   radius comes from a finite-difference Hessian (step 0.03 deg) around one Nelder-Mead start (localize.py). v7 quotes
   the offset and the TS difference, says the radius is not consistent with them and is under check, and adds the
   localization method to the limitations. The radius needs a code check.
2. **AICc window count:** the brief used n = 24 (the light-curve bins), giving 193.7. The decay fit uses n = 22 windows
   (evolution.json profile_fit.n_windows), which gives 193.5; v7 uses 22.
3. **Convergence:** the odd-point alpha2 is 1.6375 in the file, written as 1.637 (the brief said 1.638).
4. **GRB 261029A wall time:** the brief said "first product 12:22:13". The log file was created at 12:22:11 local, so
   from the start of the command the time is 7.35 min. v7 states 7.3 min from the data-check record and says so.
5. **"~89.9 deg":** not found in the run files. v7 writes "the source zenith angle then passes 90 deg", from the run
   log's limb warning ("source zenith > 90 deg").
