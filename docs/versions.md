# Code versions and hosts behind the paper

| Experiment | Code | Hosts / environment | Records |
| --- | --- | --- | --- |
| Paper runs (GRB 260226A, GRB 261029A, Banerjee bins, GRB 180720B, GRB 190114C) | engine commit ef404e1 | Fermitools 2.2.0, Python 3.9.20, NumPy 1.26.4, SciPy 1.13.1, Astropy 6.0.1, Matplotlib 3.9.2 (macOS) | `runs/v8/` (referee package), `docs/reports/` |
| Ten-burst catalogue comparison | engine commit ef404e1 | as above; weekly 1-s spacecraft files from HEASARC | `runs/pilot_v8/`, `docs/reports/` |
| Reproducibility check (GRB 260226A automatic run) | commits 1be86e0 and ef404e1 | as above | identical results to the last digit |
| Agent behaviour pilot (p3) | commit f311066 | Claude Code (claude-opus-5-5); Codex (gpt-6-astra, reasoning high); one headless session per case | `bench_agent/RESULTS_p3.md` |
| Curvature simulations (development rounds 1–2) | see `notes/HPC_JOBS.md` | gtobssim on a computing cluster | simulation records in the referee package |
| Unit tests | current commit | no Fermitools needed | `PYTHONPATH=src python -m unittest discover -s tests` (201 tests) |

Later engine changes are listed in the git history; the paper describes the tagged version (`AGENT_VERSION.txt`).
