---
name: latent-report
description: Assemble the LATENT event report of ONE finished, verified run — a polished PDF that presents every product the run made (data check, navigation and good time, selection, windows, light curve, photons, onset and duration, position, decay, spectral models, soft screen, issues, provenance), recomputes nothing, and is released only after an independent stamp by a second AI platform (Codex) with 0 FAIL. Use after `bin/agenticlat verify` passes on a run, when the user asks for the report of a burst, or when the fermi-lat-agent skill hands off.
---

# Skill: LATENT event report — present one run, stamp it, release it

**Purpose:** turn a finished, verified LATENT run folder into a report that reads as a document of everything LATENT
did for the burst: every figure at a readable size, every table typeset, every window of the light curve, every model
of the decay and spectral fits, with the file behind each number. **Audience:** any coding agent that can read files
and run shell commands (Claude Code, Codex, others); the verifier must run on a different AI platform from the
producer. **Time required:** ~1 min to build and render; the prose slots ~15 min; the stamp is the long part (the
verifier re-derives every claim). **Reusable:** any run that `bin/agenticlat verify` passes.

The report PRESENTS; it never recomputes. Formatting a number that is in a file is allowed; deriving a new analysis
number is not. The only numbers the code computes are presentation curves (navigation and good time from the run's
own FT2), and they are labelled so in the report.

## Inputs
```yaml
run: runs/<EVENT>            # a finished run folder: summary.json run_status complete, verify exit 0
verifier: codex              # codex (default) | gemini (through AGy) | external | none (stops at an unstamped draft)
producer: "report-part-generator (Claude Opus 5.5)"   # who writes the prose; never the verifier's platform
```

## Outputs (all in `<run>/assembled_report/`; nothing of the run is modified)
- `record_data.json` — the data record: one part per pipeline stage, every value `{value, source: "<file>#<key>"}`;
  a twelfth part, "Comparison with the literature", when the run has a `literature/comparison.json` that passes
  `--stage literature` (the latent-literature skill); without it the report has the eleven parts as before.
- `prose.json` — the prose slots with their fixed intents; you write the texts.
- `figures/fig_navigation.*`, `fig_groundtrack.*`, `fig_sky.*`, `fig_soft.*` — presentation figures (the run's
  figA/figB/figC are shown as they are).
- `LATENT_report_<EVENT>.json` — the machine record (data, prose, provenance hashes).
- `LATENT_report_<EVENT>.unstamped.tex` and `_DRAFT.pdf` — the text the verifier stamps, with four `%%STAMP-...%%`
  placeholder lines.
- `stamp/round<N>/` — the verifier's brief, scripts, `stamp.json`, `STAMP.md`, `claim_coverage.json`,
  `validation.json`; `verification/round<N>_*` — the record of each verifier call (prompt, output, command, model).
- `LATENT_report_<EVENT>.verify.json` (signature receipt), `LATENT_report_<EVENT>.pdf` and `.release.json` — only
  after a stamp with 0 FAIL. With a FAIL: `LATENT_report_<EVENT>_UNSTAMPED.pdf`, FAIL items in its issues section.

## Phase 1 — verify the run
```bash
bin/agenticlat verify --out runs/<EVENT>
```
VERIFY: exit 0 and `0 drifted, 0 missing`; `summary.json` `run_status` is `complete`. Otherwise stop: the build
refuses a run that does not verify, and a partial run gets its issue report first (fermi-lat-agent skill).

## Phase 1b — the literature step (latent-literature skill; before the build)
The order is: verify, freeze, collect, compare (`skills/latent-literature/SKILL.md`, Phases 2–5), then build, write,
render and stamp the report with the comparison part. Skip it only when the user asks for the report without one.
VERIFY: `bin/agenticlat assemble-report --out runs/<EVENT> --stage literature` prints `literature: valid`.

