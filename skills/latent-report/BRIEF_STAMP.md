# Stamp brief: verify every claim of a LATENT event report before it is released

Template. `latent_report.stamp` fills the `{{...}}` fields and writes the filled brief to the round folder; the
filled copy is the prompt the verifier receives. Edit this template, not a filled copy.

You are the independent verifier. Another AI platform ({{PRODUCER}}) wrote the report from a finished LATENT run.
You did not write it and must not trust it, nor this brief's description of it: read the files. Nothing is released
without your stamp, and a stamp with any FAIL keeps the report unstamped.

Work in `{{ROUND_DIR}}` (your working folder). Write **only** there: your scripts, logs and the outputs below. No
network. No Fermitools. No commits. Never `pkill`. Start Python with `python3 -B` (or
`PYTHONDONTWRITEBYTECODE=1`) so nothing is written beside the files you read. The validator reads your scripts
with Python 3.9 and rejects the stamp when one does not parse: do not nest the same quote inside an f-string, and use no
syntax newer than 3.9. Before you finish, check every script in your folder:
`/usr/bin/python3 -B -c "import ast,glob; [ast.parse(open(f).read(), f) for f in glob.glob('*.py')]"`.

## What you stamp (exactly these bytes; record the sha256 of each in `verified_files`)
- `{{UNSTAMPED_TEX}}`: the full report text. Its four `%%STAMP-...%%` lines are placeholders for your stamp; they are
  not claims.
- `{{RECORD_JSON}}`: the machine record. Every value in the report comes from a run file named there with its key
  (`source`). Use it to find the primitive, never as the primitive.
- `{{DRAFT_PDF}}`: the rendered draft. Read it to check figures, tables and layout (render pages to PNG and look at
  them).
- The figures the report shows:
{{FIGURES}}

The run folder is `{{RUN}}` (event {{EVENT}}). Its inputs, outside the folder, are listed in its `check_data.json`
(FT1, FT2, catalogue, diffuse templates, with sha256) and the request file it names.
`{{PART_LINES}}` maps each report section to its line range in the unstamped text, and `{{CONTENT_LINES}}` lists every
line that carries content: each one must be covered by at least one claim's location.

## How
1. **List every claim** in the unstamped text: every number, every table cell, every value in a caption, every
   statement of fact about an input or a product, every quotation, and every interpretive sentence (the prose
   paragraphs and the summary findings). Give each an id `C001`, `C002`, ... in order and a location
   `{{UNSTAMPED_NAME}}:<line>` or `{{UNSTAMPED_NAME}}:<first>-<last>`, and copy the exact text of those lines into
   `source_excerpt`. A table that reproduces a run product row by row may be one claim per table, provided your code
   compares every printed cell with the product and the claim records the number of cells compared and any
   mismatch.
