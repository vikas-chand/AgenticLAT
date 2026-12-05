#!/usr/bin/env python3
"""Is the TS surface near the best position parabolic? A read-only check of finished runs' localizations.

localize.py gives statistical radii from the local Hessian of TS (finite differences, 0.03 deg steps). For a parabolic
surface, the TS drop at an offset r is 4.605 (r / r90)^2. Each run also records the TS at the requested position, so
the measured drop there can be compared with the parabolic prediction. When the prediction exceeds the measured drop
several times over and the offset exceeds r90, the surface has a narrow core on a broad plateau (a few high-energy
photons) and the Hessian radius understates the uncertainty.

  python scripts/localization_consistency.py runs/v8 runs/pilot_v8 [--out FILE.json] [--factor 3]
"""
import argparse
import glob
import json
from pathlib import Path


def check(f, factor):
    d = json.loads(Path(f).read_text())
    r90, off, dts = d['stat_radii_deg']['0.9'], d['offset_from_request_deg'], d['delta_TS_request']
    pred = 4.605 * (off / r90) ** 2
    bad = off > r90 and pred > factor * max(dts, 1.0)
    return dict(run=str(Path(f).parents[1]), window=d.get('window'), n_events=d.get('n_events'), r90_deg=r90,
                offset_deg=off, delta_TS_request=dts, delta_TS_if_parabolic=pred, parabolic=not bad)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('roots', nargs='+')
    ap.add_argument('--out')
    ap.add_argument('--factor', type=float, default=3.0)
    a = ap.parse_args(argv)
    rows = [check(f, a.factor) for r in a.roots for f in sorted(glob.glob(f'{r}/*/report/localization.json'))]
    for x in rows:
        print(f"{x['run']:45s} N={x['n_events']:4d} r90={x['r90_deg']:.3f} off={x['offset_deg']:.3f} "
              f"dTS={x['delta_TS_request']:7.2f} parabolic-pred={x['delta_TS_if_parabolic']:8.1f}"
              f"{'' if x['parabolic'] else '  NOT PARABOLIC'}")
    n_bad = sum(not x['parabolic'] for x in rows)
    print(f'{len(rows) - n_bad} of {len(rows)} consistent with a parabolic TS surface (factor {a.factor:g})')
    if a.out:
        Path(a.out).write_text(json.dumps(dict(factor=a.factor, rows=rows), indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
