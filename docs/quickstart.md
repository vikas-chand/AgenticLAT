# Terminal examples

These commands run LATENT without an AI assistant, from the repository root, after `bash install.sh` reports that
LATENT is ready. A line ending in `\` continues on the next line; copy the whole command. `bin/agenticlat`
activates the conda environment (`threeML` unless `AGENTICLAT_ENV` names another) and sets the Fermitools variables,
so no `conda activate` is needed.

Every run analyses one event and writes into its own output folder. Exit codes: 0 done (then read `run_status` in
`summary.json`: `complete` or `partial`), 1 failed, 2 refused (the request must change). A finished run is never
overwritten; choose a new `--out` folder for every run.

## 0. Check the installation

```bash
bash install.sh --check
```

This verifies conda, the environment, the unit tests and the launcher, lists which input files of the examples are
on disk, and changes nothing.

## 1. Input files

The repository ships requests, not data: `data/` and `runs/` are git-ignored. Paths in a request are relative to
the request's own folder.

| Request | Input files it names |
| --- | --- |
| `examples/GRB260226A/request_auto.json` | `data/GRB260226A/`: LAT event file (FT1) `gll_ft1_tr_bn260226443_v00.fit`, spacecraft file (FT2, 30-s rows) `gll_ft2_tr_bn260226443_v00.fit`, 1-s pointing file `gll_pt_bn260226443_v00.fit`; `data/catalogs/gll_psc_v32.xml` |
| `examples/GRB130427A/request_auto.json` | `data/sample/bn130427324/`: an event file from the LAT data server and a 1-s spacecraft file cut from the HEASARC weekly files (`scripts/fetch_lat_data.py --catalog data/catalog/fermilgrb.csv --weekly-1s bn130427324`); `data/catalogs/gll_psc_v32.xml` |
| `examples/Banerjee2026_GRB260226A/request.json` | the GRB 260226A files above; the published table `reference.ecsv` ships with the request |

Place the files, or symbolic links to them, at these paths. With other files, copy the request to a new folder
and edit its paths: a changed request has a new SHA256 and needs a new output folder. `gll_psc_v32.xml` is the
4FGL-DR4 source catalogue in XML format (12.7 MB). The sources of all files are listed in
[data attribution](data_attribution.md). `run` reads local files only and downloads nothing.

## 2. GRB 260226A: automatic analysis

```bash
bin/agenticlat run \
  --request examples/GRB260226A/request_auto.json \
  --out runs/GRB260226A_auto \
  --jobs 4
```

No windows are given: the engine fits the span 0–2500 s, forms bins from photons with source probability above
0.9, fits every bin, compares spectral models, collects photon probabilities, fits the flux decay, estimates onset,
duration and position, and screens for a sustained soft spectrum. Preparation takes about a minute and each window
fit about 35 s; `--jobs` runs window fits in parallel.

Read the result from `summary.json`:

```bash
python3 -c "import json; s = json.load(open('runs/GRB260226A_auto/summary.json')); \
print(s['run_status']); print(json.dumps(s['headline']['lat_detection'], indent=1))"
```

The light curve is `runs/GRB260226A_auto/report/lightcurve.ecsv` and its figure `report/figA_lightcurve.png`; the
README lists every product.

## 3. GRB 130427A: from the trigger time and position

```bash
bin/agenticlat run \
  --request examples/GRB130427A/request_auto.json \
  --out runs/GRB130427A_auto \
  --jobs 6
```

The request names only the trigger time and position of the LAT GRB catalogue (FERMILGRB), the event file, the 1-s
spacecraft file and the span of the event file (0–42 ks), with no windows. The LAT data server names the event file
per query: set `ft1` to the name you receive.

## 4. Comparison with a published light curve

```bash
bin/agenticlat run \
  --request examples/Banerjee2026_GRB260226A/request.json \
  --out runs/Banerjee_bins \
  --jobs 4
```

The request uses the 14 bins, the energy band (0.1–1 GeV), the event class and the detection threshold of Table S1
of Banerjee et al. (2026, [arXiv:2607.26129](https://arxiv.org/abs/2607.26129)). The window-by-window comparison is
in `runs/Banerjee_bins/report/comparison.ecsv` and `report/fig_agent_vs_reference.png`, and its medians in
`summary.json` under `comparison`. `examples/GRB260226A/request.json` (nine Bayesian-block windows) compares with an
earlier analysis in the same way.

## 5. Verify a run

```bash
bin/agenticlat verify --out runs/GRB260226A_auto
```

`verify` re-hashes every product listed in `summary.json` and prints the numbers of bound, drifted and missing
products and the run status. Quote numbers from a run only when it reports no drifted or missing product and the
run is complete (or say that it is partial and which steps failed).

## 6. A short report

```bash
python3 scripts/report_card.py runs/GRB260226A_auto --out runs/report_cards/GRB260226A_auto.html --pdf
```

Any Python 3.9 or newer works; the script reads the run folder without writing into it. It writes a self-contained
HTML page with the key numbers from `summary.json`, the figures, the grouped warnings and a `verify` stamp. With
`--pdf` it also prints a PDF through headless Google Chrome, found at its standard macOS location; elsewhere only
the HTML is written.

## 7. One step at a time

`run` chains the steps; each one can also run alone with the same request and output folder:

```bash
bin/agenticlat check-data --request examples/GRB260226A/request_auto.json --out runs/GRB260226A_steps
python3 -c "import json; d = json.load(open('runs/GRB260226A_steps/check_data.json')); print(d['status']); \
[print(f) for f in d['findings'] if f['level'] != 'ok']"
bin/agenticlat prepare    --request examples/GRB260226A/request_auto.json --out runs/GRB260226A_steps
```

`prepare` refuses unless the data check passed for this exact request. The order and the flags of every step are in
the README (Steps); the skill gives a check after each one.

## 8. Benchmark against the LAT GRB catalogue

```bash
bin/agenticlat catalog-requests --catalog data/catalog/fermilgrb.csv --data-root data/sample \
  --catalog-xml data/catalogs/gll_psc_v32.xml --out runs/bench/requests --bn bn180720598
bin/agenticlat batch runs/bench/requests/*.json --out-root runs/bench --jobs 4
bin/agenticlat catalog-compare --runs runs/bench --catalog data/catalog/fermilgrb.csv --out runs/bench/compare
```

`fermilgrb.csv` is a CSV export of the HEASARC table FERMILGRB (second LAT GRB catalogue). `--data-root` holds one
folder per trigger (`bnYYMMDDFFF`) with its event and spacecraft files. `catalog-requests` writes two requests per
burst: the catalogue's own windows with the catalogue values as the reference, and an automatic request. `batch`
skips runs that are complete and verified; `catalog-compare` tabulates agent against catalogue.

`scripts/fetch_lat_data.py` fills such folders from the FSSC LAT data server and the HEASARC archive. It downloads
data: per catalogue burst, the event and spacecraft files took 1.3 MB in the median (up to 9.7 MB) and the optional
1-s spacecraft cut (`--weekly-1s`) 1.5 MB in the median (up to 9.8 MB), over about 160 bursts. An agent runs it only
after the user agrees.
