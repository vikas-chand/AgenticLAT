# Changes from draft v7 to draft v8 (5 Dec 2026)

Files (new; v7 unchanged): `paper/LATENT_paper_v8.tex`, `paper/LATENT_supplement_v8.tex`, this file, and their build
outputs. Figures: unchanged; still `paper/figures/v7/`. Both documents compile cleanly (pdflatex, bibtex,
pdflatex x2): no errors, no undefined references, no overfull boxes.

| Document | Pages |
|---|---|
| Main paper | 23 (the references start in the lower half of p. 22, so about 21.6 pages come before them) |
| Supplement | 7 |

Abstract: 250 words (LaTeX removed, `$...$` counted as one word). `\tbu` left: none (0 uses; no orange text in the
PDF). `[TODO: tag]` (p. 19) is the only red text.

## Pilot (runs/pilot_v8, commit ef404e1 = the paper's engine)
All pilot sentences were recomputed from runs/pilot_v8/compare/{catalog_summary.json, catalog_windows.ecsv,
catalog_tl0_tl1.ecsv}, the catalogue runs' report/comparison.ecsv and lightcurve.ecsv, and the automatic runs'
summary.json and evolution.json.

| Quantity | v7 (first pilot, ef8221f) | v8 (rerun, ef404e1) | Where |
|---|---|---|---|
| Runs | 18 of 20 complete; one partial, one failed | 20 finished; 19 complete and verified; GRB 090510 automatic run partial (parent P07, 316-1000 s, 19 events, failed with all three optimisers) | Sect. 7.4; Table 3; Table S2 |
| Spacecraft file | 6 stitched 1-s + 30-s, 4 with 30-s only | all 10 on the weekly 1-s cut, livetime-cube exposure (limb mode for GRB 150627A) | Sect. 7.4; Table 5 caption (FT2 column dropped); App. D |
| Flux, median over 27 windows detected in both | 1.000 | 1.006 (range 0.90-1.12; extremes GRB 150627A 0.896 and GRB 090902B LAT 1.117) | Abstract; Sect. 7.4; Conclusions |
| Index, max over windows fitted freely and away from a limit | 0.54 sigma (28) | 0.53 sigma (all 28; GRB 130427A LAT) | Abstract; Sect. 7.4; Conclusions |
| TS, median ratio | 0.81 (0.56-1.46) | 0.81 (0.56-1.45) | Abstract; Sect. 7.4 |
| TS with the 15% isotropic prior | 1.03 (0.59-2.14), first pilot | 1.03 (0.60-2.23), recomputed from the v8 runs' TS_bkg_constrained | Sect. 7.4 |
| Coinciding windows counted once | medians unchanged | flux 1.0060 (25) vs 1.0058 (27); "unchanged at the quoted precision" | Sect. 7.4 |
| Onset vs T_LAT,0 | within 0.01 s for 7 of 9 | within 0.01 s for 8 of 10: GRB 140323A now has an onset (226.80 vs 226.8 s, from the probabilities of INT); GRB 160625B (10.3 vs 25.7 s) and GRB 150627A (22.9 vs 152.0 s) unchanged | Sect. 7.4; Table 5 |
| End vs T_LAT,1 | exact for 5; 090510, 180720B, 160625B later; 090902B earlier | exact for the same 5; the same isolated late photons (090510 239.9 s, 180720B 6029.0 s, 160625B 6450.7 s); 090902B earlier (761.5 vs 884.2 s); new: GRB 140323A earlier (473.5 vs 715.6 s) | Sect. 7.4; Table 5; Sect. 9 ("three of ten bursts") |
| GRB 140323A | automatic run failed | completes without light-curve bins (2 photons with P > 0.9 < 3), with the time-integrated result (TS 22.1, 3 photons with P > 0.9, detection not established), the detection claim and the photon timing | Sect. 7.4 |
| Decay fits (Table 7, Sect. 8) | ef8221f | ef404e1: late index 1.04-2.18; GRB 160625B T0 scan 1.48-2.64 over -102 to +184 s; all rows re-filled; Code column "ef404e1 for all rows" | Sect. 8; Table 7 |
| Soft screen | 9 tested, none flagged; null rates 0.07%-6.0%, sum 0.23 | 9 tested (140323A not tested), none flagged; null rates 0.08%-6.0%, sum 0.23 (0.2305) | Sect. 8 |

