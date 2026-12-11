# The LATENT event report

`bin/agenticlat assemble-report --out <run>` turns one finished, verified run into a report that presents every
product the run made for the burst, in the order of the pipeline. It is the document a reader opens to see what
LATENT did: the request and data check, navigation and good time, event selection and the field, windows and binning,
the light curve with every window, photons with onset and duration, the position, the flux decay with every model,
the spectral models, the soft-spectrum screen, the issues, and the provenance of every file.

## It presents; it does not recompute
The report reads the run folder and writes only into its `assembled_report/` subfolder; `bin/agenticlat verify` gives
the same result before and after. No fit, scan or estimate is run again. A number from a file may be formatted
(rounded for display); a new analysis number may not be derived. The record behind the report,
`LATENT_report_<event>.json`, gives the file and key of every value.

One exception, labelled in the report: the run stores its good-time intervals but no pointing history, so the code
reads the run's own FT2 file (path and SHA-256 from `check_data.json`) and draws the boresight and zenith angles of
the burst, the zenith limit with the ROI cut, SAA rows and the spacecraft track, purely for presentation. The
intervals it recomputes are shown beside the run's own, which remain the analysis result.

The structure is fixed and rendered by code (`src/latent_report/render.py`): figures at full width with full
captions, booktabs tables with units in the headers and aligned decimals, a contents page, page numbers, and a closing
page that lists what each section presents. The coding agent writes only short prose slots, each with a stated
intent, and a lint refuses a slot with a number that is not in that part's data.

Paths are printed relative to the repository, or with the home folder written as `~`; no local absolute path
reaches the PDF.

## Verification and signature
The report is released only after an independent stamp by a different AI platform from the one that wrote it.
`--stage stamp` fills the brief `skills/latent-report/BRIEF_STAMP.md` and runs Codex non-interactively in a sandbox
confined to `assembled_report/stamp/round<N>/`, with the network off. Codex lists every claim of the report (every
number, table cell, caption value, hash and interpretive sentence, C001...), re-derives each one with its own code
from the run's files and the FT2, using a different primitive from the report's and never importing its code, and
gives each a verdict: PASS, PASS-WITH-NOTE or FAIL (unverifiable counts as FAIL). It writes `stamp.json` and
`STAMP.md`. Every call is recorded under `assembled_report/verification/` (prompt, output, command, model, version).

When Codex cannot be called, `--stage stamp --verifier gemini` sends the same brief to Gemini through AGy; a Claude model
served by AGy is refused, because Claude produced the report. `--stage stamp --verifier external` writes one upload package for a verifier on the
web (ChatGPT with its Python tool): the stamped files, the run's products and inputs with a manifest of package paths
and sha256 (files over 100 MB are left out and listed with the claims they affect), the code files the provenance
table hashes, and the brief `skills/latent-report/BRIEF_STAMP_external.md`. The user uploads it with a one-line
instruction and brings back `stamp_round<N>.zip`; `--stage import-stamp --round <N> --from <zip>` unpacks only the
expected files (stamp, notes, coverage, the verifier's scripts) and records the zip's sha256 and the stamper. The run's
files are packed byte for byte, so the package carries the local paths those files record.

`--stage validate` checks the stamp's form and binding, never its verdicts: complete claims, consistent counts,
STAMPED only with 0 FAIL, the SHA-256 of every stamped file equal to the file now, every text location and excerpt
exact, every content line of the text covered by a claim, no producer code imported, no file outside the round
folder changed.

`--stage release` signs and releases only a valid stamp with 0 FAIL. The signature receipt
`LATENT_report_<event>.verify.json` binds the SHA-256 of the stamped text, record and draft and of `stamp.json`; the
producer is excluded and must be on another AI platform, and any later edit makes the state BROKEN. The release text
differs from the stamped text only in four lines: the stamp line of the front-page status box ("codex re-derived all
N claims in this report with its own code (P PASS, W PASS-WITH-NOTE, 0 FAIL); see Provenance"), the stamp statement in
the issues section, the stamp paragraph in the provenance section and the per-section stamp table on the closing page.

A stamp with any FAIL is never signed over: LATENT runs have no human gates. The report stays unstamped
(`LATENT_report_<event>_UNSTAMPED.pdf`), its FAIL items appear in the issues section for the PI, and the producer
fixes the cause and asks for a new round. When the verifier platform is unavailable (exit code 3), the report stays an
unstamped draft; it is never stamped by the producer's platform.

The front page also carries the GenAI statement ("This report was generated by LATENT, an AI agent for Fermi-LAT
transient analysis engineered by Vikas Chand") and the status: an unofficial report, with the run status and the `verify` result at report time.

## Stages and exit codes
| Stage | What it does |
| --- | --- |
| `build` | refuses a run that does not verify; writes the data record, the presentation figures and the prose scaffold |
| `render` | lints the prose; writes the machine record, the unstamped text and the draft PDF |
| `stamp` | sends the brief to Codex and records the call; with `--verifier external`, writes the upload package |
| `import-stamp` | unpacks the stamp an external verifier returned (`--round N --from ZIP`) |
| `validate` | checks the stamp record |
| `release` | signs and compiles the release PDF (0 FAIL), or the UNSTAMPED PDF with the FAIL items |

`--stage all` (the default) runs them in order and stops where one cannot go on. Exit codes: 0 done, 1 failed,
2 refused, 3 verifier unavailable, 4 waiting for the prose slots, 5 waiting for the external stamp. The method is in `skills/latent-report/SKILL.md`.
