"""Report for one event: light-curve table, Fig A (flux and index vs time), agent-vs-reference
comparison (table + figure), and the contract response `<out>/summary.json`.

Reads only `<out>/fits/*.json` (the per-window likelihood results) and the request's reference table.
"""
import json
import math
from pathlib import Path

import numpy as np

from .util import sha256, utc_now, write_json


def _num(x):
    return float('nan') if x is None else float(x)


def _windows(out, include_helpers=False):
    rows = []
    for f in (out / 'fits').glob('*.json'):
        if f.stem.endswith('_spectra'):
            continue
        d = json.loads(f.read_text())
        r = d['row']
        rows.append(dict(
            bin=int(r['bin']), name=d['window'], t0=float(r['tstart_s']), t1=float(r['tstop_s']),
            status=d['status'], n_events=int(d.get('n_events', r['n_events'])),
            good_time_s=_num(d.get('good_time_s', r.get('good_time_s'))),
            TS=_num(d.get('TS')), upper_limit=bool(d.get('is_upper_limit', False)),
            TS_bkg_constrained=_num(d.get('TS_bkg_constrained')),
            detection_depends_on_background=bool(d.get('detection_depends_on_background')),
            optimizer=str(d.get('optimizer') or ''),
            index=_num(d.get('index')), index_err=_num(d.get('index_err')),
            photon_flux=_num(d.get('photon_flux')), photon_flux_err=_num(d.get('photon_flux_err')),
            photon_flux_ul=_num(d.get('photon_flux_ul')),
            energy_flux=_num(d.get('energy_flux')), energy_flux_err=_num(d.get('energy_flux_err')),
            energy_flux_ul=_num(d.get('energy_flux_ul')),
            Npred=_num(d.get('Npred')), n_P_gt_0p9=int(d.get('n_photons_P_gt_0p9') or 0),
            max_photon_MeV=_num(d.get('highest_photon_energy_MeV')),
            index_free=any(p['source'] == 'GRB' and p['name'] == 'Index' for p in d.get('parameters') or []),
            index_at_bound=any(w.startswith('GRB.Index at bound') for w in d.get('warnings') or []),
            warnings='; '.join(d.get('warnings') or [])))
    rows = sorted(rows, key=lambda r: r['bin'])
    # INT and the probability parents of automatic binning are not light-curve points
    from .likelihood import helper_windows
    helpers = helper_windows(out)
    if include_helpers:
        return rows
    # only light-curve windows: a faint burst can have none (too few photons with P > p_min for one bin); the
    # helpers used to be returned then and counted as light-curve points (catalogue pilot, GRB 140323A, 5 Dec 2026)
    return [r for r in rows if r['name'] not in helpers]


def _comparison_block(ref_info, cmp_rows):
    """Comparison medians with a denominator per metric (3rd v3 review, F10): TS over all paired windows; flux only over
    windows that are a detection in both analyses; index only where the agent fitted the index freely and not at a limit. A median ratio
    is an offset, not an accuracy: the 16th-84th percentile range is given beside it."""
    def stats(vals):
        v = np.asarray([x for x in vals if np.isfinite(x)], float)
        if not len(v):
            return None, None, 0
        return float(np.median(v)), [float(np.percentile(v, 16)), float(np.percentile(v, 84))], int(len(v))
    ts_m, ts_r, n_ts = stats([c['TS_ratio'] for c in cmp_rows])
    fl_m, fl_r, n_fl = stats([c['flux_ratio'] for c in cmp_rows
                              if not c.get('agent_upper_limit') and not c.get('ref_upper_limit')])
    idx = [abs(c['index_diff_sigma']) for c in cmp_rows
           if c['index_free'] and not c.get('index_at_bound') and np.isfinite(c['index_diff_sigma'])]
    return dict(reference=ref_info.get('label'), n_matched=len(cmp_rows),
                median_TS_ratio=ts_m, TS_ratio_16_84=ts_r, n_TS=n_ts,
                median_flux_ratio=fl_m, flux_ratio_16_84=fl_r, n_flux=n_fl,
                n_flux_excluded_upper_limit=sum(bool(c.get('agent_upper_limit') or c.get('ref_upper_limit'))
                                                for c in cmp_rows),
                max_abs_index_diff_sigma=float(max(idx)) if idx else None, n_index=len(idx),
                note='flux medians exclude windows that are upper limits in either analysis; a median ratio is an '
                     'offset between two analyses that share photons, not an accuracy')


def _xpos(t0, t1):
    """Plot position on a log time axis: geometric mid, or half the window if it starts at T0."""
    x = math.sqrt(t0 * t1) if t0 > 0 else 0.5 * t1
    lo = t0 if t0 > 0 else 0.5 * x
    return x, x - lo, t1 - x


def _flux_cols(kind):
    return ('energy_flux', 'energy_flux_err', 'energy_flux_ul') if kind == 'energy' else \
           ('photon_flux', 'photon_flux_err', 'photon_flux_ul')


