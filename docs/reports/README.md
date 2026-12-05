# Per-run reports

One short report per run behind the paper, made by `scripts/report_card.py` from each run folder: the key numbers read
from `summary.json`, the run's figures, its grouped warnings and the verification stamp (`verify`: SHA-256 of every
product at the time the report was made). Engine commit ef404e1 for all of them. The run folders themselves are in the
referee package (`scripts/make_referee_package.py`).

| Report | Run |
| --- | --- |
| `v8_GRB260226A_auto.pdf` | GRB 260226A, automatic windows |
| `v8_GRB260226A_bb.pdf` | GRB 260226A, by-hand Bayesian-block bins, decay origin at the GBM trigger |
| `v8_Banerjee_bins.pdf` | GRB 260226A in the 14 bins of Banerjee et al. (2026), their band and event class |
| `v8_GRB261029A_auto.pdf` | GRB 261029A from trigger time and position (rapid-response demonstration) |
| `v8_GRB261029A_auto_limb.pdf` | GRB 261029A, limb option (per-photon zenith cut), a check |
| `v8_GRB261029A_lc_matched30s.pdf` | GRB 261029A, earlier analysis's windows and 30-s spacecraft file (matched settings) |
| `v8_bn180720598_catalog.pdf`, `v8_bn190114873_catalog_limb.pdf` | catalogue windows of GRB 180720B and GRB 190114C (limb mode) |
| `pilot_v8_*_catalog.pdf`, `pilot_v8_*_auto.pdf` | the ten-burst comparison with the second LAT GRB catalogue (catalogue windows and automatic windows) |

`pilot_v8_bn090510016_auto.pdf` is stamped NOT VERIFIED because that run is partial: one parent window (316–1000 s)
failed every optimiser, as the paper states. The figures in these reports are the engine's own; the paper's figures are
redrawn from the same products by `paper/scripts/`.
