# LATENT: proposed cut to a 12–15-page main text (PROPOSAL, awaiting PI approval)

Rule (PI, via the planning terminal, 5 Dec): the paper holds what stays true tomorrow; anything that will change lives
in the repository. Target: about 9,500 words of main text (NuSrcAgent: 12-page main text, appendices A–G, usage in the
repository). Nothing below is applied yet. The cuts will be made on top of v10 (new figures and captions, in progress).

Measured on v9 (prose words, tables and figures excluded; tables add about 1,800): main text 12,450; appendices 930.

| # | Section (v9) | v9 words | Proposal | Moves to | Target |
|---|---|---:|---|---|---:|
| 1 | Introduction | 805 | Tighten. Keep the problem, the three layers in one paragraph, the related work, the contributions list | – | 600 |
| 2 | Analysis contract | 853 (+ Table 1) | Keep: it is the physics. Shorten the background paragraph to the gtburst rule, the catalogue context and the second TS | – | 750 |
| 3 | Agent design | 1,218 | Rewrite as a user journey (before / during / after the analysis), Fig. 1 kept. Keep layers, division of responsibility, Provenance with refusals. The Stop hook moves to Sect. 4. The extensions how-to goes to the repository (one sentence stays) | repo: extensions guide, quickstart detail | 850 |
| 4 | Agent reliability | 408 | Keep; absorbs the Stop hook paragraph | – | 450 |
| 5 | Methods | 2,036 | Keep binning, spectral preference, timing, soft screen and detection claim in short form. Flux-decay maths (profile objective, grid, tails, intervals) to an appendix | appendix A | 1,300 |
| 6 | Examples | 1,832 (+ table) | Reorder (presentation change 2): **6.1 benchmark**, GRB 260226A in the bins of Banerjee et al. (fluxes, indices and the decay shape agree with the published LAT table); **6.2 discovery**, the same burst's sustained soft spectrum found automatically, and its decay; **6.3 rapid response**, GRB 261029A (7.3 min, two episodes, limb cut). The example report goes to the repository (one sentence stays) | repo: full per-burst reports | 1,250 |
| 7 | Validation | 3,524 (+ 4 tables) | Each question with a short answer (presentation change 3): matched settings (GRB 261029A, 0.6%); catalogue check of ten bursts (halved: medians, ranges, timing differences, one table); agent pilot (development pilot, its limits). The convergence test and the spacecraft-cadence (exposure) test go to the supplement, a sentence each stays | supplement: convergence, cadence/exposure test, full experiments table | 2,300 |
| 8 | Flux evolution | 305 (+ Table 7) | Shorten to the pilot table and two sentences; the population version is paper 2 | – | 300 |
| 9 | Limitations and future work | 957 | Keep the limitations (one paragraph per type). Future work becomes three lines; the full roadmap goes to the repository | repo: roadmap | 450 |
| 10 | Conclusions, software, AI statement | 517 | Keep | – | 500 |
| | **Main text** | **12,455** | | | **≈ 8,750** (+ tables ≈ 1,200) |

Appendices (stay in the paper, fixed content): A, likelihood, exposure and upper limits, plus the flux-decay maths moved
from Sect. 5 (≈ 1,200 words); B, defaults and their basis (Table 9; see the note below); C, the literature audit in brief
(185 words).

Supplement (fixed but detailed): the literature audit in full, the convergence test, the spacecraft-cadence test, the
full experiments table, the rubric as run, the test-case settings (moved from App. D), the photons figure, the session
trace and the defects table (see the note below).

Repository (changes over time): installation and usage (README, docs/quickstart.md, install.sh: exist), the skill files
(exist), the defaults list (README "Defaults" section: exists), the extensions guide (extensions/README.md: exists), the
code-version and host table (new docs/versions.md), the full per-burst reports (new docs/reports/), the roadmap (new
docs/ROADMAP.md).

## One tension to decide
The repository is not public yet (code on request; public release later). Material moved there disappears for arXiv
readers until the release. Proposal: move only what changes over time to the repository (installation, usage, defaults
list, extensions guide, versions, roadmap, reports), and keep fixed historical records in the supplement (the defects
log and the example session are records of what happened, not instructions that will change).

## Estimated pages
About 8,750 words of prose plus about 1,200 of tables, six figures (Fig. 1 and the decay and Banerjee figures double
column) and the abstract: about 13–14 pages of main text, then appendices A–C (about 2 pages) and references.

## What stays whatever is cut (review-driven qualifications)
Preference not detection, with no calibrated p-value and the nominal ΔAIC = 2.1 below Banerjee et al.'s ΔAIC > 4;
conditional decay intervals; the T0-scan range is not an error; the development pilot (one pass per host, AI-scored,
no human scoring); exposure differences relative to a 1-s reference; the TS offset as sensitivity to the background
treatment (0.81 → 1.03); the timing differences against the catalogue; the GRB 261029A timed boundary and limb cut;
the localization check (25 of 28); AICc as an indicative check; the partial GRB 090510 run stated.
