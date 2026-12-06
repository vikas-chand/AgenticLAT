# Gemini review of LATENT v14: decisions (6 Dec 2026)

Applied to `paper/LATENT_paper_v14.tex` and `paper/agenticlat_v2.bib` only. PI direction: "be critical and fix genuine
problems" (PAPER_DECISIONS item 54). Item IDs follow `notes/GEMINI_REVIEW_v14_triage_20261206.md`. Each Gemini claim was
checked against the paper, the run files, the code or ADS before any edit. New and rewritten text is wrapped in `\chg`.
Every earlier comment is kept verbatim, and every new comment starts "v14 Gemini review". Not committed.

## Build and checks
- pdflatex, bibtex, pdflatex x2: 0 LaTeX errors, 0 undefined references or citations, 0 BibTeX errors. The
  baseline's BibTeX error ("Illegal end of database file", a truncated Huang et al. entry) is gone.
- 19 pages (baseline 20). Appendix A still starts on p. 12, slightly higher (text line 31 instead of 37). Section 5
  still starts on p. 10.
- Main text (Introduction to the end of Sect. 5, comments removed): 6604 prose words (baseline 6610); 7598 with captions
  and table notes (baseline 7628). Abstract: 242 words by our counter (texcount 246; baseline 246 and 250).
- Numbers: a token diff of the body text against the baseline shows no changed value. The additions are the two `\tbu`
  values; counts quoted from fixed records (pilot, planted-fault cases, CPU cores); the access date; the settings in the
  new Table 3 rows; and Table 6's GRB 260226A row at Table 5's precision. Every removal is a repetition cut listed below.
- US spelling: no British forms found in the body text. Forbidden IDs (`notes/release_forbidden.txt`): 0 hits in the
  tex, the bib and the PDF.
- Warnings:
  - Pre-existing and unchanged: one deferred float stuck at the Sect. 5 paragraph (aastex701) and one 9 pt overfull
    line at the keywords.
  - New: 9 "Font shape OT1/cmr/m/scit undefined" lines. They come from `\textit{Fermi}` in the small-caps running
    head (G1.8). LaTeX substitutes italic, and the head renders correctly.

## `\tbu` list for the number refresh (runs/v12, runs/pilot_v12)
| Where | Text | Source now |
| --- | --- | --- |
| Sect. 4.4, Spectral curvature | `\sw{Index1}` = `\tbu{$-2.6\pm0.9$}`, `\sw{Cutoff}` = `\tbu{$387\pm443$}` MeV | runs/v10/GRB260226A_auto/fits/INT_spectra.json, models.PLEC (Index1 -2.5579 +- 0.8543; Cutoff 387.28 +- 443.41) |

The `\tbu` draft marker now prints "[v12]" (it printed "[v8]").

The refresh will also change TS_curv = 4.1 and Delta AIC = 2.1 if the NewMinuit polish moves the INT fit. These numbers
are not in `\tbu`. The curvature simulations (`runs/curvsim_GRB260226A_INT_r3_*`) were compared with TS_curv 4.125 from
runs/v10.

