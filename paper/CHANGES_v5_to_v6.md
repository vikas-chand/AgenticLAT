# Changes from draft v5 to draft v6 (5 Dec 2026)

PI decision: the "~17 pp + supplement" option of `paper/V5_TARGET_OUTLINE.md`. All PROPOSED cuts applied; the
optional-supplement material moved to a separate document. v5 is unchanged.

Files (new): `paper/LATENT_paper_v6.tex` (main paper), `paper/LATENT_supplement_v6.tex` ("Supplementary material for
LATENT: A Fermi-LAT AI Agent for Transient Events", Supplement S1, sections S1-S6), this file, and their build outputs.
Both compile cleanly (pdflatex, bibtex, pdflatex x2): no errors, no undefined references or citations, no overfull
boxes.

## Page counts
| Document | v5 | v6 |
|---|---|---|
| Main paper, total | 26 | **22** |
| Main paper before the references | 25 (references after a page break) | **about 20.2** (references start in the left column of p. 21) |
| Supplement | - | **7** (S1-S6 plus one page of references; the tables sit on their own pages) |

The outline estimated about 17 pages for the main text plus the remaining appendices; the result is about 20.2. The
estimates per section were too low: Validation (Sect. 7) still takes about 6 pages with four tables (Tables 3-6) and
two figures, and Sect. 8 adds Table 7. Further cuts to reach about 17-18 pages are listed at the end; none is applied.

Non-comment words: main 18 607 (v5) -> 16 055 (v6); the supplement holds 2 937.

## What moved to the supplement (verbatim, with % src comments)
| v5 location | Supplement | Pointer left in the main paper |
|---|---|---|
| App. C, literature extraction and audit (687 words, Table 10) | Sect. S1, Table S1 (set full width) | App. C "The literature audit in brief" (169 words, all denominators: 13/71 with the split 10+2+2, 47, 11; 33/66; 31/67; 7/34) and the Introduction sentence |
| Fig. 4, photons of GRB 260226A (Sect. 6.2) | Sect. S2, Fig. S1 (caption reference to "Figure 3 of the main paper") | Sect. 6.2: "photon plot in Supplement S1, Sect. S2" |
| Table 4, experiments and code versions, full (413 words) | Sect. S3, Table S2 | Sect. 7 intro and the caption of the condensed Table 3 |
| Sect. 3.7, one session of the coding agent (text and Table 2) | Sect. S4, Table S3 | Sect. 7.7: "Supplement S1, Sect. S4, shows one session (case F03, Claude Code) in full"; Introduction |
| App. E, agent-pilot rubric as run (Table 12) | Sect. S5, Table S4 | Sect. 7.7, twice ("Supplement S1, Sect. S5") |
| App. F, defects found while building (Table 13) | Sect. S6, Table S5 | Sect. 4 (last sentence) |

Changes inside moved material: `\ref`s to the main paper became plain text ("Section 7.7 of the main paper"); labels
renamed `sup:*`; the last row of the full experiments table now names the v8 reruns (ef404e1, convergence script
e764b50) instead of the v7 runs (1be86e0), consistent with the [v8] tag. The supplement adds a short abstract, an
introduction sentence (citing 1FLGC and 2FLGC so that bibtex has citations) and one sentence before Fig. S1 and Table S2.

## What was condensed or moved inside the main paper (non-comment words, v5 -> v6)
| Item (outline row) | v5 | v6 | What changed |
|---|---|---|---|
| Intro, chain-of-choices paragraph (1) | 131 | 109 | the three examples kept, closing sentence dropped |
| Intro, literature-audit paragraph (1) | 155 | 57 | two sentences, counts kept; the split by kind moved to App. C |
| Sect. 3.2 safeguard paragraph (4) | 104 | 0 | moved into Sect. 4 (Agent reliability), now the only place that explains the three mechanisms |
| Fig. 1 caption (3) | 145 | 64 | roles text dropped (in Sect. 3.2); border meanings, untested hook and approval scope kept |
| Sects. 3.4 + 3.5, instructions and Stop hook (3) | 327 | 287 | merged into one subsection, 3.4 (labels `sec:instructions` and `sec:hook` both point to it); footnote with the two hook URLs kept |
| Sect. 3.7, session trace (3) | about 530 | 0 | to Supplement S4 |
| Sect. 4, Agent reliability (4) | 316 | 428 | gains the three-mechanism paragraph and the pointer to the defects |
| Sect. 5.3, flux decay (5) | 763 | 562 | profile-grid paragraph and the scalar-response discussion moved verbatim to App. A ("Profile grids", "Exposure weighting"); Eq. (2), the conditional errors and the T0-scan wording stay |
| Sect. 6.3, GRB 190114C (6) | 247 | 214 | one paragraph inside Sect. 7.4 ("Beyond the pilot"), label `sec:ex190114` kept; all numbers and the localization qualifier kept |
| Fig. 4, photons (6) | - | - | to Supplement S2 |
| Table 4 -> Table 3, experiments (7) | 413 | 286 | 6 rows (paper runs + 26 Nov runs; pilot; tests, tool layer and simulations; agent pilot; changes after the pilot; v8 reruns); host and sandbox notes kept |
| Sect. 7.2, exposure text (7) | 347 | 233 | one paragraph; keeps 0.73 = 1.37 exposure, 1% agreement with the 1-s file, "nine windows of one burst", both signs, flag only |
| Sect. 7.7, scorer disagreements + transcript search (7) | 271 | 152 | three sentences |
| Sect. 9, limitations before "Future work" (9) | 511 | 520 | one paragraph per type (scope; conditional results; calibration; data and instrument; evidence); no item dropped, so no saving |
| App. C (C) | 687 | 169 | summary; full text to S1 |
| Apps. E, F (E, F) | about 1 180 | 0 | to S5, S6 |
| Appendix tables (layout) | - | - | the defaults and settings tables now start the appendix and the `\clearpage` before the references is gone; they float out before the reference list (checked in the PDF) |

## Must-stay items: kept, some shortened
All items of the outline's "What must stay in the main text" list are in v6. Shortened in wording, not in substance:
- Exposure (Sect. 7.2): "consistency check, not an absolute accuracy" became "a reference that is itself not an
  absolute standard"; "not an error bound" stays in Sect. 5.7 and Sect. 9; 27% flux = 1.37 exposure and "nine windows
  of one burst" kept.
- Agent pilot (Sect. 7.7): the scorer disagreements are named (F04, F07, R1, R3) without the case-by-case detail, which
  is in Supplement S5 (rubric as run); "development pilot", one pass per host, no reliability estimate and no human
  scoring are unchanged.
- Curvature, decay errors and T0 scans, upper limits as 2FLGC Sect. 3.6.2, the pilot TS offset (0.81 free, 1.03 with
  the prior) and the timing differences: unchanged.

## Other changes in v6
- Background default (PI, 5 Dec): Sect. 2.2 now says that the background follows gtburst: Galactic template fixed at 1,
  isotropic free in [0.1, 10] with no prior. A footnote names the Fermitools package, because the bib has no gtburst
  key. The catalogue facts follow as context, with the 1FLGC wording checked against the 1FLGC text (Sect. 3.2): the
  Galactic normalisation was fixed at 1 for both event classes; the Transient-class BKGE isotropic estimate had a
  Gaussian prior of about 15%; the public isotropic template was free with no prior only in the Diffuse-class
  validation. The alternatives (both free, both fixed, a prior on the isotropic template) are presented as options.
  The same wording is in Table 1 ("as gtburst") and in the App. B row ("Follows gtburst; other treatments available;
  second TS with a 15% prior beside"). Sources: fermitools `GtBurst/commands/gtbuildxmlmodel.py` (galactic_model
  default "template (fixed norm.)", fixNormalization) and `GtBurst/LikelihoodComponent.py` (isotropic Normalization
  free, min 0.1, max 10). The paragraph grew from 57 to 107 source words (footnote and citations included): the 1FLGC wording could not be kept in
  fewer words.
- `\tbu` tag [v7] -> [v8]. The v8 reruns on ef404e1 (`runs/v8`, `runs/pilot_v8`) supersede the v7 runs, so every
  "v7 rerun" that refers to a pending number now reads v8. "On the v7 code" in Sect. 6.3 stays: the report was made from
  a v7 run. 206 `\tbu{` occurrences in both v5 and v6 (including the macro definition); none was dropped.
- `% FIGREFRESH` marks the three caption sentences that explain "AgenticLAT" in the legends (Figs. 2, 3, 6), so they can
  be removed when the v8 figures (with "LATENT" in the legends) replace them.
- The Introduction's outline paragraph lists what Supplement S1 holds.

## Open issues for the PI
1. Commit ef404e1 (the v8 engine) switches long spans with 1-s pointing to cube exposure ("cube and direct agree within
   1% with 1-s pointing"). Table 1 ("Exposure: direct integration ...") and Sect. 5.7 still describe direct
   integration. Update them together with the v8 numbers.
2. ef404e1 also changes the short-window warning to reference-relative wording, removes the negative-ROI suggestion,
   and computes the index statistic without fits at a limit. The Table 4 note on the Banerjee bins (0.40 with S1_09 at
   its limit; 0.37 without) should be checked against the v8 summary.
3. Length: about 20.2 pages before the references, not 17. Further cuts, PROPOSED and not applied (estimated saving):
   move Table 7 (decay of the showcase and pilot bursts) to the supplement and keep its text (0.35 p); move Fig. 6
   (Banerjee comparison) to the supplement (0.35 p); move the App. B defaults table and the App. D settings table to the
   supplement, keeping Table 1 (0.9 p); condense Sect. 7.1 (matched settings) by half (0.4 p); drop the condensed
   Table 3 from the main text, since the full table is in S3 (0.3 p); move the mixture identity of Sect. 6.2 to App. A
   (0.2 p); shorten Sect. 3.5 (extensions) to three sentences (0.15 p). Together about 2.7 p, to about 17.5 pages
   before the references.
4. The supplement's tables float to pages of their own (pp. 3-6). This is acceptable for a supplement; `[!t]`
   placement could gain about one page if wanted.
5. Carried over: acknowledgements and the author block are placeholders; `[TODO: tag]` (software availability, p. 18)
   is the only red text.
