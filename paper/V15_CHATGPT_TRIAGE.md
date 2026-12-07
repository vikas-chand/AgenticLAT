# ChatGPT final review of v15 (7 Dec 2026): triage

Review text: `review/CHATGPT_REVIEW_v15_20261207.md` (copied from the chat "Final referee review", ChatGPT Extra High,
6 min 20 s). Verdict: minor revision before submission. Every finding below was checked against the tex, the engine
code and the run files before being listed. Nothing has been edited yet.

## A. Verified, edit proposed (PI decides each)

| id | where | finding | evidence | proposed fix |
|----|-------|---------|----------|--------------|
| C2 | §2.2 l.520 | "the likelihood of a curved model can have more than one minimum": the likelihood has maxima | tex | "more than one maximum" |
| C3 | §2.2 l.520–525 | the rule when both curved models pass Delta AIC > 2 is not stated | `src/agenticlat/spectral.py:92-95` keeps the larger Delta AIC (`max(cands)`), i.e. the lower AIC | one sentence: "If both qualify, LATENT prefers the one with the lower AIC." |
| C4 | §4.5.1 l.1201 | "The integrated spectrum prefers PLSuperExpCutoff (Delta AIC = 3.8)" omits that BrokenPowerLaw2 also qualifies | `runs/v13/GRB260226A_auto/fits/INT_spectra.json`: PLEC valid, TS_curv 5.761, dAIC 3.761; BPL valid, 6.847, 2.847 (verify: 15 bound, 0 drifted) | "Both curved models meet the AIC criterion for the integrated spectrum; PLSuperExpCutoff has the lower AIC (Delta AIC = 3.8)" |
| C5 | App. A l.1671–1673 | optimizer ladder described as the only procedure; no link to the NewMinuit refinement and the four starts | `spectral.py:181-182`: every start runs the retry ladder (`robust_fit`) and then the polish (`polish_newminuit`) | one clause: each start of a curved model goes through this ladder, and a fit that Minuit completes is then refined with NewMinuit (Section 2.2) |
| C6 | §2.2 l.478–484 | the text gives the parent-window probabilities (used for binning) but not the rule for the final photon table (onset, duration, highest-energy photon) | `src/agenticlat/photons.py:26-27, 43-53`: with bins, each photon's P comes from its light-curve bin's own fit; without bins, or with overlapping requested windows, the copy from the highest-TS window is kept (commit bbb093e) | one sentence in §2.2 or App. B |
| C7 | §5 l.1521 (blue) | "Across the choices we varied, the late decay index changed little" is too broad for the pilot | Table 6 source comment l.2294: GRB 160625B T0 scan moves the late index 1.48–2.64 | restrict to GRB 260226A (1.27–1.73, §4.5.1) |
| C8 | §2.2 l.607–608 | the map cross-check of localization radii is described, its result is not: 19 of 21 map radii within 0.90–1.12 of gtfindsrc r90, but 2.0 (GRB 140402A auto, 3 events) and 3.5 (GRB 140323A catalog, 11 events) | source comment l.634–635 (`runs/*/report/localization.json`) | add one sentence with these numbers (new numbers from run files: PI OK needed) |
| C9 | §2.2 l.398 (violet), Table 2 l.1846 | "within 5 deg of the ROI edge" reads as an annulus | `src/agenticlat/request.py:38` (catalog_radius_deg = roi_deg + 5), `prepare.py:156` | "within the ROI or up to 5 deg beyond its edge" |
| C10 | Abstract l.158 | "27 jointly detected windows" counts window entries (28 entries, 26 distinct, Table 1) | tex §4.2 | "27 jointly detected window entries" |
| C11 | §3 l.841–842 | "..., cached-result identities and the Stop hook, on synthetic session transcripts" reads as if all 366 tests use transcripts | tex | "... cached-result identities, and the Stop hook on synthetic session transcripts" |
| C12 | App. C.1 l.1909, Fig. 5 caption l.1938 | "1.05 at 6.1 and 23.7 s" for both methods: at 23.7 s the 30-s cube gives 1.0564 (rounds to 1.06), direct 1.0547 | `review/FermiLATAgent_review_20261129/evidence/exposure_test_GRB260226A.csv` (BB4, BB5) | "1.05–1.06 at 6.1 and 23.7 s" |
| C13 | §3 l.838 | the 16-case safeguard benchmark predates v1.0.0 (bench_agent/RESULTS_p3.md); 366 tests are on 9b93263 | source comment l.843–846; engine commit of RESULTS_p3 still to read | "during development" if the commit is older than 9b93263 |

## B. Known, blocked
- C1 [r4]: the round-3 simulation counts (none of 100; 14/96, 62/97; one softening) were measured against the old
  observed statistics (PLEC 4.125, BPL 4.420) and the old fitting procedure. They must come from round 4 (same
  procedure as the final engine) and the paragraph re-read after. Blocked on the PI's cluster submission.

## C. Checked, no change
- `\email[show]`: wrong mechanism. In aastex701 `\correspondingauthor{Name}` makes the next `\email` print as a footnote
  (`paper/aastex701.cls:13322-13348`); `[show]` collects addresses of other authors. The fix is
  `\correspondingauthor{Vikas Chand}` (open question to the PI).
- §2.3 "released only after" a stamp: enforced in code (`src/latent_report/cli.py`: a stamp with any FAIL keeps the
  report UNSTAMPED; exit 3 when the verifier is unavailable).
- Multistart validity (referee Q1/Q6): the engine keeps the best converged likelihood and judges validity on that fit
  (`spectral.py:204`, `choose_model`); a better interior start is not substituted. §2.2 already says this.
- 0.15 index shift: §4.4 already says "an approximation established for one steady index".
- ChatGPT labelled the §5 sentence (C7) violet; it is blue (PI-approved). Substance stands.
- Rewrites 1–5: only the parts in C2–C5, C11, C13 add anything; the §4.4 rewrite (para 3) is a reordering.

## D. Submission (Monday) items it raised
- `\correspondingauthor`; co-author e-mail (aastex701 stops without one); funding line.
- ApJ copy: `\documentclass[twocolumn,linenumbers]{aastex701}` (option at `aastex701.cls:157`); arXiv copy without.
- Source packages: strip the 1281 comment lines (arXiv publishes the source; they hold internal notes such as the
  authorship note at l.145); flatten figure folders for ApJ; include the .bbl; compile in a clean folder.
- The repository must exist with tag v1.0.0 before posting (the paper gives its URL); Zenodo DOI recommended.
- Violet text must be read by the PI before the AI-use statement is true as written.