## Phase 2 — build the record and the figures
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage build
```
VERIFY: it prints `build: record ... (11 parts, N run files read)` (12 with the literature part) and writes
`prose.json`; an existing `prose.json` keeps its texts and gains any new slots (the literature ones) empty. Open
`figures/*.png` and look at them. Run `bin/agenticlat verify --out runs/<EVENT>` again: the same result as Phase 1.

## Phase 3 — write the prose slots
Edit only the `text` fields of `assembled_report/prose.json` (never an `intent`). Read `record_data.json` for the
numbers. House register: flowing journal prose, one action per sentence, the agent first (*LATENT selected...*,
*The run fitted...*); no headlines, no README mechanics, no run commands in the text. Existing names only: Fermitools
model names (PowerLaw2), catalogue notation (PL, BPL, $\alpha$, $\alpha_1$, $\alpha_2$, $T_b$), tool names
(`gtfindsrc`, `gtmktime`). The summary `findings` slot holds five to eight findings, one per line. LaTeX-ready text:
`$...$` for math, `\%`, `\texttt{...}`. Hedge as the evidence allows: a $\Delta$AIC preference is not a detection; a
soft-screen flag is not a second component; TS in windows of seconds depends on the background treatment.
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage render
```
VERIFY: exit 0 and `render: ..._DRAFT.pdf (P pages)`. Exit 4 lists the slots to fix: an empty slot, a LaTeX hazard,
or a number that is not in that part's data (the lint allows MeV/GeV, deg/arcmin and fraction/percent). Never add a
number to the data by hand to pass the lint: the data come from the run's files. Look at every page of the draft.

## Phase 4 — the independent stamp (a different AI platform)
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage stamp
```
It fills `skills/latent-report/BRIEF_STAMP.md` into `stamp/round<N>/BRIEF_STAMP.md` and runs
`codex exec --sandbox workspace-write -C stamp/round<N>` with the network off. The verifier lists every claim
(C001...), re-derives each with its own code and a different primitive (astropy for ECSV, its own spherical
trigonometry for the FT2 angles, its own hashing), and writes `stamp.json` and `STAMP.md`. It must not import
`latent_report` or `agenticlat`.
VERIFY: exit 0 and `stamp/round<N>/stamp.json` exists. Exit 3: the verifier platform is unavailable (for example a
usage limit); stop, tell the user, and keep the report an unstamped draft. Never stamp with the producer's platform.

**External verifier (ChatGPT on the web, when Codex cannot be called):**
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage stamp --verifier external
```
It prepares the round and writes ONE upload package, `stamp/round<N>/LATENT_stamp_package_<event>_round<N>.zip`: the
stamped files, `part_lines.json`, `content_lines.json`, `input_manifest.json`, the run's products and inputs (the FT2,
the FT1, the request, the catalogue; any file over 100 MB is left out and listed with the claims it affects), the code
files the provenance table hashes, and `BRIEF_STAMP_external.md` (from `skills/latent-report/BRIEF_STAMP_external.md`).
Every file has a package path (run-relative for run files); the verifier keys `verified_files` and `inputs_used` by
them. The command prints the package size and the one-line instruction for the user to paste with the upload; the
run's files are packed byte for byte, so tell the user that they record local paths. When the user brings back
`stamp_round<N>.zip`:
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage import-stamp --round <N> --from stamp_round<N>.zip
```
It unpacks only `stamp.json`, `STAMP.md`, `claim_coverage.json`, the verifier's `.py` scripts and plain-text outputs,
refusing paths outside the round, executables, links and other file types, and records the zip's sha256, the stamper
and a confinement snapshot in `verification/round<N>_call.json`. Then Phases 5 and 6 as for Codex: the returned
scripts are held to the same independence check, and the stamp line names ChatGPT (OpenAI).

## Phase 5 — validate the stamp
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage validate
```
It checks form and binding, never verdicts: claim fields and ids, summary counts, STAMPED only with 0 FAIL, the
first line of `STAMP.md`, the SHA-256 of every stamped file now, every text location and excerpt, every content line
covered by a claim, no producer code imported, no file outside the round folder changed.
VERIFY: `validate: round<N> valid: ...`. An invalid stamp is never released; send the problems to a new round.

## Phase 6 — release (0 FAIL only)
```bash
bin/agenticlat assemble-report --out runs/<EVENT> --stage release
```
With 0 FAIL it signs (receipt binds the stamped bytes; the producer is excluded and must be on another platform),
fills the four stamp lines (front-page stamp line, issues, provenance, closing table per section) and compiles
`LATENT_report_<EVENT>.pdf`; the release text differs from the stamped text only at those lines.
With any FAIL it writes `_UNSTAMPED.pdf` with the FAIL items in the issues section and exits 1: fix the cause
(prose via Phase 3, a renderer defect in `src/latent_report`), render again, and stamp a new round. Never edit a
stamped file by hand: the signature turns BROKEN.
VERIFY: `release: ...pdf (P pages); SIGNED by report-part-verifier (Codex ...)`; `bin/agenticlat verify` on the run
gives the result of Phase 1.

## Phase 7 — send it
Send `LATENT_report_<EVENT>.pdf` to the user with one line per stage of the stamp (claims, PASS, PASS-WITH-NOTE, 0
FAIL) and the path of `STAMP.md` for the notes. Without a release, send the draft only labelled UNSTAMPED DRAFT, with
the reason.

## Quality checklist
- [ ] `verify` passes before the build and after the release, with the same counts
- [ ] every figure looked at; every light-curve window and every decay and spectral model is in a table
- [ ] prose: journal register, existing names, every number from the part's data, hedging matches the evidence
- [ ] the draft has no lost content (the render refuses overfull boxes over 30 pt and floats too large)
- [ ] the stamp is by Codex (another platform), validated, 0 FAIL; every call recorded under `verification/`
- [ ] the release text differs from the stamped text only at the four stamp lines; the receipt state is SIGNED
- [ ] no local absolute path in the PDF (paths are repository-relative or start with `~`)

## Common pitfalls
- **Prose numbers not in the data:** the lint catches most, not all (a wrong error bar can match another value by
  chance); the stamp is the real check. Copy numbers from `record_data.json`, rounded as printed.
- **Recomputing:** a ratio, a difference or a duration that no run file holds is a new number; leave it out.
- **Editing after the stamp:** any edit to the unstamped text, the record or the draft breaks the binding; render and
  stamp a new round instead.
- **Conventions:** `delta_AIC_vs_PL` in `fits/*_spectra.json` is AIC(PL) minus AIC(model): positive favours the
  model. The timing origin (GBM trigger) can differ from the window $T_0$; say which one a time uses.
- **GTIs:** the ROI of the cut is gtselect's `rad`, not the event file's ROI.
- **Verifier unavailable:** exit 3; the report stays an unstamped draft. Do not substitute the producer's platform.

## Hand-off
Upstream of the build: the latent-literature skill (the comparison part). The released PDF and its `.release.json` go to the user (and, for the paper's runs, to `docs/reports/` with a line in
its README). `stamp/round<N>/STAMP.md` holds the verifier's notes for the PI. Upstream: the fermi-lat-agent skill.
