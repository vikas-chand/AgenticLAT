"""Light-curve figure for one automatic run (flux on top, photon index below), used by fig_261029A_auto_lightcurve.py
and fig_260226A_auto_lightcurve.py.

What is plotted reproduces Fig A of the engine, src/agenticlat/report.py run() (lines 256-305 at the paper commit):
  * data: <run>/report/lightcurve.ecsv; times t0, t1 in s from the run's T0_MET (table meta, = request event.t0_met);
  * x = geometric mid of the window (report._xpos), horizontal bars to the window edges;
  * detections (status ok, not upper_limit): photon_flux with photon_flux_err;
  * upper limits (status ok, upper_limit, finite photon_flux_ul): a downward arrow from photon_flux_ul spanning 35% of
    the value, as in the engine (none occur in the two paper runs);
  * index panel, detections only: index free and away from a limit (filled), at a fit limit (open), fixed (open grey,
    no vertical bar);
  * no reference points: the automatic runs have no reference table (asserted).
Styling only differs from the engine: PlotHelper style at print size, units in parentheses, no title.
"""
import numpy as np
from matplotlib.ticker import FixedLocator, NullFormatter, FuncFormatter

import latent_figstyle as S
plt = S.plt


def plain_log_ticks(axis, ticks):
    """Label a short log axis at the given values with plain numbers."""
    axis.set_major_locator(FixedLocator(ticks))
    axis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:g}'))
    axis.set_minor_formatter(NullFormatter())


def sci_log_ticks(axis, ticks):
    """Label a log axis at the given values as a x 10^b."""
    def fmt(v, _):
        e = int(np.floor(np.log10(v) + 1e-9))
        m = v / 10 ** e
        return rf'$10^{{{e}}}$' if abs(m - 1) < 1e-6 else rf'${m:g}\times10^{{{e}}}$'
    axis.set_major_locator(FixedLocator(ticks))
    axis.set_major_formatter(FuncFormatter(fmt))
    axis.set_minor_formatter(NullFormatter())


def make(run, stem, xlabel, xlim, xticks, ylim_flux, yticks_flux, ylim_index, span=None, height=3.05):
    """run: run folder (Path); span: dict(t0, t1, label, label_x, panel) for a light grey band (or None)."""
    from astropy.table import Table
    S.setup()
    rep = run / 'report'
    assert not (rep / 'comparison.ecsv').exists(), 'this run has a reference table; Fig A would show it'
    lc = Table.read(rep / 'lightcurve.ecsv')
    emin, emax = (float(v) for v in lc.meta['energy_band_MeV'])
    band = f'{emin / 1e3:g}–{emax / 1e3:g} GeV'
    ok = np.asarray(lc['status']) == 'ok'
    ul = np.asarray(lc['upper_limit'], bool)
    det = lc[ok & ~ul]
    uls = lc[ok & ul & np.isfinite(np.asarray(lc['photon_flux_ul'], float))]

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(S.canvas(S.COL_W), height), sharex=True, layout='constrained',
                                   gridspec_kw=dict(height_ratios=[1.55, 1]))
    fig.get_layout_engine().set(h_pad=S.W_PAD, hspace=0.0, w_pad=S.W_PAD)
    if span:
        for ax in (ax1, ax2):
            ax.axvspan(span['t0'], span['t1'], color=S.SHADE, lw=0, zorder=0)
        tx = span['panel']
        (ax1 if tx == 'top' else ax2).text(span['label_x'], span['label_y'], span['label'], fontsize=S.pt(11),
                                           style='italic', color='0.35', ha='center', va='center',
                                           rotation=span.get('rotation', 0),
                                           transform=(ax1 if tx == 'top' else ax2).get_xaxis_transform())
    ms, mew, elw = S.pt(7), S.pt(1.1), S.pt(1.3)
    hdl = {}
    if len(det):
        xs = np.array([S.xpos(float(a), float(b)) for a, b in zip(det['t0'], det['t1'])])
        hdl['det'] = ax1.errorbar(xs[:, 0], np.asarray(det['photon_flux'], float), xerr=[xs[:, 1], xs[:, 2]],
                                  yerr=np.asarray(det['photon_flux_err'], float), fmt='o', ms=ms, mfc=S.tint(S.C_LATENT),
                                  mec=S.C_LATENT, mew=mew, ecolor=S.C_LATENT, elinewidth=elw, capsize=0, zorder=5,
                                  label='LATENT')
        free = np.asarray(det['index_free'], bool)
        bound = np.asarray(det['index_at_bound'], bool)
        for key, sel, kw in (('idx_free', free & ~bound, dict(mfc=S.tint(S.C_LATENT), mec=S.C_LATENT, ecolor=S.C_LATENT)),
                             ('idx_bound', free & bound, dict(mfc='white', mec=S.C_LATENT, ecolor=S.C_LATENT)),
                             ('idx_fixed', ~free, dict(mfc='white', mec=S.C_GREY, ecolor=S.C_GREY))):
            if not np.any(sel):
                continue
            yerr = np.where(free[sel], np.asarray(det['index_err'], float)[sel], 0.0)
            hdl[key] = ax2.errorbar(xs[sel, 0], np.asarray(det['index'], float)[sel], xerr=[xs[sel, 1], xs[sel, 2]],
                                    yerr=yerr, fmt='o', ms=ms, mew=mew, elinewidth=elw, capsize=0, zorder=5, **kw)
    if len(uls):
        xs = np.array([S.xpos(float(a), float(b)) for a, b in zip(uls['t0'], uls['t1'])])
        y = np.asarray(uls['photon_flux_ul'], float)
        hdl['ul'] = ax1.errorbar(xs[:, 0], y, xerr=[xs[:, 1], xs[:, 2]], yerr=0.35 * y, uplims=True, fmt='none',
                                 ecolor=S.C_GREY, elinewidth=elw, label='95% upper limit')
    ax1.set_xscale('log')
    ax1.set_yscale('log')
    ax1.set_xlim(*xlim)
    ax1.set_ylim(*ylim_flux)
    ax2.set_ylim(*ylim_index)
    plain_log_ticks(ax2.xaxis, xticks)
    sci_log_ticks(ax1.yaxis, yticks_flux)
    ax1.set_ylabel(rf'$F_{{\rm ph}}$, {band} (cm$^{{-2}}$ s$^{{-1}}$)')
    ax2.set_ylabel('Photon index')
    ax2.set_xlabel(xlabel)
    fig.align_ylabels([ax1, ax2])
    if 'idx_bound' in hdl or 'idx_fixed' in hdl:
        ax2.legend([hdl[k] for k in ('idx_bound', 'idx_fixed') if k in hdl],
                   [l for k, l in (('idx_bound', 'index at fit limit'), ('idx_fixed', 'index fixed')) if k in hdl],
                   loc='lower right')
    if 'ul' in hdl:
        ax1.legend(loc='lower left')
    pdf = S.savefig(fig, stem)
    return fig, (ax1, ax2), hdl, pdf


