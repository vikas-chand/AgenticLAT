# LATENT paper: changes v10 to v11 (the approved cut)

Date: 5 Dec 2026. v11 applies the PI-approved plan `paper/V10_CUT_OUTLINE.md` (PI "go ahead", 5 Dec): the paper holds
what stays true tomorrow; what will change lives in the repository. v10 is untouched (md5 before and after:
`LATENT_paper_v10.tex` 3c991d446604d4a1258913f435c28170, `LATENT_supplement_v10.tex` 5c1d0f64946083d036d1252400177213);
the cut text stays recoverable in v10 and git. Nothing is committed.

Coordinator additions applied in the same pass: the four ADS bib keys replace the inline references (FLaapLUC
`2018A&C....22....9L`, AstroGenesis `2026arXiv260928579S`, Astro-COLIBRI `2026PASP..138k4505S`, Banerjee et al.
`2026arXiv260726129B`; their `% TODO-ADS` lines deleted); `\submitjournal{ApJ}` in both preambles; the Use of AI text
is the PI's short version, with the AAS-guideline src comment.

## Files

- `paper/LATENT_paper_v11.tex`, `.pdf` (20 pages; v10: 23)
- `paper/LATENT_supplement_v11.tex`, `.pdf` (8 pages; v10: 7)
- `paper/LATENT_paper_v10_to_v11_diff.pdf` (for the PI, 24 pages) and `paper/LATENT_paper_v9_to_v11_diff.pdf` (for the
  outside writing check, 24 pages). latexdiff (scratchpad copy, `latexdiff-so`, `--exclude-textcmd="section,subsection"`).
  The default underline style gave 48 TeX errors (ulem `\sout` breaks on deleted display maths and across paragraph
  breaks), so both diffs use latexdiff's CFONT style: deleted text small and red, added text blue sans-serif. 0 TeX
  errors. Undefined references in the diffs occur only inside deleted text (labels that v11 removed: `app:settings`,
  `tab:settings`, `tab:versions`, `fig:exposure`).
- Build: pdflatex, bibtex, pdflatex x2 (plus one pass to settle labels). No undefined references or citations; bibtex
  0 warnings for both documents. Two "float is stuck" warnings in the main paper (same type as v10).

## Word counts (prose; tables, figures, equations, the quickstart block, comments and LaTeX commands excluded; `$...$` = 1 word; a citation = 1 word)

Counted with one script for both versions (`scratchpad/v11/wc_sections.py`). It counts v10 at 12,193 main-text words
where the outline quoted about 12,450 for v9 (the outline also counted equations and the command blocks); the
targets below are the brief's.

| Section | v10 | v11 | Target |
|---|---:|---:|---:|
| 1 Introduction | 802 | 699 | 600 |
| 2 Analysis contract | 831 | 752 | 750 |
| 3 Agent design | 1,176 | 867 | 850 |
| 4 Agent reliability | 407 | 543 | 450 |
| 5 Methods | 1,968 | 1,512 | 1,300 |
| 6 Showcase analyses | 1,748 | 1,481 | 1,250 |
| 7 Validation | 3,489 | 2,239 | 2,300 |
| 8 Flux evolution | 303 | 303 | 300 |
| 9 Limitations and future work | 953 | 594 | 450 |
| 10 Conclusions + software + Use of AI | 516 (289+143+84) | 499 (289+169+41) | 500 |
| **Main text** | **12,193** | **9,489** | **8,750** |
| Appendices | 913 (A 637, B 77, C 184, D 15) | 1,395 (A 1,133, B 77, C 185) | about 1,400 |
| Abstract | 250 | 250 (unchanged) | |

Pages: main text before the appendices 16 pages (v10: 20; Appendix on p. 16, references on p. 19 of 20); total 20
(v10: 23); supplement 8 (v10: 7). Target was 13-14 pages: not reached (see "Not done").

## New structure of the main text

