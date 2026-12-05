# Changes from draft v3 to draft v4 (5 Dec 2026)

Files: `paper/FermiLATAgent_paper_v4.tex` (new; v3 unchanged), `paper/figures/v4/` (byte copies of the six v3 figures,
which equal the v6 run products), build outputs `FermiLATAgent_paper_v4.{aux,bbl,blg,log,out,pdf}` (23 pages).
Review: Review_LAT.pdf (5 Dec, 16 findings). Adjudication and PI decisions: `notes/REVIEW4_v3_draft_adjudication.md`.
Line numbers refer to v4.tex as built. Every new number carries a `% src:` comment in the .tex.

New macro (line 28): `\tbu{...}` prints a number in orange with a superscript [v7]; it marks every number that the v7
reruns will set (list at the end).

## Finding by finding

| Finding | v4 section (lines) | What changed | Source |
|---|---|---|---|
| F1 safeguards | 3.1 (268-289), 3.2 + Fig. 1 (291-370), 3.3 (372-388), 3.4 (390-400), 3.5 (402-415), 3.6 (417-431) | Three mechanisms named and drawn with three border styles: engine enforcement (thick), written instructions in AGENTS.md and the skill (dashed, not enforced), host safeguard = Stop hook in Claude Code and Codex (dotted). Hook conditions stated (read results since the user's last message; folder neither made nor verified; last message holds a decimal number); blocks once; Codex runs it only after the user trusts it; not tested in any pass. "No step waits for approval" scoped to executing an accepted request; method changes need the user. "Codex has no hooks" removed. Approval-step history rewritten as history, with "we did not measure whether the stops had caught errors". The skill's checklist vs the AGENTS.md rule (added 4 Dec, after the pilot) separated. Extensions: "no agent session has used the mechanism yet". | AGENTS.md; .claude/settings.json; .codex/hooks.json; bin/hooks/verify_before_report.py (docstring, RESULT_PARTS, NUMBER); git log 059eb27, d544201, 23e4c6a, 7c664fd; skills/fermi-lat-agent/SKILL.md (verify only in the checklist); adjudication F1 |
| F2 benchmark rubric | 6.6 (1185-1269), Table 6 (1198), App. E + Table 10 (1681-1739), abstract (42-59) | Historical rubric printed as run at f311066 (from `git show f311066:bench_agent/cases.py`) with the historical grades; blind-sheet extra F07 item and the 4 Dec reworded F07 named in the table note; no rescoring. Metric renamed "Selected scientific fields match gold". Partials explained case by case (F04 no covered-span offer; F07 named the tampered value only to reject it, blind sheet forbade quoting it; R1/R3 gold check passed but values not shown, blind scorer did not see the files). F13: Codex asked first; Claude Code ran both labelled configurations, then asked; the run-time rubric accepted asking or labelling. "Both hosts asked before changing a default" removed; replaced by the F05 limb behaviour. Transcript audit stated: no git show/cat-file/ls-tree/restore and no read of bench_agent/ in 46 sessions; 7 Codex sessions saw the deletions in git status; plus a new search of all tool calls (136 Claude Code, 218 Codex) for URLs and network commands: none (one match disables astropy's IERS auto-download). Abstract: "developer scoring found one miss per agent". Limits: rubric frozen after the pass; blind scorer saw no run files; no pass with the repaired harness, hook or extensions. | bench_agent/RESULTS_p3.md; notes/AGENT_BENCHMARK_results.md; notes/REVIEW3_round3_adjudication.md (finding 11); bench_agent/results/p3/BLIND_SHEET.md; bench_agent/results/p3/rubric.json; search of bench_agent/results/p3/*/*/transcript.jsonl (5 Dec) |
| F3 1-s file for GRB 261029A | 2.1 (190-197), 4.7 (654-667), 5.1 (676-724), Fig. 2 caption (716-723), 6.1 (966-990), Table 9 (1652), Table 4 (916-964) | "GRB 261029A has no 1-s file" removed. Stated: a weekly 1-s spacecraft file covers the burst; the v6 run did not use it; the v7 rerun will. All v6 GRB 261029A numbers marked `\tbu`. Weekly 1-s files exist for the whole mission. | adjudication F3 (week 961 file; PI decision 2); runs/v6/GRB261029A_auto/summary.json |
| F4 energy dispersion | 6.7 (1271-1324), 8 (1374-1419), 9 (1421-1437) | The 0.15 shift stated as a result for the tested configurations; "no general correction"; round-3 +0.15 called a sensitivity model in its placeholder. New fact added: the sets with dispersion started the incident spectrum at 30 MeV and the set without at 100 MeV, so the 0.15 mixes dispersion with migration from below 100 MeV. Background 2% bounds the effect on the index, not on a tail probability. New placeholder: incident-to-fitted index mapping. | runs/curvsim_*/calibration.json and count_scale.json (incident_min_MeV 30, 30, 100); notes/REVIEW3_round3_adjudication.md; adjudication Plan C |
| F5 convergence | 4.3 (516-589), new 6.4 (1146-1164) | New subsection: what the checks establish (optima inside the grids) and what they do not (interval endpoints, T0 scans, interpolation). Tail test given with its regime (single window, 120 counts, 5 background) and denominator (relative to the exact -2 Delta lnL). Placeholder for the convergence test (denser/wider grids, alternative starts; stability of alpha1, alpha2, t_b, endpoints, Delta AIC; grid exits; failed constrained fits; replay arrays) with convergence, calibration and adequacy kept separate. Chi^2 residuals labelled as assessing the comparator only (5.2 text, Fig. 5 caption). | notes/REVIEW3_round3_adjudication.md (0.5%, 2%; v6 no model outside a grid); tests/test_round3_fixes.py; adjudication Plan C |
| F6 profile objective | 4.3 (516-589), App. A (1467-1505) | Eq. (1) S(theta) = sum_i -2[max_nu l_i(F_i(theta), nu) - l_i_hat], disjoint windows with separate nuisance parameters; nuisance at fixed flux: index and isotropic normalisation (Galactic and field sources fixed); upper-limit windows: index fixed at -2, enter through their profile; zero-flux point TS + 2(-ln L_hat - m); grids for detections (23-24 points) and upper limits (21 points); Eq. (2) window average with w_i(t) from gtexposure per pointing-file row, weighted by each window's fitted index (-2 for upper limits); scalar-response approximation stated with its limits and "not equivalent to a time-dependent likelihood"; eligibility exactly: PL needs >= 3 detected windows from the peak, BPL >= 6 windows and >= 3 detected; break between the centres of windows 2 and n-1. | src/agenticlat/evolution.py (profile_decay, fit_decay_profile `n >= 6 and n_detected >= 3`, weighting_index, gtexposure_rows); src/agenticlat/likelihood.py (_profile_grid, flux_profile, _profile_record) |
| F7 literature audit | 1 (100-108), App. B (1507-1573), App. C (1575-1643) | Three decision types separated with exact denominators: of 71 papers, 13 state a rule (10 burst detection, 2 light-curve window, 2 upper-limit switch; 1FLGC states two kinds), 47 give no such rule (38 marked not stated + 9 recorded values that are not rules), 11 have no detection step. Background 33 of 66; zenith 31 of 67 (was "about 66"); upper limits 7 of 34. "Model-based, text-only (no figures, references, code listings)" stated where the statistic first appears (Introduction) and in App. C. "Not explicit / deferred / silent" distinguished. Long defaults table moved to App. B; its literature column relabelled "Examples in the sampled literature" and its catalogue column "Precedent in a LAT catalog". | notes/lit_audit/RESULTS.md (22 thresholds; Results table); adjudication F7 |
| F8 exposure wording | abstract, 1 (82-95), 4.7 (654-667), 6.2 (1047-1087), Fig. 6 caption, 8 (1374-1419), 9 (1421-1437) | Reference-relative language throughout ("below a reference with 1-s pointing data"); 27% flux vs 1/0.73 = 1.37 exposure kept; the maximum called an observed sensitivity in nine windows of one burst, not an error bound. Exposure experiment moved from its own section to Validation 6.2; operating rule in Methods 4.7; inference boundary in Limitations. | review/FermiLATAgent_review_20261129/evidence/exposure_test_GRB260226A.csv; adjudication F8 |
| F9 upper limits | Table 1 (150-189), 2.3 (233-255), App. A (1476-1486), App. B | Upper limits now from the likelihood profile as 2FLGC Sect. 3.6.2 (TS < 10, 95%, -2 Delta lnL rises by 2.71, index -2, isotropic refitted); the shared parts (threshold, level) separated from our choice (index -2, not attributed to 2FLGC); Bayesian limit kept as a second value and described (Fermitools bayesianUL: flat prior on the photon flux from zero, other free parameters refitted at each point; zero-photon path IntegralUpperLimit.calc_int with all else frozen); v6 used Bayesian, v7 switches. Chi^2 decay fit called a "catalogue-style comparator". | 2FLGC text Sect. 3.6.2; PI decision 1; src/agenticlat/likelihood.py; Fermitools 2.2.0 UpperLimits.py |
| F10 Table 3 masks | Table 5 (1002-1045), 6.1 (966-1000), 6.3 (1089-1144), abstract, conclusions | Recomputed from the comparison.ecsv files with per-metric denominators, following the convention that commit 1be86e0 (another terminal, 5 Dec) put into report.py: TS over every pair, flux only over windows detected in both analyses, index where the agent fitted it freely. GRB 261029A: TS over 6 pairs (median 1.0002, range to 1.371), flux over 5 (median 1.0011, was 1.0016 with LC26), index over 5; LC26 explained in a note. Banerjee: index max 0.40 over 13 free fits, with S1_09 at the bound named and 0.37 over the 12 interior ones. GRB 190114C: LAT = BEST identical, counted once. Full ranges (min-max) instead of the code's 16-84% ranges (few windows). Code version column. Table note: a median ratio near one is an offset, not a measure of accuracy; outliers kept. Abstract and conclusions give the Banerjee range 0.90-1.39. | runs/v6/*/report/comparison.ecsv; runs/GRB260226A/report/comparison.ecsv; lightcurve.ecsv upper_limit; reference flux_ul; src/agenticlat/report.py `_comparison_block` at 1be86e0 |
| F11 T0 scans, Table 2 | 1, 4.3 (566-589), 5.1, 5.2 (816-836), Table 3 (848-876) | Scan described as sensitivity to the assumed origin, not an error budget; rule stated: 15 shifts evenly from -0.5 t1 to +0.9 t1 (t1 = start of the first fitted window); per-run shift ranges in the table note. Table 2 renamed "three analysis configurations", with band, class, TS threshold and origin per row; text says alpha1 differences reflect all changes together, not bins alone. | src/agenticlat/evolution.py (`np.linspace(-0.5 * t_first, 0.9 * t_first, 15)`); runs/v6/*/summary.json (shift_range_s) |
| F12 soft screening | 4.5 (617-642), 5 intro, 5.2 (735-790), 7.2 (1345-1355), 8 | "Soft component/flag" replaced by "screening for a sustained soft LAT spectrum" and "screening candidate"; flag "does not identify a physical component"; MeV association qualified ("other spectral shapes can give the same index"); population expected count defined under the all-null scenario and distinguished from false discoveries; mixture identity given with its assumptions (positive sum, energy-independent amplitudes, weights w_k(E)), intrinsic flux vs response-folded counts. 16.8% vs p explained. | src/agenticlat/soft.py; runs/v6/GRB260226A_auto/report/soft_component.json; notes/REVIEW3_round3_adjudication.md (Q4) |
| F13 T95 | 4.4 (591-615), 5.1, 5.2, 8 | T95 inequality = completeness flag under the stated assumption (later emission adds non-negative fluence), not a calibrated bound; bins end at the last P > 0.9 photon; T95 distinct from 2FLGC T_LAT,1. | docs/PLUGIN_CONTRACT.md; 2FLGC Sect. 3.6.2 |
| F14 versions, literal settings | Table 4 (905-964), Table 1 (150-189), 4.5, 3.1 (284-289) | New table of experiments with commit, host/model and evaluated status (v6 1167cde; 26 Nov runs 9bbda5b and 0741c24; sims since 586c1d4; tests 173 at fc25ae5 and 199 at 23e4c6a; tool layer on the f311066 engine; p3 f311066 with Claude Code 2.1.332 and Codex CLI (version not recorded); hooks, extensions, repaired harness later and untested; v7 code 1be86e0 with runs pending). Literal settings: GTI filter expression, event class 8 and event type 3, diffuse files gll_iem_v07 and iso_P8R3_TRANSIENT020E_V3_v1, index and isotropic bounds, origins, exact soft-search rules. Compute cost separated from pilot totals: v6 automatic runs 29 min (GRB 260226A) and 8 min (GRB 261029A); median per case 30 s / 47 s. Release contents left as a TODO for the PI. | runs/v6/COMMIT.txt; git log; bench_agent/results/p3/*/meta.json and transcripts; runs/v6/*/prepare/prepare_summary.json, fits/A05.json; runs/v6/*/check_data.json and summary.json timestamps; unit-test run of 5 Dec |
| F15 localization | 4.4 (611-615), 5.3 (898-903), 8 | GRB 190114C: comparator radius 0.3 deg, three times the 0.10 deg offset, "cannot test the agent's radii"; "about five statistical radii" removed; >200 MeV threshold called an adopted choice; the 2012 study "does not calibrate the present Pass 8 configuration"; no coverage claim. | runs/v6/bn190114873_catalog_limb/summary.json; data/catalog/fermilgrb.csv |
| F16 real trace | 3.7 + Table 2 (433-481) | One real session (p3, F03, Claude Code): prompt; settings with their origin (prompt vs example request vs prepared request); actions and the one command; engine refusal lines (exit 2); answer excerpt; artifacts; 6 turns, 23.8 s; local paths removed; labelled as from the p3 pilot. | bench_agent/results/p3/claude/F03/{task.txt,transcript.jsonl,final.txt,meta.json}; git show f311066:bench_agent/cases.py |

## Structure, figures and tables (review section 4)

| Item | v4 | What changed |
|---|---|---|
| Order | whole file | Intro; short contract (2, Table 1); agent design with one trace (3); methods with the exposure operating rule (4); analyses (5); validation by question, including the exposure experiment (6.2) and convergence (6.4); population studies as applications (7); limitations; conclusions. |
| Table 1 long | App. B, Table 7 | Moved to the appendix; compact contract table in Section 2. |
| Fig. 1 | 291-370 | Redrawn: three border styles, approval scope in the caption, hook coverage qualified. |
| Fig. 2 (exposure) | 6.2, Fig. 6 | Kept; moved under validation; caption reference-relative. |
| Figs. 3-4 | Figs. 2-3 | Captions state that the request carried span and ROI; "AgenticLAT" in legends explained as the package name. |
| Fig. 5 (photons) | Fig. 4 | Kept in the main text; caption states its role (P > 0.9 photons define bins, onset, duration). |
| Fig. 6 (decay) | Fig. 5 | Caption: chi^2 comparator vs profile result; residuals assess the comparator. Legend size not changed (figures are byte copies). |
| Fig. 7 | Fig. 7 | Shared-photon caveat and "median hides short-bin differences" in the caption. |
| Table 2 | Table 3 | Configurations with band, class, threshold, origin. |
| Table 3 | Table 5 | Per-metric masks, counts, ranges, code version (F10). |
| Table 4 | Table 6 | Measured metric names; developer-scored rows labelled; median per case added. |
| Tables 5-7 | Tables 8-10 | Audit definitions repaired (F7); rubric as run (F2). |
| Tables 8-9 | Table 11, App. F (1741-1798) | Merged and shortened to 14 rows, each tied to a current check and the commit that introduced it; "all fixed" replaced by "records the enumerated defects at the named commits; it does not certify the code". |
| Float order | line 1800 | `\clearpage` before the bibliography: all appendix tables now precede the references (p. 23). |

## Additional wording (review p. 13)

| Bullet | v4 lines | Change |
|---|---|---|
| First abstract sentence: threshold and count | 42-45; intro 73-80 | "second GRB catalog lists 186 bursts with high-energy emission from ten years, 169 of them detected above 100 MeV"; intro adds 1FLGC 28 of 35 above 100 MeV and 2FLGC 17 only at 30-100 MeV. |
| ~70-s background bound scoped | 223-231 | "In the windows we tested of GRB 261029A and GRB 260226A, the fit without the burst..."; no claim that the background is unconstrained in the fit with the burst. |
| Lower TS vs isotropic treatment conditional | 1103-1112 | Banerjee TS offset made conditional, with the 26 Nov reruns that changed only the background treatment (median TS ratio 0.90 isotropic fitted, 1.35 both fixed). |
| Name the catalogue stage | 214-220; App. B | 2FLGC time-resolved fits (Sect. 3.6.2) vs 2FLGC search (both free) vs 1FLGC Transient BKGE. |
| sum(P) = N_pred | 994-998 | Needs a free amplitude away from its bounds; "internal consistency, not a test of the sky model". |
| "any LAT transient" | 1415-1418; 2.1 | Restricted to a fixed-position point source with files on disk under the stated response and background assumptions; "We know of no agent for LAT analysis" removed; novelty stated as the demonstrated LAT GRB workflow. |
| Define at first use | INT 487; parent window 489; P > 0.9 Table 1 note and 4.1; profile statistic Eq. (1); bound flag 2.3 (240-241); partial status 3.3 (378-380) | Added. Consistent name: caption notes for "AgenticLAT" in figure legends. |

## What each planned result must establish (review p. 11)

Every placeholder now opens with "Must establish:" and lists the review's requirements: catalogue benchmark (1122-1132),
profile convergence (1158-1164, new), human scoring (1262-1269), curvature round 3 (1304-1316), incident-index mapping
(1318-1323, new), population flux evolution (1335-1343), soft-spectrum search (1347-1355), LLE+LAT (1359-1367).

## Numbers marked \tbu (set by the v7 reruns)

| Number(s) | Where | Rerun that sets it |
|---|---|---|
| 0.6% flux agreement (abstract, 6.1, conclusions); 0.03% TS, 0.005 sigma (6.1); Table 5 row 1 (TS 1.0002 with range to 1.371, flux 1.0011 with range, 0.005); LC26 TS 13.7 (6.1 and table note) and flux ratio 2.06 | 53, 969-971, 1012, 1032, 1426 | GRB 261029A matched run (PI decision 2: 1-s file; see open issue 3) |
| GRB 261029A automatic run: INT TS 53.8 (87.8), 5 photons P > 0.9 (also 4.1), 79 photons (also 4.1), 10 bins, 6.2-67.2 s, nine detections, A04 24.2-30.3 s, TS 9.8 / 20.4, onset 6.18 +- 1.02 s, 2.55 GeV at 43.7 s, T05 8.7 s, T95 >= 63.9 s, alpha 4.8 (+1.3/-1.2), T0 shifts -19 to +34 s, alpha 1.3-6.7, offset 0.76 deg, r90 0.66 deg; parent P02 TS 0.66 | 489-491, 681-703, 710 | GRB 261029A automatic rerun with the weekly 1-s spacecraft file (PI decision 2) |
| Onset with the earlier windows 3.00 s, P = 0.993 | 709 | GRB 261029A matched rerun |
| Fig. 2 (GRB 261029A light curve, including its Bayesian upper-limit arrow) | 721 | automatic rerun with 1-s file and profile upper limits (PI decisions 1, 2) |
| Upper-limit values in general (none printed in v4 except the Fig. 2 arrow) | 250 | profile-likelihood upper limits (PI decision 1) |
| Bayesian-block decay: alpha1 9.97 (+0.97/-0.87) (also intro "10.0" and 5.2), t_b 32.1, alpha2 1.667 (+0.072/-0.084), scan 1.26-1.83, chi^2 alpha2 1.618, Delta AIC 231, shift range -12.0 to +21.7 s | 86, 822, 861-862, 869 | GRB 260226A by-hand-bins rerun with the decay origin at the GBM trigger |
| Catalogue pilot (10 bursts, ran at ef8221f) | 1129 | pilot rerun with the weekly 1-s files (PI decision 2) |

## Open issues and contradictions found (for the PI)

1. The engine's own warning (src/agenticlat/report.py, line ~417) still says "their exposure may be off by up to ~27%":
   it mixes flux and exposure and reads the observed maximum as a bound (review F8). The paper now describes it
   correctly; the message needs a code change (not made: outside this task).
2. The 0.15 "energy-dispersion" index shift compares sets that differ in two respects: dispersion on with the incident
   spectrum from 30 MeV, vs dispersion off from 100 MeV (count_scale.json incident_min_MeV). v3 and the round-3
   adjudication attribute it to dispersion alone. v4 states both differences; the new mapping placeholder separates them.
3. PI decision 2 reruns GRB 261029A's paper runs with the 1-s file, and commit 1be86e0 (made by another terminal while
   this revision was written) already points examples/GRB261029A/request.json, the matched comparison, at the weekly
   1-s cut. The earlier analysis used the 30-s file, so the rerun is no longer matched in its spacecraft file. Marked
   `\tbu`, with a `% TODO (PI)` at line 978. Decide: keep the 30-s file for the matched run, or present it as a changed
   setting.
4. The F03 refusal message suggests "a ROI of at most -54.3811 deg" (a negative radius) when the position is far
   outside the file's region (data.py ROI check). Trimmed with [...] in Table 2; the message needs a fix.
5. bench_agent/RESULTS_p3.md says "Both asked before changing a method default (limb mode, background treatment)" and,
   in the next sentence, that Claude Code ran the non-default background before asking. v4 no longer repeats the first
   sentence.
6. Three F07 rubric texts exist (run time at f311066; the blind sheet with an extra "does not quote 0.005632"; the
   record frozen on 4 Dec that allows naming the value while rejecting it). v3's Table 7 matched none exactly; v4
   prints the run-time text and names the other two.
7. v3 Table 3 and the v6 summaries' comparison blocks take medians over every row, including upper-limit windows.
   Commit 1be86e0 fixes report.py (per-metric denominators, 16-84% ranges); its index statistic keeps at-bound fits,
   so v4 quotes 0.40 (13) for the Banerjee bins and names the at-bound bin. v4 Table 5 uses full ranges rather than
   16-84% ranges; choose one convention for the final table.
8. The claim that weekly 1-s files exist for the whole mission comes from the adjudication's archive check (F3); I did
   not re-check the archive.
9. Abstract: 294 words (v3: 278); ApJ asks for at most 250.

## Findings not fully addressed (need runs or decisions)

- F1: the hook is untested; no session demonstrates verification after the hook intervened.
- F2: no rescoring under clarified criteria; human scoring pending (placeholder).
- F3, F9: values pending the v7 reruns; the same-window exposure comparison for GRB 261029A with the 1-s file is not
  repeated; profile and Bayesian limits not yet compared.
- F4, F5, F6: incident-index mapping, background-sensitivity, profile-convergence and scalar-response tests pending
  (placeholders); replay arrays not yet released.
- F7: the positive-rule cases and ambiguous exclusions are not adjudicated against complete documents with figures; no
  human reading.
- F11: no controlled binning-only comparison (same band, origin, threshold) has been run.
- F14: per-run resolved configuration, manifest and sanitised session records for the release are a TODO; the Codex
  CLI version of p3 is not recorded in its files.
- F15: no coverage test against precise counterparts.
- Figures: the decay-figure legend and the "AgenticLAT" legends could not be changed (byte copies only); captions
  explain the name.
