# Fermi LAT Agent — talk material (1 Dec 2026)

All numbers come from runs made on 26–27 Nov (folders named in brackets). GRB 260924A is NOT in any of this material.

| File | Slide message |
|---|---|
| `fig1_workflow_harness.pdf` | One request → autonomous chain of steps → report + `summary.json`. A harness (skill + tools + one command) that Claude Code, Codex or other agents drive. Checks and refusals, not human gates. |
| `fig2_260226A_agent_vs_byhand_same_settings.pdf` (+ `fig2b_…_ratios.pdf`) | GRB 260226A, same 9 Bayesian-block windows and settings as the analysis done by hand: TS within 0.4% (last window 3%), flux within 2%, photon index identical [runs/GRB260226A]. |
| `fig3_260226A_agent_vs_Banerjee2026.pdf` | Banerjee et al. 2026 (arXiv:2607.26129) Table S1, their 14 bins, 0.1–1 GeV: median flux ratio 1.06, every index within 0.4σ, TS 11% lower (background convention) [runs/v1/Banerjee_bins]. |
| `fig4_260226A_lightcurve_automatic.pdf` | Automatic run from T0, position and data: 687 photons with P > 0.9 from 5 parent windows → 24 bins of ≥ 10, all detected; every bin prefers a power law [runs/v1/GRB260226A_auto]. |
| `fig5_260226A_decay_T0scan.pdf` | Decay with T0 = GBM trigger: broken power law, α1 = 6.8 ± 0.5, t_b = 34.8 ± 1.3 s, α2 = 1.54 ± 0.06 (ΔAIC = 244). α1 depends on T0 (9.2 → 1.7 over a −11…+20 s shift) and on the binning; α2 is robust (1.25–1.8). |
| `fig6_260226A_photons.pdf` | Onset 15.8 s after the GBM trigger (133 MeV photon); highest-energy photon with P > 0.9: 1.10 GeV at 433 s; LAT T05 = 23.1 s, T95 ≥ 619 s; position 0.085° from GCN 43850 (r90 = 0.13°, stat). |
| `fig7_261029A_agent_vs_record.pdf` | GRB 261029A vs an independent analysis: median flux ratio 1.002, TS within 0.1% (direct FT2 exposure) [runs/v1/GRB261029A_lc]. |
| `fig8_261029A_from_T0_and_position.pdf` | GRB 261029A from T0 + position only: 10 bins (≥ 3 photons with P > 0.9), onset 6.2 s, 2.55 GeV photon at 43.7 s, decay α = 4.0 ± 1.0 [runs/v1/GRB261029A_auto]. |
| `fig9_exposure_30s_vs_1s.pdf` | Finding: windows shorter than one 30-s spacecraft-file row get their exposure wrong by up to 27% with either method; 1-s pointing data fix it (< 1%) [runs/exposure_test]. |

Other talking points (numbers checked):
- Defaults from the literature: 71 LAT GRB papers extracted with verbatim quotes; most leave settings unstated
  (detection threshold 49/71, background treatment 38/71); the 2nd LAT GRB catalog is the de facto reference.
- First catalog benchmark: GRB 180720B in the catalog's own windows — flux 0.97–0.99, index within 0.11σ,
  onset 11.746 s vs catalog tl0 = 11.75 s; TS depends on how the isotropic background is constrained.
- Limits: LAT-only (the Banerjee MeV afterglow needs GBM + LLE); statistical localization radii only.

## Terminal demo
`terminal_run_GRB260226A.script` is a real recording of `bin/agenticlat run` on GRB 260226A (9 windows, a few minutes with the 1-s pointing file).
Replay in any macOS terminal, with the original timing:

    script -p talk/terminal_run_GRB260226A.script

or without delays: `script -p -d talk/terminal_run_GRB260226A.script`. For a video, screen-record the replay
(QuickTime → New Screen Recording).

Recorded run result [runs/talk_demo]: 9/9 windows detected; vs the analysis by hand median TS ratio 0.99, median flux
ratio 1.01 (the short windows differ by the exposure correction of fig9); decay with T0 = GBM trigger: α1 = 9.7 ± 0.8,
t_b = 31 s, α2 = 1.60 ± 0.06; a cutoff is mildly preferred in the two brightest windows (TS_curv 4.2 and 6.7).
