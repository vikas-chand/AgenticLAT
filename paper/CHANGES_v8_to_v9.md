# Changes from draft v8 to draft v9 (5 Dec 2026)

v9 applies the final review of v6 (notes/REVIEW5_chatgpt_v6_final_review.md, Parts 1, 3 and 4) to v8 ("batch + diff",
PI approval). v8 is unchanged.

New files:
- `paper/LATENT_paper_v9.tex` and `paper/LATENT_supplement_v9.tex`, with their build outputs;
- `paper/LATENT_paper_v8_to_v9_diff.pdf`: marked-up diff of the main paper, made with latexdiff 1.3.x (the CTAN
  standalone script run with perl from the scratchpad); deletions in red, struck through; insertions in green, wavy
  underline; section titles excluded from the markup;
- this file.

Both documents compile cleanly (pdflatex, bibtex, pdflatex x2): no errors, no undefined references, no overfull boxes,
no font warnings.

| | v8 | v9 |
|---|---|---|
| Main paper, pages | 23 | 23 (references start in the lower part of p. 22, so about 21.9 pages come before them) |
| Supplement, pages | 7 | 7 |
| Abstract, words | 250 | 250 (LaTeX removed, `$...$` counted as one word) |
| `\tbu` | 0 | 0 |

Checks on the v8 -> v9 change:
- No number changed. A script compared every number in the body text, comments excluded. The only new numbers are
  the Astro-COLIBRI journal reference and DOI (PASP 138, 114505; 10.1088/1538-3873/aeb62b) and the 299 in the binning
  rule ("5 from 100 to 299"). No number disappeared.
- All 60 labels and all citation keys are kept, and no new key was added.
- `% src` comments: 124 in v8, 125 in v9 (one added); every edited paragraph keeps its source comment, and new claims
  carry new source lines.

## The 67 edits of Part 3
Counts: **33 applied, 33 adapted, 1 skipped.**
- "applied": the v8 text matched the review's "Before" exactly, and the review's replacement was used verbatim.
- "adapted": either the v8 text had changed (v8 numbers, the GRB 261029A section, the pilot, the exposure and tracker
  sentences), or the edit matched but its replacement needed a v8 number or a qualification on our keep-list. Where
  the review's replacement carried a v6 placeholder (8 min, 1.000, 0.54 sigma, 10.0, 4.82, old pilot counts), v9 uses
  the v8 value already in v8.