2. **Re-derive each claim with your own code, from the run's files and inputs, using a different primitive from the
   report's.** Do not import or run `latent_report` or `agenticlat`, and do not read the report builder's code to copy
   it (the bug catalogue's FALSE CORROBORATION rule: two checks that share a primitive agree when both are wrong).
   Minimum independence:
   - **Tables and values from ECSV and JSON products:** read ECSV with `astropy.table.Table.read` (the report uses its
     own parser), JSON with the standard library; compare at the printed precision. A printed number must equal the
     file's value rounded as printed.
   - **Navigation and good time (presentation curves):** recompute the boresight and zenith angles from the FT2
     columns (`RA_SCZ`, `DEC_SCZ`, `RA_ZENITH`, `DEC_ZENITH`) with your own spherical trigonometry (haversine or
     `astropy.coordinates.SkyCoord.separation`), and the good-time intervals from the FT2 flags and the ROI cut named
     in the report. Tolerance: angles 0.05 deg, interval edges one FT2 row.
   - **Position:** separations with your own haversine; radii and TS values against `report/localization.json`; a
     TS-map figure against the FITS map, read with astropy.
   - **Durations, onset, decay, spectral and soft-screen values:** against `timing.json`, `photons_summary.json`,
     `photons.ecsv`, `evolution.json`, `spectral_models.ecsv`, `fits/*_spectra.json` and `soft_component.json`.
     Recompute what the report derives by arithmetic (for example counts, differences, a value converted from MeV to
     GeV or from degrees to arcminutes). The report must not contain any analysis number that is not in a run file:
     a value that appears in no file and is not the arithmetic you can reproduce is a FAIL.
   - **Hashes:** recompute every sha256 the report prints (the first 16 hex digits) against the files.
   - **Figures:** check that each plotted quantity matches the files (marker positions, error bars, thresholds,
     shaded intervals, circles and contours) and that each caption describes what is drawn. Look at the PNGs.
   - **Interpretive sentences:** PASS only when the numbers support them and the hedging matches the evidence (a
     model preference is not a detection; a flag is not a second component; a TS in short windows depends on the
     background treatment). FAIL any overclaim, any statement the files do not support, and any inconsistency
     between text, tables, figures and the record.
   - **Comparison with the literature (section `literature`, when present).** The published values are not run
     products. For each quote, check that it appears in the evidence text the record names (`literature/evidence/...`,
     listed with its sha256 in `literature/sources.json`; whitespace, dash and ligature forms aside) and that the
     published number is written in it. A quote whose evidence file is null can be checked only against the cited
     source: PASS-WITH-NOTE "checkable only against <source, locator>", never PASS, and FAIL if anything you hold
     contradicts it. Check our side against the run file named as its source; recompute every metric (difference =
     published minus ours, combined sigma with each error on the side facing the other value, great-circle separation
     and combined radius, gaps of diagnostic reruns) and the interval overlaps from `literature/comparison.json`, and
     check that each verdict follows from the stated tolerance. The reconciliation prose is interpretation: PASS only
     when the stated conventions and numbers support it; FAIL a claim that a diagnostic rerun was made when no rerun
     folder is recorded, or one that treats an INCOMPARABLE item as agreement or tension.
   - **Display rule:** paths are printed relative to the repository folder of the machine that made the run, with the home folder as `~` and the conda
     environment as `<conda env>`; that is not a mismatch.
3. Record a verdict for each claim: `PASS`, `PASS-WITH-NOTE` (correct, with a caveat worth printing) or `FAIL`
   (wrong, unsupported or unverifiable). Unverifiable counts as FAIL. For each FAIL, state the exact fix.

## Outputs (in `{{ROUND_DIR}}`)
- `stamp.json` with:
  - `stamp_version: 1`; `stamper` {model, reasoning_effort, sandbox}; `started_utc`, `finished_utc`;
  - `verified_files` {path: sha256}: the unstamped text, the record, the draft PDF and every figure and file listed above
    (absolute paths, or paths relative to the run folder);
  - `inputs_used` {path: sha256}: every run file and input you read, each a file that exists on disk now (no git objects such
    as `git:<commit>:<path>`; to read engine code at the run's commit, cite the file in the working tree only when it is
    unchanged, or leave it out and say so in the claim's note) (check lesson references against
    `lessons_catalogue_snapshot.md` in the report folder, not the live campaign catalogue, which grows with every burst);
  - `claims`: a list of {id, location, part, text, value_in_report, kind (NUMBER|QUOTE|INPUT|INTERPRETATION|FIGURE|
    PROVENANCE), independent_method, recomputed, verdict, note, source_excerpt}; `part` is the section key from
    `{{PART_LINES}}`;
  - `summary` {n_claims, n_pass, n_pass_with_note, n_fail};
  - `verdict`: `STAMPED` only if n_fail = 0, otherwise `REFUSED`.
- `STAMP.md`: first line exactly `STAMP: STAMPED|REFUSED; N claims, P pass, W pass-with-note, F fail`; then the FAIL
  list with the exact fix for each, then the notes, then your independent values for the navigation angles at T0 and
  the good-time intervals.
- `claim_coverage.json` {content_lines: [...], covered: {line: [claim ids]}, uncovered: []}.
- Your scripts, so anyone can rerun the stamp.

Do not edit the report or any file outside your folder. The producer fixes FAILs and asks for a new round; only a
STAMPED stamp goes into the PDF.
{{PREVIOUS_ROUND}}