1 Introduction; 2 Analysis contract (2.1-2.4 unchanged headings); 3 Agent design as a user journey: 3.1 three layers and
the five-line quickstart, 3.2 division of responsibility (Fig. 1), 3.3 provenance with the refusals, 3.4 before the
analysis, 3.5 during, 3.6 after (reports, verify, one-sentence extensions pointer); 4 Agent reliability with 4.1 written
instructions and the Stop hook; 5 Methods; 6 Showcase analyses: 6.1 benchmark (GRB 260226A in the bins of Banerjee et
al., Fig. 2), 6.2 discovery (sustained soft spectrum and decay, Figs. 3-4, Table 2), 6.3 rapid response (GRB 261029A,
Fig. 5); 7 Validation, one short answer per question: 7.1 matched settings, 7.2 cadence (one-sentence answer), 7.3
ten-burst catalogue pilot, 7.4 convergence (one-sentence answer), 7.5 failures, 7.6 agent pilot, 7.7 calibration;
8 Flux evolution; 9 Limitations (future work three sentences pointing to docs/ROADMAP.md); 10 Conclusions; software and
data availability; Use of AI; Appendices A (likelihood, exposure, upper limits and the decay fit), B (defaults), C
(literature audit in brief).

Supplement: S1-S6 keep their numbers (S2 gains the GRB 260226A timing, S3 is now the only experiments table, S5 gains
the scoring notes); new S7 cadence test with Fig. S2, S8 numerical checks of the fits, S9 test-case settings (Table
S6), S10 GRB 190114C in limb mode, S11 fitted indices in the curvature simulations. Main-paper section numbers in the
supplement updated to v11.

## Every moved or removed block (v10 section and line numbers; destinations in v11 numbering)

