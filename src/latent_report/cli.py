"""bin/agenticlat assemble-report --out <run> [--stage ...] [--verifier codex|none]

Stages (each refuses rather than guesses; the default `all` runs every stage that can run):
  build     verify the run, read its products, draw the presentation figures, write the data record and a prose
            scaffold (assembled_report/prose.json) with the intent of every slot
  render    lint the prose (filled slots, LaTeX-ready, every number in the part's data), write the machine record
            LATENT_report_<event>.json, the unstamped LaTeX and the DRAFT PDF
  stamp     send the stamp brief to the verifier platform (Codex), which re-derives every claim with its own code and
            writes stamp/round<N>/stamp.json and STAMP.md; every call is recorded under verification/.
            With --verifier external: write the upload package stamp/round<N>/LATENT_stamp_package_<event>_round<N>.zip
            for a verifier the code cannot call (ChatGPT on the web) and stop
  import-stamp  unpack the zip the external verifier returned (--round N --from ZIP) into round<N>/, expected files
            only, and record it
  validate  check the stamp record's form and its bindings (validate.json); never its verdicts
  release   with a valid stamp of 0 FAIL: sign, fill the stamp lines and compile LATENT_report_<event>.pdf;
            with any FAIL: compile the report marked UNSTAMPED with the FAIL items in its issues section

Exit codes: 0 done, 1 failed, 2 refused (the run does not verify, or a stage's precondition is not met),
3 the verifier platform is unavailable (the report stays an unstamped draft), 4 waiting for the prose slots,
5 waiting for the external verifier's stamp.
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
    rec = RC.build(run, paths.out)
    write_json(paths.f('record_data.json'), rec)
    pf = paths.f('prose.json')
    if pf.exists():
        old = PR.load(pf)
        bad = PR.merge(json.loads(json.dumps(rec)), old)
        if bad:
            print('assemble-report: the existing prose.json does not fit the new record:\n  ' + '\n  '.join(bad))
            return 2
        print(f'build: kept the existing prose slots in {pf}')
    else:
        write_json(pf, PR.scaffold(rec))
        print(f'build: wrote the prose scaffold {pf}')
    print(f'build: record {paths.f("record_data.json")} ({len(rec["parts"])} parts, '
          f'{len(rec["cited_run_files"])} run files read)')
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
                    choices=['build', 'render', 'stamp', 'import-stamp', 'validate', 'release', 'all'])
    ap.add_argument('--verifier', default='codex', choices=['codex', 'external', 'none'])
    ap.add_argument('--from', dest='from_zip', help='import-stamp: the zip the external verifier returned')
    ap.add_argument('--report-dir', help=f'write here instead of <run>/{OUT_DIRNAME}')
    ap.add_argument('--round', type=int, help='stamp round to validate or release (default: the latest)')
    ap.add_argument('--force', action='store_true', help='build even if a released report exists in the folder')
    a = ap.parse_args(argv)
    paths = Paths(a.out, a.report_dir)
    try:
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
            code = ST.run_codex(paths)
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