DETECT_TS, DETECT_NP, DETECT_P = 25.0, 3, 0.9


def detection_claim(out, an):
    """'LAT detection' is a separate, stricter claim than a light-curve point (TS >= ts_detect): TS >= 25 in ONE window
    fixed before the fit and >= 3 photons with P > 0.9 in it (2nd LAT GRB catalogue, 2019ApJ...878...52A Sect. 3.3:
    TS = 25 is > 5 sigma for one test; quality cut N(P>0.9) >= 3). The window is analysis.detection_window, else the
    integrated window INT. No trials correction: position and window are fixed in advance, unlike the catalogue's
    blind search. TS_bkg_constrained is reported beside TS."""
    crit = dict(TS_min=DETECT_TS, n_P_gt_0p9_min=DETECT_NP,
                rule='TS >= 25 and >= 3 photons with P > 0.9 in one window fixed before the fit (2019ApJ...878...52A '
                     'Sect. 3.3); light-curve points use the weaker TS >= ts_detect; an operational criterion for a '
                     'window chosen in advance, not an unconditional 5-sigma claim')
    name = an.get('detection_window') or ('INT' if (out / 'fits' / 'INT.json').exists() else None)
    if not name:
        return dict(status='not evaluated', reason='no integrated window (INT) and no analysis.detection_window', **crit)
    f = out / 'fits' / f'{name}.json'
    if not f.exists():
        return dict(status='not evaluated', window=name, reason=f'window {name} was not fitted', **crit)
    d = json.loads(f.read_text())
    if d.get('status') != 'ok' or d.get('TS') is None:
        return dict(status='not evaluated', window=name, reason=f"fit status {d.get('status')}", **crit)
    n_hi = None
    pf = d.get('probability_file')
    if pf and Path(pf).is_file():
        from astropy.io import fits
        with fits.open(pf) as h:
            n_hi = int(np.sum(np.asarray(h['EVENTS'].data['GRB'], float) > DETECT_P))
    ts, tsb = float(d['TS']), d.get('TS_bkg_constrained')
    if n_hi is None:
        status = 'not evaluated'
    else:
        status = 'established' if ts >= DETECT_TS and n_hi >= DETECT_NP else 'not established'
    res = dict(status=status, window=name, span_s=[d['row']['tstart_s'], d['row']['tstop_s']], TS=ts,
               TS_bkg_constrained=tsb, n_P_gt_0p9=n_hi, **crit)
    if n_hi is None:
        res['reason'] = 'no probability file for the window'
    if status == 'established' and tsb is not None and tsb < DETECT_TS:
        res['depends_on_background'] = True
    return res


def _t0_scan_range(evj):
    """Range of the late decay index over the stored T0 scan, beside its statistical error (review answer d: report
    statistical error, T0 sensitivity and model adequacy separately)."""
    scan = evj.get('t0_scan') or []
    if not scan:
        return None
    late = 'alpha2' if evj.get('preferred') == 'BPL' else 'alpha_PL'
    vals = [s.get(late) for s in scan if s.get(late) is not None and np.isfinite(s.get(late))]
    if not vals:
        return None
    stat = evj['BPL'].get('alpha2_err') if late == 'alpha2' else evj['PL'].get('alpha_err')   # chi^2 or profile block
    return dict(index=late, min=float(min(vals)), max=float(max(vals)), n_shifts=len(vals),
                shift_range_s=[scan[0]['t0_shift_s'], scan[-1]['t0_shift_s']], statistical_err=stat)


def _flux_label(kind, emin, emax):
    band = f'{emin / 1e3:g}–{emax / 1e3:g} GeV'
    return (rf'$F_E$ ({band}) [erg cm$^{{-2}}$ s$^{{-1}}$]' if kind == 'energy'
            else rf'$F_{{\rm ph}}$ ({band}) [cm$^{{-2}}$ s$^{{-1}}$]')


