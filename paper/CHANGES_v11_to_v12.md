# LATENT paper: changes v11 to v12 (final trim)

Date: 5 Dec 2026. The PI chose four options for the final trim: (1) Table 6 to the supplement, (2) Table 3 to the
supplement, (3) Figs. 3 and 4 merged into one figure*, (4) floats placed near their first reference. Goal: main text
before the appendices in 15 pages or fewer (v11: 16). **Reached: 15 pages.**

v11 is untouched (md5 before and after this pass: `LATENT_paper_v11.tex` 0e10a4260453e99fbce5a84111561d0b,
`LATENT_supplement_v11.tex` c7ac0283a8e40a155927a0872cb638ec, `LATENT_paper_v11.pdf` 1894d3f1a4d5e541de676d011f493d26,
`LATENT_supplement_v11.pdf` 2e1aa1a23c65198878d6ee0fb52b34cd). Nothing is committed.

## Files

- `paper/LATENT_paper_v12.tex`, `.pdf`: 19 pages (v11: 20)
- `paper/LATENT_supplement_v12.tex`, `.pdf`: 9 pages (v11: 8)
- `paper/LATENT_paper_v11_to_v12_diff.pdf`: marked-up diff, 20 pages. latexdiff (scratchpad copy,
  `latexdiff_dl/latexdiff/latexdiff-so`, `--type=CFONT --exclude-textcmd="section,subsection"`, as for v11): deleted text
  small and red, added text blue sans-serif. 0 TeX errors. Undefined references occur only inside deleted text (the
  labels v12 removes: `fig:260226lc`, `fig:260226decay`, `tab:validation`, `tab:decayall`).
- `paper/scripts/fig_260226A_lightcurve_decay.py` (new): the merged Figure 3 and its value check
- `paper/figures/v12/fig_260226A_lightcurve_decay.pdf`, `.png`, `value_checks.txt` (new folder; the v10 figures are
  unchanged)
- Build: pdflatex, bibtex, pdflatex x2 (plus one pass to settle labels). No undefined references or citations in either
  document; bibtex 0 warnings; no "float is stuck" warning (v11 had two). The one overfull box (9 pt, the title line) is
  as in v11.

## Page counts

| | v11 | v12 |
|---|---:|---:|
| Main text before the appendices | 16 (Appendix on p. 16-17) | **15** (main text ends and Appendix A starts on p. 15) |
| Total main paper | 20 | 19 (references p. 18-19) |
| Supplement | 8 | 9 |

Prose words (same counter as v11, `scratchpad/v11/wc_sections.py`): main text 9,493 -> 9,348 (Sect. 8: 303 -> 136;
Sect. 6: 1,481 -> 1,486 and Sect. 7: 2,239 -> 2,256 from the panel and supplement pointers); appendices 1,395 (unchanged);
abstract 250 (unchanged).

## Renumbering (v11 -> v12)

| v11 | v12 |
|---|---|
| Fig. 3 (GRB 260226A light curve, column) and Fig. 4 (decay, figure*) | Fig. 3 (one figure*, panels a-d) |
| Fig. 5 (GRB 261029A light curve) | Fig. 4 |
| Table 3 (comparisons with other analyses) | Supplement S1, Table S7 (new Sect. S12) |
| Table 4 (ten-burst pilot) | Table 3 |
| Table 5 (agent pilot) | Table 4 |
| Table 6 (decay of the showcase and pilot bursts) | Supplement S1, Table S8 (new Sect. S13) |
| Table 7 (defaults and their basis) | Table 5 |

Section numbers of the main paper are unchanged, so the plain-text section references in the supplement stay valid.
Supplement Sects. S1-S11 and Tables S1-S6 keep their numbers; the two new sections are added at the end.

## 1. Table 6 to the supplement (Sect. 8 shortened)

