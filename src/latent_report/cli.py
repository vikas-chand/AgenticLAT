"""bin/agenticlat assemble-report --out <run> [--stage ...] [--verifier codex|gemini|external|none]

Stages (each refuses rather than guesses; the default `all` runs every stage that can run):
  freeze    the literature step (skills/latent-literature/SKILL.md; step 9 of the Two_Breaks harness): bind the
            verified run in <run>/literature/P0_frozen.json (summary.json sha256, engine commit, request, cross-step
            QC, blindness label with the D1 rule); written once, never overwritten
  literature  check the agent's <run>/literature/sources.json and comparison.json: schemas, bindings to the freeze,
            our values at the run files they name, quotes inside their evidence, P3 metrics and verdicts recomputed,
            diagnostic reruns (at most 3, one request change each) verified and their gaps recomputed
  lessons   append the comparison's P6 lessons to the campaign catalogue (default notes/CAT231_LESSONS.md); proposed
            skill changes wait for the PI
  build     verify the run, read its products, draw the presentation figures, write the data record and a prose
            scaffold (assembled_report/prose.json) with the intent of every slot
  render    lint the prose (filled slots, LaTeX-ready, every number in the part's data), write the machine record
            LATENT_report_<event>.json, the unstamped LaTeX and the DRAFT PDF
  stamp     send the stamp brief to the verifier platform (Codex, or Gemini through AGy), which re-derives every claim with its own code and
            writes stamp/round<N>/stamp.json and STAMP.md; every call is recorded under verification/.
            With --verifier external: write the upload package stamp/round<N>/LATENT_stamp_package_<event>_round<N>.zip
            for a verifier the code cannot call (ChatGPT on the web) and stop
  import-stamp  unpack the zip the external verifier returned (--round N --from ZIP) into round<N>/, expected files
            only, and record it
  validate  check the stamp record's form and its bindings (validate.json); never its verdicts
  release   with a valid stamp of 0 FAIL: sign, fill the stamp lines and compile LATENT_report_<event>.pdf;
            with any FAIL: compile the report marked UNSTAMPED with the FAIL items in its issues section

When <run>/literature/comparison.json exists and passes the literature check, build adds the optional part
"Comparison with the literature" after the issues; without it the report is built as before.

Exit codes: 0 done, 1 failed, 2 refused (the run does not verify, or a stage's precondition is not met),
3 the verifier platform is unavailable (the report stays an unstamped draft), 4 waiting for agent-written files (the
prose slots, or the literature files), 5 waiting for the external verifier's stamp.
"""
import argparse
import json
import sys
from pathlib import Path

from . import OUT_DIRNAME
from . import latex as LX
from . import prose as PR
from . import record as RC
from .reader import Run, RunError
from .util import sha256, utc_now, write_json


def stem_of(event):
    return 'LATENT_report_' + ''.join(c for c in str(event) if c.isalnum())


class Paths:
    def __init__(self, run_root, out=None):
        self.run = Path(run_root).resolve()
        self.out = Path(out).resolve() if out else self.run / OUT_DIRNAME

    def stem(self, event):
        return stem_of(event)

    def f(self, name):
        return self.out / name


def stage_build(paths, force=False):
    run = Run(paths.run)
    ver = RC.verify_now(run.root)
    if ver['exit_code'] != 0:
        print('assemble-report: REFUSED: agenticlat verify does not pass on this run:\n  ' + '\n  '.join(ver['output']))
        return 2
    stem = stem_of(run.summary.get('event'))
    if (paths.out / f'{stem}.release.json').exists() and not force:
        print(f'assemble-report: REFUSED: {paths.out}/{stem}.release.json exists: this report is released. Move the '
              f'folder aside to build a new one.')
        return 2
    paths.out.mkdir(parents=True, exist_ok=True)
    from . import literature as LT
    try:
        rec = RC.build(run, paths.out)
    except LT.Refused as exc:
        print(f'assemble-report: REFUSED: {exc}')
        return 2
    write_json(paths.f('record_data.json'), rec)
    import platform as _pl, numpy as _np, astropy as _ap, matplotlib as _mpl
    from . import __version__ as _lrv
    write_json(paths.f('build_environment.json'),          # the versions the provenance names, bound by the stamp (C180)
               dict(made_utc=utc_now().isoformat(), latent_report=_lrv, python=_pl.python_version(), numpy=_np.__version__,
                    astropy=_ap.__version__, matplotlib=_mpl.__version__, platform=_pl.platform()))
    from .literature import CATALOGUE
    if (paths.run / 'literature' / 'comparison.json').is_file() and not CATALOGUE.is_file():
        print(f'assemble-report: REFUSED: the literature part cites the lessons catalogue and {CATALOGUE} is missing '
              '(audit A010)')
        return 2
    if (paths.run / 'literature' / 'comparison.json').is_file():
        # the campaign catalogue grows with every burst: the report cites its state at build time, so a stamp that
        # reads it stays bound while later bursts append (stamp round 3, GRB 121123B, 10 Dec 2026)
        import shutil
        shutil.copy(CATALOGUE, paths.f('lessons_catalogue_snapshot.md'))
    pf = paths.f('prose.json')
    if pf.exists():
        old = PR.load(pf)
        bad = PR.merge(json.loads(json.dumps(rec)), old)
        if bad:
            print('assemble-report: the existing prose.json does not fit the new record:\n  ' + '\n  '.join(bad))
            return 2
        added = PR.add_missing(old, rec)
        if added:
            write_json(pf, old)
            print(f'build: added {len(added)} empty prose slot(s) to {pf}: {", ".join(added)}')
        print(f'build: kept the existing prose slots in {pf}')
    else:
        write_json(pf, PR.scaffold(rec))
        print(f'build: wrote the prose scaffold {pf}')
    print(f'build: record {paths.f("record_data.json")} ({len(rec["parts"])} parts, '
          f'{len(rec["cited_run_files"])} run files read)')
    return 0