def run(req, out, run_status=None, stages=None):
    """run_status: 'running' (intermediate call in the chain), 'complete' or 'partial' (final call); None for a
    standalone report, which keeps the previous run_status if there is one."""
    from astropy.table import Table

    from . import style
    out = Path(out).resolve()
    rep = out / 'report'
    rep.mkdir(exist_ok=True)
    an, ev = req['analysis'], req['event']
    emin, emax = float(an['emin_mev']), float(an['emax_mev'])
    rows = _windows(out)
    all_rows = _windows(out, include_helpers=True)
    if not all_rows:
        print('report: no fitted windows')
        return 1
    no_lc_reason = None
    if not rows:
        bj = out / 'prepare' / 'binning.json'
        b = json.loads(bj.read_text()) if bj.exists() else {}
        no_lc_reason = ((f"no light-curve bins: {(b.get('bayesian_blocks') or {}).get('n_input')} input events for "
                         f"the Bayesian blocks in the span" if b.get('bayesian_blocks') else
                         f"no light-curve bins: {b.get('n_photons_P_gt_pmin')} photons with P > "
                         f"{(b.get('params') or {}).get('p_min')} in the span, a bin needs >= {b.get('n_min_used')}")
                        if b else 'no light-curve windows')
    from .likelihood import all_windows
    summ_prep = json.loads((out / 'prepare' / 'prepare_summary.json').read_text())
    from .likelihood import helper_windows
    expected = len([w for w in all_windows(out, summ_prep) if w['name'] not in helper_windows(out)])
    intj = out / 'fits' / 'INT.json'
    time_integrated = None
    if intj.exists() and an.get('auto_binning'):
        di = json.loads(intj.read_text())
        time_integrated = {k: di.get(k) for k in ('status', 'TS', 'index', 'index_err', 'photon_flux', 'photon_flux_err',
                                                 'energy_flux', 'energy_flux_err', 'n_events', 'Npred')}
        time_integrated['span_s'] = [di['row']['tstart_s'], di['row']['tstop_s']]
    binning_info = None
    bj = out / 'prepare' / 'binning.json'
    if bj.exists():
        bjd = json.loads(bj.read_text())
        binning_info = dict(scheme=bjd['params']['scheme'], n_min=bjd['n_min_used'], n_bins=len(bjd['windows']),
                            n_photons_P_gt_pmin=bjd['n_photons_P_gt_pmin'])
        if bjd.get('bayesian_blocks'):
            binning_info.update(p0=bjd['params'].get('p0'), bb_input=bjd['params'].get('bb_input'),
                                n_bb_input=bjd['bayesian_blocks'].get('n_input'))
    # a window with no exposure (no good time, or no source response) is set aside: flagged in the light curve with no
    # flux or limit, listed in the issues, and the run still completes (a v8 light curve of the PI's earlier
    # single-burst analysis: one window lies after the ROI reached the zenith limit); any other unaccepted status is a
    # failure
    from .issues import SET_ASIDE
    set_aside = [r['name'] for r in rows if r['status'] in SET_ASIDE]
    failed = [r['name'] for r in rows if r['status'] not in ('ok',) + SET_ASIDE]

    # windows shorter than one row of the spacecraft file get an uncertain exposure (up to 27% for 1-s windows
    # with 30-s rows, GRB 260226A referee test); flag them
    from astropy.io import fits as _fits
    with _fits.open(json.loads((out / 'prepare' / 'prepare_summary.json').read_text())['ft2_path']) as h:
        sc = h['SC_DATA'].data
        cadence = float(np.median(sc['STOP'] - sc['START']))
    for r in rows:
        r['ft2_cadence_s'] = cadence
        r['short_window'] = bool((r['t1'] - r['t0']) < cadence)
    if rows:
        lc = Table(rows=rows)
    else:                                   # keep the columns so later steps can read an empty light curve
        tmpl = dict(all_rows[0], ft2_cadence_s=cadence, short_window=False)
        lc = Table(rows=[tmpl])[:0]
    lc.meta.update(event=ev['name'], T0_MET=float(ev['t0_met']), energy_band_MeV=[emin, emax],
                   irf_key=an['irf_key'], ts_detect=float(an['ts_detect']), made_utc=utc_now(),
                   request_sha256=req['_sha256'],
                   index_convention='dN/dE proportional to E**index (negative index)',
                   time_convention='t0, t1 in s from T0_MET')
    lc_path = rep / 'lightcurve.ecsv'
    lc.write(lc_path, overwrite=True)

    # ---- reference comparison
    ref_info = req.get('reference') or {}
    ref, cmp_rows, kind = None, [], 'photon'
    if ref_info.get('table'):
        ref = Table.read(Path(req['_path']).resolve().parent / ref_info['table'])
        kind = 'energy' if str(ref.meta.get('flux_kind', '')).startswith('energy') else 'photon'
        fcol, ecol, _ = _flux_cols(kind)
        by_name = {r['name']: r for r in rows}
        for rr in ref:
            a = by_name.get(str(rr['name']))
            if a is None:
                continue
            rf, rfe = float(rr['flux']), float(rr['flux_err'])
            af, afe = a[fcol], a[ecol]
            sig_f = math.hypot(afe, rfe) if np.isfinite(afe) else float('nan')
            rie = float(rr['index_err']) if np.isfinite(float(rr['index_err'])) else float('nan')
            sig_i = math.hypot(a['index_err'], rie) if np.isfinite(a['index_err']) and rie > 0 else float('nan')
            cmp_rows.append(dict(
                name=a['name'], t0=a['t0'], t1=a['t1'], n_events=a['n_events'],
                TS_agent=a['TS'], TS_ref=float(rr['TS']), TS_ratio=a['TS'] / float(rr['TS']) if float(rr['TS']) else float('nan'),
                flux_agent=af, flux_agent_err=afe, flux_ref=rf, flux_ref_err=rfe,
                flux_ratio=af / rf if rf else float('nan'), flux_diff_sigma=(af - rf) / sig_f if sig_f else float('nan'),
                index_agent=a['index'], index_agent_err=a['index_err'],
                index_ref=float(rr['index']), index_ref_err=rie,
                index_free=a['index_free'], index_at_bound=a['index_at_bound'],
                index_diff_sigma=(a['index'] - float(rr['index'])) / sig_i
                if a['index_free'] and sig_i and np.isfinite(sig_i) else float('nan'),
                # a window that is an upper limit in either analysis has no flux to compare (3rd v3 review, F10)
                agent_upper_limit=bool(a['upper_limit']),
                ref_upper_limit=bool(float(rr['TS']) < float(an['ts_detect'])) if np.isfinite(float(rr['TS']))
                else False))
        if cmp_rows:
            ct = Table(rows=cmp_rows)
            ct.meta.update(reference=ref_info.get('label'), flux_kind=ref.meta.get('flux_kind'),
                           note='sigma = agent and reference 1-sigma errors added in quadrature; the two '
                                'analyses share most photons, so this overstates the independent error')
            ct.write(rep / 'comparison.ecsv', overwrite=True)

    # ---- figures
    style.apply_pub_style()
    import matplotlib.pyplot as plt
    fcol, ecol, ucol = _flux_cols(kind)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 7.5), sharex=True, gridspec_kw=dict(height_ratios=[1.6, 1], hspace=0.05))
    det = [r for r in rows if r['status'] == 'ok' and not r['upper_limit']]
    uls = [r for r in rows if r['status'] == 'ok' and r['upper_limit'] and np.isfinite(r[ucol])]
    for group, is_ul in ((det, False), (uls, True)):
        if not group:
            continue
        xs = np.array([_xpos(r['t0'], r['t1']) for r in group])
        xerr = [xs[:, 1], xs[:, 2]]
        if is_ul:
            y = np.array([r[ucol] for r in group])
            ax1.errorbar(xs[:, 0], y, xerr=xerr, yerr=0.35 * y, uplims=True, fmt='none',
                         ecolor=style.COLORS['ul'], elinewidth=1.0, label=f'agent 95% UL (TS < {an["ts_detect"]:g})')
        else:
            ax1.errorbar(xs[:, 0], [r[fcol] for r in group], xerr=xerr, yerr=[r[ecol] for r in group], fmt='o',
                         ms=5, color=style.COLORS['agent'], elinewidth=1.0, capsize=0, label='LATENT', zorder=5)
            for sel, kw, lab in (
                    (lambda r: r['index_free'] and not r['index_at_bound'], dict(fmt='o'), None),
                    (lambda r: r['index_free'] and r['index_at_bound'], dict(fmt='o', mfc='white'), 'index at fit limit'),
                    (lambda r: not r['index_free'], dict(fmt='o', mfc='white', color=style.COLORS['ul']),
                     'index fixed (too few photons)')):
                ii = [k for k, r in enumerate(group) if sel(r)]
                if not ii:
                    continue
                col = kw.pop('color', style.COLORS['agent'])
                ax2.errorbar(xs[ii, 0], [group[k]['index'] for k in ii], xerr=[xs[ii, 1], xs[ii, 2]],
                             yerr=[group[k]['index_err'] if group[k]['index_free'] else 0 for k in ii],
                             ms=5, color=col, elinewidth=1.0, capsize=0, zorder=5, label=lab, **kw)
    if cmp_rows:
        xs = np.array([_xpos(c['t0'], c['t1']) for c in cmp_rows])
        lab = ref_info.get('label', 'reference')
        ax1.errorbar(xs[:, 0] * 1.04, [c['flux_ref'] for c in cmp_rows], yerr=[c['flux_ref_err'] for c in cmp_rows],
                     fmt='s', ms=5, mfc='none', color=style.COLORS['reference'], elinewidth=0.9, label=lab, zorder=4)
        ax2.errorbar(xs[:, 0] * 1.04, [c['index_ref'] for c in cmp_rows],
                     yerr=[c['index_ref_err'] if np.isfinite(c['index_ref_err']) else 0 for c in cmp_rows],
                     fmt='s', ms=5, mfc='none', color=style.COLORS['reference'], elinewidth=0.9, zorder=4)
    ax1.set_xscale('log')
    if det or uls:                      # nothing detected or limited: keep linear axes instead of failing
        ax1.set_yscale('log')
    ax1.set_ylabel(_flux_label(kind, emin, emax), fontsize=15)
    ax2.set_ylabel(r'Photon index')
    if any(h.get_label() and not h.get_label().startswith('_') for h in ax2.get_legend_handles_labels()[0]):
        ax2.legend(loc='lower right', fontsize=11)
    ax2.set_xlabel(rf'$t - T_0$ [s]   ($T_0$ = MET {float(ev["t0_met"]):.3f})')
    ax1.legend(loc='lower left')
    ax1.set_title(ev['name'], loc='left', fontsize=16)
    figA = style.save_fig(fig, str(rep / 'figA_lightcurve'))

    figC = []
    if cmp_rows:
        fig, axs = plt.subplots(1, 3, figsize=(15, 4.6), gridspec_kw=dict(wspace=0.32))
        ts_a = np.array([c['TS_agent'] for c in cmp_rows], dtype=float)
        ts_r = np.array([c['TS_ref'] for c in cmp_rows], dtype=float)
        # A log panel needs positive values and limits taken from all windows, else matplotlib stops the run (v1.0.1;
        # campaign lesson S1-24: catalogue runs with the index fixed in every window, or TS = 0, ended without summary.json)
        pos = np.isfinite(ts_a) & np.isfinite(ts_r) & (ts_a > 0) & (ts_r > 0)
        if pos.any():
            axs[0].loglog(ts_r[pos], ts_a[pos], 'o', color=style.COLORS['agent'], ms=6)
            lo = max(1.0, 0.5 * float(np.min(np.r_[ts_a[pos], ts_r[pos]])))
            lim = [lo, max(2 * float(np.max(np.r_[ts_a[pos], ts_r[pos]])), 10 * lo)]
            axs[0].plot(lim, lim, '--', color='0.5', lw=0.9)
            axs[0].set_xlim(lim)
            axs[0].set_ylim(lim)
        else:
            axs[0].text(0.5, 0.5, 'no window with a positive TS\non both sides', ha='center', va='center',
                        transform=axs[0].transAxes)
        axs[0].set_xlabel('TS (reference)')
        axs[0].set_ylabel('TS (LATENT)')
        xs = np.array([_xpos(c['t0'], c['t1'])[0] for c in cmp_rows])
        xlim = ((0.7 * float(np.min(xs)), 1.4 * float(np.max(xs)))
                if len(xs) and np.all(np.isfinite(xs)) and np.min(xs) > 0 else None)
        for ax, key, ylab, ref_line in ((axs[1], 'flux_ratio', 'Flux ratio (agent / reference)', 1.0),
                                        (axs[2], 'index_diff_sigma', r'$\Delta$ index / $\sigma$', 0.0)):
            y = np.array([c[key] for c in cmp_rows])
            if key == 'flux_ratio':
                rel = np.array([math.hypot(c['flux_agent_err'] / c['flux_agent'], c['flux_ref_err'] / c['flux_ref'])
                                if c['flux_agent'] > 0 and c['flux_ref'] > 0 else np.nan for c in cmp_rows])
                ax.errorbar(xs, y, yerr=y * rel, fmt='o', ms=5, color=style.COLORS['agent'], elinewidth=1.0)
            else:
                ax.axhspan(-1, 1, color='0.9', zorder=0)
                ax.plot(xs, y, 'o', ms=5, color=style.COLORS['agent'])
            if not np.isfinite(y).any():
                ax.text(0.5, 0.5, 'no finite value' + (' (index fixed in every window)' if key == 'index_diff_sigma'
                                                       else ''), ha='center', va='center', transform=ax.transAxes)
            ax.axhline(ref_line, ls='--', color='0.5', lw=0.9)
            ax.set_xscale('log')
            if xlim:
                ax.set_xlim(xlim)
            ax.set_xlabel(r'$t - T_0$ [s]')
            ax.set_ylabel(ylab)
        fig.suptitle(f"{ev['name']}: LATENT vs {ref_info.get('label', 'reference')}", fontsize=15, y=1.02)
        figC = style.save_fig(fig, str(rep / 'fig_agent_vs_reference'))

    # ---- contract response (photons and evolution are folded in when they exist)
    products = [lc_path] + ([rep / 'comparison.ecsv'] if cmp_rows else []) + [Path(p) for p in figA + figC]
    extra = {}
    for fname in ('photons.ecsv', 'photons_summary.json', 'figB_photons.png', 'figB_photons.pdf',
                  'evolution.json', 'figC_decay.png', 'figC_decay.pdf'):
        if (rep / fname).exists():
            products.append(rep / fname)
    if (rep / 'photons_summary.json').exists():
        ps = json.loads((rep / 'photons_summary.json').read_text())
        extra.update(max_energy_photon=ps.get('max_energy'), first_photon_above_100MeV=ps.get('first_above_100MeV'),
                     first_photon_above_1GeV=ps.get('first_above_1GeV'))
    # spectral models per window (from the `spectra` step)
    spec_rows = []
    for f in sorted((out / 'fits').glob('*_spectra.json')):
        sj = json.loads(f.read_text())
        if sj['window'] in helper_windows(out) and len(rows) > 1:
            continue
        m = sj['models']
        c = (m.get('PLEC') or {}).get('parameters', {}).get('Cutoff') or {}
        spec_rows.append(dict(window=sj['window'], preferred=sj['preferred'] or 'none',
                              TS_curv_PLEC=(m.get('PLEC') or {}).get('TS_curv', float('nan')),
                              TS_curv_PLEC_nominal_sigma=(m.get('PLEC') or {}).get('TS_curv_nominal_sigma', float('nan')),
                              TS_curv_BPL=(m.get('BPL') or {}).get('TS_curv', float('nan')),
                              cutoff_MeV=c.get('value', float('nan')), cutoff_err_MeV=c.get('error', float('nan')),
                              cutoff_at_bound=bool(c.get('at_bound', False))))
    if spec_rows:
        Table(rows=spec_rows).write(rep / 'spectral_models.ecsv', overwrite=True)
        products.append(rep / 'spectral_models.ecsv')
        extra['spectral_models'] = dict(n_windows=len(spec_rows),
                                        preferred_counts={k: sum(s['preferred'] == k for s in spec_rows)
                                                          for k in ('PL', 'PLEC', 'BPL')},
                                        windows_preferring_curvature=[s['window'] for s in spec_rows
                                                                      if s['preferred'] not in ('PL', 'none')],
                                        windows_without_valid_baseline=[s['window'] for s in spec_rows
                                                                        if s['preferred'] == 'none'],
                                        note='preferred = Delta AIC > 2, a model preference, not a detection of '
                                             'curvature; TS_curv significances are nominal (not calibrated)')
    if (rep / 'soft_component.json').exists():
        sc = json.loads((rep / 'soft_component.json').read_text())
        products.append(rep / 'soft_component.json')
        extra['soft_component'] = dict(flagged=sc.get('flagged'), status=sc.get('status'),
                                       p_value_trials=(sc.get('trials') or {}).get('p_value'),
                                       false_flag_rate_at_null=(sc.get('trials') or {}).get('false_flag_rate_at_null'),
                                       longest_soft_run={k: (sc.get('longest_soft_run') or {}).get(k) for k in
                                                         ('t_start', 't_stop', 'duration_s', 'mean_index', 'mean_index_err')})
    for fname, key in (('timing.json', 'timing'), ('localization.json', 'localization')):
        if (rep / fname).exists():
            products.append(rep / fname)
            j = json.loads((rep / fname).read_text())
            if key == 'timing':
                best = j['aeff_corrected'] if j['aeff_corrected'].get('status') == 'ok' else j['counts']
                extra['timing'] = dict(onset_s=j['onset']['first_photon_s'],
                                       onset_err_s=j['onset'].get('first_photon_err_s'),
                                       onset_window=j['onset'].get('first_photon_window'), T0_source=j['T0_source'],
                                       duration_estimate=('aeff_corrected' if best is j['aeff_corrected'] else
                                                          'counts' if best.get('status') == 'ok' else 'unavailable'),
                                       **{k: best.get(k) for k in ('T05', 'T95', 'T90', 'T95_is_lower_limit')})
            else:
                extra['localization'] = {k: j[k] for k in ('window', 'best_ra_deg', 'best_dec_deg', 'stat_radii_deg',
                                                           'offset_from_request_deg', 'peak_TS')}
                extra['localization'].update({k: j.get(k) for k in ('radius_source', 'radius_reliable')})
    if (rep / 'evolution.json').exists():
        evj = json.loads((rep / 'evolution.json').read_text())
        chi2_fit = dict(preferred=evj['preferred'], PL_alpha=evj['PL']['alpha'],
                        BPL={k: evj['BPL'][k] for k in ('alpha1', 'alpha2', 't_break')} if 'BPL' in evj else None,
                        delta_AIC_PL_minus_BPL=evj.get('delta_AIC_PL_minus_BPL'), converged=evj.get('converged'),
                        T0_scan_range=_t0_scan_range(evj))
        pf = evj.get('profile_fit') or {}
        if pf.get('status') == 'ok':
            main = dict(method='profile likelihood, ' + pf['weighting']['kind'].split(':')[0],
                        preferred=pf['preferred'], PL_alpha=pf['PL']['alpha'], PL_alpha_err=pf['PL']['alpha_err'],
                        PL_alpha_err_minus=pf['PL'].get('alpha_err_minus'),
                        PL_alpha_err_plus=pf['PL'].get('alpha_err_plus'),
                        BPL={k: pf['BPL'].get(k) for k in ('alpha1', 'alpha1_err', 'alpha1_err_minus', 'alpha1_err_plus',
                                                           'alpha2', 'alpha2_err', 'alpha2_err_minus', 'alpha2_err_plus',
                                                           't_break', 't_break_err_minus', 't_break_err_plus')}
                        if 'BPL' in pf else None,
                        delta_AIC_PL_minus_BPL=pf.get('delta_AIC_PL_minus_BPL'), converged=pf['converged'],
                        n_upper_limit_windows=len(pf['upper_limit_windows']), T0_scan_range=_t0_scan_range(pf),
                        outside_grid=[f"{o['model']} {o['window']} {o['side']}" for o in pf.get('outside_grid', [])],
                        errors_note='likelihood-ratio intervals (Delta S = 1): asymptotic, conditional on T0 and the '
                                    'binning; the T0-scan range is a separate systematic, not a Gaussian error')
        else:
            main = dict(method=f"chi2 on flux points (profile fit {pf.get('status', 'absent')})", **chi2_fit)
        extra.update(decay=dict(T0_decay_MET=evj['T0_decay_MET'], T0_decay_source=evj['T0_decay_source'], **main,
                                chi2_fit=chi2_fit))
    ok = [r for r in rows if r['status'] == 'ok']
    from .likelihood import ISO_PRIOR
    allfits = [json.loads(f.read_text()) for f in sorted((out / 'fits').glob('*.json')) if not f.stem.endswith('_spectra')]
    backgrounds = sorted({d.get('TS_background') for d in allfits} - {None})
    ts_note = (f"TS: {'; '.join(backgrounds) or 'background treatment not recorded'}; detections and upper limits use "
               f"TS. TS_bkg_constrained: both models refitted with a Gaussian prior (mean {ISO_PRIOR[0]:g}, sigma "
               f"{ISO_PRIOR[1]:g}) on the isotropic template normalisation (after the 1st LAT GRB catalog, which puts "
               f"such a prior on its BKGE background estimate instead). In windows of seconds the "
               f"isotropic normalisation is not constrained by the data, so TS there depends on this treatment.")
    flips = [r['name'] for r in ok if r['detection_depends_on_background']]
    retried = [f"{d['window']} ({d['optimizer']})" for d in allfits
               if d.get('optimizer') and not str(d['optimizer']).startswith('Minuit')]
    summary = dict(
        status='ok' if not failed and len(rows) == expected else 'incomplete', made_utc=utc_now(),
        event=ev['name'], T0_MET=float(ev['t0_met']), out_dir=str(out),
        steps_done=['check-data', 'prepare', 'fit', 'report'] + [s for s, f in (('photons', 'photons_summary.json'),
                    ('evolution', 'evolution.json'), ('spectra', 'spectral_models.ecsv'), ('timing', 'timing.json'),
                    ('localize', 'localization.json')) if (rep / f).exists()],
        products=[dict(path=str(p), sha256=sha256(p)) for p in products],
        headline=dict(n_windows=len(rows), n_expected=expected, n_detected=len(det), failed=failed,
                      no_exposure=set_aside,
                      TS_max=max((r['TS'] for r in ok), default=None),
                      max_photon_MeV=max((r['max_photon_MeV'] for r in ok if np.isfinite(r['max_photon_MeV'])), default=None),
                      lat_detection=detection_claim(out, an),
                      first_window_detected=det[0]['name'] if det else None,
                      n_detected_bkg_constrained=sum(1 for r in ok if np.isfinite(r['TS_bkg_constrained'])
                                                     and r['TS_bkg_constrained'] >= float(an['ts_detect'])),
                      detection_depends_on_background=[r['name'] for r in ok if r['detection_depends_on_background']],
                      # review answer (c): how many indices are not measurements (fixed, or stuck at a fit limit)
                      index_fixed=[r['name'] for r in det if not r['index_free']],
                      index_at_bound=[r['name'] for r in det if r['index_free'] and r['index_at_bound']],
                      ts_note=ts_note,
                      time_integrated=time_integrated, binning=binning_info, **extra),
        comparison=_comparison_block(ref_info, cmp_rows),
        warnings=[f"{r['name']}: {r['warnings']}" for r in rows if r['warnings']]
        + ([f"{sum(r['short_window'] for r in rows)} windows are shorter than one {cadence:.0f}-s row of the spacecraft "
            f"file: their fluxes are sensitive to the spacecraft-file cadence (in the GRB 260226A test, fluxes from a "
            f"30-s file differed by up to 27% from the 1-s reference); use a 1-s pointing file (data.ft2_fine)"]
           if cadence > 2 and any(r['short_window'] for r in rows) else [])
        + ([f"{len(flips)} window(s) change between detection and upper limit when the isotropic normalisation is "
            f"constrained (TS vs TS_bkg_constrained): {', '.join(flips)}"] if flips else [])
        + ([f"{len(retried)} fit(s) converged only with a fallback optimiser: {', '.join(retried)}"]
           if retried else []))
    prev = json.loads((out / 'summary.json').read_text()) if (out / 'summary.json').exists() else {}
    from .request import effective_sha256
    bj = out / 'prepare' / 'binning.json'
    failed_parents = json.loads(bj.read_text()).get('failed_parents', []) if bj.exists() else []
    psj = out / 'prepare' / 'prepare_summary.json'
    near = (json.loads(psj.read_text()).get('catalog') or {}).get('extended_templates_not_modelled_in_field', []) \
        if psj.exists() else []
    if no_lc_reason:
        summary['warnings'].append(no_lc_reason + ': the run gives the time-integrated result and the detection claim only')
    if set_aside:
        summary['warnings'].append(f"{len(set_aside)} window(s) with no exposure set aside (no flux, no upper limit; "
                                   f"see report/issues.md): {', '.join(set_aside)}")
    if near:
        summary['warnings'].append('extended template source(s) within the field are not in the sky model: '
                                   + ', '.join(x['name'] for x in near))
    lat_det = summary['headline']['lat_detection']
    if det and lat_det['status'] == 'not established':
        summary['warnings'].append(
            f"{len(det)} light-curve point(s) have TS >= {float(an['ts_detect']):g}, but a LAT detection is not "
            f"established in {lat_det['window']} (TS {lat_det['TS']:.1f}, {lat_det['n_P_gt_0p9']} photon(s) with "
            f"P > 0.9; needs TS >= 25 and >= 3): do not claim LAT emission from the light curve alone")
    if lat_det.get('depends_on_background'):
        summary['warnings'].append(f"LAT detection in {lat_det['window']} holds with TS but not with "
                                   f"TS_bkg_constrained ({lat_det['TS_bkg_constrained']:.1f} < 25)")
    if (extra.get('decay') or {}).get('converged') is False:
        summary['warnings'].append(f"decay fit ({extra['decay']['method']}): the preferred model "
                                   f"({extra['decay']['preferred']}) did not converge; do not quote its indices")
    if 'profile fit incomplete' in str((extra.get('decay') or {}).get('method', '')):
        summary['warnings'].append('decay: the profile fit is incomplete (a window has no usable flux profile; see '
                                   'report/evolution.json profile_fit.reason); the decay block shows the chi^2 fit')
    if (extra.get('decay') or {}).get('outside_grid'):
        summary['warnings'].append('decay profile fit: a best model falls outside a window\'s profile grid ('
                                   + ', '.join(extra['decay']['outside_grid']) + '); that term uses the tail '
                                   'continuation, not a likelihood evaluation')
    if (extra.get('localization') or {}).get('radius_reliable') is False:
        summary['warnings'].append('localization: the radius is unreliable (parabolic check failed and no valid TS-map '
                                   'contour from gttsmap or profile_grid; see report/localization.json radius_reason); '
                                   'do not quote it')
    nl = out / 'localization' / 'not_localized.json'
    if nl.exists() and not (rep / 'localization.json').exists():
        summary['localization_status'] = json.loads(nl.read_text())
        summary['warnings'].append('no position: ' + summary['localization_status']['reason'])
    if failed_parents:
        summary['warnings'].append(f'{len(failed_parents)} parent window(s) failed; their photons are not in the bins: '
                                   + ', '.join(f"{f['name']} ({f['n_events']} events)" for f in failed_parents))
    rs = run_status if run_status is not None else prev.get('run_status', 'standalone report')
    if rs == 'complete' and (failed_parents or failed or len(rows) != expected):
        rs = 'partial'
    summary.update(run_status=rs, stages=stages if stages is not None else prev.get('stages'),
                   request_sha256=req['_sha256'], effective_sha256=effective_sha256(req), failed_parents=failed_parents)
    # the issue report (summary.json issues and report/issues.md), from the run folder's own records
    from . import issues as iss
    summary['issues'] = iss.collect(out, req, stages=summary['stages'])
    summary['issues_counts'] = iss.counts(summary['issues'])
    md = rep / 'issues.md'
    md.write_text(iss.render_md(summary['issues'], ev['name'], rs, out))
    summary['issues_file'] = str(md)
    summary['products'].append(dict(path=str(md), sha256=sha256(md)))
    write_json(out / 'summary.json', summary)

    print(f"report: {len(rows)}/{expected} windows, {len(det)} detected, failed={failed or 'none'}"
          + (f", no exposure (set aside)={set_aside}" if set_aside else '')
          + f"; issues {summary['issues_counts']['n_issues']} ({summary['issues_counts']['n_needs_PI_action']} need the "
            f"PI's action): {md}")
    if cmp_rows:
        print(f"{'window':>8} {'t0':>8} {'t1':>8} {'N':>4} {'TS agent':>9} {'TS ref':>7} {'flux ratio':>10} "
              f"{'dF/sig':>7} {'idx agent':>9} {'idx ref':>8} {'dI/sig':>7}")
        for c in cmp_rows:
            print(f"{c['name']:>8} {c['t0']:8.2f} {c['t1']:8.2f} {c['n_events']:4d} {c['TS_agent']:9.1f} {c['TS_ref']:7.1f} "
                  f"{c['flux_ratio']:10.3f} {c['flux_diff_sigma']:7.2f} {c['index_agent']:9.2f} {c['index_ref']:8.2f} "
                  f"{c['index_diff_sigma']:7.2f}")
    return 0 if summary['status'] == 'ok' else 1