v11 Sect. 8 (two paragraphs) and Table 6 move verbatim to the new Supplement S1, Sect. S13 ("Flux evolution of the
showcase and pilot bursts"), with Table S8 and every `% src:` comment. Changes in the moved text: `\ref`s to the main
paper made plain ("Section 5.3 of the main paper", "main paper, Section 6.3", "Section 5.5 of the main paper").

Sect. 8 of the main paper now reads (three sentences, numbers unchanged):

> Among the eleven bursts with automatic light-curve bins, the two showcase bursts and nine pilot bursts, the
> profile-likelihood decay fit prefers the BPL for six (four with the AICc check of Section 5.3) and the PL for five;
> without the partial GRB 090510 run, whose bins lack the photons of a failed parent window, it prefers the BPL for five
> of ten (three with the AICc check). For the pilot bursts the late index, alpha_2 or alpha, lies between 1.04 and 2.18,
> with or without GRB 090510, conditional on the bins and T0. The soft-spectrum screen flagged none of the nine pilot
> bursts with light-curve bins, against an expected 0.23 flags if every measured index were -2.5 (Section 5.5);
> Supplement S1, Sect. S13 and Table S8, gives the fits, the T0 scans and the null rates.

Its src comment names the moved material and the files behind each number (6 of 11 / 5 of 10; AICc 4 / 3;
1.04-2.18; 0.2305).

## 2. Table 3 to the supplement (Sect. 7 pointer)

v11 Table 3 moves verbatim to the new Supplement S1, Sect. S12 ("Comparisons with other analyses"), as Table S7 with its
src comment; note a's `\ref{sec:val-numerical}` became "main paper, Section 7.1". One sentence introduces it there.

Main text:
- Sect. 7 introduction: "Table 3 gives the comparisons with other analyses." -> "Supplement S1, Sect. S12 and Table S7,
  gives the comparisons with other analyses and the windows entering each statistic." (the pointer sentence)
- Sect. 7.1 "(Table 3, note a)", Sect. 7.3 "(Table 3), TS was 0.65-0.73" and "0.993 times the catalogue's (Table 3)"
  -> "Supplement S1, Table S7".

Check of the numbers Sect. 7 relies on (each row of the moved table):
- GRB 261029A, matched: TS within 0.03%, flux within 0.6%, index within 0.005 sigma: in the text of Sect. 7.1. Note a
  (TS 13.7 vs 10.0; flux ratio 2.06) is detail; the text's claim (the sixth window, an upper limit in both, stays out
  of the flux statistics) stands without it.
- GRB 260226A by hand, matched: TS within 0.7% (2.7% in the last window), fluxes within 1.8%: in the text of Sect. 7.1.
- GRB 260226A by hand, agent defaults: pointed to Supplement Sect. S7, which holds the numbers (14-38%, 5%, TS within
  4.3%, indices within 0.24 sigma).
- Banerjee et al. bins: median flux ratio 1.06, range 0.90-1.39, indices within 0.37 sigma, median TS 11% lower: in the
  text of Sect. 6.1.
- GRB 180720B, catalogue windows: TS 0.65-0.73 (1.06-1.11 with the prior): in the text of Sect. 7.3.
- GRB 190114C, limb mode: flux 0.993 in the LAT/BEST window: in the text of Sect. 7.3; the rest in Supplement Sect. S10.
- The pilot numbers are in Table 3 (v11 Table 4) and the text of Sect. 7.3, unchanged.

## 3. Figs. 3 and 4 merged into one figure* (new Fig. 3)

**Script.** `paper/scripts/fig_260226A_lightcurve_decay.py`, built from `fig_260226A_auto_lightcurve.py` (with
`lightcurve_panels.py`) and `fig_260226A_auto_decay.py`, with PlotHelper exactly as they use it: `plot_style.py`
(byte copy) through `latent_figstyle.py` (`setup()` scaling, NPP-proposal palette, `tint`, marker and line sizes; the
same engine functions `_avg`, `_bpl`, `_pl`, `good_pieces` for the curves and residuals). Width `\textwidth`
(7.10 in), height 3.75 in.

**Layout.** Left column, one shared log time axis: (a) photon flux, the 22 fitted windows filled and the 2 pre-peak
windows open grey, the profile-likelihood BPL thick solid (main result), the chi^2 BPL thin dashed and chi^2 PL thin
dash-dotted, the nine flagged bins as a light grey band; (b) photon index of the same 24 bins with the same markers and
band; (c) residuals of the chi^2 BPL. Right column: (d) alpha1, alpha(PL), alpha2 against the shift of T0 (profile
filled/solid, chi^2 open/dashed), dotted line at the GBM trigger, dash-dotted line at the first LAT photon with P > 0.9.