def stage_freeze(paths, notes, label=None):
    from . import literature as LT
    try:
        path, p0 = LT.freeze(paths.run, notes, label)
    except LT.Refused as exc:
        print(f'freeze: REFUSED: {exc}')
        return 2
    print(f'freeze: {path} written (read-only): {p0["P0_STATUS"]} ({p0["P0_STATUS_EVIDENCE"]}); summary.json sha256 '
          f'{p0["summary_sha256"][:16]}...; engine {p0["engine"]["commit_record"] or "commit not recorded"}, code '
          f'{"unchanged" if p0["engine"]["unchanged_since_run"] else "CHANGED"} since the run')
    for d in p0['disclosures']:
        print(f'freeze: disclosure: {d}')
    for q in p0['qc']:
        print(f'freeze: QC {q["status"]:4s} {q["check"]}: {q["detail"]}')
    print(f'freeze: next: COLLECT (skills/latent-literature/SKILL.md), list only, about {LT.CAP_MINUTES} minutes')
    return 0


def stage_literature(paths):
    from . import literature as LT
    bad, notes = LT.check(paths.run)
    for n in notes:
        print(f'literature: {n}')
    if bad:
        print(f'literature: {len(bad)} problem(s) to fix in {paths.run / "literature"}:')
        for b in bad:
            print(f'  {b}')
        return 4
    print('literature: valid' + ('' if (paths.run / LT.CF).is_file() else ' so far (no comparison.json yet)'))
    return 0


def stage_lessons(paths, catalogue):
    from . import literature as LT
    try:
        added, skipped, cat = LT.append_lessons(paths.run, catalogue)
    except LT.Refused as exc:
        print(f'lessons: REFUSED: {exc}')
        return 2
    print(f'lessons: {len(added)} appended to {cat}' + (f': {", ".join(added)}' if added else '')
          + (f'; {len(skipped)} already there: {", ".join(skipped)}' if skipped else ''))
    print('lessons: proposed skill changes wait for the PI; none is applied')
    return 0


def stage_render(paths):
    rec = json.loads(paths.f('record_data.json').read_text())
    prose = PR.load(paths.f('prose.json'))
    bad = PR.merge(rec, prose)
    if bad:
        print('render: REFUSED:\n  ' + '\n  '.join(bad))
        return 2
    problems = PR.lint(rec)
    if problems:
        print(f'render: the prose slots in {paths.f("prose.json")} are not ready ({len(problems)} problem(s)):')
        for p in problems:
            print('  ' + p)
        return 4
    run = Run(paths.run)
    from . import provenance
    from . import render as RD
    rec['_out_dir'] = str(paths.out)
    rec['provenance'] = provenance.build(run, rec)
    rec.pop('_out_dir')
    stem = stem_of(rec['event'])
    made = utc_now()
    rec['rendered_utc'] = made.isoformat().replace('+00:00', 'Z')
    write_json(paths.f(f'{stem}.json'), rec)
    rec_sha = sha256(paths.f(f'{stem}.json'))
    import os
    text = RD.render(rec, made.strftime('%Y-%m-%d %H:%M UTC'), f'{stem}.json', rec_sha,
                     run_prefix=os.path.relpath(paths.run, paths.out))
    write_json(paths.f('part_lines.json'), RD.part_lines(text))
    paths.f(f'{stem}.unstamped.tex').write_text(text)
    draft = draft_text(text)
    paths.f(f'{stem}_DRAFT.tex').write_text(draft)
    ok, log = LX.compile_pdf(paths.f(f'{stem}_DRAFT.tex'))
    if not ok:
        print('render: pdflatex FAILED on the draft:\n' + log)
        return 1
    probs = LX.log_problems(paths.f(f'{stem}_DRAFT.log'))
    n = LX.pdf_pages(paths.f(f'{stem}_DRAFT.pdf'))
    print(f'render: {paths.f(stem + "_DRAFT.pdf")} ({n} pages); unstamped text {paths.f(stem + ".unstamped.tex")}')
    if probs:
        print('render: the rendered draft lost content:\n  ' + '\n  '.join(probs))
        return 1
    return 0