## G1 clear fixes
| Item | Verdict | Change (old -> new, short) and check |
| --- | --- | --- |
| G1.1 event report | applied | 2.3 "After the analysis": "The report combines ..." -> "The run's report combines ...". Added two sentences: `bin/agenticlat assemble-report` builds from a verified run an event report that presents every product and recomputes nothing; it is released only after a coding agent on a second AI platform has re-derived each claim from the run files with its own code and found none failing, otherwise it stays an unstamped draft. Sources: docs/report.md, skills/latent-report/SKILL.md, bin/agenticlat (src/latent_report is outside the engine hash). No claim that stamped reports exist. See also the 4.5 intro under "Other genuine problems". |
| G1.2 photon, TS | applied (Summary: partly) | Abstract: "it recovers the burst's 94.1 GeV photon" -> "it identifies a 94.1 GeV photon"; "The median TS ratio" -> "The median test-statistic (TS) ratio". To stay under 250 words: "on which the results depend" -> "that change the results"; "over 27 windows detected in both analyses" -> "over 27 jointly detected windows"; "bind the products" -> "bind products". Summary: "recovering its highest-energy photon" -> "identifying a photon close to its published highest-energy photon". "94.1 GeV" was not added there, because PI decision 38 removed it from the Summary. |
| G1.3 curvature fit | applied | 4.4: added "all 100 PLSuperExpCutoff fits converged" (calibration.json PLEC n_valid 100, n_failed 0, n_second_start 0 under both nulls) and Index1 / Cutoff in `\tbu`. Added that the +0.15 shift is applied to every bin, "an approximation established for one steady index (Appendix C.3)". Verified in the calibration.json null texts: steady "one index -3.1006, indices shifted by +0.15"; evolving "with their own indices, indices shifted by +0.15". |
| G1.4 localization | applied | 2.2: the window is named ("the highest-TS window among INT and the parent windows, or among the requested windows"; localize.py step 1, helper_windows, and the 29 localization.json files). The one-sided rule is one sentence with "or 3 when that drop is below 1". "Capped" is explained: the flux limit of the stock gttsmap test source holds the map of a bright burst below the fitted TS (localize.py step 6, TsMap.cxx). Sect. 5 keeps the result: 24 non-trivial plus 5 trivial runs, and the GRB 190114C example. "predicts there a TS drop" is gone. |
| G1.5 pilot | applied; premise partly wrong | Counts quoted from bench_agent/RESULTS_p3.md: each host passed 22 cases in developer scoring; blind scoring gave Claude Code 22 pass and 1 fail, and Codex 18 pass, 4 partial and 1 fail. Unit tests do exercise the Stop hook: tests/test_verify_hook.py has 14 tests on synthetic Claude Code and Codex transcripts and was present at 082c1ae. No benchmark session exercised it. Correction: the "16 faults planted" were 16 tool-layer cases, 10 planted faults (F01-F10) plus 6 controls (C1-C6) (bench_agent/cases.py, harness.py tool_layer). They were built from copies of real requests and run folders. The text now says so, and that no control raised a flag. |
| G1.6 run times | partly applied | Machine named: "a shared Apple M4 Max computer (16 CPU cores)" (sysctl). The exposure difference is stated from the requests: GRB 260226A used direct integration on its 1-s file (no exposure key, ft2_fine); GRB 130427A used a cube on the weekly 1-s rows. Rejected: Gemini's causal claim that the exposure method explains why the longer burst ran faster. The runs also shared the machine differently (4-6 vs 2 concurrent runs; 3 vs 2 fit jobs), and the timestamps do not isolate the cause. |
| G1.7 background, 2.7%, Table D.1, access date | (a) applied; (b) rejected; (c) applied; (d) applied with a different date | (a) "In the tested windows" -> "In the tested windows of GRB 260226A". (b) No reason in the run files: BB9's reference TS is quoted as an integer (32), which explains at most about 1.6% of the 2.7%; the sentence is left. (c) Table 3 (settings) gains rows for runs/v10/GRB260226A_bblocks and for the two background variants, read from their requests. The variants use the 30-s spacecraft file (no ft2_fine), unlike the base Banerjee run. (d) "accessed 2026 November 12": data/catalog/fermilgrb_SOURCE.txt says the VOTable was fetched 2026-11-12. 5 December is the date of the CSV conversion, not of access. |
| G1.8 front matter | applied | `\shortauthors{Chand \& Sharma}`; `\textit{Fermi}` in `\title` and `\shorttitle`. Both render correctly; see the font note under Build and checks. |
| G1.9 note letters | applied | Table 1: c, a, b -> a (090510), b (140323A), c (150627A). Table 6: a = the new GRB 260226A cross-reference, b = AICc (080916C, 160625B), c = partial run (090510). They were b before a. |
| G1.10 agent -> LATENT | applied | Table 1 "agent / catalog" and its note -> "LATENT / catalog". Table 4 "agent defaults" -> "LATENT defaults". The App. A sentence "the agent integrates ..." is removed (G3 exposure repeat). Under PI rule 10, "the agent" -> "the coding agent" in 2.3 (extensions) and 3 (hook). |
| G1.11 software, facilities | applied | NumPy (2020Natur.585..357H), SciPy (2020NaMet..17..261V, ADS's bibcode) and Matplotlib (2007CSE.....9...90H) cited, with BibTeX from the ADS export (API). Added `\facilities{Fermi (LAT)}`. |
| G1.12 bibliography | applied, plus one fix | Fermitools: `howpublished` -> `publisher`. aasjournalv7's misc type adds a comma after the title and another before howpublished; tested, it now prints a single comma. Zhou, Chang & Murase re-exported from ADS (pages and doi; no bare URL). Huang et al.: ADS doi 10.48550/arXiv.2607.27650 added. The committed entry also ended inside its abstract (no closing quote or brace), which BibTeX reported as an error in every build; it is replaced by the ADS export without the abstract. The plain-text "Note:" line is commented out. |
| G1.13 duplicated decay row | applied (same precision + cross-reference) | Table 6's GRB 260226A row: alpha2 1.63 +0.08/-0.10 -> 1.633 +0.078/-0.101, as in Table 5 and the text, with note a "The automatic configuration of Table 5, given at its precision." The row stays, so the ten-burst table remains complete. |
| G1.14 Use of AI | applied | "... and ChatGPT (OpenAI) and Gemini (Google) with rewriting and reviewing the manuscript". |

## G2 rewrites (take what is better)
All ten are applied; the before and after texts are at the end of this file. Facts, numbers, citations and references
are unchanged, except for the mandated additions marked below.

| Paragraph | Words before -> after | What changed |
| --- | --- | --- |
| 2.2 binning | 192 -> 188 | three methods in order; the untested-scheme caveat moved to the end (it sat between methods 2 and 3) |
| 2.2 spectral models | 193 -> 188 | AIC rule stated once (it read "improves ... by more than 2, that is ... exceeds 2"); "in the opposite direction" -> "hardens" |
| 2.2 soft screen, para 1 | 164 -> 164 | prose instead of a rule list. The score (-2.5 - mu)/sigma_mu is now defined (soft.py); "score" was used but never defined |
| 2.2 soft screen, para 2 | 101 -> 101 | caveat moved after the resolution of p |
| 2.3 during the analysis | 131 -> 142 | The rewrite itself is about 3 words shorter. The growth is the G1.6 machine and exposure clause plus the G3 move of the 130427A run time, with "products and summary" (PI). |
| 3 Barnes/PROOF | 158 -> 155 | list split from its claim; Stop hook brief but still conditional (G3); "adds four safeguards" kept |
| 4.2 para 1 | 198 -> 194 | shorter sentences. Accuracy fix: both pilot runs took the catalog's class (requests); the old text implied only the catalog-window run did |
| 4.5.1 para 2 | 221 -> 209 | null flag rate and p cited from 4.4 (G3); "this soft emission", after the hard component of Huang et al., -> "the soft LAT emission"; time origins kept |
| 4.5.2 para 2 | 154 -> 152 | catalog agreements first, then the two comparisons with Ackermann et al. together; same-photon caveat kept |
| 5 para 2 | 151 -> 136 | sample first, then counts; "retain the PL" kept; GRB 090510 explained once (4.2) |
| 5 para 5 | 175 -> 148 | rule moved to 2.2 (G1.4); "predicts there a TS drop" gone; the energy-dispersion sentence (G6.2) replaces the repeated 0.15 sentence |

## G3 repetition cuts
| Item | Verdict | Change |
| --- | --- | --- |
| App. A exposure repeat | applied | sentence replaced by a pointer to the 2.2 exposure paragraph |
| App. A UL repeat | applied | index -2, refit and 2.71 rule not repeated; the tool call kept |
| App. A "Background prior" | applied | folded into 2.2 ("LATENT uses this penalized statistic only to flag ...; detections and upper limits use TS"); pointer removed |
| per-burst Delta AICc -> D.5 | applied | moved verbatim with its src comment; App. A points to D.5 |
| 4.5.2 timing repeat | applied | 31.7 min, endpoint and exclusions said once, in 2.3 |
| Stop hook once in 3 | applied | full statement in the instructions paragraph; brief in Barnes and in Sect. 5; Fig. 1 caption unchanged (PI) |
| Pilot once in 3 | applied | Sect. 5 keeps only the limitation |
| Sect. 5 para 1 decimals | applied | "(median photon-flux ratio 1.006, indices within 0.53 sigma)" dropped |
| GRB 090510 once | applied | Sect. 5 and D.5 point to 4.2; the table notes keep their wording |
| GRB 190114C | applied | 4.2 in two sentences; D.4 drops the zenith and refusal repeat. The automatic-request failure stays in Sect. 5 (it is not stated elsewhere), shortened |
| Profile checks | applied | 4.3 shortened to the verdict |
| Scalar response | applied | C.2 mention removed (App. A and Sect. 5 keep theirs) |
| Curvature 0.15 | applied | separate 4.4 paragraph merged into the curvature paragraph; Sect. 5 keeps only the G6.2 pointer |
| Soft-screen rates | applied | 4.5.1 cites 4.4; also dropped 4.4's "these calculations do not calibrate the full adaptive analysis" (said in 2.2) |
| 0.23 flags once | applied | D.5 refers to Sect. 5 |
| GRB 260226A photon | applied | numbers kept in the D.2 text, dropped from the Fig. 6 caption |
| Fig. 4 caption | applied | request sentence removed |
| Extended sources | applied | dropped from 4.2 and Sect. 5 (stated in 2.2 and D.4) |
| Untested coverage | partly | 2.2 localization "with untested coverage" dropped. Kept: 2.2 decay; Sect. 5's robust-vs-conditional sentence (PI); Sect. 5's localization statement (specific to counterparts); the abstract (PI). |
| Further repeats (not in the triage, same rule) | applied | 2.2 exposure "not an error bound" (Sect. 5 says it); 2.3 instruction sentence (Sect. 3 says it); 2.3 consultation sentence (2.1 says it; "or needs a download" added there, AGENTS.md); Sect. 5 "T95 completeness flag is not a calibrated bound" (2.2 says it); Sect. 5 localization paraboloid repeat |

## G4 appendices
- A: kept and trimmed (above). B: kept.
- C: kept. The orphaned C.3 first sentence ("Earlier curvature simulations in Section 4.4 used the measured indices
  directly ..."; Sect. 4.4 describes no earlier simulations) -> "To measure the index shift applied in Section 4.4,
  we first simulated spectra with the measured indices unshifted, since LATENT's fits omit energy dispersion."
- D.4: no longer repeats 4.2. D.5: repeated prose removed (Sect. 5, App. A and Table 6 already hold it). Table D.1:
  three rows added (G1.7).

## G5 checklist (not in this task)
Not addressed: email for K. Sharma, repository URL and Zenodo DOI, funding, `\finaltrue` and `\todofalse`, UAT IDs,
Fig. 1 "User" vs "Researcher". The abstract target of 210-230 words was not adopted; the task set 230-245, and the
abstract has 242. `bin/agenticlat` is now introduced in the text (2.3, assemble-report).

## G6 referee questions
| Item | Verdict | Change |
| --- | --- | --- |
| 1 TS offsets | applied | Sect. 5: the catalog and Banerjee et al. TS offsets are not decomposed into causes "such as event-class version, field-source catalog and Galactic template", and are not attributed to the background treatment alone. ("Such as" is used because Banerjee et al. used the same P8R3 TRANSIENT020 class as our run.) |
| 2 energy dispersion | applied | Sect. 5: it matters below a few hundred MeV and for soft spectra (PI decision 54); App. C.3 measured about 0.15; neither the soft-screen threshold nor the cutoff preference has been tested with dispersion enabled (the engine never enables it) |
| 3 PLEC parameters, convergence | via G1.3 | |
| 4 event class | applied | Sect. 5: the catalog runs took the catalog's class, for most bursts TRANSIENT010E (Appendix B), so they do not test the default TRANSIENT020E against it. Gemini's "cosmic-ray background in long spans" is not in this task, and nothing on disk measures it, so it was not added. |
| 5 pilot counts | via G1.5 | What the coding agent adds beyond the CLI is left for the PI's referee reply |
| 6 break and localization sensitivity | partly (G1.4) | The rule and its never-fired result are stated. No new analysis. |

## Other genuine problems found while applying the review
- 4.5 intro: "and the repository holds the report of each run, with the outcome of verify" was dropped. docs/reports
  holds only the v8 reports (engine ef404e1), none from the final runs, and no stamped event report exists yet.
  Restore it when the final-run reports are in the repository.
- Validation intro: "separates agreement with published analyses from numerical convergence, failure handling and
  coding-agent behavior" -> "... from numerical convergence and the calibration of thresholds". Failure handling and
  the pilot are in Sect. 3 (PI decision 17).
- Banerjee background variants (Table 3 comment): the 1.35 run uses the 30-s spacecraft file, while the 0.89 base run
  uses the 1-s file. The galfixed run (30-s file, default background) gives 0.90, so the cadence moves the median TS
  ratio by about 0.01 and the background treatment by about 0.45. The text's claim stands; it now notes the file in
  Table 3 only.

## For the PI
1. G1.5 correction to approved text: "16 faults planted" -> 16 cases = 10 planted faults + 6 controls.
2. The \tbu values (above), and the possible change of TS_curv and Delta AIC with the v12 polish relative to the
   simulations.
3. The dropped claim that the repository holds a report of each run (restore when true).
4. Whether Sect. 4.5.1 should name the 30-s file of the fixed-background run (0.90 with the default background on the
   same file).
5. Summary wording for GRB 130427A (no "94.1 GeV", per decision 38).

## G2 before and after
#### G2.1  Sect. 2.2, binning

Before (192 words):

> LATENT offers three methods for constructing the light curve. In our earlier single-burst analyses, including that of GRB 260226A, we used Bayesian blocks on the photon arrival times [2013ApJ...764..167S]. LATENT implements this method with the bayesian_blocks function of Astropy [2022ApJ...935..167A], adopting a false-alarm parameter $p_0=10^{-3}$ and using events of the event file within the ROI, subject to the time and energy selection. For GRB 260226A it recovers the raw edges of the nine blocks of our earlier analysis. The default for automatic runs follows 2FLGC [2019ApJ...878...52A] in using photons with $P>0.9$: LATENT constructs a logarithmic grid of 20 bins per decade between the first and last such photon and merges adjacent bins until each contains at least $N$ of them. We set $N=3$ below 100 such photons, $N=5$ from 100 to 299 and $N=10$ from 300 on. The minimum $N=3$ follows 2FLGC, corresponding to one photon per free parameter (index, normalization and isotropic normalization); the higher minima, the parent windows and the 20-per-decade grid are our choices. We have not tested the complete adaptive scheme with injected light curves. Alternatively, LATENT can group every $N$ consecutive photons with $P>0.9$ into a bin.

After (188 words):

> LATENT builds the light curve in one of three ways. The first, used in our earlier single-burst analyses including that of GRB 260226A, applies Bayesian blocks to the photon arrival times [2013ApJ...764..167S]: LATENT calls the bayesian_blocks function of Astropy [2022ApJ...935..167A] with a false-alarm parameter $p_0=10^{-3}$ on the events of the event file within the ROI that pass the time and energy selection, and for GRB 260226A it recovers the raw edges of the nine blocks of our earlier analysis. The second, the default for automatic runs, follows 2FLGC [2019ApJ...878...52A] in using photons with $P>0.9$: it merges adjacent bins of a logarithmic grid, 20 per decade between the first and last such photon, until each contains at least $N$ of them, with $N=3$ below 100 such photons, 5 from 100 to 299 and 10 from 300 on. The minimum $N=3$ follows 2FLGC, one photon per free parameter (index, normalization and isotropic normalization); the higher minima, the parent windows and the 20-per-decade grid are our choices. The third groups every $N$ consecutive photons with $P>0.9$ into a bin. We have not tested the complete adaptive default with injected light curves.

#### G2.2  Sect. 2.2, spectral models

Before (193 words):

> Spectral models. For windows with $\mathrm{TS}\geq25$ and at least 15 predicted burst photons, LATENT also fits the Fermitools functions PLSuperExpCutoff (with Index2${}=1$, an exponential cutoff) and BrokenPowerLaw2. A fit is valid if it converges with finite errors and no parameter at a limit of its range. When both the alternative and PowerLaw2 fits are valid, LATENT prefers the alternative if it improves the Akaike information criterion [1974ITAC...19..716A], $\mathrm{AIC}=2k-2\ln L$ for $k$ free parameters, by more than 2, that is, if $\Delta\mathrm{AIC}$, the AIC of PowerLaw2 minus that of the alternative, exceeds 2. This rule identifies a model preference, not a curvature detection. We also report $\mathrm{TS}_\mathrm{curv}$, twice the gain in $\ln L$, as defined for 4FGL [2020ApJS..247...33A]. Its nominal significance assumes Wilks' theorem even though the PowerLaw2 limit can lie on a parameter boundary [1954AnnMS..25..573C]; we assess its null distribution by simulation for one window only. In the last automatic bin of GRB 260226A, PLSuperExpCutoff gave $\mathrm{TS}_\mathrm{curv}=7.4$, but its Index1 reached the limit of $+1$, so LATENT retained PowerLaw2. A cutoff softens with energy, whereas evolution of the power-law index within a window curves the summed intrinsic spectrum in the opposite direction (Appendix <app:likelihood>).

After (188 words):

> Spectral models. For windows with $\mathrm{TS}\geq25$ and at least 15 predicted burst photons, LATENT also fits the Fermitools functions PLSuperExpCutoff, with Index2${}=1$ (an exponential cutoff), and BrokenPowerLaw2. A fit is valid if it converges with finite errors and no parameter at a limit of its range. When an alternative and PowerLaw2 are both valid, LATENT prefers the alternative if $\Delta\mathrm{AIC}$, the Akaike information criterion [1974ITAC...19..716A], $\mathrm{AIC}=2k-2\ln L$ for $k$ free parameters, of PowerLaw2 minus that of the alternative, exceeds 2. This rule identifies a model preference, not a curvature detection. We also report $\mathrm{TS}_\mathrm{curv}$, twice the gain in $\ln L$, as defined for 4FGL [2020ApJS..247...33A]. Its nominal significance assumes Wilks' theorem even though the PowerLaw2 limit can lie on a parameter boundary [1954AnnMS..25..573C], so we assess its null distribution by simulation, for one window only. The validity rule can override a large gain: in the last automatic bin of GRB 260226A, PLSuperExpCutoff gave $\mathrm{TS}_\mathrm{curv}=7.4$, but its Index1 reached the limit of $+1$, so LATENT retained PowerLaw2. A cutoff softens the spectrum with energy, whereas evolution of the power-law index within a window hardens the summed intrinsic spectrum (Appendix <app:likelihood>).

#### G2.3a Sect. 2.2, soft screen, paragraph 1

Before (164 words):

> Soft-spectrum screen. The photon indices of GRB 260226A were softer than $-3$ in 11 of the 13 LAT bins between 23.6 and 103 s, motivating a screen for sustained soft spectra. LATENT examines consecutive bins after the highest detected flux, allowing gaps of at most 1 s. A measured index must come from a detection with a free index inside its fit range and a finite error. Starting at each eligible bin, LATENT selects the shortest span that lasts at least 40 s, contains at least three measured indices and begins and ends at a measured index. It retains the span only if bins with measured indices cover at least half its duration, then computes their error-weighted mean index $\mu\pm\sigma_\mu$. A burst is flagged if any span meets our thresholds $\mu\leq-3$ and $(-2.5-\mu)/\sigma_\mu\geq2$; fewer than three detected bins or no eligible span instead yields ``not tested''. A flag identifies a candidate from its fitted LAT indices and does not establish a distinct physical component.

After (164 words):

> Soft-spectrum screen. The photon indices of GRB 260226A were softer than $-3$ in 11 of the 13 LAT bins between 23.6 and 103 s, motivating a screen for sustained soft spectra. The screen examines consecutive bins after the highest detected flux, with gaps of at most 1 s, using only measured indices, from detections with a free index inside its fit range and a finite error. From each eligible bin it takes the shortest span that lasts at least 40 s, contains at least three measured indices and begins and ends at one, and keeps it if measured bins cover at least half its duration. For each kept span it computes the error-weighted mean index $\mu\pm\sigma_\mu$ and the score $(-2.5-\mu)/\sigma_\mu$, and flags the burst if any span has $\mu\leq-3$ and a score of at least 2, our thresholds. Fewer than three detected bins or no eligible span yields ``not tested''. A flag marks a candidate from fitted LAT indices, not a distinct physical component.

#### G2.3b Sect. 2.2, soft screen, paragraph 2

Before (101 words):

> LATENT ranks candidates by the largest score among the retained spans. With these spans held fixed, it redraws each measured index 10 000 times from a normal distribution centered on $-2.5$ with that bin's error and recomputes the maximum score among spans satisfying $\mu\leq-3$. It reports our conditional Monte Carlo tail probability $p=(r+1)/(R+1)$, where $r$ of $R$ draws reach the observed score, and the null flag rate, the fraction of draws that trigger the flag. Both estimates depend on the selected bins, errors and Gaussian approximation; neither calibrates the full adaptive analysis. With $R=10\,000$, the minimum possible $p$ is about $10^{-4}$.

After (101 words):

> LATENT ranks candidates by the largest score among the kept spans. Holding these spans fixed, it redraws each measured index 10 000 times from a normal distribution centered on $-2.5$ with that bin's error and recomputes the maximum score among spans with $\mu\leq-3$. It reports our conditional Monte Carlo tail probability $p=(r+1)/(R+1)$, where $r$ of $R$ draws reach the observed score, and the null flag rate, the fraction of draws that trigger the flag. With $R=10\,000$, the smallest possible $p$ is about $10^{-4}$. Both estimates depend on the selected bins, errors and Gaussian approximation, and neither calibrates the full adaptive analysis.

#### G2.4  Sect. 2.3, during the analysis

Before (131 words):

> The coding agent invokes the engine with a single command. Depending on the request, the engine uses automatic bins, specified windows (e.g., to reproduce published results), or catalog windows. After checking and preparing the data, LATENT fits the full span, constructs bins in automatic mode and fits the light curve. From the spectral fits and photon probabilities it derives the spectral comparisons, decay, timing, soft-spectrum screen and localization, then writes the report without further approval. On the shared development machine, the automatic GRB 260226A run took 45 min from the data check to report generation, with three parallel fit jobs per run and four to six concurrent runs. The GRB 130427A run took 31.7 min with two parallel fit jobs. These times exclude data retrieval, request preparation and any coding-agent session.

After (142 words):

> The coding agent invokes the engine with a single command. The request selects automatic bins, specified windows (for example, to reproduce published results) or catalog windows. After checking and preparing the data, LATENT fits the full span, builds bins in automatic mode and fits the light curve; from the spectral fits and photon probabilities it derives the spectral comparisons, decay, timing, soft-spectrum screen and localization, and it writes the report without further approval. On a shared Apple M4 Max computer (16 CPU cores), the automatic GRB 260226A run took 45 min from the data check to its products and summary, with three parallel fit jobs and four to six concurrent runs; the GRB 130427A run, with two fit jobs and a livetime cube instead of direct exposure integration, took 31.7 min. These times exclude data retrieval, request preparation and any coding-agent session.

#### G2.5  Sect. 3, Barnes/PROOF

Before (158 words):

> [2026arXiv261123334B] describes properties that make AI-assisted numerical work trustworthy, among them containment, decomposition, verification, observability, reproducibility, falsifiability, enforcement and replayability, and grades such work by provenance, reproducibility, openness, oversight and falsifiability (PROOF). LATENT adopts most of these elements: runs write only into their own folders, prerequisites govern their steps, verify re-hashes the products bound to a run, repeated analyses test reproducibility, planted faults exercise the checks, executable checks enforce part of the skill files, and the code and agent instructions are public. Because LATENT runs a fixed analysis rather than writing new code, it adds four safeguards: the deterministic engine computes the numerical products, the data check refuses requests inconsistent with the data, the Stop hook sends the coding agent back once to run verify when it quotes numbers from a run it has neither made nor verified, and a bounded run sets aside a failed step and reports it to the researcher with a request for action.

After (155 words):

> [2026arXiv261123334B] describes properties that make AI-assisted numerical work trustworthy, among them containment, decomposition, verification, observability, reproducibility, falsifiability, enforcement and replayability, and grades such work by provenance, reproducibility, openness, oversight and falsifiability (PROOF). LATENT adopts most of these elements. Its runs write only into their own folders, prerequisites govern their steps, verify re-hashes the products bound to a run, repeated analyses test reproducibility, planted faults exercise the checks, executable checks enforce part of the skill files, and the code and agent instructions are public. Because LATENT runs a fixed analysis rather than writing new code, it adds four safeguards: a deterministic engine computes the numerical products; the data check refuses requests inconsistent with the data; the Stop hook sends the coding agent back to verify a run that it quotes but has neither made nor verified; and a bounded run sets aside a failed step and reports it to the researcher with a request for action.

#### G2.6  Sect. 4.2, paragraph 1

Before (198 words):

> The LAT GRB catalog gives TS, photon flux and index in three of its windows: GBM, the burst duration $T_{90}$ measured by the GBM; LAT, from the onset $T_\mathrm{LAT,0}$ to the end time $T_\mathrm{LAT,1}$, the first and last photons with $P>0.9$; and BEST, the window whose likelihood analysis returned the highest TS [2019ApJ...878...52A]. To examine agreement across a range of observing conditions, rather than estimate a representative success fraction, we selected ten bursts spanning bright and faint events, long and short events and a burst near the Earth limb: GRB 080916C, 090510, 090902B, 130427A, 140323A, 140402A, 150523A, 150627A, 160625B and 180720B. For each burst we ran the paper's engine (commit 082c1ae) twice, once with the catalog windows and event class (the P8R3 version of the class the catalog lists for the burst) and once with automatic binning over the event-file span. We used limb mode for GRB 150627A, whose zenith angle at the trigger was $98^\circ$. All 20 runs finished, of which 19 were complete and passed verify. The automatic run of GRB 090510 was partial because the parent window at 316--1000 s (19 events) failed with all three optimizers, leaving its photons out of the automatic bins.

After (194 words):

> The LAT GRB catalog gives TS, photon flux and index in three of its windows: GBM, the burst duration $T_{90}$ measured by the GBM; LAT, from the onset $T_\mathrm{LAT,0}$ to the end time $T_\mathrm{LAT,1}$, the first and last photons with $P>0.9$; and BEST, the window whose likelihood analysis returned the highest TS [2019ApJ...878...52A]. To test agreement across observing conditions, not to estimate a representative success rate, we chose ten bursts that span bright and faint, long and short events and include one near the Earth limb: GRB 080916C, 090510, 090902B, 130427A, 140323A, 140402A, 150523A, 150627A, 160625B and 180720B. We analyzed each burst twice with the paper's engine (commit 082c1ae), in the P8R3 version of the event class that the catalog lists for it: once in the catalog windows and once with automatic binning over the event-file span. For GRB 150627A, at a zenith angle of $98^\circ$ at the trigger, we used limb mode. All 20 runs finished, and 19 were complete and passed verify. The automatic run of GRB 090510 was partial: its parent window at 316--1000 s (19 events) failed with all three optimizers, so its photons are missing from the automatic bins.

#### G2.7  Sect. 4.5.1, paragraph 2

Before (221 words):

> From a request that named only the span 0--2500 s, LATENT built 24 bins of at least 10 photons with $P>0.9$, all detections (Figure <fig:260226>). Window times count from MET 793795080.000, the rounded trigger time of the event file, 0.958 s before the GBM trigger, which is the origin of the decay fit. After the peak the flux decay prefers a BPL with $\alpha_1=7.61\pmud{0.92}{1.19}$, a break at $32.9\pmud{2.9}{1.4}$ s and $\alpha_2=1.633\pmud{0.078}{0.101}$. Shifting $T_0$ from $-11.3$ to $+20.4$ s moves $\alpha_1$ from 9.5 to 1.8 but keeps $\alpha_2$ between 1.27 and 1.73 (Figure <fig:260226>(d); Table <tab:decay> compares three binnings). The soft-spectrum screen flagged nine bins between 23.6 and 65.5 s with a mean index of $-3.18\pm0.10$. The null flag rate for these bins is 16.8\%, but none of 10 000 redraws reached the observed score ($p=10^{-4}$); we developed the screen on this burst, so the flag is not an independent test. The integrated spectrum prefers PLSuperExpCutoff ($\Delta\mathrm{AIC}=2.1$), with a simulated tail probability of about 0.01 (Section <sec:val-calibration>). In the prompt emission, [2026arXiv260727650H] find an extra hard component peaking at sub-GeV energies, which a cutoff power law describes best at early times. Whether this soft emission is the component peaking at 15--60 MeV that [2026arXiv260726129B] reported cannot be decided from LAT data alone. Appendix <sup:photons> gives the onset, duration, highest-energy photon and position.

After (209 words):

> From a request that named only the span 0--2500 s, LATENT built 24 bins of at least 10 photons with $P>0.9$, all detections (Figure <fig:260226>). The window times count from MET 793795080.000, the rounded trigger time of the event file, 0.958 s before the GBM trigger, which is the origin of the decay fit. After the peak, the decay prefers a BPL with $\alpha_1=7.61\pmud{0.92}{1.19}$, a break at $32.9\pmud{2.9}{1.4}$ s and $\alpha_2=1.633\pmud{0.078}{0.101}$. Shifting $T_0$ from $-11.3$ to $+20.4$ s moves $\alpha_1$ from 9.5 to 1.8 but keeps $\alpha_2$ between 1.27 and 1.73 (Figure <fig:260226>(d); Table <tab:decay> compares three binnings). The soft-spectrum screen flagged nine bins between 23.6 and 65.5 s with a mean index of $-3.18\pm0.10$ (Section <sec:val-calibration> gives its null flag rate and $p$); because we developed the screen on this burst, the flag is not an independent test. The integrated spectrum prefers PLSuperExpCutoff ($\Delta\mathrm{AIC}=2.1$), with a simulated tail probability of about 0.01 (Section <sec:val-calibration>). In the prompt emission, [2026arXiv260727650H] find an extra hard component peaking at sub-GeV energies, which a cutoff power law describes best at early times. LAT data alone cannot decide whether the soft LAT emission is the component peaking at 15--60 MeV that [2026arXiv260726129B] reported. Appendix <sup:photons> gives the onset, duration, highest-energy photon and position.

#### G2.8  Sect. 4.5.2, paragraph 2

Before (154 words):

> The highest-energy photon with $P>0.9$ has an energy of 94.1 GeV and arrived at 243.1 s, close to the 95 GeV photon at 244 s that [2014Sci...343...42A] reported as the highest-energy photon then observed from a GRB; we have not established that the two are the same photon. The onset at 0.14 s and the last photon with $P>0.9$ at 34.4 ks coincide with the catalog's $T_\mathrm{LAT,0}$ and $T_\mathrm{LAT,1}$ (Table <tab:pilot>), and the fitted position lies $0.018^\circ$ from the catalog position, inside the statistical 90\% radius of $0.030^\circ$. After the peak the flux decays as a BPL, with $\alpha_1=0.88\pmud{0.05}{0.05}$ and $\alpha_2=1.27\pmud{0.24}{0.07}$ around a break at 365 s; [2014Sci...343...42A] found the photon flux steepening after a few hundred seconds from an index of 0.85 to 1.35 (each $\pm0.08$, in our sign convention), in agreement with ours within $0.4\sigma$. The soft-spectrum screen did not flag this burst; its softest span has a mean index of $-2.24\pm0.13$.

After (152 words):

> The onset at 0.14 s and the last photon with $P>0.9$ at 34.4 ks coincide with the catalog's $T_\mathrm{LAT,0}$ and $T_\mathrm{LAT,1}$ (Table <tab:pilot>), and the fitted position lies $0.018^\circ$ from the catalog position, inside the statistical 90\% radius of $0.030^\circ$. The highest-energy photon with $P>0.9$, of 94.1 GeV, arrived at 243.1 s, close to the 95 GeV photon at 244 s that [2014Sci...343...42A] reported as the highest-energy photon then observed from a GRB; we have not established that the two are the same photon. After the peak the flux decays as a BPL, with $\alpha_1=0.88\pmud{0.05}{0.05}$ and $\alpha_2=1.27\pmud{0.24}{0.07}$ around a break at 365 s, in agreement within $0.4\sigma$ with the steepening of the photon flux from an index of 0.85 to 1.35 (each $\pm0.08$, in our sign convention) after a few hundred seconds that [2014Sci...343...42A] found. The soft-spectrum screen did not flag this burst; its softest span has a mean index of $-2.24\pm0.13$.

#### G2.9  Sect. 5, paragraph 2 (decay counts)

Before (151 words):

> Among the ten bursts with automatic light-curve bins (GRB 260226A and the nine catalog bursts with bins, among them GRB 130427A), the profile-likelihood fits prefer a BPL for six and retain the PL for four, including GRB 140402A, for which the rule admits only the PL. Four BPL preferences survive the AICc check of Section <sec:decay>. Excluding the partial GRB 090510 run, whose bins omit the photons of a failed parent window, leaves five BPL preferences among nine bursts (three under AICc). For the pilot bursts, the late decay index, $\alpha_2$ or $\alpha$, ranges from 1.04 to 2.18 whether or not GRB 090510 is included, conditional on the binning and $T_0$. None of the nine pilot bursts with light-curve bins triggered the soft-spectrum screen, compared with 0.23 flags expected if all measured indices were $-2.5$ (Section <sec:soft>). Appendix <sup:population> (Table <tab:decayall>) gives the individual fits, $T_0$ scans and null flag rates.

After (136 words):

> Ten bursts have automatic light-curve bins: GRB 260226A and nine of the catalog bursts, among them GRB 130427A. The profile-likelihood fits prefer a BPL for six and retain the PL for four, including GRB 140402A, for which the rule admits only the PL; four of the BPL preferences survive the AICc check of Section <sec:decay>. Without the partial GRB 090510 run, five of nine bursts prefer a BPL (three under AICc). The late decay index of the pilot bursts, $\alpha_2$ or $\alpha$, ranges from 1.04 to 2.18 with or without GRB 090510, conditional on the binning and $T_0$. None of the nine pilot bursts with bins triggered the soft-spectrum screen, against 0.23 flags expected if every measured index were $-2.5$ (Section <sec:soft>). Appendix <sup:population> (Table <tab:decayall>) gives the individual fits, $T_0$ scans and null flag rates.

#### G2.10 Sect. 5, paragraph 5 (limitations)

Before (175 words):

> The curvature simulations use 100 realizations per null for a single window of one burst. The fits omit energy dispersion; in the tested configurations they return indices about 0.15 softer than generated, and we apply no general correction. The soft-spectrum screen selects candidates at a bin-dependent null flag rate rather than detecting physical components. Localization starts once at the input position and takes statistical radii from the paraboloid fit of gtfindsrc, without special handling near the celestial poles. Our check flags a radius only when the requested position lies outside the 90\% radius and the radius predicts there a TS drop more than three times the observed one (or more than 3 when the observed drop is below 1). It flagged none of the 24 runs in which gtfindsrc moved from the requested position; in the other five, all with catalog positions, gtfindsrc stayed there, so the check holds trivially. The check is one-sided: an observed drop larger than predicted, as for GRB 190114C, does not flag the radius. Coverage against precise counterparts remains untested.

After (148 words):

> The curvature result rests on 100 realizations per null for a single window of one burst. The fits omit energy dispersion, which matters below a few hundred MeV and for soft spectra (Appendix <sup:index> measured a softening of about 0.15); neither the soft-screen threshold nor the cutoff preference has been tested with dispersion enabled. The soft-spectrum screen selects candidates at a bin-dependent null flag rate rather than detecting physical components. Localization starts once at the input position and has no special handling near the celestial poles. The parabolic check of Section <sec:timing> flagged none of the 24 runs in which gtfindsrc moved from the requested position; in the other five, all with catalog positions, gtfindsrc stayed there, so the check holds trivially. Because the check is one-sided, an observed drop larger than predicted, as for GRB 190114C, does not flag the radius. Coverage against precise counterparts remains untested.

