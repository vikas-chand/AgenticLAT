# LATENT paper: changes v9 to v10 (figures and captions)

Date: 5 Dec 2026. v10 = v9 with every figure rebuilt from the run products and every figure caption rewritten. Text, tables and numbers outside the captions are unchanged; v9 (.tex/.pdf) is untouched (md5 of the v9 sources before and after: LATENT_paper_v9.tex 03a06d8c998f76bf83ac8bf1d0f899ef, LATENT_supplement_v9.tex 612c9cd1acc343d1c032b50c8aa923e5). Nothing is committed.

## Files

- Sources: `paper/LATENT_paper_v10.tex`, `paper/LATENT_supplement_v10.tex` (copies of v9; header line, figure paths, captions and one `% src (v10)` comment per figure added; labels, `\ref` targets and the v9 `% src` comments kept).
- Figures: `paper/figures/v10/*.pdf` and `*.png` (300 dpi); `paper/figures/v10/fig_architecture.tex` (standalone TikZ); `paper/figures/v10/value_checks.txt`; `paper/figures/v10/contact_sheet.png`.
- Scripts: `paper/scripts/fig_261029A_auto_lightcurve.py`, `fig_260226A_auto_lightcurve.py`, `fig_260226A_auto_decay.py`, `fig_exposure_referee.py` (rewritten), `fig_banerjee_comparison.py`, `fig_260226A_auto_photons.py`; shared helpers `latent_figstyle.py` (print-size scaling, colours, value-check and layout-check helpers) and `lightcurve_panels.py` (the two light curves); `plot_style.py` (PlotHelper, byte copy, md5 31cd48d4874799d78605b6302e7b5cac, checked); `make_v10_figures.py` rebuilds everything: `/Users/salim/anaconda3/bin/python3 paper/scripts/make_v10_figures.py`.
- The engine (`src/agenticlat/`) is not edited. The decay script imports the engine model functions `_pl`, `_bpl`, `_avg` and `good_pieces` read-only, so the curves and residuals are the engine definitions; its check recomputes them independently.

## Style decisions (all figures)

