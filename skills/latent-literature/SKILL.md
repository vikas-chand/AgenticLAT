---
name: latent-literature
description: Compare ONE finished, verified LATENT run with the published results on the same burst (step 9 of the PI's Two_Breaks harness — QC, literature verdict, assembly). Freeze the run, list the sources in about ten minutes (LAT-team GCN circulars, ADS papers, the LAT GRB catalog row), compare quantity by quantity under the reconciliation rules P1–P6 (quotes, aligned conventions, stated tolerances, explanation and at most three capped diagnostic reruns, verdicts, attributed lessons), and fold the comparison into the event report as the part "Comparison with the literature". Use after `bin/agenticlat verify` passes and before the latent-report build, or when the user asks how a run compares with the literature.
---

# Skill: LATENT literature comparison — freeze, collect, compare, distil

**Purpose:** after each LATENT analysis, find what was published on the burst, compare it with the frozen run
quantity by quantity, think about what differs and why, and keep the lesson. It is step 9 of the PI's Two_Breaks
harness (`~/Desktop/Projects/SingleRest/Two_Breaks/dev/ai_guides/BurstWalkthrough.md`), scored by the reconciliation
rules of `SpectralFitting.md` section G (P0–P6, L1, L2, L7, L10, L22, L23), with the harvest rules of
`LiteratureHarvest.md` and the circular rules of `~/Desktop/LATBright/skills/gcn_intelligence.md`, without the old
harness's planning overhead. **Audience:** any coding agent that can read files, run shell commands and reach the
network. **Time required:** collect about 10 minutes (a cap: list only); compare 20–40 minutes; the code stages
take seconds. **Reusable:** every burst of the cat231 campaign and any other verified run.

The code freezes, validates, recomputes and renders; the reading, the judging and the writing are yours. The code
never reads a paper and never decides a reconciliation, but it refuses a verdict that does not follow from the stated
numbers and tolerance.

**A11, why the freeze can come after a first look:** what must be blind is the FIT, not the reading. A LATENT run is
finished and verified before this step, and the engine cannot be steered by what you read now; the freeze binds the
run's bytes (`summary.json` SHA-256) so that nothing read later can change the result compared. Reading earlier is
allowed and is disclosed in the frozen record.

## Inputs
```yaml
run: runs/<EVENT>               # a finished run: summary.json run_status complete, bin/agenticlat verify exit 0
cap_minutes: 10                 # COLLECT stops starting channels after this
two_breaks: ~/Desktop/Projects/SingleRest/Two_Breaks   # the PI's ADS and GCN tools (dev/ads_sweep.py, dev/gcn_identity.py)
ads_token: .env ADS_DEV_KEY      # never printed, never written into a file
tolerance_default: {kind: combined_sigma, n: 2}         # pilot default; see the table in Phase 4
```

## Outputs (all in `<run>/literature/`; nothing of the run is modified)
- `P0_frozen.json` — the frozen run: `summary.json` SHA-256, engine commit record and code hash, the request, the
  cross-step QC, the blindness label (`schemas/literature_p0_frozen.schema.json`) with the Codex-audit D1 rule
  verbatim. Read-only, written once.
- `collect/collect_log.json`, `sources.draft.json` — every query with its hit count and first hit; the draft list.
- `evidence/` — verbatim texts that hold the quotes: ADS abstracts, circular bodies, the catalog row and its column
  description, page texts of the papers you quote. Each is listed with its SHA-256 in `sources.json`.
- `sources.json` — the sources (`schemas/literature_sources.schema.json`).
- `comparison.json` — P1 cards, P2 intervals and camps, the items with P3–P6, the diagnostic reruns, the lessons and
  the refit proposals (`schemas/literature_comparison.schema.json`).
- In the event report (latent-report skill): part 12, "Comparison with the literature" (tables, the figure by eye,
  your prose); in `notes/CAT231_LESSONS.md`: the burst's lessons (git-ignored, local).
- Diagnostic reruns, when any: new run folders beside the frozen run, `<run>_diag_<kind>`, each labelled DIAGNOSTIC.

## Phase 1 — verify the run
```bash
bin/agenticlat verify --out runs/<EVENT>
```
VERIFY: exit 0, `0 drifted, 0 missing`, `run_status` complete. Otherwise stop (fermi-lat-agent skill: issue report).

## Phase 2 — freeze (P0)
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage freeze \
    [--note "what the label alone does not say, e.g. the burst was a development benchmark"]
```
The label comes from the request the run recorded: `BLIND_FROZEN` (windows `auto`), `CATALOG_WINDOWS` (explicit
windows with a reference labelled as the LAT GRB catalog: not blind with respect to 2FLGC, so agreement with the
catalog in those windows is a reproduction check), `NONBLIND_CONTAMINATED` (windows or a reference from another
published analysis). `--label ARCHIVAL_POSTFIT|NONBLIND_CONTAMINATED --note "why"` can only lower it (for example a
run made by an earlier engine version, frozen after its comparison was seen). A wrong frozen file is never edited:
write a dated sidecar `literature/P0_status_<UTC>.json` with `frozen_file_sha256`, `P0_STATUS` and the evidence.
VERIFY: `freeze: ... written (read-only)`, the label and evidence printed, nine `QC` lines. Read every QC NOTE or
FLAG: it is a cross-step fact you must carry into the comparison (for example two definitions of the highest-energy
photon), and a FLAG may be our bug (P6).

## Phase 3 — collect, about 10 minutes, list only
```bash
python3 -I scripts/literature_collect.py --out runs/<EVENT>      # 10-20 s; the clock runs until sources.json
```
The driver imports the PI's `dev/ads_sweep.py` and `dev/gcn_identity.py` and applies `LiteratureHarvest.md`: the
five identity forms (GRB name with suffix, `bn` name, bare fraction, trigger number, dotted form), the known-bibcode
probe before any zero is believed, hit counts and first hits for every query, targeted refereed and e-print queries
that name the burst and the LAT, the GCN archive (known-positive recipe check; circulars whose subject names the burst
and the LAT are fetched verbatim), and the local catalog row (`data/catalog/fermilgrb.csv`, the HEASARC table:
2FLGC supplemented with bursts to June 2022) with the HEASARC column description. A burst outside the table's range
is a membership verdict by sample cutoff, not a missing channel.
Then curate `sources.draft.json` into `sources.json` in a few minutes: set `use` (`compare` for the sources you will
diff, normally the catalog row, the refined LAT circular and the refereed LAT paper or papers of the burst; `context`
for interpretation papers; `skip` for hits about other objects), fill `measures` from the abstract or circular, keep
`match` (identity by trigger number and time, rule 1), and record `collect.minutes_spent` and `cap_hit` honestly. A
channel that could not run is BLOCKED or INOPERATIVE with its reason, never a zero. Extract nothing yet.
VERIFY: `bin/agenticlat assemble-report --out runs/<EVENT> --stage literature` prints `valid so far` and the minutes
against the cap.

## Phase 4 — compare (P1–P6)
Read the compared sources at their primary text. Store each page you quote as `evidence/arxiv_<id>_p<NN>.txt` (the
page text, e.g. PyMuPDF) and list it with its SHA-256 under the source in `sources.json`. Then write
`comparison.json`:

- **P1, cards and quotes.** One card per compared source: episode, intervals, instrument and event class, energy range,
  binning, statistic, confidence-level convention, model menu, best model. Each entry is a short verbatim quote with
  its locator (page, section, circular paragraph), else PENDING. Each published number carries its quote; the code
  checks that the number is written in the quote and the quote in its evidence file (whitespace, dash and ligature
  forms aside). A number without a quote is PENDING and is not diffed (P3 PENDING).
- **P2, align before any diff.** List each side's intervals with their own T0 as MET (`P2.intervals`): the report
  computes the interval-overlap table. Per item, record the conventions of both sides (band, interval and T0, event
  class, index sign, photon or energy flux, confidence level, radius definition) and the alignment: ALIGNED, NORMALISED
  (state the transform and the aligned value) or NOT-ALIGNABLE. **L1:** a trigger is not an episode; an interval
  mismatch is INCOMPARABLE, never a tension. **L2:** the literature disagrees with itself; group the sources in camps
  and compare per camp. The comparable subset and the normalisation map follow from the items.
- **P3, verdicts with numbers.** AGREE / TENSION / INCOMPARABLE / PENDING against a stated tolerance; the code
  recomputes every metric (difference = published minus ours) and refuses a verdict that does not follow. Name the
  shared primitive (L23): the same photon or the same request position agreeing is one look, not two. The report
  draws the figure by eye (L10).
- **P4, reconcile.** Explain each TENSION and INCOMPARABLE item. For a TENSION, first rule out our own railing (L7:
  `summary.json` headline `index_at_bound`, `index_fixed`). Capped diagnostic reruns (PI, 6 Dec 2026): at most three
  per burst, each in a NEW folder with exactly ONE request change toward the paper's setup — band, windows, event class
  or T0 — the way `runs/v10/Banerjee_bins` reproduces Banerjee's bins (but with one change only):
  ```bash
  cp <request of the run> runs/<parent>/requests/<run>_diag_<kind>.json      # edit ONE thing
  bin/agenticlat run --request runs/<parent>/requests/<run>_diag_<kind>.json --out runs/<parent>/<run>_diag_<kind> --jobs 2
  bin/agenticlat verify --out runs/<parent>/<run>_diag_<kind>
  ```
  Record each in `reruns` (folder relative to the frozen run's parent, kind, the change, results per item with the
  value's source in the rerun folder, `delta_before/after`, `gap_before/after` in tolerance units,
  `moved_toward_theirs`, `closes_gap`); the code checks the single change, the verify and every gap. A rerun never
  touches or replaces the frozen result. Only a TENSION calls for one, and only if a request change could move the
  quantity (an arrival time cannot be moved). A test beyond the cap is a `refit_proposal` for the PI.
- **P5, verdict.** EXPLAINED (the choice) / GENUINE-DISAGREEMENT (the evidence) / UNRESOLVED, which result is better
  supported and why, the domain in which each holds, and what data would discriminate.
- **P6, distil with attribution.** our-bug (the issue to open, the test, the commit once fixed), their-issue (the
  discriminating test) or convention (the normalisation rule), each with its trigger condition and verification hook
  ("when X, check Y before claiming Z"). Read `notes/CAT231_LESSONS.md` first and set `dedup_of` when a lesson repeats
  an entry. An unattributed difference teaches nothing. A skill change you propose waits for the PI.

Default tolerances of the pilot (the PI to confirm): indices and other quantities with errors, two combined standard
deviations, each error on the side facing the other value; positions, the 95% containment of the combined
two-dimensional Gaussian (separation below 1.62 times the quadrature sum of 68% radii, 1.14 times that of 90% radii);
photon energies and arrival times, the printed precision of the published value; a limit, satisfied or not.
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage literature
```
VERIFY: exit 0 and `literature: valid`; it prints every recomputed metric (copy them, rounded as you write them) and
the L7 values. Exit 4 lists each problem to fix in your files; never change a run file to pass it.

## Phase 5 — lessons
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage lessons
```
VERIFY: `lessons: N appended` (or `already there`); a recurrence names its entry; a new lesson with the trigger of an
existing entry is refused until it sets `dedup_of`. Proposed skill changes are listed, never applied.

## Phase 6 — the report part (hand-off to the latent-report skill)
Order: collect, compare, then build, write, render and stamp the report including the comparison part.
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage build    # adds part 12 when comparison.json passes
```
`build` adds the empty literature slots to an existing `prose.json` (opening, reading, one paragraph per TENSION or
UNRESOLVED item); write them to their intents, then `--stage render` and the stamp as the latent-report skill says.
The prose lint refuses a number that is not in the part's data. A report without `literature/comparison.json` builds
as before. If `comparison.json` changes after a build, build and render again (and stamp a new round).
VERIFY: `build: ... (12 parts, ...)`; `render` exit 0; look at the section's pages; `bin/agenticlat verify` on the
run gives the result of Phase 1.

## Quality checklist
- [ ] verify passes before the freeze and after the report; `literature/` does not disturb it
- [ ] P0 written by the code, read-only; label and disclosures right; QC notes carried into the comparison
- [ ] collection under the cap, minutes recorded; every channel RUN, BLOCKED or INOPERATIVE with its evidence; the
      ADS probe ran
- [ ] every compared number quoted with a locator, its evidence stored, or PENDING; a P1 card per compared source
- [ ] conventions side by side; interval mismatches INCOMPARABLE (L1); camps named where sources disagree (L2)
- [ ] every P3 verdict recomputed by `--stage literature`; shared primitives named (L23)
- [ ] TENSIONs: L7 checked, at most one diagnostic rerun in a pilot (three in the campaign), one request change each,
      verified, frozen run untouched
- [ ] P5 with domain and discriminating data; P6 attributed, with trigger and hook, deduplicated
- [ ] lessons appended; proposed skill changes left for the PI
- [ ] no string of `notes/release_forbidden.txt` in any file that may leave the machine (the check warns)

## Common pitfalls
- **Diffing across intervals (L1).** An auto run's INT window spans the FT1 file; it matches neither the catalog's
  LAT window nor a circular's 0–1.5 ks. Close numbers invite the diff; the overlap table forbids it. For 2FLGC window
  quantities the burst's catalog-window run (`*_catalog`, label CATALOG_WINDOWS) is the comparable one.
- **The same photon is not two measurements (L23).** The highest-energy photon, the onset (2FLGC `tl0`) and the last
  photon (`tl1`) agree because they are the same events in the FT1; and the request position is often the catalog or
  circular position, so the position agrees by construction.
- **Two highest-energy photons in one run.** `summary.json` headline `max_photon_MeV` is the highest energy of any
  probability; `max_energy_photon` requires P > 0.9 (the catalog's convention). Say which one you compare (QC NOTE).
- **Window T0 and trigger time.** A run's window T0 can differ from the GBM trigger (GRB 260226A: 0.958 s); shift the
  published time onto the run's axis as a stated transform.
- **Quick-look circulars.** A circular is preliminary by its own nature; later papers cite it beside their own,
  different value (GRB 260226A: 420 s cited, 433 s measured). Check photon times against the FT1 event.
- **A component claim is a claim about its continuum (L22).** A bolometric afterglow decay or an extra component over a
  Band function has no counterpart in LATENT's LAT-only products; verify chained claims at the primary source.
- **Catalog columns that contradict their description (T5).** fermilgrb `lat_bpl_timebreak`, `lat_f0` and
  `lat_bpl_f0` look like log10 values though described linearly; record the contradiction, never resolve it silently.
- **Quotes across PDF line breaks.** A hyphenated line end ("inter-\nval") does not match; quote a stretch without one.
- **Collecting by name alone.** Identity is by trigger number and time; a same-day burst's papers are contamination.
- **Over the cap.** Stop collecting; mark the channels not run as BLOCKED by the cap. Comparing has no cap but should
  stay proportionate.

## Hand-off
Downstream: the latent-report skill (Phase 2 build onward), whose stamp brief covers the literature claims: each quote
must appear in its stored evidence (or be marked checkable only against the cited source), each metric is
recomputed, and our side is checked against the run file named. The lessons feed `notes/CAT231_LESSONS.md`, which the
PI reads before any skill changes. Upstream: the fermi-lat-agent skill (run and verify).