**One time axis: time since the GBM trigger.** From `runs/v8/GRB260226A_auto`: window origin `summary.json` T0_MET =
MET 793795080.0 (= `report/evolution.json` T0_windows_MET = `lightcurve.ecsv` T0_MET); decay origin
`report/evolution.json` T0_decay_MET = MET 793795080.95811 (GBM trigger, TRIGTIME of the GBM TTE file). Shift =
0.958110 s. Window edges and band edges are plotted as t - 0.958110 s; the curves, residuals and T0 scan were in the
decay frame already. The band (23.60-65.45 s in the window frame, "23.6 to 65.5 s" in the text) is drawn at
22.65-64.50 s. The caption states the shift.

**Value check: PASS (118 checks, `paper/figures/v12/value_checks.txt`).** Plotted values are read back from the
matplotlib artists and compared with the run products re-read with the csv module and json:
- origins: the three T0_MET values agree; T0_decay source is the GBM trigger; shift 0.958110 s (rounds to 0.958);
- 24 windows: lightcurve.ecsv has 24 rows = summary.json n_windows = n_detected; 22 fitted (= evolution.json n_points)
  + 2 pre-peak flux points; x = sqrt(t0 t1), x-bars = window edges - shift, flux and both error halves: max relative
  difference <= 6e-16; 24 index points with index and both error halves equal to lightcurve.ecsv (every index free and
  away from a limit);
- curves: chi^2 PL, chi^2 BPL and profile BPL on the plotted grid equal independent formulas with the evolution.json
  parameters (max relative difference 0); the profile BPL (alpha1 7.61, t_b 32.9 s, alpha2 1.633) is the thickest line;
- residuals: the model behind each plotted residual equals the analytic good-time average of the chi^2 BPL to 2.3e-6;
  chi^2 rebuilt from the plotted residuals = 31.8745 = evolution.json BPL chi2 (relative difference 2e-16);
- band: soft_component.json flagged, 9 bins A03-A11 consecutive in lightcurve.ecsv; band edges in (a) and (b) =
  soft_component.json t_start, t_stop - shift = t0 of A03 and t1 of A11 - shift (relative difference 0);
- T0 scans (chi^2 and profile, alpha_PL, alpha1, alpha2, 15 shifts each) equal evolution.json; the first-photon line =
  evolution.json first_LAT_photon_P_gt_0p9_s = photons_summary first_above_100MeV t - shift;
- ranges and layout: every point inside its axes; legends, labels and panel letters free of data and of each other.

**Looked at the PNG at print size** (7.1 in wide; tick labels 7.7 pt, legend 6.6 pt, as the v10 figures). Fixed before
moving on: the flux label set on two lines (one line overran the 1.5-in panel); the T0-scan panel's y range raised to
11.2 so that "(d)" clears the alpha1 points; its legend kept left of the first-photon line (as in v11 Fig. 4); a small
"GBM trigger" label added on the dotted zero-shift line. No mislabelling found: the legend entries match the drawn
styles, the open grey circles are the same two windows in (a) and (b), the residual label names the chi^2 BPL.

**Caption (CaptionHelper).** `caption-suggest figures/v12/fig_260226A_lightcurve_decay.pdf -k 10 --text-query "GRB LAT
photon flux light curve with broken power-law decay fit, photon index, residuals, and decay index versus assumed T0
shift"`; top hits 0.73-0.66 (Zhang et al. 2025 GRB 240825A LAT flux and index with a BPL; an XRT light curve with
residuals in sigma and a temporal-index panel, Left/Right; a stacked-LAT light-curve figure with lettered panels). Used
as style only: open with subject and run, then one clause per panel in panel order with lettered panels, the
take-home last. The two v11 captions are merged; every number is kept. Changes of wording: "T0 is MET 793795080.000" of
v11 Fig. 3 became "count from MET 793795080.000" so that T0 means only the decay origin shifted in (d); the shift is
stated; marker and band sentences now cover (a) and (b) together.

Old caption, v11 Fig. 3:
> Light curve of GRB~260226A from the automatic run. Top: photon flux in 0.1--100\,GeV. Bottom: photon index. Each
> circle is one of the 24 bins of at least 10 photons with $P>0.9$; the horizontal bar spans the bin, and the vertical
> bars are $1\sigma$ errors. Every bin is a detection. The index lies between $-2.6$ and $-5.5$ from 23.6 to 103\,s and
> between $-2.4$ and $-2.6$ in the last three bins. The grey band marks the nine bins from 23.6 to 65.5\,s that the
> soft-spectrum screen flagged (Section~\ref{sec:soft}). $T_0$ is MET 793795080.000, the rounded trigger time of the
> event file, 0.958\,s before the GBM trigger.