DRAFT_LINES = {
    '%%STAMP-STATUS%%': r'\textbf{UNSTAMPED DRAFT:} not yet independently verified; not for distribution.',
    '%%STAMP-ISSUES%%': r'\textbf{Independent stamp:} none yet (draft).',
    '%%STAMP-PROV%%': r'\noindent\textbf{Independent stamp:} none yet (draft).',
    '%%STAMP-CLOSING%%': r'\noindent\textbf{Independent stamp:} none yet (draft); this document is not a release.',
}


def draft_text(text):
    out = []
    for line in text.split('\n'):
        out.append(DRAFT_LINES.get(line, line))
    return '\n'.join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='agenticlat assemble-report', description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', required=True, help='the finished, verified run folder')
    ap.add_argument('--stage', default='all',
                    choices=['freeze', 'literature', 'lessons', 'build', 'render', 'stamp', 'import-stamp', 'validate',
                             'release', 'all'])
    ap.add_argument('--note', action='append', default=[],
                    help='freeze: a disclosure the label alone does not carry (repeatable)')
    ap.add_argument('--label', choices=['ARCHIVAL_POSTFIT', 'NONBLIND_CONTAMINATED'],
                    help='freeze: lower the derived blindness label (never raises it); needs a --note saying why')
    ap.add_argument('--catalogue', help='lessons: the campaign catalogue (default notes/CAT231_LESSONS.md)')
    ap.add_argument('--verifier', default='codex', choices=['codex', 'gemini', 'external', 'none'])
    ap.add_argument('--from', dest='from_zip', help='import-stamp: the zip the external verifier returned')
    ap.add_argument('--report-dir', help=f'write here instead of <run>/{OUT_DIRNAME}')
    ap.add_argument('--round', type=int, help='stamp round to validate or release (default: the latest)')
    ap.add_argument('--force', action='store_true', help='build even if a released report exists in the folder')
    a = ap.parse_args(argv)
    paths = Paths(a.out, a.report_dir)
    try:
        if a.stage == 'freeze':
            return stage_freeze(paths, a.note, a.label)
        if a.stage == 'literature':
            return stage_literature(paths)
        if a.stage == 'lessons':
            return stage_lessons(paths, a.catalogue)
        if a.stage in ('build', 'all'):
            code = stage_build(paths, a.force)
            if code or a.stage == 'build':
                return code
        if a.stage in ('render', 'all'):
            code = stage_render(paths)
            if code or a.stage == 'render':
                return code
        from . import stamp as ST
        if a.stage == 'import-stamp':
            from . import external as EX
            if not (a.round and a.from_zip):
                print('import-stamp: REFUSED: give --round N and --from <the returned zip>')
                return 2
            try:
                meta = EX.import_stamp(paths, a.round, a.from_zip)
            except (EX.ImportRefused, OSError, ValueError) as exc:
                print(f'import-stamp: REFUSED: {exc}')
                return 2
            print(f'import-stamp: round {a.round}: {len(meta["files_imported"])} file(s) from {meta["returned_zip"]} '
                  f'(sha256 {meta["returned_zip_sha256"][:16]}...), stamper {meta["stamper"]}; next: --stage validate')
            return 0 if not meta['files_changed_outside_round'] else 1
        if a.stage in ('stamp', 'all'):
            if a.verifier == 'none':
                print('assemble-report: --verifier none: the report stays an UNSTAMPED DRAFT (no release).')
                return 0 if a.stage == 'all' else 2
            if a.verifier == 'external':
                from . import external as EX
                n, zpath, meta = EX.prepare(paths)
                print(f'stamp: round {n}: upload package {zpath} ({meta["package_bytes"] / 1024 ** 2:.1f} MB, '
                      f'{meta["files_in_package"]} files)')
                for x in meta['left_out']:
                    print(f'stamp: left out {x["package_path"]} ({x.get("bytes")} bytes): {x["reason"]}; affects '
                          f'{x.get("claims_affected", "its provenance row")}')
                print(f'stamp: instruction for the verifier: {meta["instruction"]}')
                print(f'stamp: then: --stage import-stamp --round {n} --from stamp_round{n}.zip')
                return 0 if a.stage == 'stamp' else 5
            code = ST.run_verifier(paths, a.verifier)
            if code or a.stage == 'stamp':
                return code
        if a.stage in ('validate', 'all'):
            code = ST.stage_validate(paths, a.round)
            if code or a.stage == 'validate':
                return code
        if a.stage in ('release', 'all'):
            from . import sign as SG
            return SG.stage_release(paths, a.round)
    except RunError as exc:
        print(f'assemble-report: REFUSED: {exc}')
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main())