GRB 180720B, Sect. 7.3: the old sentence "the pilot gave the same ratios" no longer holds. The pilot uses the weekly
1-s file with cube exposure; the v8 catalogue run uses the 30-s trigger file. The text now gives the pilot's ratios
for the same windows (TS 0.64-0.73, flux 0.94-1.01).

## AICc (R2-1.8f)
Sect. 5.3 now says that the engine applies the preference rule to the AIC and reports AICc as a check (k = 2 and 4;
n = fitted windows). The BPL is kept with AICc for all three GRB 260226A configurations (193.5, 215.1, 142.0) and for
GRB 090510, 090902B and 130427A (14.9, 3.8, 15.2). It is not kept for GRB 080916C (3.3 -> 1.2) or GRB 160625B
(2.1 -> -3.1). Both are marked in Table 7 (note c), and Sect. 8 now reads "six of eleven (four with the AICc check)".
Source: runs/pilot_v8/aicc_check.txt.

## Localization (I-1)
Source: runs/pilot_v8/localization_consistency.json (factor 3; 25 of 28 runs consistent).
- **GRB 261029A (Sect. 6.1):** "under check" is replaced. The TS surface is not parabolic: the curvature radius would
  predict a drop of 432 at the 0.61 deg offset, against the observed 8.0. The radius understates the uncertainty, is
  not quoted, and contour-based radii are planned.
- **GRB 190114C (Sect. 7.4):** the 0.021 deg radius is no longer quoted. The TS drop at the catalogue position is 27.8,
  against 108 predicted.
- **Limitations:** the engine's radius is checked against the TS drop at the requested position; 25 of 28 runs
  agree; no radius is quoted for the three that do not.

## Other content
- **Banerjee decay (Sect. 7.3, one sentence plus its qualifier):** a chi^2 fit of their Table S1 fluxes breaks at
  30.3 s to alpha2 = 1.84 +- 0.10; the agent's fluxes give 1.76 +- 0.10 with the same break. This 0.1-1 GeV decay is
  kept distinct from their bolometric t^-1.5 -> t^-2.8. Source: `python scripts/banerjee_decay_check.py
  runs/v8/Banerjee_bins` (commit b4109dc), run read-only on 5 Dec; its output is quoted in the `% src` comment.
- **Future work:** the PI-approved screening sentence, verbatim. The clause on analysis below 100 MeV with energy
  dispersion is planned as an engine option; standard LAT events reach 30 MeV (2FLGC, cited) and the public Galactic
  model starts at 50 MeV (gll_iem_v07.fits ENERGIES extension, first plane 50.0 MeV, checked 5 Dec).

## Tracker leftovers (notes/REVIEW_TRACKER_v7.md)
| ID / item | v8 text | Where |
|---|---|---|
| R1-20 / R2-1.15 | Referee package adds "the literature-extraction and audit records" | Software and data availability |
| Sect. 5.7 opening | Rewritten: two methods chosen per request. Direct integration by default (GRB 260226A runs, matched GRB 261029A comparison); cube from the 1-s rows for requests whose spacecraft file is the weekly 1-s cut over a long span (automatic GRB 261029A, the pilot), for all their windows. The 1% agreement and the 30-s warning follow | Sect. 5.7 |
| Sect. 7.5 T0 scan | The scan re-evaluates the summed statistic on the same per-window flux profiles and exposure weights; only the window times shift; the window fits are not repeated, and no intervals are computed at shifted origins (src/agenticlat/evolution.py, profile_decay) | Sect. 7.5 |
| Sect. 9 pilot sentence | "a pilot of ten bursts, not a reproduction of the catalogue: it covers the catalogue's windows, onsets and end times, not its full method" | Sect. 9 |

## Numbers I could not trace, and open items
1. **aicc_check.txt** has no generating script among the committed scripts. Its numbers agree with my own arithmetic
   for GRB 260226A (193.51). The other rows are quoted from the file as written.
2. **The Banerjee decay check writes no output file.** I ran it read-only and quote its printed output in the `% src`
   comment.
3. **scripts/make_referee_package.py (7c7282f) does not yet copy notes/lit_audit/,** although the paper now promises
   the literature-extraction and audit records. The script, or the sentence, needs to match.
4. **The two GRB 180720B analyses now differ.** The v8 catalogue run (30-s trigger file, direct exposure) and the
   pilot (weekly 1-s, cube) give different flux ratios for the GBM window (0.970 and 0.942). Both are reported; the
   difference has not been traced further.