Old caption, v11 Fig. 4:
> Decay of the GRB~260226A photon flux (0.1--100\,GeV) after its peak, with $T_0$ at the GBM trigger. Top left: the 22
> windows from the peak on (filled circles) and the two earlier windows, which the fit leaves out (open grey circles).
> The thick red curve is the profile-likelihood broken power law, the main result (Section~\ref{sec:decay}). The dashed
> red curve and the grey dash-dotted line are the $\chi^2$ comparator fits of a broken power law and a power law.
> Bottom left: residuals of the $\chi^2$ broken power law in units of the flux error; they assess the comparator, not
> the profile fit. Right: the decay indices $\alpha_1$ (squares), $\alpha_2$ (diamonds) and the power-law $\alpha$
> (circles) as the assumed $T_0$ shifts, from the profile fits (filled, solid lines) and the $\chi^2$ comparator (open,
> dashed lines). The dotted line marks the GBM trigger and the dash-dotted line the first LAT photon with $P>0.9$. Over
> the shifts, from $-11.3$ to $+20.4$\,s, the profile $\alpha_1$ falls from 9.5 to 1.8, while $\alpha_2$ stays between
> 1.27 and 1.73.

New caption, v12 Fig. 3:
> Light curve and flux decay of GRB~260226A from the automatic run, against time since the GBM trigger, the origin of
> the decay fit. The window times quoted in this caption and in the text count from MET 793795080.000, the rounded
> trigger time of the event file, 0.958\,s before the GBM trigger, so on this axis each window lies 0.958\,s earlier. In
> (a) and (b), each circle is one of the 24 bins of at least 10 photons with $P>0.9$: filled for the 22 windows from the
> peak on, and open grey for the two earlier windows, which the decay fit leaves out; the horizontal bar spans the bin,
> and the vertical bars are $1\sigma$ errors. Every bin is a detection. (a) Photon flux in 0.1--100\,GeV. The thick red
> curve is the profile-likelihood broken power law, the main result (Section~\ref{sec:decay}). The dashed red curve and
> the grey dash-dotted line are the $\chi^2$ comparator fits of a broken power law and a power law. (b) Photon index. It
> lies between $-2.6$ and $-5.5$ from 23.6 to 103\,s and between $-2.4$ and $-2.6$ in the last three bins. The grey band
> in (a) and (b) marks the nine bins from 23.6 to 65.5\,s that the soft-spectrum screen flagged (Section~\ref{sec:soft}).
> (c) Residuals of the $\chi^2$ broken power law in units of the flux error; they assess the comparator, not the profile
> fit. (d) The decay indices $\alpha_1$ (squares), $\alpha_2$ (diamonds) and the power-law $\alpha$ (circles) as the
> assumed decay origin $T_0$ shifts, from the profile fits (filled, solid lines) and the $\chi^2$ comparator (open,
> dashed lines). The dotted line marks the GBM trigger and the dash-dotted line the first LAT photon with $P>0.9$. Over
> the shifts, from $-11.3$ to $+20.4$\,s, the profile $\alpha_1$ falls from 9.5 to 1.8, while $\alpha_2$ stays between
> 1.27 and 1.73.

**References updated** (the text referred to both figures):
- Sect. 6.2, first paragraph: "(Figure~\ref{fig:260226lc})" -> "(Figure~\ref{fig:260226}(a)--(b))";
- Sect. 6.2, decay paragraph: "(Figure~\ref{fig:260226decay}, Table~\ref{tab:decay})" -> "(Figure~\ref{fig:260226}(a),
  Table~\ref{tab:decay})", and "(Figure~\ref{fig:260226}(d))" added after "falls from 9.5 to 1.8";
- Supplement Fig. S1 caption: "$T_0$ is MET 793795080.000, as in Figure~3 of the main paper." -> "$T_0$ is MET
  793795080.000, the window origin of the automatic run (main paper, Section~6.2)." (the main-paper Figure 3 now plots
  time since the GBM trigger).