| # | Section | Status | Reason / what was adapted |
|---|---|---|---|
| 01 | Abstract | adapted | review abstract merged with v8 facts: 7.3 min with the timed boundary, pilot 1.006/0.53 sigma/0.81, TS sensitivity, fixed-position |
| 02 | Introduction | applied | direct statements |
| 03 | Introduction | adapted | review wording; 9.6 (v8) instead of the v6 placeholder 10.0 |
| 04 | Introduction | adapted | "a model" -> "language models", "the text" -> "the stored texts" (App. C: several model readers) |
| 05 | Introduction | applied | "prompt" -> "rapid"; contribution stated as characterisation |
| 06 | Introduction | applied | review text applied verbatim |
| 07 | Introduction | applied | scope: fixed-position point-source transients (M1) |
| 08 | Introduction | adapted | added "fixed-position" (M1) |
| 09 | Introduction | applied | review text applied verbatim |
| 10 | Analysis Contract | applied | review text applied verbatim |
| 11 | Data and selections | applied | download approval is a written instruction (m2) |
| 12 | Sky model and background | applied | review text applied verbatim |
| 13 | Sky model and background | adapted | review wording kept with the v8 control-interval sentence; second TS described as a penalised-fit sensitivity statistic (M3, checked in likelihood.py constrained_ts) |
| 14 | Likelihood, test statistic and upper limits | applied | review text applied verbatim |
| 15 | Time origins | applied | review text applied verbatim |
| 16 | Three layers: a pipeline, skill files and checks | applied | portability and "same way every time" claims removed (m2) |
| 17 | Three layers: a pipeline, skill files and checks | applied | review text applied verbatim |
| 18 | Three layers: a pipeline, skill files and checks | adapted | review wording; v8 wall times kept; timed boundary added (M1); 5-line quickstart added (M6) |
| 19 | Division of responsibility and three kinds of safeguard | applied | review text applied verbatim |
| 20 | Provenance | adapted | review wording with the v8 parent-window gloss (V3-W7) kept |
| 21 | Provenance | applied | checksums establish file integrity (M6) |
| 22 | Extensions | applied | extension rule stated as instruction and policy (m2) |
| 23 | Agent Reliability | applied | review text applied verbatim |
| 24 | Agent Reliability | applied | review text applied verbatim |
| 25 | Agent Reliability | applied | review text applied verbatim |
| 26 | Agent Reliability | adapted | review wording; "five AI reviews (ChatGPT)" (M7); v8 reproducibility sentence kept |
| 27 | Photon probabilities and automatic binning | adapted | review wording; v8 counts (5, 71); conditional on model and selection (m4) |
| 28 | Photon probabilities and automatic binning | adapted | review wording; exact branches at 100 and 300 from binning.py choose_n (m6); implementation choices named |
| 29 | Spectral models: a preference, not a detection | applied | nominal significance, Wilks caveat (M4) |
| 30 | Flux decay: profile likelihood | adapted | review wording; AIC rule descriptive, not goodness of fit; AICc kept with its numbers but called indicative (M5) |
| 31 | Flux decay: profile likelihood | applied | review text applied verbatim |
| 32 | Onset, duration and position | adapted | added m4 sentence on what the onset error describes |
| 33 | Onset, duration and position | applied | review text applied verbatim |
| 34 | Screening for a sustained soft LAT spectrum | adapted | "conditional Monte Carlo tail probability" (M4) |
| 35 | The LAT detection claim | applied | "criterion adapted from 2FLGC" (m3) |
| 36 | Exposure: the operating rule | skipped | v8 rewrote Sect. 5.7 for the tracker (methods chosen per request, cube for long 1-s spans); the reference-relative wording the edit keeps is already in the v8 text |
| 37 | Showcase Analyses | applied | review text applied verbatim |
| 38 | GRB 261029A: rapid response from the trigger time and position | adapted | review wording on the v8 run (7.3 min, 15 fits, shared machine); explicitly not a speed comparison (M1) |
| 39 | GRB 261029A: rapid response from the trigger time and position | applied | listener not built; standing approval (M1) |
| 40 | GRB 260226A: a sustained soft spectrum found automatically | adapted | score described as standardized relative to the assumed index; plus-one estimate vs upper bound (M4) |
| 41 | GRB 260226A: a sustained soft spectrum found automatically | applied | nominal significances (M4) |
| 42 | GRB 260226A: a sustained soft spectrum found automatically | applied | review text applied verbatim |
| 43 | Validation | applied | review text applied verbatim |
| 44 | Does the agent reproduce an analysis with matched settings? | adapted | review wording; v8 numbers in black and the v8 limb-crossing sentences kept |
| 45 | Does the agent reproduce an analysis with matched settings? | applied | review text applied verbatim |
| 46 | How does the spacecraft-file cadence affect short windows? | applied | cadence statement limited to this burst |
| 47 | Does it agree with published analyses? | adapted | review wording; v8 index statistic (12 windows, 0.37 sigma; the at-limit bin left out) |
| 48 | Does it agree with published analyses? | applied | sensitivity, not full cause (M3) |
| 49 | Does it reproduce the LAT GRB catalog? A ten-burst pilot | adapted | review wording on the v8 pilot; defensive scope sentence removed; sampling stated (m5) |
| 50 | Does it reproduce the LAT GRB catalog? A ten-burst pilot | adapted | review wording with v8 numbers; 2FLGC time-resolved fits also fit the isotropic normalisation (verified, Sect. 3.6.2) (M3) |
| 51 | Does it reproduce the LAT GRB catalog? A ten-burst pilot | adapted | review wording on the v8 timing statements |
| 52 | Does it reproduce the LAT GRB catalog? A ten-burst pilot | adapted | review wording; v8 facts (the run now completes; the first-pilot failure no longer applies) |
| 53 | Is the decay fit numerically converged? | adapted | review wording; "seven paper runs" -> "v8 paper runs" |
| 54 | Does the coding agent behave correctly? A development pilot | adapted | matched exactly; adapted to name the scorer (AI development session), the R5 field-versus-interpretation point and the shortened refusal trace (M7) |
| 55 | Does the coding agent behave correctly? A development pilot | applied | review text applied verbatim |
| 56 | Does the coding agent behave correctly? A development pilot | adapted | review wording; F04 cause kept (V3-F2); historical F13 rubric vs current rule (M7) |
| 57 | Does the coding agent behave correctly? A development pilot | adapted | review wording; tokens sentence kept (R3-13); Stop hook not exercised (M7) |
| 58 | Are the method thresholds calibrated? | adapted | the 2% background-fraction sentences deleted; evolving contrast called conditional (M4) |
| 59 | Flux Evolution of the Showcase and Pilot Bursts | adapted | review wording on the v8 values; partial GRB 090510 run named, counts given with and without it (M5) |
| 60 | Flux Evolution of the Showcase and Pilot Bursts | adapted | review wording on v8 values; partial run named and the sum without it given (M5) |
| 61 | Limitations, Applicability and Future Work | applied | review text applied verbatim |
| 62 | Limitations, Applicability and Future Work | adapted | review wording; "three of ten" (v8 pilot) and the coverage sentence kept |
| 63 | Limitations, Applicability and Future Work | adapted | review wording; v8 localization sentences (I-1) kept |
| 64 | Limitations, Applicability and Future Work | adapted | review wording; duplicated phrase fixed; v8 pilot sentence kept |
| 65 | Conclusions | adapted | review wording; 0.6% (v8, black) instead of the v6 placeholder |
| 66 | Conclusions | applied | "Building it changed our analyses" removed; values kept |
| 67 | Conclusions | adapted | review wording; v8 values (7.3 min, 1.006, 0.53 sigma, 0.81); timed boundary (M1); TS sensitivity (M3) |
## Majors and minors (Part 1)
| Item | What v9 does | Where |
|---|---|---|
| M1 timed boundary, scope | The 7.3 min is stated, with its boundary, in the abstract, Sect. 3.1, Sect. 6.1 and Sect. 10: a scripted engine run with the data on disk; data retrieval, request writing and any coding-agent session not timed; the listener not built; the rapid response to a new notice is the goal. "fixed-position LAT transients" / "fixed-position point-source transients" (abstract, Sects. 1, 10). Sect. 6.1 adds that the timing is not a comparison with an expert or another package | edits 01, 07, 08, 18, 38, 39, 67 |
| M2 release reconciliation | Already done in v7-v8: all numbers from the v8 runs and the pilot rerun on the paper's engine; no placeholder left. Edits 44 and 53 carry the matched-file and convergence wording | Sects. 7.1, 7.5 |
| M3 TS sensitivity | "TS is lower because..." replaced everywhere by sensitivity wording: the median TS ratio (0.81) moves toward unity (1.03) when LATENT constrains the isotropic normalisation. Sect. 7.4 adds that the 2FLGC time-resolved fits also fit the isotropic normalisation (2FLGC Sect. 3.6.2, verified in the local text: "3 degrees of freedom ... 1 with the normalization of the isotropic diffuse component"). The second TS is described as refits of both models with the Gaussian prior active, a sensitivity statistic of the penalised fits, not an ordinary likelihood-ratio detection test and not used for detection (src/agenticlat/likelihood.py constrained_ts) | abstract; Sects. 2.2, 7.3, 7.4, 10; Table 1; App. A |
| M4 soft and curvature wording | "conditional Monte Carlo tail probability" in Sects. 5.5, 6.2 and 7.8 (paragraph retitled "Soft-spectrum screen"). The 7.1 score is described as the distance of the mean index from the assumed -2.5 in units of its error, not a Gaussian significance. The plus-one estimate (1e-4) is kept apart from the one-sided 95% upper bound (3e-4). The 2% background-fraction sentences are deleted. The evolving-index contrast is called conditional. Nominal sigma is kept only where labelled nominal (Sects. 5.2, 6.2), with the Wilks caveat | edits 29, 34, 40, 41, 58; Sect. 7.8 |
| M5 temporal inference | Eq. (1) described as the likelihood of the time-marginalized window model under its assumptions, not an exact photon-level likelihood; App. A's "exact when ..." qualified the same way. Peak and bins called data-dependent; intervals conditional and not coverage-tested. The AIC rule is descriptive, not a goodness-of-fit test, small-sample behaviour untested. The AICc numbers are kept but called an indicative check (n = windows is an approximation). The partial GRB 090510 run is named in Sect. 8: it is included in Table 7, the counts (six of eleven BPL; five of ten without it; four and three with AICc), the late-index range (1.04-2.18 with or without it) and the soft-screen denominator (expected flags 0.23; 0.21 without it). It stays as a diagnostic row and is not treated as representative of the whole burst | Sects. 5.3, 8; App. A |
| M6 reproducibility | Five-line terminal quickstart in Sect. 3.1 (`bash install.sh --check`, `bin/agenticlat run --request examples/GRB260226A/request_auto.json --out runs/<name>`, `bin/agenticlat verify --out runs/<name>`, `python scripts/report_card.py runs/<name> --out <file>.html --pdf`). Availability: how to request (journal editor or corresponding author), the conda package list, the quickstart file, and the records listed in v8. threeML was corrected in v7 | Sect. 3.1; availability |
| M7 agent pilot | First scoring named as the AI development session, not a person (Sect. 7.7, Table 6 note, and the Sect. 7.7 limits). R5 point (fields matched, name interpretation unreported) next to the metric and in the Table 6 note. F03 called a shortened refusal trace. "five AI reviews (ChatGPT)". The historical F13 rubric is contrasted with the stricter current rule. The Stop hook did not exist when the pilot ran, so neither host exercised it. Token/cost records not kept (already in v8) | edits 26, 54, 56, 57; Table 6 |
| m1 terminology | "prompt" no longer appears in the main text (edits 05, 23); "bound" in the report stamp explained as checksum-matched; "parent window" glossed at first use (v8, kept in edit 20) | Sects. 1, 4, 6.3 |
| m2 literal claims | Download approval is an instruction (11); no "any coding agent" or "same way every time" (16); refusals are consistency checks (20); extension rule is policy (22); checksums establish file integrity (21) | Sects. 2.1, 3.1, 3.3, 3.5 |
| m3 detection conventions | "criterion adapted from 2FLGC" (35; Table 1 "adapted from 2FLGC"); the zero-photon exception clarified in App. A (m10) | Sect. 5.6; Table 1 |
| m4 probabilities and duration | Probabilities conditional on the fitted model and selection (27); the onset error describes only photon spacing (32); T95 as a completeness flag (33) | Sects. 5.1, 5.4 |
| m5 pilot framing | Defensive "same steps" sentence removed; sampling stated ("tests a range of conditions, not a representative success fraction"); index mask stated (all 28 free and away from a limit, v8) | Sect. 7.4 (edit 49) |
| m6 binning branches | From src/agenticlat/binning.py `choose_n`: N = 3 below 100, 5 from 100 to 299, 10 from 300 on; the parent scheme and grid named as implementation choices; no injection test | Sect. 5.1 (edit 28) |
| m7 format | The supplement's draft-v5 migration sentence is removed, and its abstract no longer says "moved from the main paper". The decay-figure legend (v8 figure) says LATENT and is readable at full width. Tables 3 and 7 checked in the PDF (no overfull boxes) | supplement |
| m8 references | FLaapLUC, AstroGenesis and Banerjee et al. stay inline arXiv IDs with `% TODO-ADS` (BibTeX must come from ADS). Astro-COLIBRI now gives "PASP 138, 114505, 2026, doi:10.1088/1538-3873/aeb62b" inline (DOI verified by the coordinator via Crossref) | Sect. 1 |
| m9 small inconsistencies | Trace "shortened". Scoring actor named. Audit actors: the AI development session read the 22 thresholds and checked the quotes, and no person has read the sample (App. C; Suppl. S1). The overturned zenith cut is stated: one mark, in a software paper's code listing, not a science analysis. "Code listings mostly absent" replaces "lack code listings". Detection rules qualified as event-level (one supernova search) | App. C; Suppl. S1 |
| m10 notation | PL and BPL forms written out: F_ref (t/t_ref)^-alpha with t_ref the geometric mean of the fitted span; BPL continuous at t_b; free parameters (k = 2, 4). App. A: the zero-photon IntegralUpperLimit value is the second value and becomes the reported limit, with a warning, only if the profile limit is unavailable (src/agenticlat/likelihood.py) | Sect. 5.3; App. A |
| Tracker typo | "the hook, the extension mechanism and" twice in Sect. 9: fixed | Sect. 9 (edit 64) |