| v10 block | Destination in v11 |
|---|---|
| 2.2 1FLGC sentence (250-251): "for both event classes", the Diffuse-class validation clause | removed (detail; the 1FLGC context stays in Table 7, App. B) |
| 2.2 second-TS definition (265-268) | shortened in 2.2; the qualifier "sensitivity statistic of the penalised fits, not an ordinary likelihood-ratio detection test" is in App. A "Background prior" |
| 2.3 the one upper-limit window, 7.7e-4 and 8.7e-4 (293-295) | App. A "Upper limits" |
| 3.1 request/run paragraph (333-344) | split into 3.4 (request), 3.5 (one command, exit codes, 37 and 7.3 min) and 3.6 (report from summary.json) |
| 3.1 quickstart (345-359) | stays in 3.1; adds the README.md / docs/quickstart.md pointer |
| 3.4 written instructions and Stop hook (422-449) | 4.1 (Stop hook paragraph condensed; "it did not exist when the pilot ran" added from 7.6) |
| 3.5 extensions (451-465) | one sentence in 3.6 pointing to extensions/README.md; the how-to is in extensions/README.md and CONTRIBUTING.md; the NuSrcAgent contrast sentence removed |
| 4 safeguards paragraphs 2-3 (476-490) | merged without welding: the repeated data-check, verify and Stop-hook sentences removed (in 3.3 and 4.1) |
| 4 blind re-score sentence, "does not estimate the probability of success" (494-496) | removed (repeated in 7.6 and 9) |
| 5.1 GRB 261029A numbers, 5 and 71 photons (519-522) | removed (repeated in 6.3); pointer to 6.3 |
| 5.1 "does not split photons with equal arrival times" (534) | removed (detail) |
| 5.3 flux-decay maths: PL/BPL definitions, Eq. (profile), nuisance treatment, grid sentence, Eq. (average) and weights, break range, smooth-break caveat, AICc formula and values, chi2 detail (557-627) | App. A: "Flux-decay models", "Profile objective" (Eq. A1), "Window average and exposure weighting" (Eq. A2, merged with the v10 "Exposure weighting" paragraph, duplicate sentence removed), "Break rule and AICc"; the grid sentence (583-584) removed as a repeat of "Profile grids" |
| 5.3 kept in the main text | the fitted windows, the PL/BPL fitting conditions, the AIC rule as descriptive, AICc as indicative, the conditional likelihood-ratio intervals, the T0 scan as sensitivity, the chi2 comparator in two sentences |
| 5.7 exposure: "work this way" clause and the within-1% sentence (700-705) | removed (in 7.2 and S7) |
| 6 intro (723-727) | rewritten for the new order; one sentence points to docs/reports/ (28 per-run reports with verify stamps) |
| 6.1 onset-binning paragraph (793-797) | 7.1 |
| 6.1 listener paragraph (745-748) | shortened in 6.3 ("We have not implemented the listener ..."; standing download approval kept); the data-fetch sentence removed |
| 6.1 "contour-based radii are planned" (769) | removed (docs/ROADMAP.md) |
| 6.1 limb-option definition clause (777-778) | removed (in 2.1); pointer kept |
| 6.2 sum-of-power-laws identity (856-865) | App. A "Spectral evolution and curvature"; two-sentence pointer in 5.2 |
| 6.2 onset, duration, highest-energy photon, position (876-884) | Supplement S2 (verbatim); one-sentence pointer in 6.2 |
| 6.2 request details and the "span ran to 2500 s" repeat (820-821, 878) | shortened (Table S6 has the settings) |
| 6.2 score definition repeat (833-834) | shortened (definition in 5.5); the score of 7.1 and the threshold of 2 kept |
| 6.2 configurations sentence (908-911) | shortened (Table 2 lists band, class and threshold) |
| 6.2 chi2 residual clause (914) | removed (in the Fig. 4 caption) |
| 6.3 example report (977-996) | replaced by the docs/reports/ sentence in the 6 intro; the stamp numbers of the v7 report (14 bound, 0 drifted, 0 missing) are in the reports themselves |
| 7.3 Banerjee et al. comparison and TS paragraphs (1180-1205) and Fig. 6 (1352-1368) | 6.1 and Fig. 2; "both analyses fix the first bin's index" removed (in the Fig. 2 caption) |
| 7.3 GRB 180720B paragraph (1207-1221) | one sentence in the 7.3 TS paragraph (TS 0.65-0.73 free, 1.06-1.11 with the 15% prior); fluxes, indices, onset and the pilot values are in Tables 3 and 4 |
| Table 3, condensed experiments (1009-1049) | Supplement Table S2 (the full form, already there; "25 of 28 radii consistent" added to its last row); docs/versions.md pointer in the 7 intro |
| 7.1 matched GRB 261029A: upper-limit window TS 13.7 vs 10.0 sentence (1056-1057) | shortened; the values are in Table 3 note a |
| 7.1 agent defaults vs the analysis by hand (1078-1083) | Supplement S7; one sentence in 7.1 |
| 7.1 sum of photon probabilities, 704.07 and 704.04 (1085-1089) | Supplement S8; a clause in 7.4 |
| 7.2 cadence test and Fig. 5 (1139-1176) | Supplement S7 and Fig. S2; two-sentence answer in 7.2 (0.73-1.05, within 1%, relative to the 1-s reference, not an error bound) |
| 7.4 pilot: "every burst used ... 1-s pointing" (1231-1232) | removed (in the Table 4 caption) |
| 7.4 timing paragraph (1271-1280) | halved: onset and end values now only in Table 4; the gap starts (170.0, 625.0, 731.2 s), the matching 169.98 and 625.02 s, the 160625B episodes and both "cause not established" statements kept |
| 7.4 GRB 140323A (1289-1293) | two duplicate sentences made one |
| 7.4 GRB 190114C (1299-1317) | Supplement S10 (verbatim); short version in 7.3 (refusal, 0.993, isotropic at its bound, missing extended source, pointer to the radius statement) |
| 7.5 convergence (1370-1396) | Supplement S8 (verbatim); one-sentence answer in 7.4 |
| 7.6 unit-test list (1401-1403) | shortened |
| 7.6 two engine defects (1412-1414) | pointer to Supplement S6 (both rows already there) |
| 7.7 R5 gold-metric sentence (1422-1423) | removed (in the Table 5 note and the failures paragraph) |
| 7.7 blind-scoring disagreements and the F13/F05 observations (1464-1469) | Supplement S5 (verbatim); the 46-session search stays in 7.6 |
| 7.7 human-scoring paragraph (1494-1497) | shortened |
| 7.8 fitted-index simulations and the index-mapping sentence (1524-1541) | Supplement S11 (verbatim); two sentences in 7.7 (about 0.15 softer, no correction) |
| 9 limitations (1617-1664) | every limitation kept; explanations repeated from the body shortened; the further exposure tests (1650-1651) to Supplement S7 |
| 9 future work (1666-1686) | three sentences pointing to docs/ROADMAP.md (systematics and robustness; the follow-up search with the frozen screen and GRB 260226A as development burst; operations and evaluation) |
| App. D and Table 10 (1821-1858, 1950-1952) | Supplement S9 and Table S6 |
| Use of AI (1745-1749) | PI's short text (coordinator) |
| `\usepackage{tikz}` (15-16) | removed (no TikZ in the paper since v10) |