## 4. Float placement

Changes in the source (placement options unchanged: `[t]` for figure*/table*, `[tbp]` for the column figure):
- Fig. 2 (Banerjee comparison) defined after the Sect. 6 introduction instead of inside Sect. 6.1, so it prints at the
  top of the page where 6.1 starts (p. 8).
- New Fig. 3 defined after the first paragraph of Sect. 6.2 (its first reference), Table 2 right after it.
- Table 3 (pilot) defined after the Sect. 7 introduction (its first reference) instead of at the end of Sect. 7.3.
- Table 5 (defaults) defined in Appendix B (its first reference) instead of at the start of Appendix A;
  `\usepackage{placeins}` and a `\FloatBarrier` after Appendix C keep it before the references.
- Each moved float keeps its `% src:` comment, with a one-line `% v12:` note on the move.

Float map, v12 (page of the first mention outside the caption -> page printed):

| Float | First mention | Printed | v11 |
|---|---:|---:|---|
| Table 1 (contract) | p. 2 (Sect. 2) | p. 2 | p. 2 |
| Fig. 1 (roles) | p. 4 (Sect. 3.2) | p. 5 | p. 5 |
| Fig. 2 (Banerjee bins) | p. 8 (Sect. 6.1) | p. 8 | p. 9 |
| Fig. 3 (GRB 260226A light curve and decay) | p. 8 (Sect. 6.2) | p. 9 | Figs. 3, 4: pp. 10, 11 |
| Table 2 (GRB 260226A decay, three configurations) | p. 9 (Sect. 6.2) | p. 10 | p. 9 |
| Fig. 4 (GRB 261029A light curve) | p. 10 (Sect. 6.3) | p. 11 | Fig. 5: p. 13 (6.3 on p. 8) |
| Table 3 (ten-burst pilot) | p. 10 (Sect. 7) | p. 11 | Table 4: p. 13 |
| Table 4 (agent pilot) | p. 13 (Sect. 7.6) | p. 13 | Table 5: p. 14 |
| Table 5 (defaults) | p. 17 (App. B) | p. 18 | Table 7: p. 17 (before its reference on p. 19) |

Every float now prints on the page of its first mention or the next.

Sections, v12: 1 p. 1; 2 p. 2 (2.1 p. 2, 2.2-2.4 p. 3); 3 p. 3 (3.1 p. 3, 3.2-3.6 p. 4); 4 p. 5 (4.1 p. 5); 5 p. 6
(5.1-5.3 p. 6, 5.4-5.7 p. 7); 6 p. 7 (6.1, 6.2 p. 8; 6.3 p. 10); 7 p. 10 (7.1 p. 11; 7.2-7.4 p. 12; 7.5-7.7 p. 13);
8 p. 14; 9 p. 14; 10 p. 15; Appendix A p. 15; B, C p. 17; references pp. 18-19.

Supplement, v12: S1 p. 1; S2-S5 p. 2; S6, S7 p. 3; S8 p. 4; S9-S11 p. 6; S12, S13 p. 7. Table S1 p. 2, S2 p. 3,
S3 p. 4, S4 p. 5, S5 p. 6, S6 p. 7, S7 and S8 p. 8; Fig. S1 p. 2, Fig. S2 p. 4.

## Checks

- Numbers: every number of the v11 main text (comments removed) is in the v12 main text or the v12 supplement
  (`scratchpad/v11/numcheck.py`, run as v11/v12): 0 vanished. Three counts drop by one, all explained: "0.1" and "100"
  (the two old captions each said 0.1-100 GeV; the merged caption says it once) and "3" (the supplement's "Figure 3
  of the main paper" pointer, a figure number). No number is new to the main text; "0.958" appears once more (the
  stated shift).
- Citations: the same 28 keys in the main paper and 3 in the supplement as in v11; the .bbl files list the same entries.
- References: no undefined `\ref` or citation in either document; no "??" in either PDF.
- Unchanged: author block, `\submitjournal{ApJ}`, the Use of AI text, the abstract.
- The burst ID in `notes/release_forbidden.txt` does not occur in the v12 sources, PDFs, the new script or this file.

## Not done / notes

- `paper/scripts/make_v10_figures.py` still rebuilds the v10 set; the new figure is built by running its own script.
- No supplement diff was made (not requested).
