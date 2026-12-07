# Gemini final review of v15 (7 Dec 2026): triage

Review text: `review/GEMINI_REVIEW_v15_20261207.md` (the PI's Gemini chat "LATENT Paper Review", Deeper analysis,
thinking High; files: prompt, PDF, tex, bib). Gemini read the `%` source comments and checked the text against
them. Every finding below was checked against the tex, the engine code or the run files. Nothing edited yet.

## A. Verified, edit proposed

| id | where | finding | evidence | proposed fix |
|----|-------|---------|----------|--------------|
| G1 | App. A, Profile grids l.1779–1781 | zero-flux value TS + 2(l* - l^) is right only because the tabulated profile is measured from the grid's own maximum l*, not from l^ as Eq. (A1) reads (ChatGPT raised it too) | `src/agenticlat/likelihood.py` _profile_record: `dloglike2 = 2 (x - m)`, m the grid minimum of -lnL; `d2_at_zero_flux = TS + 2 (neglog_best - m)` | one clause: the tabulated values are -2(l_i - l_i*), measured from the largest log-likelihood on the grid, l_i*, so the zero-flux value is TS + 2(l_i* - l^_i) |
| G2 | Table 2 l.1875 | "whole ROI above the zenith limit" reads as z > 100 deg; Sect. 2.2 says "within the zenith cut" | tex l.392 | "whole ROI within the zenith cut" |
| G3 | Sect. 2.2 l.457 | "-2 Delta lnL increases by 2.71" | wording | "-2 ln L increases by 2.71" |
| G4 | Sect. 2.2 l.427 | "there it was 1.2–1.8 times TS": "there" points to the windows < 70 s, but the range is over all 24 bins and INT (max 1.811 in A23) | source comment l.437–438 | "in the automatic bins and the integrated window of GRB 260226A it was 1.2–1.8 times TS" |
| G5 | Sect. 2.2 l.650 | "consecutive bins after the highest detected flux": the screen starts at the peak bin | `src/agenticlat/soft.py:133-134` (`after = rows[ipk:]`) | "from the bin with the highest detected flux onward" |
| G6 | Table 4 l.2218 | GRB 180720B row: settings "catalog windows and class" omit the 30-s file, so it seems to contradict Table 1 (1-s pointing) | tex l.1024 ("A separate GRB 180720B run with the 30-s spacecraft file") | "catalog windows and class; 30-s file" |
| G7 | App. D.4 l.2276–2278 | "...outside this statistical radius, which excludes the effects of the isotropic normalization at its bound and the missing extended source": ambiguous ("excludes" = rules out?), and the isotropic bound is in the LAT and BEST windows, not the GBM window that is localized | source comment (isotropic 9.99981 in LAT and BEST) | "...which does not include systematic effects such as the missing extended source." |
| G8 | Sect. 2.2 l.581 | T0 scan "reports the resulting range of alpha2"; for PL fits it is alpha (Table 6) | Table 6 note | "range of alpha2 (alpha for a PL)" |
| G9 | Sect. 4.5.2 l.1293 | "a break at 365 s" without its error (ChatGPT raised it too) | `runs/pilot_v13/bn130427324_auto/summary.json`: t_break 364.80 +764.83/-88.92 s (verify 15 bound, 0 drifted) | "a break at $365^{+765}_{-89}$ s" |
| G10 | Sect. 5 (new sentence) | the two sparse windows with larger map radii stayed unflagged; the sentence does not say so | source comment (radius_source gtfindsrc, radius_reliable true in all) | add "; LATENT kept the gtfindsrc radii there" |
| G11 | Fig. 1 | "labelled as unreviewed" (UK spelling) | `paper/figures/v13/fig_architecture.tex:118` | "labeled"; rebuild the figure |
| G12 | Table 3 l.2096, 2099 | "P8R3\_TRANSIENT020" in roman, without E and \_V3 | tex | `\sw{P8R3\_TRANSIENT020E\_V3}` |
| G13 | Sect. 2.3 / 5 | no event report in the paper has been stamped yet; Fig. 1 and Sect. 2.3 describe stamping as the release rule without saying so (V14 G1.1: no claim that stamped reports exist) | supervision log (stamp packages round 1 not yet returned) | one caveat in Sect. 5: the stamping step was not exercised on the paper runs (PI decision) |
| G14 | Sect. 2.2 l.~490 | Bayesian blocks input: "the events of the event file ... that pass the time and energy selection"; all event classes in the file enter (ChatGPT raised it too) | source comment | "of all event classes in the event file" |

## B. Known / blocked
- [r4] counts against the v1.0.0 statistics (Gemini error 1, mismatch 3): round 4 running (jobs 1370656/7).
- Repository not live (claims list): to be created before posting.
- `\correspondingauthor`, ORCIDs, line numbers, stripping `%` comments, flat figures: Monday packaging.

## C. Checked, no change or optional
- "77 min" beside "50.4 min": precision only.
- "1.05 at 23.7 s", "0.80 at 2.0 s" (cube 0.8040, direct 0.8064): rounding (C12 of the ChatGPT triage, deferred).
- 366-test sentence "omits the 111 new tests": not a mismatch.
- Fermi italic vs roman: make uniform (count first); Gemini's claim that AAS uses roman not verified.
- Reproducibility gaps (curved-model bounds, multistart span, parent-window grid, duration correction, chi2 errors):
  could go into Table 2 (appendix); optional.
- Five rewritten paragraphs: overlap with G4, G5, G10; not adopted wholesale.
- Referee questions: edisp in unbinned fits, Bayesian blocks and exposure, sparse localizations, limb exposure of
  GRB 190114C, scope beyond bright GRBs; the paper states the edisp and scope limits already.
