# Data attribution

LATENT analyses public *Fermi* data and ships none: `data/` is git-ignored, and `bin/agenticlat run` reads local
files only. The table names where each input comes from. These are the original sources of the data, so that credit
for the *Fermi* observations stays distinct from credit for this software.

| Input | Source | Where |
| --- | --- | --- |
| LAT event files (FT1) and spacecraft files with 30-s rows (FT2) | *Fermi* Science Support Center (FSSC), LAT data server | <https://fermi.gsfc.nasa.gov/cgi-bin/ssc/LAT/LATDataQuery.cgi> |
| Weekly spacecraft files with 1-s rows | HEASARC *Fermi* archive | <https://heasarc.gsfc.nasa.gov/FTP/fermi/data/lat/weekly/1s_spacecraft/> |
| 1-s pointing files of LAT trigger data (`gll_pt_bn…`), where they exist | HEASARC *Fermi* archive, LAT trigger folders | <https://heasarc.gsfc.nasa.gov/FTP/fermi/data/lat/triggers/> |
| 4FGL-DR4 source catalogue in XML format (`gll_psc_v32.xml`, 12.7 MB) | FSSC, LAT 14-year Source Catalog | <https://fermi.gsfc.nasa.gov/ssc/data/access/lat/14yr_catalog/> |
| Galactic interstellar emission model (`gll_iem_v07.fits`) and isotropic templates | FSSC; included in the Fermitools installation (`fermitools-data`) | <https://fermi.gsfc.nasa.gov/ssc/data/access/lat/BackgroundModels.html> |
| Second LAT GRB catalogue table, for the catalogue benchmark | HEASARC table FERMILGRB | <https://heasarc.gsfc.nasa.gov/W3Browse/fermi/fermilgrb.html> |
| Published light curves in `examples/*/reference.ecsv` | the publication named in each table's metadata | e.g. Banerjee et al. (2026), [arXiv:2607.26129](https://arxiv.org/abs/2607.26129), Table S1 |

The FSSC data policy page (<https://fermi.gsfc.nasa.gov/ssc/data/policy/>, read on 5 December 2026) states: "Since
the beginning of the second year of operations, all LAT science data has been released as early as possible,
typically within a day or two of acquisition."

On the diffuse templates, the FSSC background-models page
(<https://fermi.gsfc.nasa.gov/ssc/data/access/lat/BackgroundModels.html>) states that "the files for the most recent
data release are included in the Fermitools installation (in the $FERMI_DIR/refdata/fermi/galdiffuse/ directory)".
`install.sh` checks that the Galactic template is there.

## Downloads

`install.sh` downloads no data. The coding agent never downloads data without the user's OK and names the file, the
source and the size first (`AGENTS.md`). `scripts/fetch_lat_data.py` retrieves, for bursts of the LAT GRB
catalogue, the event and spacecraft files from the LAT data server, the 1-s pointing file from the HEASARC trigger
folder and, with `--weekly-1s`, the 1-s rows from the HEASARC weekly files. It records the query, the file sizes and
their SHA-256 checksums in `FETCH.json` beside the files.

## Acknowledgement

LATENT does not prescribe acknowledgement wording for the data. The FSSC pages consulted for this file (data policy,
data access, background models, user support, library) give no acknowledgement text; follow the FSSC's guidance
and your journal's. Please cite the LATENT paper (README, Citation) for the software, and the Fermitools
(2019ascl.soft05011F) on which it is built.

LATENT is an independent tool. It is not a product of NASA, the *Fermi* Science Support Center or the *Fermi*-LAT
Collaboration.
