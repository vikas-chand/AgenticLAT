"""Command line: `bin/agenticlat <command> --request req.json --out DIR`.

Exit codes (the plugin contract): 0 ok, 1 failed, 2 refused, 3 awaiting approval.
"""
import argparse
import sys

from . import request as rq


def _req(args):
    try:
        return rq.load(args.request)
    except (rq.RequestError, KeyError, ValueError) as exc:
        print(f'request refused: {exc}')
        raise SystemExit(2)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='agenticlat', description=__doc__)
    sub = ap.add_subparsers(dest='cmd', required=True)
    for name in ('check-data', 'prepare', 'fit', 'report', 'run'):
        p = sub.add_parser(name)
        p.add_argument('--request', required=True)
        p.add_argument('--out', required=True)
        if name in ('fit', 'run'):
            p.add_argument('--window', help='fit only this window (fit)')
            p.add_argument('--jobs', type=int, default=4)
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
    p = sub.add_parser('status')
    p.add_argument('--out', required=True)
    args = ap.parse_args(argv)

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
    if args.cmd == 'run':
        from . import data, likelihood, prepare, report
        req = _req(args)
        for step in (lambda: data.run(req, args.out), lambda: prepare.run(req, args.out),
                     lambda: likelihood.fit_all(req, args.out, jobs=args.jobs), lambda: report.run(req, args.out)):
            code = step()
            if code:
                return code
        return 0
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
