---
name: latent-literature
description: Compare a finished, verified LATENT run with the published results on the same burst (step 9 of the PI's Two_Breaks harness — QC, literature verdict, assembly). Freeze the run, list the sources in at most ten minutes (LAT-team GCN circulars, ADS papers, the LAT GRB catalog row), compare quantity by quantity under the reconciliation rules P1–P6 (quotes, aligned conventions, stated tolerances, explanation and at most three capped diagnostic reruns, verdicts, attributed lessons), and fold the comparison into the event report as the part "Comparison with the literature". Both runs of a burst get it: the auto run (blind) and the catalog-window run (a reproduction check). Use after `bin/agenticlat verify` passes and before the latent-report build, or when the user asks how a run compares with the literature.
---

# Skill: LATENT literature comparison — freeze, collect, compare, distil

**Purpose:** after each LATENT analysis, find what was published on the burst, compare it with the frozen run
quantity by quantity, think about what differs and why, and keep the lesson. It is step 9 of the PI's Two_Breaks
harness (`~/Desktop/Projects/SingleRest/Two_Breaks/dev/ai_guides/BurstWalkthrough.md`), scored by the reconciliation
rules of `SpectralFitting.md` section G (P0–P6, L1, L2, L7, L10, L22, L23), with the harvest rules of
`LiteratureHarvest.md` and the circular rules of `~/Desktop/LATBright/skills/gcn_intelligence.md`, without the old
harness's planning overhead. **Audience:** any coding agent that can read files, run shell commands and reach the
network. **Time required:** collect at most 10 minutes per run (the PI's cap; list only); compare 20–40 minutes; the
code stages take seconds. **Reusable:** every burst of the cat231 campaign and any other verified run.

The code freezes, validates, recomputes and renders; the reading, the judging and the writing are yours. The code
never reads a paper and never decides a reconciliation, but it refuses a verdict that does not follow from the stated
numbers and tolerance.

**A11, why the freeze can come after a first look:** what must be blind is the FIT, not the reading. A LATENT run is
finished and verified before this step, and the engine cannot be steered by what you read now; the freeze binds the
run's bytes (`summary.json` SHA-256) so that nothing read later can change the result compared. Reading earlier is
allowed and is disclosed in the frozen record.

**Names (PI, 6 Dec 2026):** "LAT GRB catalog (FERMILGRB)" for the HEASARC table (`data/catalog/fermilgrb.csv`: the
2FLGC analysis supplemented with bursts to June 2022, 231 rows); "2FLGC" only for the published analysis (Ajello et
al. 2019).

## Which run compares what (PI, 6 Dec 2026)
Both runs of each burst get this step.
- The **catalog-window run** (`<bn>_catalog`, label `CATALOG_WINDOWS`) compares ONLY the window quantities of the LAT
  GRB catalog: the likelihood columns of the FERMILGRB row (`like_gbm_*`, `like_lat_*`, `like_best_*`, `like_ext_*`:
  TS, photon and energy flux, fluence, photon index) in the matching windows. Its items are scored **REPRODUCTION**:
  they test the reproduction of the catalog analysis and are kept apart from blind comparisons.
- The **auto run** (`<bn>_auto`, label `BLIND_FROZEN`) compares everything else: positions, photons, onset and
  duration, the decay, spectra, circulars and papers. Its items are scored **BLIND**. A catalog window quantity can
  appear in it only as INCOMPARABLE, pointing to the catalog-window run.
- The code derives the scoring class from the frozen label (`NONBLIND_CONTAMINATED` gives NOT-BLIND,
  `ARCHIVAL_POSTFIT` gives PRIOR) and refuses an item in the wrong run.

## Inputs
```yaml
runs: [runs/<batch>/<bn>_auto, runs/<batch>/<bn>_catalog]   # finished runs; bin/agenticlat verify exit 0 on each
cap_minutes: 10                 # per run; COLLECT stops starting channels after this
tools: scripts/vendor/two_breaks   # byte copies of the PI's ads_sweep.py and gcn_identity.py (source and MD5 in headers)
ads_token: .env ADS_DEV_KEY      # never printed, never written into a file
```

## Outputs (all in `<run>/literature/`; nothing of the run is modified)
- `P0_frozen.json` — the frozen run: `summary.json` SHA-256, engine commit record and code hash, the request, the
  cross-step QC, the blindness label (`schemas/literature_p0_frozen.schema.json`) with the Codex-audit D1 rule
  verbatim. Read-only, written once.
- `collect/collect_log.json`, `sources.draft.json` — every query with its hit count and first hit; the draft list.
- `evidence/` — verbatim texts that hold the quotes: ADS abstracts, circular bodies, the FERMILGRB row and its column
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
Do Phases 1–5 for each of the burst's two runs.

## Phase 2 — freeze (P0)
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage freeze \
    [--note "what the label alone does not say, e.g. the burst was a development benchmark"]
```
The label comes from the request the run recorded: `BLIND_FROZEN` (windows `auto`), `CATALOG_WINDOWS` (explicit
windows with a reference labelled as the LAT GRB catalog), `NONBLIND_CONTAMINATED` (windows or a reference from another
published analysis). `ARCHIVAL_POSTFIT` is never derived: only `--label ARCHIVAL_POSTFIT --note "why"` sets it (PI,
6 Dec 2026), for example for a run made by an earlier engine version; `--label` can only lower a label. A wrong frozen
file is never edited: write a dated sidecar `literature/P0_status_<UTC>.json` with `frozen_file_sha256`, `P0_STATUS`
and the evidence.
VERIFY: `freeze: ... written (read-only)`, the label and evidence printed, nine `QC` lines. Read every QC NOTE or
FLAG: it is a cross-step fact you carry into the comparison, and a FLAG may be our bug (P6).

## Phase 3 — collect, at most 10 minutes, list only
```bash
python3 -I scripts/literature_collect.py --out runs/<EVENT>      # 10-20 s; the clock runs until sources.json
```
The driver imports the vendored byte copies of the PI's `ads_sweep.py` and `gcn_identity.py` and applies
`LiteratureHarvest.md`: the five identity forms (GRB name with suffix, `bn` name, bare fraction, trigger number, dotted
form), the known-bibcode probe before any zero is believed, hit counts and first hits for every query, targeted
refereed and e-print queries that name the burst and the LAT, the GCN archive (known-positive recipe check; circulars
whose subject names the burst and the LAT are fetched verbatim), and the FERMILGRB row with the HEASARC column
description. A burst outside the table's range is a membership verdict by sample cutoff, not a missing channel. For
the second run of a burst you may copy the first run's `sources.json` and `evidence/` after its own freeze instead of
collecting again.
Then curate `sources.draft.json` into `sources.json` in a few minutes: set `use` (`compare` for the sources you will
diff: normally the FERMILGRB row, the refined LAT circular and the refereed LAT paper or papers of the burst;
`context` for interpretation papers; `skip` for hits about other objects), fill `measures` from the abstract or
circular, keep `match` (identity by trigger number and time, rule 1), and record `collect.minutes_spent` and `cap_hit`
honestly. A channel that could not run is BLOCKED or INOPERATIVE with its reason, never a zero. Extract nothing yet.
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
  forms aside). A number without a quote is PENDING and is not diffed: P3 PENDING (accepted by the PI, 6 Dec 2026).
- **P2, align before any diff.** List each side's intervals with their own T0 as MET (`P2.intervals`): the report
  computes the interval-overlap table. Per item, record the conventions of both sides (band, interval and T0, event
  class, index sign, photon or energy flux, confidence level, radius definition) and the alignment: ALIGNED, NORMALISED
  (state the transform and the aligned value) or NOT-ALIGNABLE. **L1:** a trigger is not an episode; an interval
  mismatch is INCOMPARABLE, never a tension; mark `alignment.interval_only` when the interval is the only difference.
  **L2:** the literature disagrees with itself; group the sources in camps and compare per camp. The comparable
  subset and the normalisation map follow from the items.
- **P3, verdicts with numbers.** AGREE / TENSION / INCOMPARABLE / PENDING against a stated tolerance; the code
  recomputes every metric (difference = published minus ours) and refuses a verdict that does not follow. Name the
  shared primitive (L23): the same photon or the same request position agreeing is one look, not two. The report
  draws the figure by eye (L10).
- **P4, reconcile.** Explain each TENSION and INCOMPARABLE item. Capped diagnostic reruns (PI, 6 Dec 2026): at most
  three per burst, each in a NEW folder with exactly ONE request change toward the paper's setup — band, windows,
  event class or T0 — the way `runs/v10/Banerjee_bins` reproduces Banerjee's bins (but with one change only). A rerun
  is allowed for
  - a TENSION, after ruling out our own railing (L7: `summary.json` headline `index_at_bound`, `index_fixed`), and
    only if a request change could move the quantity (an arrival time cannot be moved);
  - an item INCOMPARABLE only because of its interval (`interval_only`): ONE windows rerun with the paper's
    interval; state the item's tolerance, which the rerun's value is judged against (`verdict_after`).
  ```bash
  cp <request of the run> runs/<parent>/requests/<run>_diag_<kind>.json      # edit ONE thing
  bin/agenticlat run --request runs/<parent>/requests/<run>_diag_<kind>.json --out runs/<parent>/<run>_diag_<kind> --jobs 2
  bin/agenticlat verify --out runs/<parent>/<run>_diag_<kind>
  ```
  Record each in `reruns` (folder relative to the frozen run's parent, kind, the change, results per item with the
  value's source in the rerun folder, `delta_before/after`, `gap_before/after` in tolerance units,
  `moved_toward_theirs`, `closes_gap`, `verdict_after`; the "before" fields are null for an interval rerun). The code
  checks the single change, the verify and every gap. A rerun never touches or replaces the frozen result, and the
  item's own P3 stays the frozen run's. A test beyond the cap is a `refit_proposal` for the PI.
- **P5, verdict.** EXPLAINED (the choice) / GENUINE-DISAGREEMENT (the evidence) / UNRESOLVED, which result is better
  supported and why, the domain in which each holds, and what data would discriminate.
- **P6, distil with attribution.** our-bug (the issue to open, the test, the commit once fixed), their-issue (the
  discriminating test) or convention (the normalisation rule), each with its trigger condition and verification hook
  ("when X, check Y before claiming Z"). Read `notes/CAT231_LESSONS.md` first and set `dedup_of` when a lesson repeats
  an entry. An unattributed difference teaches nothing. A skill change you propose waits for the PI.

**Default tolerances (PI, 6 Dec 2026):**

| Quantity | Tolerance |
|---|---|
| indices and other quantities with errors | 2 combined standard deviations, each error on the side facing the other value |
| positions | the 95% containment of the combined two-dimensional Gaussian: separation ≤ 1.62 × the quadrature sum of the 68% radii, or ≤ 1.14 × that of the 90% radii |
| photon energies | 5% (the printed rounding); 10% across reconstruction passes (e.g. Pass 7 against Pass 8) |
| arrival times and other printed values | their printed precision |
| a limit | satisfied or not |

```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage literature
```
VERIFY: exit 0 and `literature: valid`; it prints every recomputed metric (copy them, rounded as you write them), the
scoring classes and the L7 values. Exit 4 lists each problem to fix in your files; never change a run file to pass it.

## Phase 5 — lessons
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage lessons
```
VERIFY: `lessons: N appended` (or `already there`); a recurrence names its entry; a new lesson with the trigger of an
existing entry is refused until it sets `dedup_of`. Proposed skill changes are listed, never applied; a decided one
carries `ACCEPTED by the PI` or `REJECTED by the PI`.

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

## Questions to the PI (Ask-PI)
A question that arises in this step (a convention, a tolerance, which source governs, whether a rerun is allowed)
goes through the Ask-PI protocol (`.claude/agents/ask-pi.md`): search this skill, then `notes/CAT231_LESSONS.md` (the
entries' triggers and hooks, and the PI decisions under them) and the dated PI decisions, then the whole corpus
(`python3 scripts/ask_pi_log.py search --step literature "<question>"`). A hit is applied and cited in the
comparison, not asked; a miss goes to the PI as a derived proposal. Log every intended question with
`python3 scripts/ask_pi_log.py log --step literature ...`; the burst's outcome record counts them (a question that
reached the PI is an intervention; a hit counts toward the hit rate). After the PI rules, record his words
(`ask_pi_log.py resolve`) and propose the lesson or skill change; it is applied only between waves.

## Quality checklist
- [ ] verify passes before the freeze and after the report; `literature/` does not disturb it
- [ ] both runs of the burst done: the catalog-window run holds only FERMILGRB window quantities (REPRODUCTION), the
      auto run everything else (BLIND)
- [ ] P0 written by the code, read-only; label and disclosures right; QC notes carried into the comparison
- [ ] collection under 10 minutes, minutes recorded; every channel RUN, BLOCKED or INOPERATIVE with its evidence; the
      ADS probe ran
- [ ] every compared number quoted with a locator, its evidence stored, or PENDING; a P1 card per compared source
- [ ] conventions side by side; interval mismatches INCOMPARABLE (L1); camps named where sources disagree (L2)
- [ ] every P3 verdict recomputed by `--stage literature`; shared primitives named (L23)
- [ ] reruns: at most three per burst, one request change each, verified, frozen run untouched; TENSIONs after L7,
      interval-only items one windows rerun each
- [ ] P5 with domain and discriminating data; P6 attributed, with trigger and hook, deduplicated
- [ ] lessons appended; proposed skill changes left for the PI
- [ ] every intended question to the PI searched first and logged (`scripts/ask_pi_log.py`), hit or miss
- [ ] no string of `notes/release_forbidden.txt` in any file that may leave the machine (the check warns)

## Common pitfalls
- **Diffing across intervals (L1).** An auto run's INT window spans the event file; it matches neither the catalog's
  LAT window nor a circular's 0–1.5 ks. Close numbers invite the diff; the overlap table forbids it. FERMILGRB window
  quantities belong to the catalog-window run (accepted by the PI, 6 Dec 2026, from CAT-001).
- **A shared primitive is one look (L23).** Two results that use the same photon, or a fit started from the published
  position, agree by construction; name it.
- **A component claim is a claim about its continuum (L22).** Verify chained claims at the primary source.
- **A source that contradicts itself (T5).** Record the contradiction; never resolve it silently.
- **Quotes across PDF line breaks.** A hyphenated line end ("inter-\nval") does not match; quote a stretch without one.
- **Collecting by name alone.** Identity is by trigger number and time; a same-day burst's papers are contamination.
- **Over the cap.** Stop collecting; mark the channels not run as BLOCKED by the cap.
- **Editing items by id (S9-15).** Select a comparison item to edit by its quantity and assert it; ids are renumbered.
- **Railing from the wrong run (S9-17).** The L7 check of a catalog-window item reads that run's own `summary.json`
  `index_fixed`/`index_at_bound` and `report/lightcurve.ecsv` `index_free` (a window below `ts_detect` holds the index
  fixed without being listed in `index_fixed`).
- **Names (S9-14).** The catalog names some bursts by trigger number (GRB + 9 digits); papers and circulars use the
  letter name, which the catalog row does not give: verify the identity (trigger time or number) before using a source.
- **Numbers in prose.** Every number in a paragraph must be in that part's data; write ratios and thresholds from
  other parts in words.

## Rules learned in agent wave 1 (PI, 8 Dec 2026: "unique rules goes into the skills")
Distilled from 58 comparisons of 29 bursts (`notes/CAT231_WAVE1_DISTILLATION.md`; the lessons behind each rule are in
`notes/CAT231_LESSONS.md`). They are rules of this skill from wave 2 on; wave 1 was scored without them.

1. **Windows (CAT-001, CAT-006).** Window quantities (photon index, flux, TS) are compared only between matching
   windows: an auto run's INT is not a catalog window, so those items are INCOMPARABLE (interval) in the auto run and
   compared in the catalog-window run. Catalog TS depends on the background prescription: TS is INCOMPARABLE, its ratio
   is reported for information, and the flux and index of the same window carry the reproduction verdict.
2. **Duration (CAT-003).** Never LATENT T90 against the catalog tl100 (INCOMPARABLE, definition); compare tl0 and tl1
   photon by photon (rule 3).
3. **Identify the photon first (CAT-004, CAT-007, CAT-009, CAT-011).** A published first, last or highest-energy photon
   is found in `report/photons.ecsv` (any P) or the run event file by arrival time, and by energy when the time is
   doubtful; that event is diffed. An arrival time does not depend on the reconstruction: a circular time that matches no
   event of that energy is GENUINE-DISAGREEMENT, ours better supported (their issue). An energy from an older
   reconstruction is compared with the Pass 8 value of the same event. When our own first, last or highest photon is a
   different event (the probability model, or limb mode keeping photons near the limb), score that item INCOMPARABLE
   and list the other photons with P, energy and, in limb mode, zenith and off-axis angle.
4. **Good time and span (CAT-008, CAT-014).** Before diffing a catalog photon (tl0, tl1), check that it lies in our
   good-time intervals and inside our light curve; otherwise INCOMPARABLE (good time, or analysed span).
5. **Upper limits and missing errors (CAT-013, CAT-015; PI, 8 Dec 2026: "we have rules for where to get an upper limit
   and how to get one").** Our rule decides where a window is an upper limit and how it is computed
   (`docs/PLUGIN_CONTRACT.md`: TS < `ts_detect` gives the Fermitools profile-likelihood 95% upper limit with the index
   fixed at `ul_index`). A published value printed without an error (e.g. a catalog flux error of 0.0) is not a
   measurement with an error: compare it as an upper limit (`limit: upper`), our measured flux or our upper limit
   against it, never as a TENSION weighed by our error alone. A window that is a non-detection in both analyses has no
   flux or index comparison.
6. **Decay models (CAT-002, CAT-010).** The catalog break time (`lat_bpl_timebreak`) reads as log10(t/s) when seconds
   are implausible; say so. Compare like with like: our PL index with `lat_spl_index1` only when both analyses prefer a
   single power law; our BPL indices with `lat_bpl_index1/2` only when the breaks pair (log reading); `late_index`
   names whichever catalog model has the lower chi2. Otherwise INCOMPARABLE (model).
7. **Decomposed components (CAT-005).** A component separated in a broadband fit (an additional power law over a Band
   function, a bolometric afterglow) is not a LAT-band quantity: INCOMPARABLE, with our LAT-band value beside it.
8. **Values without an error or interval (CAT-012).** Look for the error and interval in the paper body within the
   collection cap; INCOMPARABLE only if the body gives neither.

QC note (GRB 260226A): `summary.json` headline `max_photon_MeV` is the highest energy of any probability;
`max_energy_photon` requires P > 0.9; say which one you compare.

## Hand-off
Downstream: the latent-report skill (Phase 2 build onward), whose stamp brief covers the literature claims: each quote
must appear in its stored evidence (or be marked checkable only against the cited source), each metric is
recomputed, and our side is checked against the run file named. The lessons feed `notes/CAT231_LESSONS.md`, which the
PI reads before any skill changes. Upstream: the fermi-lat-agent skill (run and verify).
