# Stamp brief (external verifier): verify every claim of a LATENT event report before it is released

Template. `latent_report.stamp` fills the `{{...}}` fields and puts the filled brief in the upload package; the
filled copy is what the verifier reads. Edit this template, not a filled copy.

You are the independent verifier of a report written by another AI platform ({{PRODUCER}}). You did not write it and
must not trust it, nor this brief's description of it: read the files. Nothing is released without your stamp, and a
stamp with any FAIL keeps the report unstamped.

The upload `{{PACKAGE}}` holds everything you need. Unpack it in your sandbox and work there with your own Python
code. No network.

## The package
`package_manifest.json` lists every file with its **package path**, its sha256, its size and its role. Package paths
are run-relative for the files of the run folder (`report/lightcurve.ecsv`, `assembled_report/...`); inputs from
outside the run folder sit under `inputs/` and code files (for hashing only) under `code/`. **Key `verified_files` and
`inputs_used` by these package paths, never by your sandbox paths.**
- What you stamp (exactly these bytes; record the sha256 of each in `verified_files`):
{{STAMPED}}
  The unstamped text has four `%%STAMP-...%%` lines; they are placeholders for your stamp, not claims. The machine
  record names the run file and key behind every value (`source`): use it to find the primitive, never as the
  primitive. Read the draft PDF (render its pages to PNG and look at them) to check figures, tables and layout.
- `part_lines.json` maps each report section to its line range in the unstamped text; `content_lines.json` lists every
  line that carries content, and each one must be covered by at least one claim's location.
- The run's products and inputs: `summary.json`, `check_data.json`, `prepare/`, `fits/`, `report/`, the FT2 the run
  used and the other inputs under `inputs/`; with a comparison part, `literature/` (the frozen record, the sources,
  the comparison and the evidence texts that hold the quotes).
- `code/` holds the producer's code and the engine's code **only so that you can hash them** for the provenance
  table. Do not import, run or read them to copy their method.
{{LEFT_OUT}}

## How
1. **List every claim** in the unstamped text: every number, every table cell, every value in a caption, every
   statement of fact about an input or a product, every quotation, and every interpretive sentence (the prose
   paragraphs and the summary findings). Give each an id `C001`, `C002`, ... in order and a location
   `{{UNSTAMPED_NAME}}:<line>` or `{{UNSTAMPED_NAME}}:<first>-<last>`, and copy the exact text of those lines into
   `source_excerpt`. A table that reproduces a run product row by row may be one claim per table, provided your code
   compares every printed cell with the product and the claim records the number of cells compared and any mismatch.
2. **Re-derive each claim with your OWN Python code, from the package files, using a different primitive from the
   producer's** (two checks that share a primitive agree when both are wrong):
   - **Tables and values from ECSV and JSON products:** read ECSV with `astropy.table.Table.read` (the producer uses
     its own parser), JSON with the standard library; compare at the printed precision. A printed number must equal
     the file's value rounded as printed.
   - **Navigation and good time (presentation curves):** recompute the boresight and zenith angles from the FT2
     columns (`RA_SCZ`, `DEC_SCZ`, `RA_ZENITH`, `DEC_ZENITH`) with your own spherical trigonometry (haversine or
     `astropy.coordinates.SkyCoord.separation`), and the good-time intervals from the FT2 flags and the ROI cut named
     in the report. Tolerance: angles 0.05 deg, interval edges one FT2 row.
   - **Position:** separations with your own haversine; radii and TS values against `report/localization.json`; a
     TS-map figure against the FITS map, read with astropy.
   - **Durations, onset, decay, spectral and soft-screen values:** against `report/timing.json`,
     `report/photons_summary.json`, `report/photons.ecsv`, `report/evolution.json`, `report/spectral_models.ecsv`,
     `fits/*_spectra.json` and `report/soft_component.json`. Recompute what the report derives by arithmetic (unit
     changes, differences, counts). The report must not contain any analysis number that is not in a run file: a value
     that appears in no file and is not arithmetic you can reproduce is a FAIL.
   - **Hashes:** recompute every sha256 the report prints (the first 16 hex digits) against the package files. A hash
     whose file is listed as left out above can only be compared with the value the run recorded in
     `check_data.json`; give it PASS-WITH-NOTE saying so.
   - **Figures:** check that each plotted quantity matches the files (marker positions, error bars, thresholds, shaded
     intervals, circles and contours) and that each caption describes what is drawn.
   - **Interpretive sentences:** PASS only when the numbers support them and the hedging matches the evidence (a model
     preference is not a detection; a flag is not a second component; a TS in short windows depends on the background
     treatment). FAIL any overclaim, any statement the files do not support, and any inconsistency between text,
     tables, figures and the record.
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
   - **Display rule:** paths are printed repository-relative, with the home folder as `~`; that is not a mismatch.
3. Record a verdict for each claim: `PASS`, `PASS-WITH-NOTE` (correct, with a caveat worth printing) or `FAIL` (wrong,
   unsupported or unverifiable). Unverifiable counts as FAIL. For each FAIL, state the exact fix.

Work in passes if the report is long (for example section by section), keeping your scripts, but deliver ONE complete
stamp that covers every claim.

## What you return: ONE zip, `stamp_round{{ROUND}}.zip`, holding exactly
- `stamp.json` with:
  - `stamp_version: 1`; `stamper` {model (your exact model name), reasoning_effort, sandbox}; `started_utc`,
    `finished_utc`;
  - `verified_files` {package path: sha256} for the stamped files listed above;
  - `inputs_used` {package path: sha256} for every package file you read (check lesson references against the
    package's `lessons_catalogue_snapshot.md`, not a live catalogue);
  - `claims`: a list of {id, location, part, text, value_in_report, kind (NUMBER|QUOTE|INPUT|INTERPRETATION|FIGURE|
    PROVENANCE), independent_method, recomputed, verdict, note, source_excerpt}; `part` is the section key from
    `part_lines.json`;
  - `summary` {n_claims, n_pass, n_pass_with_note, n_fail};
  - `verdict`: `STAMPED` only if n_fail = 0, otherwise `REFUSED`.
- `STAMP.md`: first line exactly `STAMP: STAMPED|REFUSED; N claims, P pass, W pass-with-note, F fail`; then the FAIL
  list with the exact fix for each, then the notes, then your independent values for the navigation angles at T0 and
  the good-time intervals.
- `claim_coverage.json` {content_lines: [...], covered: {line: [claim ids]}, uncovered: []}.
- ALL your scripts (`.py`), so anyone can rerun the stamp. Your scripts must not import the producer's or the
  engine's code.
Put nothing else in the zip (no copies of the package files, no executables). Do not edit any package file.
{{PREVIOUS_ROUND}}
