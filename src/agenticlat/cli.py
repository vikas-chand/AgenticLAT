"""Command line: `bin/agenticlat <command> --request req.json --out DIR`.

Exit codes (the plugin contract): 0 ok, 1 failed, 2 refused, 3 awaiting approval.
"""
import argparse
import json
from pathlib import Path
import sys

from . import request as rq


def _req(args):
    try:
        return rq.load(args.request)
    except (rq.RequestError, KeyError, ValueError) as exc:
        print(f'request refused: {exc}')
        raise SystemExit(2)


def reusable(out_dir, request_path):
    """(ok, reason): a finished run may be skipped by `batch` only if its summary says complete, it was made from the
    same resolved request, every listed product verifies (as `verify` does), every input file still has the hash
    check-data recorded, and its fits were made by this package code and these Fermitools packages (3rd review,
    finding 5: the request hashes alone used to suffice)."""
    from . import request as rq
    from . import verify
    from .util import code_sha256, fermitools_versions, sha256
    out = Path(out_dir)
    ps = verify.product_states(out)
    if ps is None:
        return False, 'no summary.json'
    states, bad, s = ps
    try:
        req = rq.load(request_path)
    except Exception as exc:
        return False, f'request does not load: {exc}'
    if s.get('run_status') != 'complete':
        return False, f"run_status {s.get('run_status')!r}"
    if s.get('request_sha256') != req['_sha256'] or s.get('effective_sha256') != rq.effective_sha256(req):
        return False, 'made from another request or other resolved settings'
    if not s.get('products'):
        return False, 'summary lists no products'
    if bad:
        return False, f"{len(bad)} product(s) {', '.join(sorted({b[0] for b in bad}))}"
    cd = out / 'check_data.json'
    files = json.loads(cd.read_text()).get('files', []) if cd.exists() else []
    if not files:
        return False, 'no check_data.json input record'
    for f in files:
        p = Path(f.get('path', ''))
        if not p.is_file() or sha256(p) != f.get('sha256'):
            return False, f"input {f.get('role')} changed or missing ({p.name})"
    fits_ = [json.loads(f.read_text()) for f in sorted((out / 'fits').glob('*.json')) if not f.stem.endswith('_spectra')]
    idents = [d.get('identity') or {} for d in fits_]
    if not idents or any(i.get('code_sha256') != code_sha256() for i in idents):
        return False, 'fits made by other package code'
    if any(i.get('fermitools') != fermitools_versions() for i in idents):
        return False, 'fits made with other Fermitools packages'
    return True, 'complete, verified, same request, inputs, code and Fermitools'


def is_complete(out_dir, request_path):
    """Kept for callers: True only if `reusable` says so."""
    return reusable(out_dir, request_path)[0]


def _positive_int(x):
    """--jobs: 0 or a negative count would leave the fit queue waiting forever."""
    n = int(x)
    if n < 1:
        raise argparse.ArgumentTypeError(f'must be a positive integer, not {x}')
    return n


class _Tee:
    """sys.stdout that also keeps the last lines printed, so a refusal's reason reaches the issue report."""

    def __init__(self, stream, keep=40):
        self.stream, self.keep, self.lines, self._buf = stream, keep, [], ''

    def write(self, x):
        self.stream.write(x)
        self._buf += x
        *done, self._buf = self._buf.split('\n')
        self.lines = (self.lines + done)[-self.keep:]
        return len(x)

    def flush(self):
        self.stream.flush()

    def __getattr__(self, name):
        return getattr(self.stream, name)


def _sub(argv):
    """Run a step in its own process (steps that chdir or hold pyLikelihood state stay isolated)."""
    import subprocess
    return subprocess.run([sys.executable, '-B', '-u', '-m', 'agenticlat'] + argv).returncode


