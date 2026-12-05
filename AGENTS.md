# Fermi LAT Agent — instructions for AI coding agents

The Fermi LAT Agent is a harness: a skill, tools and one command that any AI coding agent able to read files and run
shell commands can drive (Claude Code, Codex, Gemini-based agents and others). The method lives in these files, not
in the model. One run analyses ONE transient event; to cover a sample, run once per event.

## Boot
Read `skills/fermi-lat-agent/SKILL.md` first. It is the procedure: inputs, outputs, phases with commands, a VERIFY
check after each phase, the quality checklist and the known pitfalls. Claude Code loads it as the skill
`/fermi-lat-agent`; Codex finds it under `.agents/skills/`.

## Run
1. Write a request JSON (see `docs/PLUGIN_CONTRACT.md`, `schemas/request.schema.json`, `examples/*/request*.json`).
2. `bin/agenticlat run --request REQ.json --out runs/<EVENT> --jobs <N>`
3. Read `runs/<EVENT>/summary.json` and report from it, naming the file behind each number.
4. Read `runs/<EVENT>/report/issues.md` (the same list as `summary.json` `issues`; the run prints its path).
5. After `bin/agenticlat verify --out runs/<EVENT>` passes, make the event report with
   `bin/agenticlat assemble-report --out runs/<EVENT>` (skill `skills/latent-report/SKILL.md`; `docs/report.md`):
   build, write the prose slots, stamp by Codex, validate, release only with 0 FAIL, and send the PDF
   `runs/<EVENT>/assembled_report/LATENT_report_<event>.pdf` to the user. If the verifier is unavailable (exit 3), say
   so and send nothing as released.

Exit codes: 0 done, 1 failed, 2 refused. The run is autonomous; a refusal or failure stops it by itself.

## Rules
- Run anything that imports the Fermitools only through `bin/agenticlat`; it activates the conda environment, and a
  bare interpreter aborts on `import pyLikelihood`.
- Never download data without the user's OK; state the file, the source and the size first.
- A refusal (exit 2) means the request must change. Never work around a check.
- Never overwrite a finished run; use a new `--out` folder.
- Report only numbers that exist in the run's files. Say so when something could not be verified.
- Before reporting numbers from a run folder you did not make in this session, run
  `bin/agenticlat verify --out <folder>`. If it reports DRIFTED or MISSING products or an incomplete run, say so
  and do not present the affected numbers as results. (A Stop hook enforces this in Claude Code,
  `.claude/settings.json`, and in Codex, `.codex/hooks.json`, once the user trusts it with `/hooks`; other hosts
  follow this rule.)
- Issue report: when a run is partial, refused or failed, or has any issue with `needs_PI_action` true, send
  `report/issues.md` to the user (or the `issues_<UTC>.md` file the run names, when the folder held another run) and
  ask for feedback on each request in it before going further. Results independent of the issues may still be
  reported, each labelled with the run status (e.g. "partial run: P07 failed"). Never work around an issue yourself.
- Ask the user before changing a method default (background treatment, exposure, binning, reference time T0).
- A request the engine does not support: never edit `src/agenticlat` or a check to serve it. Offer an extension
  instead (`extensions/README.md`): its own folder copied from `extensions/_template`, run with
  `bin/agenticlat ext <name> --out <run> [-- args]` on a verified run, results labelled "unreviewed extension" in
  every answer. It becomes part of the engine only through a reviewed pull request (`CONTRIBUTING.md`).
- Tests: `PYTHONPATH=src python -m unittest discover -s tests` (no Fermitools needed).
