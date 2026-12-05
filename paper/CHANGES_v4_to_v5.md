# Changes from draft v4 to draft v5 (5 Dec 2026)

Files: `paper/LATENT_paper_v5.tex` (new; v1-v4 unchanged), `paper/figures/v5/` (byte copies of the six v4 figures),
`paper/V5_TARGET_OUTLINE.md` (proposed cuts to 15-20 pages, NOT applied), build outputs
`LATENT_paper_v5.{aux,bbl,blg,log,out,pdf}` (26 pages; no overfull boxes, no undefined references).
Title: "LATENT: A Fermi-LAT AI Agent for Transient Events". Abstract: 248 words (LaTeX commands removed, `$...$`
counted as one word). Every new number carries a `% src:` comment in the .tex.

## PI decisions of 5 Dec and where they are in v5

| Decision | v5 location | What changed | Source of new numbers |
|---|---|---|---|
| 1. Name LATENT | title, short title, abstract, Sects. 1, 3, captions, tables | `\fla` = LATENT; "the Fermi LAT Agent" rewritten as "LATENT"; code names (`bin/agenticlat`, package `agenticlat`, skill `fermi-lat-agent`) kept; "AgenticLAT" in figure legends explained as the package name; independent-tool sentence kept (Sect. 1); "design for LAT transients generally, demonstrated on GRBs" in the abstract and Sect. 1 | - |
| 2a. Showcase events, rapid response | Sect. 6 intro, 6.1 (new first two paragraphs), 6.2 (heading and soft-screen paragraph), Sect. 3.1, abstract, conclusions | GRB 261029A: 8.0 min from the start of the command (15:22:32Z, end of the previous pair of runs) to products that pass verify (15:30:33Z); covers the whole engine chain (17 window fits) and verify, six fit jobs, another run on the machine for the first 3.9 min; excludes data retrieval, writing the request and any coding-agent session (scripted run). Goal: initial analysis before any human when the LAT Transient Factory or a GCN notice reports an event; listener not built. GRB 260226A: screen runs on every burst and located the soft episode (23.6-65.5 s); qualifier "developed on this burst" kept | runs/v6/run_all.sh; runs/v6/GRB260226A_auto.log (mtime 15:22:32Z); runs/v6/GRB261029A_auto/check_data.json (15:22:34Z); summary.json (made_utc 15:30:32Z); runs/v6/GRB261029A_auto.log (mtime 15:30:33Z, verify line); runs/v6/Banerjee_bins.log (mtime 15:26:25Z) |
| 2b. Ten-burst pilot | new Sect. 7.4 + Table 6; abstract; conclusions; Table 4 row; App. D row | Replaces the 231-burst placeholder. 28 windows (no catalogue GBM window for 140323A and 150627A; 26 distinct: 150627A LAT = BEST, 160625B GBM = BEST). Flux median 1.000 over 27 windows detected in both (0.90-1.12); excluded: 140323A LAT (TS < 10 both). Index within 0.54 sigma (130427A LAT). TS median 0.81 (0.56-1.46); with the 15% isotropic prior 1.03 (0.59-2.14), so the offset follows the background treatment. Onset within 0.01 s for 7 of 9; 160625B 10.3 vs 25.7 s (three emission episodes, 2FLGC Sect. 4.2); 150627A (limb) 22.9 vs 152.0 s; causes not established. End exact for 5; 090510 and 180720B end on an isolated photon after a gap, with the photon before the gap equal to the catalogue's T_LAT,1 (170.0 vs 169.98 s; 625.0 vs 625.02 s); 160625B 6450.7 vs 840.5 s (after a gap from 731.2 s); 090902B 761.5 vs 884.2 s. GRB 140323A: 2 photons with P > 0.9, no bins; run failed at ef8221f, fixed since (time-integrated result + warning); TS 22.1, detection not established. Runs: 18 of 20 complete and verified, 090510 auto partial (P07), 140323A auto failed. All pilot numbers in `\tbu` | runs/pilot/compare_masked/catalog_summary.json, catalog_windows.ecsv, catalog_tl0_tl1.ecsv; runs/pilot/bn*_catalog/report/lightcurve.ecsv (TS_bkg_constrained, recomputed 5 Dec); runs/pilot/bn*_auto/report/photons.ecsv; runs/pilot/STATUS.txt, COMMIT.txt, requests/, *.log; 2FLGC text Sects. 3.6, 4.2 |
| 2c (as corrected). Report example | new Sect. 6.4 (no figure) | One command (`python scripts/report_card.py <run> --out <file> --pdf`), what the report holds (key numbers from summary.json, figures, grouped warnings, verify stamp with every product's SHA-256, reviewer slot "not yet reviewed"); GRB 260226A v7 stamp: 14 bound, 0 drifted, 0 missing; reports stay in the repository. The PNG render made earlier was deleted | scripts/report_card.py (a193176); runs/report_cards/GRB260226A_auto.pdf (made from runs/v7/GRB260226A_auto, engine 1be86e0; its headline numbers equal the v6 run's) |
| 3. No red placeholder | Sects. 7.4, 7.5, 7.7, 7.8, 8, 9 | All eight `\placeholderblock`s removed (macro deleted). Catalogue benchmark -> pilot. Population flux evolution -> new Sect. 8 + Table 8 (decay of 2 showcase + 9 pilot bursts; BPL 6, PL 5; pilot late index 1.05-2.18; 160625B T0-scan 1.44-2.61 over -102..+184 s; no comparison with the catalogue's chi^2 decay fits) and the pilot soft-screen result (none of 9 flagged; null rates 0.07-6.0%; expected flags under all-null 0.23). GRB 260226A-like search -> future work (follow-up paper; data download started: 93 burst folders in data/sample on 5 Dec, fetch running). LLE+LAT -> future work (Banerjee et al. fitted NaI, BGO, LLE, LAT: their Fig. 2). Curvature round 3 -> rounds 1-2 stated as development runs with a faulty background, no calibrated p, Delta AIC = 2.1 nominal (< 4), corrected simulations and the index mapping as future work. Human scoring -> stated as not done; packets prepared; next step. Convergence -> `\tbu` sentence | runs/pilot/bn*_auto/summary.json (headline.decay, soft_component); runs/*/report/evolution.json; data/sample/; Banerjee et al. arXiv:2607.26129v1 Fig. 2; notes/AGENT_BENCHMARK_results.md |
| 4. Software availability | end matter | Frozen, tagged version (`\todo{tag}`, the only red text left); code keeps being developed; available to referees on request; public release in a later version; no URL, no GitHub | PI decision relayed 5 Dec |
| 5 (as corrected). Length | whole file; V5_TARGET_OUTLINE.md | No content cut. Proposed cuts to about 19.7 pages (main text about 15.5) listed section by section for approval | heading positions in the built PDF |
| 6. Related work | Sect. 1, paragraph 3 | LAT Transient Factory (real-time search since the first catalog), blind searches in ground processing, automated 2FLGC scripts (2FLGC Sects. 1, 3.2, 3.6, key 2019ApJ...878...52A); FLaapLUC as arXiv:1709.04065 with `% TODO-ADS` (abstract checked: aperture photometry, predefined sources, alerts) | 2FLGC stored text (Astrograph lat_recipes/2019ApJ...878...52A/source_text.txt lines 33, 93, 147); arXiv:1709.04065 abstract page |

## Content decisions relayed by the coordinator (5 Dec)

| Decision | v5 location | What changed |
|---|---|---|
| Provenance title, refusals inside it | Sect. 3.3 "Provenance" | Opens with what the engine will not do: refusals (exit 2, reason named) for files not covering the windows, ROI beyond the file, missing event class, limb geometry in default mode, stale or foreign cached fits, a later step before an earlier one passed; then the SHA-256 identities and verify (v4 text) |
| Agent reliability section | new Sect. 4 | Same prompt, different finished answers (pilot: same prompts on both hosts, F07 and R5 missed by different hosts; identical task.txt checked); an end check sees the answer, not the steps; deterministic engine plus checkpoints: unit tests (CONTRIBUTING.md; 199 at 23e4c6a), check-data, verify, Stop hook (exit 2); method changes stay with people (ask before a default changes; reviewed pull requests for extensions); five outside reviews adjudicated; blind re-score; the behaviour pilot as the only test so far. Hook documentation cited by URL in a footnote in Sect. 3.5 (Claude Code and Codex); no auto-mode statistics used |
| Three-layer framing | Sect. 1 (paragraph 5), Sect. 3.1 (retitled), abstract | (i) engine = pipeline for the standard analysis; (ii) skill files distilled from 1FLGC/2FLGC and the reproduced analyses, citing sources where they exist (skill pitfalls cite 2013ApJS..209...11A Sect. 3.2 and 2019ApJ...878...52A; contract cites 2FLGC Sect. 3.3 and 3.6); (iii) checks enforce part of what the skill asks, the rest stays instruction |
| Repository governance | Sect. 9, last sentence of "Future work" | One line: pull-request review rules and protection against automated or bot contributions before the repository opens |

## Numbers marked \tbu and the run that sets each

| Number(s) | Where (v5) | Run that sets it |
|---|---|---|
| Wall time 8 / 8.0 min | abstract; Sect. 3.1; Sect. 6.1; Sect. 10 | v7 GRB 261029A automatic rerun (1-s weekly pointing, profile upper limits; runs/v7/GRB261029A_auto, running at the time of writing) |
| All GRB 261029A automatic-run values (INT TS 53.8/87.8, 5 and 79 photons, 10 bins, 6.2-67.2 s, nine detections, A04 values, onset 6.18 +- 1.02 s, 2.55 GeV at 43.7 s, T05/T95, alpha 4.82, T0-scan 1.34-6.67 over -19..+34 s, offset 0.76 deg, r90 0.66 deg, P02 TS 0.66); Fig. 2; Table 8 row GRB 261029A | Sects. 5.1, 6.1; Table 8 | same v7 GRB 261029A automatic rerun |
| 0.6% flux (abstract, 7.1, 10); 0.03% TS; 0.005 sigma; Table 5 row 1; LC26 TS 13.7 and flux ratio 2.06; onset 3.00 s with P = 0.993 | abstract; Sects. 6.1, 7.1, 10; Table 5 | v7 GRB 261029A matched rerun (runs/v7/GRB261029A_lc_matched30s, on the 30-s file the earlier analysis used) |
| Bayesian-block decay: intro 10.0; alpha1 9.97, t_b 32.1, alpha2 1.667, scan 1.26-1.83, chi^2 1.618, Delta AIC 231, shifts -12.0..+21.7 | Sect. 1; Sect. 6.2; Table 3 row 2 | v7 GRB 260226A Bayesian-block rerun with the GBM-trigger decay origin (runs/v7/GRB260226A_bb, finished; values not yet transferred) |
| Upper-limit construction (marker only) | Sect. 2.3 | v7 profile-likelihood upper limits |
| Pilot: abstract 1.000, 27, 0.54 sigma, 0.81; Sect. 7.4 (0.90-1.12, 0.90, 1.12, 0.54 sigma, 0.81, 0.56-1.46, 1.03, 0.59-2.14, 7 of 9, 10.3 s, 22.9 s, 5 bursts, 239.9, 6029.0, 6450.7, 761.5 s, 140323A 2 photons, TS 22.1, 3 photons); all agent values in Table 6; Sect. 8 pilot values (1.05, 2.18, 1.44-2.61, -102..+184 s, 0.07%, 6.0%, 0.23); Table 8 pilot rows; conclusions 1.000 and 0.54 sigma | abstract; Sects. 7.4, 8, 10; Tables 6, 8 | pilot rerun on the final engine with true 1-s pointing for every burst |
| Profile-convergence sentence | Sect. 7.5 | denser/wider-grid and alternative-start rerun of the automatic GRB 260226A analysis |

`\finaltrue` (line 28) prints the `\tbu` values in black once all are replaced.

## Open issues found while writing (for the PI)

1. Pilot spacecraft files: the logs show four bursts with 30-s files only (140323A, 140402A, 150627A, 180720B; the
   180720B file `gll_ft2_tr_..._v00.fit` has 30-s cadence); notes/REVIEW4_v3_draft_adjudication.md says three. v5
   follows the logs.
2. The 2FLGC text does not state how the background was constrained in the time-integrated GBM/LAT/BEST windows
   (Sect. 3.6.1); the time-resolved fits fix the Galactic and fit the isotropic normalisation (Sect. 3.6.2), the LTF
   frees both (Sect. 3.2). v5 therefore does not write "the catalogue's background estimate"; it states that the TS
   offset follows the background treatment (0.81 free, 1.03 with the 15% prior) and that the catalogue text does not
   state its treatment for these windows.
3. The skill's background pitfall says both catalogues fix the Galactic and fit the isotropic normalisation, citing
   1FLGC Sect. 3.2; the paper (since v3) says the 1FLGC Transient-class analysis used a BKGE estimate with a 15% prior.
   One of the two needs correcting (skill not changed: outside this task).
4. Not traced: the pilot flux extremes (150627A 0.90, limb mode with cube exposure; 090902B LAT 1.12), the 150627A and
   160625B onsets, the 090902B end time.
5. The report example is from the v7 run of GRB 260226A (engine 1be86e0); the paper's GRB 260226A numbers come from the
   v6 run. Their headline numbers are identical (checked: TS, photons, bins, index, decay, onset, T95, soft p, position).
6. The Codex hooks URL given by the PI redirects to learn.chatgpt.com/docs/hooks; the footnote keeps the given URL. In
   the fetched portions of the Claude Code page, no statement that project hooks need user trust was found; v5 states
   trust only for Codex (verbatim on its page: "Non-managed hooks must be reviewed and trusted before they run").
7. Acknowledgements: black placeholder "[Acknowledgements to be added.]" (the author block also stays a placeholder).
8. Carried over from v4: the engine's short-window warning (src/agenticlat/report.py) still says "exposure may be off by
   up to ~27%" (mixes flux and exposure); the F03 refusal message suggests a negative ROI.
9. v7 runs were in progress while v5 was written (GRB 261029A automatic run started 11:52 local); no v7 number was
   transferred into v5.