def main(argv=None):
    ap = argparse.ArgumentParser(prog='agenticlat', description=__doc__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('check-data', 'prepare', 'fit', 'bin', 'spectra', 'report', 'photons', 'evolution', 'timing',
                 'soft', 'localize', 'run'):
        p = sub.add_parser(name)
        p.add_argument('--request', required=True)
        p.add_argument('--out', required=True)
        if name in ('fit', 'spectra', 'localize', 'run'):
            p.add_argument('--window', help='only this window (fit, spectra, localize)')
        if name in ('fit', 'spectra', 'bin'):
            p.add_argument('--jobs', type=_positive_int, default=4)
        if name in ('localize', 'run'):
            p.add_argument('--emin-loc', type=float, default=200.0, help='localisation energy cut in MeV (default 200)')
            p.add_argument('--jobs', type=_positive_int, default=4)
        if name in ('evolution', 'timing', 'run'):
            p.add_argument('--t0-met', type=float,
                           help=('timing origin (MET); default: event.trigger_met, evolution.t0_met or event T0'
                                 if name == 'timing' else
                                 'decay-fit time origin (MET); default: evolution.t0_met or event T0. In run it sets '
                                 'the decay origin only; the timing origin comes from the request'))
            p.add_argument('--t0-source', help='where --t0-met comes from (recorded in the output)')
    p = sub.add_parser('present')
    p.add_argument('--out', required=True)
    p.add_argument('--step', required=True)
    p.add_argument('--opener', required=True, help='JSON file with the four opener parts')
    p.add_argument('--by', required=True)
    p.add_argument('products', nargs='+')
    p = sub.add_parser('approve')
    p.add_argument('--out', required=True)
    p.add_argument('--step', required=True)
    p.add_argument('--by', required=True)
    p = sub.add_parser('catalog-requests', help='write benchmark requests from the LAT GRB catalog table')
    p.add_argument('--catalog', required=True)
    p.add_argument('--data-root', required=True, help='folder with one sub-folder per trigger (bnYYMMDDFFF)')
    p.add_argument('--out', required=True)
    p.add_argument('--bn', nargs='*', help='only these triggers')
    p.add_argument('--catalog-xml', help='4FGL XML for the field sources')
    p = sub.add_parser('batch', help='run several requests, one output folder each; finished runs are skipped')
    p.add_argument('requests', nargs='+')
    p.add_argument('--out-root', required=True)
    p.add_argument('--jobs', type=_positive_int, default=4)
    p = sub.add_parser('catalog-compare', help='population comparison of finished benchmark runs with the catalog')
    p.add_argument('--runs', required=True)
    p.add_argument('--catalog', required=True)
    p.add_argument('--out', required=True)
    p = sub.add_parser('verify', help='check that the products in summary.json are unchanged since the run')
    p.add_argument('--out', required=True)
    p = sub.add_parser('status')
    p.add_argument('--out', required=True)
    p = sub.add_parser('ext', help='run an unreviewed extension (extensions/<name>/run.py) on a verified, finished run')
    p.add_argument('name')
    p.add_argument('--out', required=True)
    argv = list(sys.argv[1:] if argv is None else argv)
    ext_rest = []
    if argv and argv[0] == 'ext' and '--' in argv:          # everything after -- belongs to the extension
        i = argv.index('--')
        argv, ext_rest = argv[:i], argv[i + 1:]
    args = ap.parse_args(argv)
    if getattr(args, 'out', None):
        args.out = str(Path(args.out).resolve())   # steps may chdir; every later path must be absolute

    if args.cmd == 'check-data':
        from . import data
        return data.run(_req(args), args.out)
    if args.cmd == 'prepare':
        from . import prepare
        return prepare.run(_req(args), args.out)
    if args.cmd == 'fit':
        from . import likelihood
        req = _req(args)
        if args.window:
            return likelihood.fit_window(req, args.out, args.window)
        return likelihood.fit_all(req, args.out, jobs=args.jobs)
    if args.cmd == 'report':
        from . import report
        return report.run(_req(args), args.out)
    if args.cmd == 'bin':
        from . import binning
        return binning.run(_req(args), args.out, jobs=args.jobs)
    if args.cmd == 'spectra':
        from . import spectral
        req = _req(args)
        if args.window:
            return spectral.refit_window(req, args.out, args.window)
        return spectral.run(req, args.out, jobs=args.jobs)
    if args.cmd == 'soft':
        from . import soft
        return soft.run(_req(args), args.out)
    if args.cmd == 'timing':
        from . import timing
        return timing.run(_req(args), args.out, t0_met=args.t0_met, t0_source=args.t0_source)
    if args.cmd == 'localize':
        from . import localize
        return localize.run(_req(args), args.out, window=args.window, emin_loc=args.emin_loc)
    if args.cmd == 'photons':
        from . import photons
        return photons.run(_req(args), args.out)
    if args.cmd == 'evolution':
        from . import evolution
        return evolution.run(_req(args), args.out, t0_met=args.t0_met, t0_source=args.t0_source)
    if args.cmd == 'run':
        # Autonomous chain. Required steps stop the run on failure; optional steps are recorded and the run goes on.
        # summary.json carries run_status: 'running' mid-chain, then 'complete' or 'partial' (with the failed steps).
        # A refusal or a failed required step stops the run; either way the issue report (report/issues.md, and
        # summary.json when the folder has none) tells the researcher what happened and what to decide.
        import contextlib
        from . import binning, data, evolution, issues, likelihood, photons, prepare, report, soft, spectral, timing
        try:
            req = rq.load(args.request)
        except (rq.RequestError, KeyError, ValueError) as exc:
            print(f'request refused: {exc}')
            rec = dict(step='request', reason=str(exc)[:600], suggested_fix=issues.suggested_fix('request', str(exc)))
            path = issues.write_standalone(args.out, None, 'refused', {'request': 2}, refusal=rec)
            print(f'run: refused at request; issue report {path}')
            return 2
        auto = req['analysis'].get('auto_binning')
        stages = {}
        required = [('check-data', lambda: data.run(req, args.out)), ('prepare', lambda: prepare.run(req, args.out)),
                    ('fit-INT', lambda: likelihood.fit_all(req, args.out, jobs=1, names=['INT']) if auto else 0),
                    ('bin', lambda: binning.run(req, args.out, jobs=args.jobs)),
                    ('fit', lambda: likelihood.fit_all(req, args.out, jobs=args.jobs,
                                                       names=likelihood.lightcurve_names(args.out))),
                    ('report', lambda: report.run(req, args.out, run_status='running', stages=stages))]
        for name, step in required:
            tee = _Tee(sys.stdout)
            with contextlib.redirect_stdout(tee):
                code = step()
            stages[name] = code
            if code == 1 and name == 'fit':
                # failed light-curve windows are set aside (each with its optimiser attempts in report/issues.md); the
                # run goes on and ends partial (PI, 5 Dec 2026: bounded analysis)
                print('run: light-curve window(s) failed; set aside, the run goes on (it will be partial)')
                continue
            sj = Path(args.out) / 'summary.json'
            if code == 1 and name == 'report' and sj.exists() and json.loads(sj.read_text()).get('status') == 'incomplete':
                continue                                  # the report was written; windows are missing (run partial)
            if code:
                if code == 2:
                    rec = issues.refusal_record(name, args.out, tee.lines)
                    path = issues.write_standalone(args.out, req, 'refused', stages, refusal=rec)
                    print(f'run: required step {name} refused (exit 2): {rec["reason"][:200]}; issue report {path}')
                else:
                    path = issues.write_standalone(args.out, req, 'failed', stages)
                    print(f'run: required step {name} failed (exit {code}); stopping; issue report {path}')
                return code
        optional = [('spectra', lambda: spectral.run(req, args.out, jobs=args.jobs)),
                    ('photons', lambda: photons.run(req, args.out)),
                    ('evolution', lambda: evolution.run(req, args.out, t0_met=args.t0_met, t0_source=args.t0_source)),
                    ('timing', lambda: timing.run(req, args.out)),        # own origin, independent of the decay T0
                    ('soft', lambda: soft.run(req, args.out)),
                    ('localize', lambda: _sub(['localize', '--request', req['_path'], '--out', args.out,
                                               '--emin-loc', str(args.emin_loc)]))]
        for name, step in optional:
            try:
                stages[name] = step()
            except Exception as exc:              # an optional step must never hide its failure
                print(f'run: optional step {name} raised {exc!r}')
                stages[name] = 1
        bad = [n for n, c in stages.items() if c]
        report.run(req, args.out, run_status='partial' if bad else 'complete', stages=stages)
        final = json.loads((Path(args.out) / 'summary.json').read_text())
        why = ([f'failed steps: {", ".join(bad)}'] if bad else []) + \
              ([f"failed parent windows: {', '.join(f['name'] for f in final.get('failed_parents', []))}"]
               if final.get('failed_parents') else [])
        print(f"run: {final['run_status']}" + (f" ({'; '.join(why)})" if why else ''))
        ic = final.get('issues_counts') or {}
        print(f"run: issues {ic.get('n_issues', 0)} ({ic.get('n_needs_PI_action', 0)} need the PI's action): "
              f"{final.get('issues_file')}")
        return 0
    if args.cmd == 'catalog-requests':
        from . import catalog
        made, _ = catalog.make_requests(args.catalog, args.data_root, args.out, bns=args.bn, catalog_xml=args.catalog_xml)
        return 0 if made else 1
    if args.cmd == 'catalog-compare':
        from . import catalog
        return catalog.compare(args.runs, args.catalog, args.out)
    if args.cmd == 'batch':
        codes = {}
        for r in args.requests:
            o = Path(args.out_root) / Path(r).stem
            ok, why = reusable(o, r)
            if ok:
                print(f'batch: {o.name} skipped: {why}')
                codes[o.name] = 0
                continue
            if (o / 'summary.json').exists():
                print(f'batch: {o.name} not reused ({why}); running it again (fit caches refuse stale results)')
            codes[o.name] = _sub(['run', '--request', r, '--out', str(o), '--jobs', str(args.jobs)])
            print(f'batch: {o.name} -> exit {codes[o.name]}')
        bad = {k: v for k, v in codes.items() if v}
        print(f'batch: {len(codes) - len(bad)} of {len(codes)} runs ok' + (f'; not ok: {bad}' if bad else ''))
        return 1 if bad else 0
    if args.cmd == 'verify':
        from . import verify
        return verify.run(args.out)
    if args.cmd == 'ext':
        from . import extensions
        return extensions.run_extension(args.name, args.out, ext_rest)
    from . import gates
    if args.cmd == 'present':
        return gates.present(args.out, args.step, args.opener, args.products, args.by)
    if args.cmd == 'approve':
        return gates.approve(args.out, args.step, args.by)
    if args.cmd == 'status':
        return gates.status(args.out)
    return 1


if __name__ == '__main__':
    sys.exit(main())