- PlotHelper `apply_style()` sets every rcParam; its values are not retyped. The style guide gives absolute sizes (base 16, label 18, tick 14, legend 12 pt) without a canvas width, and the FBOT scripts that use PlotHelper draw a single-column figure at 7.2-7.4 in for LaTeX to shrink by about 0.46. Here each figure is drawn at its slot width, measured from aastex701 (`\columnwidth` 242.27 pt = 3.352 in, `\textwidth` 513.12 pt = 7.100 in; the slots are 3.35, 5.54 and 6.39 in), and every size-type rcParam is multiplied by 0.55, which equals drawing at 1.8 times the slot and shrinking. Printed sizes: axis labels 9.9 pt, ticks 7.7 pt, legend 6.6 pt (the NPP figure legend size), axes 0.66 pt, ticks 3.3/1.65 pt (NPP: 0.7 pt, 3.5/1.8 pt). The saved PDFs are within 0.2% of the slot width, so LaTeX does not rescale them.
- Added to PlotHelper, not replacing it: STIXGeneral as the serif text face (PlotHelper selects STIX mathtext but leaves the text face to the matplotlib default) and TrueType font embedding (`pdf.fonttype` 42), as in the NPP scripts.
- Colours: PAL is the base (LATENT points PAL['G1'], grey context PAL['RET']/PAL['pre'], reference analysis PAL['B1']); model curves take the NPP red hues (C['gam'] #b2182b, C['xr'] #ef8a62). Filled markers use a pastel tint of their hue with a darker edge (NPP bars: alpha 0.45 face, full-hue edge); light grey (0.90) for bands and spans; framed legends (framealpha 0.9, edgecolor 0.6). Triangles are used for nothing (no upper limits occur in these runs; the code draws limits as arrows).
- Section 14 patterns, chosen per figure: 14a and 14h for the decay figure; 14f-style edged markers for all data; 14l for the photon colour bar. Panels are named by position words in the captions (no figure has four or more panels).
- Time axes: "Time since GBM trigger (s)" where T0 is the GBM trigger (GRB 261029A run, the decay fit, the Banerjee bins), "Time since $T_0$ (s)" where it is not (the GRB 260226A automatic run counts from MET 793795080.000, 0.958 s earlier), with T0 defined in the caption.

## Verification (the cheap protocol)

1. Value checks, in every script after it saves: the plotted values are read back from the matplotlib artists and compared with the run products read a second way (csv module for the ECSV tables, json for the JSON files; the plot uses astropy). Counts are compared with summary.json, values to float precision (relative 1e-12, error bars 1e-9). Layout checks in the same pass: no data vertex inside a legend or label, no label overlap, every axis and tick label inside the figure. All six scripts pass; full output in `paper/figures/v10/value_checks.txt`. Before reporting, `bin/agenticlat verify` passed on the three paper runs (GRB261029A_auto 14 bound, GRB260226A_auto 14 bound, Banerjee_bins 17 bound; 0 drifted, 0 missing; run_status complete).
2. One look at each final PNG for legibility and labelling. Found and fixed: decay legend over the late data and the "first LAT photon" label under the legend; the Banerjee middle y label clipped at the figure edge. The fixes were confirmed by the layout checks and the contact sheet.
3. Contact sheet: `paper/figures/v10/contact_sheet.png` (each figure at its printed width).

## Build

pdflatex, bibtex, pdflatex x3 (a fourth pass settles the labels, as for v9). LATENT_paper_v10.pdf: 23 pages (v9: 23); LATENT_supplement_v10.pdf: 7 pages (v9: 7). No undefined references or citations. The two "float is stuck" warnings of the paper (a table near line 1480) and three of the supplement are the same as in v9.

## Per figure

### Figure 1, architecture (figure*, \textwidth) (`fig:roles`)

Changes:
- Redrawn: the v9 TikZ picture inside the .tex is replaced by a standalone TikZ file, paper/figures/v10/fig_architecture.tex (compiled with pdflatex to fig_architecture.pdf, 7.10 x 3.35 in, included at \textwidth, so its type sizes are the printed sizes: titles 8.2-8.6 pt, text 7.0 pt, smallest 6.8 pt).
- Style of the NPP proposal schematic (fig_harness_flow.tex): pale rose boxes with thin darker borders, bold coloured titles with Font Awesome 5 icons (fontawesome5 compiles here), solid arrows for a request or task and dashed arrows for a result returned with a two-entry legend, a light grey frame with its title on the frame line ("LATENT"), a grey band for extensions, a products column with icons, Latin Modern (the Computer Modern of the paper).
- Layout: user and researcher (left), coding agent (top), the three layers side by side inside the LATENT frame (skill files, checks, Python engine), extensions (bottom band), products (right). The three kinds of safeguard are kept as labels instead of border styles: "written instructions, not enforced" (skill files), "executable" (engine checks), "conditional" (Stop hook).
- Content check: every element is in v9 Figure 1 or Sects. 3.1-3.5 and 4 of the text. "Unit tests" (listed by the planning brief under the checks) comes from Sect. 4 ("Engine changes must pass the unit tests") and Sect. 3.1 (install.sh --check). The v9 picture showed no products; the products column shows summary.json with checksums, the light-curve and photon tables, the figures of the report (Sect. 3.1: "It writes the report"), and extension results in their own folder (Sect. 3.5). The short report of Sect. 6.3 is not shown, because report_card.py, not the engine run, writes it.
- Verification: a word-box script (pdftotext -bbox) confirmed that no word crosses a box border (236 words, 0 crossings); one look at the 300-dpi PNG, then at the contact sheet. \usepackage{tikz} stays in the v10 preamble although the paper now has no TikZ picture (harmless; remove at the cut).

Value check: not applicable (a schematic); word-box overflow check 0 crossings.

CaptionHelper hits leaned on (style only): Ajello_2019 Fig. 1 (flow diagram of the LAT analysis pipeline; colour-coded stages named in the caption); Andreoni_2021_ApJ_918_63 Fig. 1 (ZTFReST flowchart); Murphy_et_al2013_transients Fig. 4 (pipeline illustration). Image query; similarity 0.69-0.70. Text queries returned only unrelated quicklook captions (similarity 0.19-0.22).

Old caption (v9):

```latex
Division of responsibility in LATENT and its three kinds of safeguard. Thick border: checks the engine
enforces (Section~\ref{sec:provenance}). Dashed border: written instructions, not enforced. Dotted border: the Stop
hook (Section~\ref{sec:hook}), which acts under stated conditions, sends a session back once and has not been tested
in a benchmark pass. An accepted request runs without approval steps; a change of method default needs the user.
```

New caption (v10):

```latex
Division of responsibility in LATENT, its three layers and its three kinds of safeguard. Left: the user, who
asks and decides on method changes, and the researcher, who sets the method defaults and reviews pull requests. Top:
the coding agent, which writes the request, runs the engine with one command and reports from \sw{summary.json}.
Middle: the three layers of LATENT. The skill files are written instructions; the engine does not enforce them. The
engine enforces its own checks (Section~\ref{sec:provenance}). The Stop hook acts only under stated conditions, sends a
session back once and has not been tested in a benchmark pass (Section~\ref{sec:hook}). Bottom: an extension runs only
on a complete run that verifies and joins the engine only through a reviewed pull request
(Section~\ref{sec:extensions}). Right: the products of a run. Solid arrows mark a request or a task, and dashed arrows
a result returned. An accepted request runs without approval steps; a change of method default needs the user.
```

### Figure 2, GRB 261029A light curve (column) (`fig:261029lc`)

Changes:
- Script paper/scripts/fig_261029A_auto_lightcurve.py (with lightcurve_panels.py) reproduces Fig A of the engine (src/agenticlat/report.py): lightcurve.ecsv detections at the geometric bin mid with bars to the bin edges, photon_flux and its error, index panel split into free / at limit / fixed (all eight free here), upper limits as arrows (none).
- T0 = 814930028.806162 = GBM trigger (summary.json timing.T0_source: TRIGTIME in glg_trigdat_all_bn261029060_v01.fit), so the axis reads "Time since GBM trigger (s)".
- New: light grey band after the end of the first good-time interval (prepare_summary.json gtis_relative_s, 57.79 s), labelled "no good time"; it shows the statement the v9 caption already made. Plain tick labels on the short log time axis (5, 10, 20, 50).
- 3.35 x 3.09 in (\columnwidth), units in parentheses, no title, no single-entry legend.

Value check: **PASS** (26 items ok, 0 failed). Examples:
  - light-curve windows in the table vs summary.json n_windows: 8 plotted, 8 in the products
  - detections in the table vs summary.json n_detected: 8 plotted, 8 in the products
  - flux points (detections): 8 plotted, 8 in the products
  - flux x (geometric window mid, s from T0): 8 values, max relative difference 0.0e+00
  - flux x-bar ends = window edges t0, t1: 16 values, max relative difference 0.0e+00
  - photon_flux: 8 values, max relative difference 0.0e+00
  - photon_flux_err (bar half-length): 16 values, max relative difference 2.6e-16

CaptionHelper hits leaned on (style only): Ronchi_et_al_2020 Fig. 3 (Top panel / Bottom panel: LAT light curve and photon indices); Fraija_190829A Fig. 6; Fraija_2019 Fig. 9. Text query; similarity 0.61-0.66 (image hits were visually similar but unrelated).

Old caption (v9):

```latex
Light curve of GRB~261029A from the automatic run in default mode; its request named the trigger time, the
position, the data files, a span of 0--30\,ks and an ROI of $10^\circ$, and no windows. Top: photon flux
(0.1--100\,GeV). Bottom: photon index. The good time ends at 57.8\,s, when the ROI reaches the zenith limit. $T_0$ is
the GBM trigger time, MET 814930028.806.
```

New caption (v10):

```latex
Light curve of GRB~261029A from the automatic run in default mode. Its request named the trigger time, the
position, the data files, a span of 0--30\,ks and an ROI of $10^\circ$, and no windows. Top: photon flux in
0.1--100\,GeV. Bottom: photon index. Each circle is one of the eight automatic bins; the horizontal bar spans the bin,
and the vertical bars are $1\sigma$ errors. All eight bins are detections, and every index was fitted freely. The
light curve shows two episodes, with flux peaks at 8.7--11.0\,s and 30.7--43.4\,s. The grey band marks the time after
the good time ends at 57.8\,s, when the ROI reaches the zenith limit. $T_0$ is the GBM trigger time, MET
814930028.806.
```

### Figure 3, GRB 260226A light curve (column) (`fig:260226lc`)

Changes:
- Script paper/scripts/fig_260226A_auto_lightcurve.py: same reproduction of Fig A as Figure 2.
- T0 = MET 793795080.000 (the request event.t0_met, the rounded trigger time of the event file), not the GBM trigger, so the axis reads "Time since $T_0$ (s)" and the caption defines T0, as in v9.
- New: light grey band over the nine bins (A03-A11, 23.60-65.45 s) that the soft-spectrum screen flagged (report/soft_component.json longest_soft_run), labelled in the index panel; the text of Sect. 6.2 describes this span next to the figure reference.
- 3.35 x 3.09 in.

Value check: **PASS** (26 items ok, 0 failed). Examples:
  - light-curve windows in the table vs summary.json n_windows: 24 plotted, 24 in the products
  - detections in the table vs summary.json n_detected: 24 plotted, 24 in the products
  - flux points (detections): 24 plotted, 24 in the products
  - flux x (geometric window mid, s from T0): 24 values, max relative difference 0.0e+00
  - flux x-bar ends = window edges t0, t1: 48 values, max relative difference 0.0e+00
  - photon_flux: 24 values, max relative difference 0.0e+00
  - photon_flux_err (bar half-length): 48 values, max relative difference 6.1e-16

CaptionHelper hits leaned on (style only): Ronchi_et_al_2020 Fig. 3; Fraija_190829A Fig. 6. Text query, similarity 0.61-0.65.

Old caption (v9):

```latex
Light curve of GRB~260226A from an automatic run: photon flux (0.1--100\,GeV, top) and photon index (bottom)
in 24 bins of at least 10 photons with $P>0.9$. $T_0$ is MET 793795080.000, the rounded trigger time of the event file,
0.958\,s before the GBM trigger.
```

New caption (v10):

```latex
Light curve of GRB~260226A from the automatic run. Top: photon flux in 0.1--100\,GeV. Bottom: photon index.
Each circle is one of the 24 bins of at least 10 photons with $P>0.9$; the horizontal bar spans the bin, and the
vertical bars are $1\sigma$ errors. Every bin is a detection. The index lies between $-2.6$ and $-5.5$ from 23.6 to
103\,s and between $-2.4$ and $-2.6$ in the last three bins. The grey band marks the nine bins from 23.6 to 65.5\,s
that the soft-spectrum screen flagged (Section~\ref{sec:soft}). $T_0$ is MET 793795080.000, the rounded trigger time of
the event file, 0.958\,s before the GBM trigger.
```

### Figure 4, GRB 260226A decay (figure*, 0.78 \textwidth) (`fig:260226decay`)

Changes:
- Script paper/scripts/fig_260226A_auto_decay.py reproduces Fig C of the engine (src/agenticlat/evolution.py): decay frame t - T0_decay with T0_decay = 793795080.95811 (GBM trigger), shift 0.958 s from the window T0; 22 fitted windows and 2 pre-peak windows; curves on the engine grid (np.geomspace, 400 points) evaluated with the engine model functions _pl/_bpl from evolution.json; residuals of the chi^2 BPL averaged over good time with the engine _avg; both T0 scans; dotted line at zero shift, dash-dotted line at the first LAT photon with P > 0.9.
- The review asked to emphasise the profile fit and keep the chi^2 comparator identified: the profile-likelihood BPL is the thick solid red curve ("main result" in the legend); the chi^2 BPL is a thin dashed curve of the same colour and the chi^2 PL a thin grey dash-dotted line, both named "(comparator)"; the residual panel is labelled "residuals of the chi^2 BPL". In the T0-scan panel the profile fits are filled symbols on solid lines and the chi^2 fits open symbols on dashed lines (style guide 14a), with direct labels alpha_1, alpha_2, alpha (PL); models in the red family, data in blue (14h).
- Removed: triangle markers for the BPL alpha_2 (house rule: triangles only for limits; now diamonds) and the numbers in the legend (they are in the text and Table 3). Legend moved off the data (the first look found it over the late points); "first LAT photon" label moved below the legend.
- 5.54 x 2.79 in (0.78 \textwidth).

Value check: **PASS** (65 items ok, 0 failed). Key items: the chi^2 in log flux rebuilt from the 22 plotted residuals is 31.8745 and equals evolution.json BPL chi2 (relative difference 2e-16); the window-averaged model behind the residuals equals the analytic good-time average to 2.3e-6; the three curves equal the evolution.json models at all 400 points; both T0 scans (2 x 3 x 15 values) equal evolution.json. Examples:
  - T0 shift (T0_decay 793795080.95811 - T0_windows 793795080.0): 1 values, max relative difference 0.0e+00
  - fitted windows plotted vs evolution.json n_points: 22 plotted, 22 in the products
  - fitted x = sqrt(t0 t1), decay frame: 22 values, max relative difference 0.0e+00
  - fitted x-bar ends = window edges: 44 values, max relative difference 0.0e+00
  - fitted photon_flux: 22 values, max relative difference 0.0e+00
  - fitted photon_flux_err: 22 values, max relative difference 6.1e-16
  - pre-peak detections plotted: 2 plotted, 2 in the products

CaptionHelper hits leaned on (style only): QV2023 Fig. 8 (light curve with BPL/PL fits in the top panels, a second quantity below, T0 definition at the end); aa7119-07 Fig. 2 (line styles of competing fits named in the caption); Ronchi_et_al_2020 Fig. 3. Text query, similarity 0.48-0.50.

Old caption (v9):

```latex
Decay of the GRB~260226A flux after its peak, with $T_0$ at the GBM trigger. Left: the $\chi^2$ comparator
fits of a power law and a broken power law, the profile-likelihood broken power law (the main result) and the
residuals of the $\chi^2$ broken power law, which assess the comparator only. Right: the decay indices as the assumed
$T_0$ is shifted, from the $\chi^2$ fits (filled) and the profile fits (open); the dash-dotted line marks the first LAT
photon with $P>0.9$.
```

New caption (v10):

```latex
Decay of the GRB~260226A photon flux (0.1--100\,GeV) after its peak, with $T_0$ at the GBM trigger. Top left:
the 22 windows from the peak on (filled circles) and the two earlier windows, which the fit leaves out (open grey
circles). The thick red curve is the profile-likelihood broken power law, the main result (Section~\ref{sec:decay}).
The dashed red curve and the grey dash-dotted line are the $\chi^2$ comparator fits of a broken power law and a power
law. Bottom left: residuals of the $\chi^2$ broken power law in units of the flux error; they assess the comparator,
not the profile fit. Right: the decay indices $\alpha_1$ (squares), $\alpha_2$ (diamonds) and the power-law $\alpha$
(circles) as the assumed $T_0$ shifts, from the profile fits (filled, solid lines) and the $\chi^2$ comparator (open,
dashed lines). The dotted line marks the GBM trigger and the dash-dotted line the first LAT photon with $P>0.9$. Over
the shifts, from $-11.3$ to $+20.4$\,s, the profile $\alpha_1$ falls from 9.5 to 1.8, while $\alpha_2$ stays between
1.27 and 1.73.
```

### Figure 5, exposure comparison (column) (`fig:exposure`)

Changes:
- paper/scripts/fig_exposure_referee.py rewritten in place (the v9 version is in git at 53a7bc7). Same inputs and same values: runs/exposure_test/GRB260226A_{cube_ft2_30s, direct_ft2_30s, cube_pt_1s}/fits/*.json over direct_pt_1s; x = tstop - tstart.
- Open red squares under filled blue circles, so the two 30-s variants stay distinguishable where they coincide; open grey diamonds for the cube with the 1-s file; grey band below one 30-s row; dashed line at 1.
- Extra check: the 27 plotted ratios equal review/FermiLATAgent_review_20261129/evidence/exposure_test_GRB260226A.csv to its four decimals. bin/agenticlat verify on the four exposure-test runs: 6 bound, 0 drifted, 0 missing each; run_status not recorded (they predate the run-status record).
- 3.35 x 2.39 in.

Value check: **PASS** (25 items ok, 0 failed). Examples:
  - reference windows (direct, 1-s file) with status ok: 9 plotted, 9 in the products
  - cube_ft2_30s: points: 9 plotted, 9 in the products
  - cube_ft2_30s: duration tstop - tstart: 9 values, max relative difference 0.0e+00
  - cube_ft2_30s: flux ratio: 9 values, max relative difference 0.0e+00
  - cube_ft2_30s: ratios equal the review evidence CSV to its 4 decimals (max |diff| 5.0e-05 <= 5e-5)
  - cube_ft2_30s: durations equal the CSV to its 2 decimals (max |diff| 4.5e-03)
  - direct_ft2_30s: points: 9 plotted, 9 in the products

CaptionHelper hits leaned on (style only): Freeburn_2024_fast_cadence Fig. 3 (relative flux difference against a second quantity, reference line and shaded region); Ajello_2019 Fig. 14 (fluxes against durations); Kocevski_2013_ApJ_765_116 Fig. 6. Text query, similarity 0.44-0.50, so no close neighbours; general AAS conventions.

Old caption (v9):

```latex
Flux in the nine Bayesian-block windows of GRB~260226A relative to the reference fit with direct exposure and
the 1-s pointing file, against the window duration. Squares: livetime cube with the 30-s spacecraft file; circles:
direct integration with the 30-s file; diamonds: cube with the 1-s file. The shaded region marks windows shorter than
one 30-s row. The ratios are relative to the reference, not absolute errors.
```

New caption (v10):

```latex
Photon flux in the nine Bayesian-block windows of GRB~260226A relative to the reference fit, which uses direct
exposure and the 1-s pointing file, against the window duration. Open red squares: livetime cube with the 30-s
spacecraft file. Filled blue circles: direct integration with the 30-s file. Open grey diamonds: cube with the 1-s
file. The grey band marks windows shorter than one 30-s row, and the dashed line marks equality with the reference.
With the 30-s file, both methods depart from the reference in the short windows, with ratios from 0.73 at 1.3\,s to
1.05 at 6.1 and 23.7\,s. With the 1-s file, the cube agrees with the reference within 1\%. In the longest window,
481\,s, the cube with the 30-s file gives 0.93. The ratios are relative to the reference, not absolute errors.
```

### Figure 6, Banerjee et al. bins (figure*, 0.9 \textwidth) (`fig:banerjee`)

Changes:
- Script paper/scripts/fig_banerjee_comparison.py reproduces the engine comparison figure (src/agenticlat/report.py): TS against TS with the engine limits [max(1, 0.5 min), 2 max] and a 1:1 line; flux ratio with bars ratio x hypot of the relative errors; index difference over sigma with the +-1 band.
- T0 = 793795080.958 = GBM trigger and Banerjee et al.'s T0, so both time axes read "Time since GBM trigger (s)".
- New: the bin whose LATENT index sits at the fit limit (S1_09, index_at_bound) is an open circle with a legend entry, because the text leaves it out of the index statistic. The value check caught one defect of the first draft: the fixed-index bin S1_00 entered the filled series as a NaN (13 drawn values, 12 in the products); the script now plots finite values only (the engine figure drew the same NaN, invisibly).
- Middle y label shortened to F_E^LATENT / F_E^Banerjee after the first look showed the long label clipped; the three axes now have the same height (checked in the script). The suptitle is gone. 6.38 x 2.09 in (0.9 \textwidth = 6.39 in).

Value check: **PASS** (28 items ok, 0 failed). Examples:
  - bins plotted (TS panel) vs summary.json comparison n_matched: 14 plotted, 14 in the products
  - TS_ref (x, left): 14 values, max relative difference 0.0e+00
  - TS_agent (y, left): 14 values, max relative difference 0.0e+00
  - axis limits [max(1, 0.5 min), 2 max]: 4 values, max relative difference 0.0e+00
  - flux-ratio points: 14 plotted, 14 in the products
  - x = sqrt(t0 t1): 14 values, max relative difference 0.0e+00
  - flux_ratio: 14 values, max relative difference 0.0e+00

CaptionHelper hits leaned on (style only): No close neighbours (text query, similarity <= 0.52): Freeburn_2024_fast_cadence Fig. 3; 2507.05215v1_2025 Fig. 3 (open vs filled markers named in the caption). General AAS conventions otherwise.

Old caption (v9):

```latex
GRB~260226A in the 14 bins of Banerjee et al.\ (Table~S1). Left: TS from the agent against TS from the paper.
Middle: ratio of the 0.1--1\,GeV energy fluxes. Right: index difference over the combined error; the grey band marks
$\pm1\sigma$. $T_0$ is MET 793795080.958. The two analyses share photons, so the combined errors overstate their
independence; the short bins show differences that the median ratio hides.
```

New caption (v10):

```latex
GRB~260226A in the 14 bins of Banerjee et al.\ (Table~S1), with their band, event class and $T_0$. Left: TS
from LATENT against TS from the paper; the dashed line marks equality. Middle: ratio of the 0.1--1\,GeV energy fluxes,
LATENT over Banerjee et al., with the relative errors of the two added in quadrature; the dashed line marks a ratio of
one. Right: index difference over the combined error; the grey band marks $\pm1\sigma$. The open circle is the bin
whose LATENT index reaches the fit limit of $-6$; the index comparison leaves it out. The first bin has its index fixed
at $-2$ in both analyses and has no point. $T_0$ is the GBM trigger time, MET 793795080.958. The two analyses share
photons, so the combined errors overstate their independence; the short bins show differences that the median ratio
hides.
```

### Supplement Figure S1, GRB 260226A photons (column) (`fig:260226photons`)

Changes:
- Script paper/scripts/fig_260226A_auto_photons.py reproduces Fig B of the engine (src/agenticlat/photons.py): photons.ecsv, P on viridis 0-1, star at photons_summary max_energy, log axes, energy in GeV.
- No photon in this run has P < 0.1, so the v9 legend entry "P_GRB < 0.1" named an empty class; the legend now names it only when such photons exist (checked in the script). Colour-bar label P above the bar (style guide 14l). The numbers left the legend (they are in Sect. 6.2).
- T0 = MET 793795080.000 (as Figure 3), axis "Time since $T_0$ (s)". 3.35 x 2.59 in.

Value check: **PASS** (20 items ok, 0 failed). Examples:
  - photons in photons.ecsv vs photons_summary n_photons: 721 plotted, 721 in the products
  - photons plotted (grey + coloured): 721 plotted, 721 in the products
  - grey photons, P < 0.1: 0 plotted, 0 in the products
  - grey photons: t: 0 values, max relative difference 0.0e+00
  - grey photons: energy in GeV: 0 values, max relative difference 0.0e+00
  - coloured photons: t: 721 values, max relative difference 0.0e+00
  - coloured photons: energy in GeV: 721 values, max relative difference 0.0e+00

CaptionHelper hits leaned on (style only): Chand_2020_ApJ_898_42 Fig. 3 (LAT photons and their association probabilities, shaded regions defined); Zhang_2025 (GRB 240825A) Fig. 1 (bottom panel: energies of high-probability events); Fraija_190829A Fig. 6 (right panel). Text query, similarity 0.50-0.55.

Old caption (v9):

```latex
Photon energy against time for GRB~260226A, coloured by the probability $P$ of coming from the burst; the
photons with $P>0.9$ define the bins, the onset and the duration. The star marks the highest-energy photon with
$P>0.9$. $T_0$ as in Figure~3 of the main paper.
```

New caption (v10):

```latex
Energy against time for the 721 photons in the bins of the automatic GRB~260226A run. The colour gives the
probability $P$ that a photon comes from the burst, on the scale at right. The photons with $P>0.9$ define the bins,
the onset and the duration. The open red star marks the highest-energy photon with $P>0.9$, 1.10\,GeV at 434.0\,s.
$T_0$ is MET 793795080.000, as in Figure~3 of the main paper.
```

## Caption protocol

For each figure: every `\ref` to it in the v9 text was read (Sects. 3.2, 4, 6.1, 6.2, 7.1-7.3; Supplement S2); `~/Desktop/Projects/CaptionHelper/caption-suggest <figure.pdf> -k 10` was run on the image and, because the image hits were visually similar but unrelated in content, again with a short `--text-query`; the hits served as a style corpus (length, panel naming, how lines and symbols are described, T0 stated last), not as a phrase bank; the figure PNG was looked at; the caption was composed in the WritingHelper voice (agent first, one action per sentence, no unearned emphasis, "prompt" not used). Every number in a new caption appears in the v9 text or in a run file: 22 fitted windows and two earlier windows (evolution.json n_points, lightcurve.ecsv), 721 photons (photons_summary.json n_photons); all others are quoted in the v9 text. New captions run 69-171 words (corpus norm 80-180; v9: 43-80).

## Not done / open

- The `\usepackage{tikz}` line is now unused in the main paper; left in place.
- Figure errors are called "1-sigma errors" in the captions of Figures 2 and 3: they are the likelihood errors of `pyLikelihood` (`fluxError`, Minuit index errors), which the v9 text does not label explicitly.
- The cut planned in `paper/V10_CUT_OUTLINE.md` (moving Figure 5 to the supplement, reordering Sect. 6) is not applied; it is meant to build on this v10.
