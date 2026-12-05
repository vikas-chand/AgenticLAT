#!/usr/bin/env python3
"""Small-sample check of the decay preferences: AICc from each run's report/evolution.json (read-only).

AICc = AIC + 2k(k+1)/(n-k-1) with k = 2 (PL) and 4 (BPL) and n = windows in the decay fit, so
Delta AICc = Delta AIC - [2*4*5/(n-5) - 2*2*3/(n-3)]. The engine applies its preference rule to AIC; this reports AICc.

  python scripts/aicc_check.py runs/pilot_v8/*_auto runs/v8/GRB260226A_auto runs/v8/GRB260226A_bb runs/v8/Banerjee_bins \
      runs/v8/GRB261029A_auto_limb > runs/pilot_v8/aicc_check.txt
"""
import json
import sys
from pathlib import Path


def corr(k, n):
    return 2 * k * (k + 1) / (n - k - 1)


def main(runs):
    print('AICc check of decay preferences (PL k=2, BPL k=4; n = windows in the decay fit), from report/evolution.json')
    for r in runs:
        f = Path(r) / 'report' / 'evolution.json'
        if not f.exists():
            continue
        pf = json.loads(f.read_text()).get('profile_fit') or {}
        n, d = len(pf.get('fitted_windows') or []), pf.get('delta_AIC_PL_minus_BPL')
        name = '/'.join(Path(r).parts[-2:])
        if d is None or n < 6:
            print(f'{name:32s} n={n:2d}  no BPL comparison (preferred {pf.get("preferred")})')
            continue
        dc = d - (corr(4, n) - corr(2, n))
        print(f'{name:32s} n={n:2d}  dAIC={d:7.2f}  dAICc={dc:7.2f}  BPL kept: {"yes" if dc > 2 else "no"}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