Kept in substance, as the brief requires (v11 sections): curvature as a preference with no calibrated p-value and Delta AIC = 2.1 below
the Delta AIC > 4 rule (6.2, 7.7); the conditional Monte Carlo tail probability (5.5, 6.2, 7.7); conditional decay
intervals and the T0-scan range as not an error (5.3, Table 6); the AIC rule as descriptive and AICc as indicative (5.3,
App. A); the partial GRB 090510 run in the counts (7.3, 8, Tables 4 and 6); the development agent pilot, one pass per
host, AI-scored, no human scoring, Stop hook absent (4.1, 7.6, 9); exposure differences relative to a 1-s reference, not
a bound (5.7, 7.2, 9, S7); the TS offset 0.81 to 1.03 and the 2FLGC isotropic fit (7.3); the timing differences (7.3,
Table 4); the GRB 261029A timed boundary and limb statements (6.3); the localization check, 25 of 28, no radius for GRB
261029A or GRB 190114C (6.3, 7.3, 9, S10); "fixed-position LAT transients" and the independent-tool sentence (1).

Repository pointers (each path checked on 5 Dec): README.md, docs/quickstart.md, install.sh (3.1, software
availability), extensions/README.md (3.6), docs/reports/ with README.md and 28 report PDFs (6), docs/versions.md (7),
docs/ROADMAP.md (9). The repository status "available to referees on request; public release planned" is stated once,
in software availability.

## Number check

Script `scratchpad/v11/numcheck.py`: every number token in the v10 main text (comments removed; prose, tables,
captions and equations) must occur in the v11 main text or the v11 supplement. Result: 16 tokens vanished, all
explained; no number in v11 is absent from v10 except the new section reference "5.7"; no number of the v10
supplement was lost (only old section references 6.3, 7.4, 7.5 and 7.7 were renumbered).

Vanished, with the reason:
- 10.1088, 1538, 3873 (the Astro-COLIBRI DOI), 138 and 114505 (its PASP volume and page), 2026 (the year written in the
  Astro-COLIBRI and Banerjee et al. inline references), 1709.04065, 2607.26129, 2608.23270, 2609.28579 (arXiv IDs):
  inline reference metadata replaced by `\citet`/`\citep` (coordinator); in the bibliography.
- 10.3, 25.7, 152.0: rounded repeats of the Table 4 values 10.27, 25.65 and 152.01 (deleted repetition).
- 625, 6029: the limitations repeat of 625.0 and 6029.0 (7.3, Table 4); the 5400-s gap is kept.
- 50 (MeV, the lower edge of the public Galactic model): future-work detail moved to docs/ROADMAP.md, which states it.

Count reduced but still present (each a deleted repeat): values of the removed condensed Table 3 (173, 199, 16 of 16,
19 of 20, 26 Nov, 4741812; all in Table S2); the report stamp of the v10 example report (14 bound, 0 drifted, 0
missing); the introduction's 33 of 66 and 31 of 67 (App. C); 5 and 71 photons in 5.1 (6.3); TS 13.7 vs 10.0 (Table 3
note a); the GRB 180720B values (Tables 3 and 4); the timing values 22.9, 239.9, 473.5, 715.6, 761.5, 840.5, 884.2,
6029.0, 6450.7 (Table 4); TS 9 and 0.1-1 GeV in 6.2 (Table 2); the -2.5 of the score definition (5.5); repeated
"SHA-256", "P > 0.9" and small integers.

## Not done, or done differently from the brief

1. Word target: 9,489 against 8,750 (+8%). Over target: Introduction (+99), Reliability (+93), Methods (+212),
   Showcase (+231), Limitations (+144). These sections carry the must-stay statements and the results; further cuts
   would have meant welding sentences or dropping limitations. Validation is under target.
2. Page target: the main text before the appendices is 16 pages, not 13-14. Floats (eleven tables and figures, seven
   of them full width) take about 3.5 pages. Options for the PI: Sect. 8 with Table 6 to the supplement (the outline
   text said "the pilot table and two sentences"), Table 3 to the supplement, or one light curve fewer.
3. Supplement additions beyond the brief's list (moved to meet the validation target, "each question with a short
   answer"): S10 (GRB 190114C details), S11 (index simulations), the GRB 260226A timing in S2, the scoring notes in S5,
   the sum-of-P check in S8.
4. App. A also holds the sum-of-power-laws identity (moved from 6.2 to keep Methods and Showcase near their targets).
5. Diff style CFONT instead of underline/strike (TeX errors with ulem, above).
6. Float placement: Fig. 5 (GRB 261029A light curve, 6.3 on p. 8) prints on p. 13, because floats keep their order
   behind the full-width Figs. 2 and 4 and Table 2. Not changed.
