"""Photons: per-photon source probabilities from each window's gtsrcprob file -> table, headline photons, Fig B.

Each window's probabilities come from that window's best-fit model (power law + background), as in the
by-hand analyses. Windows are contiguous, so every photon in the analysed span appears exactly once.
"""
import json
from pathlib import Path

import numpy as np

from .util import write_json


def run(req, out, p_min=0.9):
    from astropy.io import fits
    from astropy.table import Table, vstack

    from . import style
    out = Path(out).resolve()
    rep = out / 'report'
    rep.mkdir(exist_ok=True)
    T0, name = float(req['event']['t0_met']), req['event']['name']
    parts = []
    from .likelihood import helper_windows
    files = [f for f in sorted((out / 'fits').glob('*.json')) if not f.stem.endswith('_spectra')]
    helpers = helper_windows(out)
    if any(f.stem not in helpers for f in files):   # automatic binning: use the bins, not INT or the parents
        files = [f for f in files if f.stem not in helpers]
    for f in files:
        d = json.loads(f.read_text())
        pf = d.get('probability_file')
        if d.get('status') != 'ok' or not pf or not Path(pf).is_file():
            continue
        with fits.open(pf) as h:
            ev = h['EVENTS'].data
            assert 'GRB' in ev.columns.names, f'{pf}: no GRB probability column'
            parts.append(Table(dict(window=[d['window']] * len(ev), t=ev['TIME'] - T0,
                                    energy_MeV=ev['ENERGY'].astype(float), P_GRB=ev['GRB'].astype(float),
                                    _ts=[float(d.get('TS') or 0.0)] * len(ev))))
    if not parts:
        print('photons: no probability files')
        return 1
    ph = vstack(parts)
    # Overlapping windows (e.g. catalog GBM/LAT/BEST, or INT and parents without bins) hold the same photon more than
    # once. Keep it once, deterministically on every platform: the copy from the window with the highest TS (the
    # catalogue's BEST notion), ties broken by window name (PI, 6 Dec 2026; cluster pilot lesson S1-8: the former
    # unstable sort kept a platform-dependent copy). np.lexsort is stable; the last key is the primary one.
    order = np.lexsort((np.asarray(ph['window']).astype(str), -np.asarray(ph['_ts'], dtype=float),
                        np.asarray(ph['energy_MeV'], dtype=float), np.asarray(ph['t'], dtype=float)))
    ph = ph[order]
    tt, ee = np.asarray(ph['t'], dtype=float), np.asarray(ph['energy_MeV'], dtype=float)
    first = np.ones(len(ph), bool)
    first[1:] = (tt[1:] != tt[:-1]) | (ee[1:] != ee[:-1])
    ph = ph[first]
    ph.remove_column('_ts')
    assert np.all(np.isfinite(ph['P_GRB'])) and np.all((ph['P_GRB'] >= -1e-6) & (ph['P_GRB'] <= 1 + 1e-6))
    ph.meta.update(event=name, T0_MET=T0, time_convention='t in s from T0_MET',
                   note="P_GRB from gtsrcprob with each window's best-fit model")
    ph.write(rep / 'photons.ecsv', overwrite=True)

    hi = ph[ph['P_GRB'] > p_min]
    first = lambda emin: (lambda s: dict(t=float(s['t']), energy_MeV=float(s['energy_MeV']), P_GRB=float(s['P_GRB']),
                                         window=str(s['window'])))(hi[hi['energy_MeV'] > emin][0]) \
        if np.any(hi['energy_MeV'] > emin) else None
    top = hi[np.argsort(hi['energy_MeV'])[::-1][:10]]
    summ = dict(n_photons=len(ph), n_P_gt=int(len(hi)), p_min=p_min,
                sum_P=float(ph['P_GRB'].sum()),
                max_energy=dict(t=float(top[0]['t']), energy_MeV=float(top[0]['energy_MeV']),
                                P_GRB=float(top[0]['P_GRB']), window=str(top[0]['window'])) if len(top) else None,
                first_above_100MeV=first(100.0), first_above_1GeV=first(1000.0),
                top10=[dict(t=float(r['t']), energy_MeV=float(r['energy_MeV']), P_GRB=float(r['P_GRB'])) for r in top])
    write_json(rep / 'photons_summary.json', summ)

    style.apply_pub_style()
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8.5, 5.8))
    lo = ph['P_GRB'] < 0.1
    ax.scatter(ph['t'][lo], ph['energy_MeV'][lo] / 1e3, s=8, c='0.75', lw=0, label=r'$P_{\rm GRB} < 0.1$', zorder=2)
    sc = ax.scatter(ph['t'][~lo], ph['energy_MeV'][~lo] / 1e3, s=16, c=ph['P_GRB'][~lo], cmap='viridis',
                    vmin=0, vmax=1, lw=0.3, edgecolors='k', zorder=3)
    if summ['max_energy']:
        m = summ['max_energy']
        ax.scatter([m['t']], [m['energy_MeV'] / 1e3], s=220, marker='*', facecolors='none', edgecolors='#c0392b',
                   lw=1.6, zorder=4, label=rf"max. energy ($P>{p_min}$): {m['energy_MeV'] / 1e3:.2f} GeV at {m['t']:.1f} s")
    if np.any((np.asarray(ph['t'], float) > 0) & (np.asarray(ph['energy_MeV'], float) > 0)):
        ax.set_xscale('log')
        ax.set_yscale('log')
    else:                                            # a log axis without a positive value stops the run (as S1-24)
        ax.text(0.5, 0.5, 'no photon after $T_0$ in the fitted windows', ha='center', va='center', transform=ax.transAxes)
        ax.set_ylim(0.1, 1.0)
    ax.set_xlabel(rf'$t - T_0$ [s]   ($T_0$ = MET {T0:.3f})')
    ax.set_ylabel('Photon energy [GeV]')
    cb = fig.colorbar(sc, ax=ax, pad=0.02)
    cb.set_label(r'$P_{\rm GRB}$')
    y0, y1 = ax.get_ylim()
    ax.set_ylim(y0, y1 * 4)                          # headroom so the legend never hides the top photons
    ax.legend(loc='upper right', fontsize=11)
    ax.set_title(name, loc='left', fontsize=16)
    figB = style.save_fig(fig, str(rep / 'figB_photons'))
    print(f"photons: {len(ph)} photons, {len(hi)} with P>{p_min}; max energy "
          f"{summ['max_energy']['energy_MeV']:.0f} MeV at t={summ['max_energy']['t']:.1f} s" if summ['max_energy'] else '')
    return 0
