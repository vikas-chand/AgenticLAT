# Code versions and hosts behind the paper

| Experiment | Code | Hosts / environment | Records |
| --- | --- | --- | --- |
| Paper runs (GRB 260226A, an unpublished burst, Banerjee bins, GRB 180720B, GRB 190114C) | engine commit ef404e1 | Fermitools 2.2.0, Python 3.9.20, NumPy 1.26.4, SciPy 1.13.1, Astropy 6.0.1, Matplotlib 3.9.2 (macOS) | `runs/v8/` (referee package), `docs/reports/` |
| Ten-burst catalogue comparison | engine commit ef404e1 | as above; weekly 1-s spacecraft files from HEASARC | `runs/pilot_v8/`, `docs/reports/` |
| Reproducibility check (GRB 260226A automatic run) | commits 1be86e0 and ef404e1 | as above | identical results to the last digit |
| Agent behaviour pilot (p3) | commit f311066 | Claude Code (claude-opus-5-5); Codex (gpt-6-astra, reasoning high); one headless session per case | `bench_agent/RESULTS_p3.md` |
| Curvature simulations (development rounds 1–2) | see `notes/HPC_JOBS.md` | gtobssim on a computing cluster | simulation records in the referee package |
| Unit tests | current commit | no Fermitools needed | `PYTHONPATH=src python -m unittest discover -s tests` (201 tests) |

Later engine changes are listed in the git history; the paper describes the tagged version (`AGENT_VERSION.txt`).

## Detailed history

This table lists the experiments of the LATENT paper (draft v13, 5 Dec 2026), the code they ran and what they
evaluated. It was the full experiments table of the paper's former supplement (its condensed form was Table 3 of draft
v10) and moved here on 5 Dec 2026, when the paper was set up for ApJ, which publishes no separate supplement. The table
above keeps the code versions and hosts current. Paper section numbers are those of draft v13. One burst of the paper
runs is unpublished and is not named here.

| Experiment | Code (commit, date) | Agent host and model | Status |
| --- | --- | --- | --- |
| Paper runs (v8): the runs of Sects. 4 and 5 of the paper, the matched run of an unpublished burst on the 30-s file and its limb-mode check | ef404e1, 5 Dec | none (scripted runs of the launcher) | complete and verified, except the run of the unpublished burst on the earlier windows with 1-s pointing (stopped: window without exposure); the v6 runs (1167cde, 4 Dec) gave the same GRB 260226A results |
| Matched rerun of the GRB 260226A analysis by hand; background variants of the bins of Banerjee et al. (2026) | code of 26 Nov (committed as 9bbda5b) | none | products pass `verify`; runs predate the run-status record |
| Exposure experiment | code of 26 Nov (committed as 0741c24) | none | four configurations, one burst |
| Curvature simulations, rounds 1–2 | engine unchanged since 586c1d4 | none | development runs only (background from three events) |
| Unit tests | fc25ae5; 23e4c6a | none | 173 and 199 tests, all pass |
| Tool layer of the agent pilot (16 cases) | engine of f311066, 3 Dec | none | 16 of 16 as expected |
| Agent pilot p3 (paper, Sect. 3) | f311066, 3 Dec | Claude Code 2.1.332 with claude-opus-5-5; Codex CLI with gpt-6-astra, reasoning high | one session per case; developer and blind scoring |
| Stop hook for Claude Code; for Codex | 059eb27 and d544201, 4 Dec; 23e4c6a, 5 Dec | — | not tested in any pass |
| Extensions | 7c664fd, 5 Dec | — | not tested in any pass |
| Repaired benchmark harness | 4741812, 4 Dec | — | pass p4 not run |
| Catalogue pilot: 10 bursts, catalogue windows and automatic runs (paper, Sect. 5.2) | ef404e1, 5 Dec (first pilot: ef8221f, 18 of 20 complete) | none (scripted runs) | 19 of 20 complete and verified; one partial |
| Report script (paper, Sects. 2.3 and 4) | a193176, 5 Dec | none | one report made (GRB 260226A, v7 run); later the 28 reports of `docs/reports/` |
| Read-only checks: profile convergence (GRB 260226A), AICc, localization consistency, decay in the bins of Banerjee et al. (2026) | scripts e764b50, ecc5fd2, b4109dc, 5 Dec | — | paper, Sects. 2.2, 4.1 and 6 and Appendix A; 25 of 28 radii consistent |

Notes. The Codex CLI version is not recorded in the pilot files. The pilot sessions ran headless. Claude Code loaded
only the project's settings file (its user-level instruction file still loaded) and ran with deletions, network
commands and installs denied; Codex ran in a workspace sandbox with the network off. Neither host had a Stop hook at
f311066.

Sources (the paper's source record for this table; the files of the unpublished burst are not named):

```text
runs/v8/COMMIT.txt (ef404e1); runs/v8/STATUS.txt; the limb-mode log of the unpublished burst in runs/v8/;
runs/v6/COMMIT.txt (1167cde); runs/v6/STATUS.txt; runs/GRB260226A/summary.json, runs/Banerjee2026_GRB260226A*/
summary.json (made 2026-11-26T22:10-22:21Z; verify: bound, run_status None); git log (9bbda5b 2026-11-26 16:13 -0600;
0741c24 22:07 -0600); runs/exposure_test/*/summary.json (made 2026-11-27T04:00-04:07Z); notes/CURVATURE_SIMS_plan.md
("src/ unchanged since 586c1d4"); notes/REVIEW3_round3_adjudication.md (173 tests at fc25ae5); unit tests run on
5 Dec at 23e4c6a: "Ran 199 tests ... OK"; bench_agent/results/p2/tool/tool_summary.json (made between 4873d63 and
f311066; f311066 changes bench_agent only); bench_agent/RESULTS_p3.md; bench_agent/results/p3/claude/*/transcript.jsonl
(claude_code_version 2.1.332 in all); bench_agent/results/p3/*/F03/meta.json (commands: --setting-sources project,
disallowed rm/curl/wget/pip/conda; codex exec --sandbox workspace-write, network_access=false); git log (059eb27,
d544201, 23e4c6a, 7c664fd, 4741812; 1be86e0: profile upper limits, masked comparison medians, weekly 1-s requests for
an unpublished burst, GBM-trigger decay origin for the by-hand request); bench_agent/README.md (p4 not run);
runs/pilot/COMMIT.txt (ef8221f); runs/pilot/STATUS.txt (20 runs: bn140323433_auto run exit 1; bn090510016_auto
verify exit 1, run partial with parent P07 failed; the other 18 run and verify exit 0); git log a193176
(scripts/report_card.py); runs/report_cards/GRB260226A_auto.pdf; runs/v7/COMMIT.txt (1be86e0), runs/v7/STATUS.txt;
runs/v8/COMMIT.txt and runs/pilot_v8/COMMIT.txt (ef404e1); runs/pilot_v8/STATUS.txt (20 run exit 0; 19 verify exit 0);
git log e764b50, ecc5fd2, b4109dc; runs/pilot_v8/aicc_check.txt; runs/pilot_v8/localization_consistency.json
(v11: 25 of 28 consistent, from the condensed table of v10, now removed from the main paper); docs/reports/README.md (28
reports, engine ef404e1)
```