def check(name, run, hdl, axes, span=None, span_src=None):
    """Plotted values against lightcurve.ecsv (csv reader) and summary.json."""
    ck = S.Check(name)
    rep = run / 'report'
    rows = S.read_ecsv_plain(rep / 'lightcurve.ecsv')
    summ = S.read_json(run / 'summary.json')
    det = [r for r in rows if r['status'] == 'ok' and not r['upper_limit']]
    uls = [r for r in rows if r['status'] == 'ok' and r['upper_limit'] and np.isfinite(r['photon_flux_ul'])]
    ck.count('light-curve windows in the table vs summary.json n_windows', len(rows), summ['headline']['n_windows'])
    ck.count('detections in the table vs summary.json n_detected', len(det), summ['headline']['n_detected'])
    ck.true(f"table T0_MET equals summary.json T0_MET ({summ['T0_MET']})",
            abs(S.ecsv_meta(rep / 'lightcurve.ecsv', 'T0_MET') - summ['T0_MET']) < 1e-6)
    d = S.errorbar_arrays(hdl['det']) if 'det' in hdl else dict(x=np.array([]))
    ck.count('flux points (detections)', len(d['x']), len(det))
    exp = np.array([S.xpos(r['t0'], r['t1']) for r in det])
    ck.close('flux x (geometric window mid, s from T0)', d['x'], exp[:, 0])
    ck.close('flux x-bar ends = window edges t0, t1', np.r_[d['xlo'], d['xhi']], [r['t0'] for r in det] + [r['t1'] for r in det])
    ck.close('photon_flux', d['y'], [r['photon_flux'] for r in det])
    ck.close('photon_flux_err (bar half-length)', np.r_[d['yhi'] - d['y'], d['y'] - d['ylo']],
             [r['photon_flux_err'] for r in det] * 2, rtol=1e-9)
    n_idx = 0
    for key, sel in (('idx_free', lambda r: r['index_free'] and not r['index_at_bound']),
                     ('idx_bound', lambda r: r['index_free'] and r['index_at_bound']),
                     ('idx_fixed', lambda r: not r['index_free'])):
        want = [r for r in det if sel(r)]
        got = S.errorbar_arrays(hdl[key]) if key in hdl else dict(x=np.array([]), y=np.array([]))
        ck.count(f'index points, {key}', len(got['x']), len(want))
        n_idx += len(got['x'])
        if want:
            ck.close(f'index, {key}', got['y'], [r['index'] for r in want])
            ck.close(f'index x, {key}', got['x'], [S.xpos(r['t0'], r['t1'])[0] for r in want])
            if key != 'idx_fixed':
                ck.close(f'index_err, {key}', got['yhi'] - got['y'], [r['index_err'] for r in want], rtol=1e-9)
    ck.count('index points in all', n_idx, len(det))
    got_ul = S.errorbar_arrays(hdl['ul']) if 'ul' in hdl else dict(x=np.array([]))
    ck.count('upper limits', len(got_ul.get('x_from_bars', got_ul.get('x', []))), len(uls))
    ax1 = axes[0]
    xl = ax1.get_xlim()
    ck.true(f'every window inside the x range {xl[0]:g}-{xl[1]:g} s',
            all(xl[0] <= r['t0'] and r['t1'] <= xl[1] for r in det))
    yl = ax1.get_ylim()
    ck.true('every flux bar inside the y range', bool(np.all(d['ylo'] >= yl[0]) and np.all(d['yhi'] <= yl[1])))
    yl2 = axes[1].get_ylim()
    ck.true('every index bar inside the y range',
            all(yl2[0] <= r['index'] - r['index_err'] and r['index'] + r['index_err'] <= yl2[1] for r in det))
    if span is not None:
        ck.close('shaded span edges', [span['t0'], span['t1']], span_src)
    S.layout_check(ck, axes[0].figure)
    return ck
