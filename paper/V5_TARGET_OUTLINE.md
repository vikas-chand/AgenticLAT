# v5 target outline: from 26 to 15-20 pages (PROPOSAL, awaiting PI approval)

Status: `paper/LATENT_paper_v5.tex` keeps all v4 content apart from the decided scope changes (name, no 231-burst
reproduction, placeholders replaced, no repository URL, abstract <= 250 words) and the new content (pilot, rapid
response, report example, Provenance title, Agent Reliability section, three-layer framing). **No cut below has been
applied.** Each line marked PROPOSED waits for "approved / revise / skip".

Built PDF: 26 pages = about 20 pages of main text (title to Conclusions, including availability and Use of AI),
5.5 pages of appendices, 0.7 page of references. Page estimates below are from heading positions in the built PDF.

| # | Section (v5) | Now (pp) | Proposed main text | Moves to appendix / supplement | Target (pp) |
|---|---|---|---|---|---|
| - | Title, abstract (248 words) | 0.6 | unchanged | - | 0.6 |
| 1 | Introduction | 1.9 | PROPOSED: shorten the chain-of-choices paragraph to its three examples and the literature-audit paragraph to two sentences (counts kept) | audit detail is already in App. C | 1.4 |
| 2 | Analysis contract (Table 1; data, background, likelihood and upper limits, origins) | 1.1 | keep: review-driven qualifications (profile upper limits as 2FLGC Sect. 3.6.2; background bounds; reference-relative exposure) | - | 1.1 |
| 3 | Agent design: three layers, Fig. 1, Provenance, instructions, Stop hook, extensions, one session (Table 2) | 2.4 | PROPOSED: merge 3.4-3.5 (instructions, Stop hook) into one subsection; shorten Fig. 1 caption (it repeats 3.2) | PROPOSED: session trace (Table 2) to an appendix | 1.8 |
| 4 | Agent reliability | 0.4 | PROPOSED: absorb the safeguard paragraph of 3.2 here, so the three mechanisms are explained once | - | 0.4 |
| 5 | Methods | 2.5 | keep equations (1)-(2), the preference-not-detection rule, conditional errors, T0-scan wording, T95 completeness flag | PROPOSED: profile-grid details and the scalar-response discussion to App. A | 2.0 |
| 6 | Showcase analyses (GRB 261029A rapid response; GRB 260226A; GRB 190114C; report example) | 3.2 | keep 6.1, 6.2, 6.4; PROPOSED: drop Fig. 4 (photons; the review called it optional); PROPOSED: move GRB 190114C (6.3) into the pilot section as the limb example (one paragraph) | Fig. 4 to the supplement | 2.4 |
| 7 | Validation (Tables 4-7, Figs. 6-7) | 6.2 | keep 7.1 matched settings, 7.3 Banerjee, 7.4 pilot (Table 6), 7.5 convergence (\tbu text), 7.7 agent pilot (Table 7 and limits), 7.8 calibration statements; PROPOSED: condense 7.2 exposure text to half (keep Fig. 6 and the 27% / 1.37 wording); PROPOSED: condense the scorer-disagreement and transcript-search paragraphs of 7.7 to three sentences; PROPOSED: Table 4 (experiments and versions) to 6 rows | full Table 4 to an appendix | 4.8 |
| 8 | Flux evolution of the showcase and pilot bursts (Table 8) | 0.5 | keep | - | 0.5 |
| 9 | Limitations, applicability and future work | 1.3 | PROPOSED: one paragraph per limitation type; future work kept as the five items plus the governance line | - | 1.0 |
| 10 | Conclusions, software availability, Use of AI | 0.5 | keep | - | 0.5 |
| A | Likelihood, exposure, upper limits | 0.8 | keep (plus the material moved from Sect. 5) | - | 1.1 |
| B | Defaults and their basis (Table 9) | 0.6 | keep (review asked for the long contract table here) | - | 0.6 |
| C | Literature extraction and audit (Table 10) | 1.8 | PROPOSED: move to the supplement; keep a 6-line summary with the denominators (13 of 71; 33 of 66; 31 of 67; 7 of 34) | supplement | 0.3 |
| D | Settings of the test cases (Table 11) | 0.3 | keep | - | 0.3 |
| E | Agent-pilot rubric as run (Table 12) | 0.7 | PROPOSED: move to the supplement (pointer kept; the review required the rubric as run, which the supplement holds verbatim) | supplement | 0.1 |
| F | Defects found while building (Table 13) | 1.0 | PROPOSED: move to the supplement (it is development history) | supplement | 0.1 |
| - | References | 0.7 | unchanged | - | 0.7 |
| | **Total** | **26** | | | **about 19.7** (main text about 15.5) |

## What must stay in the main text whatever is cut (review-driven qualifications)
- Curvature is a preference, not a detection; no calibrated p-value; the integrated window's Delta AIC = 2.1 is nominal
  and below the Banerjee et al. Delta AIC > 4 rule.
- Decay errors are conditional on T0 and the binning; the T0-scan range is reported beside the statistical error and is
  not an error.
- The agent pilot is a development pilot (one pass per host; no reliability estimate; not yet scored by a person).
- Exposure differences are relative to a reference with 1-s pointing data (27% in flux = 1.37 in exposure), observed in
  nine windows of one burst, not a bound.
- Upper limits from the likelihood profile as in 2FLGC Sect. 3.6.2 (index -2 our choice; Bayesian limit kept beside).
- The pilot's TS offset follows the background treatment (median 0.81 free; 1.03 with the 15% prior); the timing
  differences (GRB 160625B, GRB 150627A onsets; four end times) stay stated.

## Optional supplement (if the PI wants a 15-page main text)
Supplement S1: App. C (literature audit), App. E (rubric as run), App. F (defects), Table 2 (session trace), Fig. 4
(photons), full Table 4 (experiments). This brings the main text plus remaining appendices to about 17 pages.