## Part 4 abstract
The review's prose is merged with the v8 facts. Kept from the review: the opening, "guides coding agents", "Skill
files derived from ... guide scientific decisions", the TS-sensitivity sentence and "fixed-position LAT transients".
Changed from the review's v6 version:
- 7.3 min (not 8) "after the data check", with the boundary (data retrieval, request writing and coding-agent session
  not timed; the data were on disk);
- 1.006 / 27 / 0.53 sigma / 0.81;
- 0.6% in black;
- "fitted photon source probabilities" (m1);
- "We demonstrate it on GRBs" kept, as the PI asked.

250 words.

## Items I could not verify, or that need the PI
1. **Scoring actor.** The paper now says the first scoring was done by "the AI development session that built the
   benchmark rather than by a person". This is inferred from three facts: the paper's "no person has scored";
   RESULTS_p3.md "the PI spot-check is still to do"; and notes written by the development session ("first scoring by
   the developer"; "read by me" in notes/lit_audit/RESULTS.md). No file states it in those words. Please confirm.
2. **The quickstart check currently reports "Not ready" on this machine.** `bash install.sh --check` (run 5 Dec)
   passes sections 1-5, 7 and 8, but one unit test fails (200 of 201 pass):
   `test_bench_harness.TestWorkspace.test_export_has_no_git_and_no_benchmark_files`. The benchmark-export leak scan
   flags `paper/LATENT_paper_v5.tex`, which commit cf49ad4 put in HEAD and which contains rubric text. The paper's
   quickstart commands are correct, but the check will not pass until paper/ is excluded from the benchmark export
   or v5 leaves HEAD. Code change, not made here.
3. **Second TS formula.** I did not confirm whether the reported second TS value includes the prior's log term
   (pyLikelihood priors live in the C++ objective). The paper says only what the code shows: both models are refitted
   with the prior active. It calls the result a sensitivity statistic of the penalised fits, not a likelihood-ratio
   detection test.
4. **Edit 36 skipped.** v8 had already rewritten Sect. 5.7 for the tracker, and the review's qualifications are in
   that text.
5. **Edit 58: the 2% sentences are deleted outright.** The review's version kept a "does not establish" sentence. The
   coordinator asked to delete any 2% inference, and removing the sentences leaves none.
