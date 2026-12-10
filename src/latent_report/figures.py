"""Presentation figures the run did not store: navigation, ground track, sky position and the soft-spectrum screen.

Each figure is drawn only from values already in the run's files (or, for navigation, from the run's FT2 read for
presentation) and is written to <run>/assembled_report/figures/. The run's own figures (figA, figB, figC) are shown as
they are and never redrawn.
"""
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Circle  # noqa: E402

from latent_plot import COLORS, save_to as save_fig  # noqa: E402  (the PI's PlotHelper style; PI, 6 Dec 2026)
from latent_plot import apply_style as apply_pub_style  # noqa: E402

GTI_COLOR = '#2e8b57'
SAA_COLOR = '0.55'


def _bands(ax, ivs, color, alpha, label=None, hatch=None):
    for i, (a, b) in enumerate(ivs):
        ax.axvspan(a, b, color=color, alpha=alpha, lw=0, hatch=hatch, label=label if i == 0 else None)


def navigation(nav, run_gtis, event, path_stem):
    """Source boresight angle and zenith angle against time, the ROI edge, the zenith limit, SAA rows and GTIs."""
    apply_pub_style()
    plt.rcParams['path.simplify'] = False                 # the curves must follow the FT2 values (stamp C041)
    a = nav['arrays']
    fig, ax = plt.subplots(figsize=(9.5, 5.6))
    _bands(ax, run_gtis, GTI_COLOR, 0.13, 'GTI of the run (gtmktime)')
    _bands(ax, nav['saa_intervals_s'], SAA_COLOR, 0.35, 'FT2 IN_SAA')
    ax.plot(a['t_mid'], a['theta'], color=COLORS['agent'], lw=1.6, label=r'boresight angle $\theta$')
    ax.plot(a['t_mid'], a['zenith'], color=COLORS['reference'], lw=1.6, label=r'zenith angle $\zeta$')
    if nav['roicut']:
        ax.plot(a['t_mid'], a['zenith'] + nav['roi_deg'], color=COLORS['reference'], lw=1.0, ls='--',
                label=rf"ROI-cut quantity, $\zeta + {nav['roi_deg']:g}^\circ$")
    ax.axhline(nav['zmax_deg'], color='k', lw=1.0, ls=':', label=rf"zenith limit {nav['zmax_deg']:g}$^\circ$")
    ax.set_xlim(*nav['span_s'])
    ax.set_ylim(0, 180)
    ax.set_xlabel(rf"$t - T_0$ [s]   ($T_0$ = MET {nav['t0_met']:.3f})")
    ax.set_ylabel('angle to the source [deg]')
    ax.set_title(event, loc='left')
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.16), ncol=3, fontsize=11, frameon=False)
    return save_fig(fig, path_stem)


def ground_track(nav, event, path_stem):
    """The spacecraft's geographic track over the span, coloured by time; SAA rows and good-time rows marked."""
    apply_pub_style()
    a = nav['arrays']
    lon = np.where(a['lon_geo'] > 180, a['lon_geo'] - 360, a['lon_geo'])
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    ax.scatter(lon[a['good']], a['lat_geo'][a['good']], s=28, color=GTI_COLOR, alpha=0.25, lw=0,
               label='rows in good time', rasterized=True)
    sc = ax.scatter(lon, a['lat_geo'], c=a['t_mid'], s=2, cmap='viridis', rasterized=True)
    if a['saa'].any():
        ax.scatter(lon[a['saa']], a['lat_geo'][a['saa']], s=6, color='#c0392b', label='IN_SAA rows', rasterized=True)
    cb = fig.colorbar(sc, ax=ax, pad=0.01)
    cb.set_label(r'$t - T_0$ [s]')
    ax.set_xlim(-180, 180)
    ax.set_ylim(-30, 30)
    ax.set_xlabel('geographic longitude [deg]')
    ax.set_ylabel('latitude [deg]')
    ax.set_title(event, loc='left')
    ax.legend(loc='lower left', fontsize=11, markerscale=3)
    return save_fig(fig, path_stem)


def _tsmap_offsets(tsmap_file, ra0, dec0):
    from astropy.io import fits
    from astropy.wcs import WCS
    import warnings
    with fits.open(tsmap_file) as h, warnings.catch_warnings():
        warnings.simplefilter('ignore')
        img = np.asarray(h[0].data, float)
        w = WCS(h[0].header)
    ny, nx = img.shape
    yy, xx = np.mgrid[0:ny, 0:nx]
    ra, dec = w.all_pix2world(xx, yy, 0)
    dx = ((ra - ra0 + 180) % 360 - 180) * np.cos(np.radians(dec0)) * 60
    dy = (dec - dec0) * 60
    return dx, dy, img


def sky(loc, event, path_stem, tsmap_file=None):
    """Best position, its statistical circles, the request position and, when the run made one, the gttsmap TS map."""
    apply_pub_style()
    ra0, dec0 = loc['best_ra_deg'], loc['best_dec_deg']
    rq_ra, rq_dec = loc['request_position_deg']
    fig, ax = plt.subplots(figsize=(6.8, 6.2))
    radii = loc['stat_radii_deg']
    extent = 60 * max(1.6 * radii['0.95'], 1.5 * loc['offset_from_request_deg'], 0.05)
    if tsmap_file is not None:
        dx, dy, img = _tsmap_offsets(tsmap_file, ra0, dec0)
        dts = np.nanmax(img) - img
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            pc = ax.pcolormesh(dx, dy, img, shading='nearest', cmap='Greys', rasterized=True)
        cb = fig.colorbar(pc, ax=ax, pad=0.01, fraction=0.05)
        cb.set_label('TS (gttsmap)')
        for lev, ls, cl in ((2.30, '-', '68'), (4.61, '--', '90'), (5.99, ':', '95')):
            ax.contour(dx, dy, dts, levels=[lev], colors=['#1f4e9c'], linestyles=[ls], linewidths=1.3)
            ax.plot([], [], color='#1f4e9c', ls=ls, lw=1.3, label=rf'TS map, $\Delta$TS = {lev:.2f} ({cl}%)')
        extent = max(extent, float(np.nanmax(np.abs(dx))))
    for cl, ls in (('0.68', '-'), ('0.9', '--'), ('0.95', ':')):
        ax.add_patch(Circle((0, 0), 60 * radii[cl], fill=False, ec=COLORS['reference'], ls=ls, lw=1.6,
                            label=f'{float(cl) * 100:.0f}% radius (gtfindsrc)'))
    ax.plot(0, 0, marker='+', ms=14, mew=2, color=COLORS['reference'], ls='none', label='best position')
    rdx = ((rq_ra - ra0 + 180) % 360 - 180) * np.cos(np.radians(dec0)) * 60
    rdy = (rq_dec - dec0) * 60
    ax.plot(rdx, rdy, marker='x', ms=10, mew=2, color='k', ls='none', label='request position')
    ax.set_xlim(extent, -extent)
    ax.set_ylim(-extent, extent)
    ax.set_aspect('equal')
    ax.set_xlabel(r'$\Delta\alpha\,\cos\delta$ [arcmin] (east to the left)')
    ax.set_ylabel(r'$\Delta\delta$ [arcmin]')
    ax.set_title(event, loc='left')
    ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.13), ncol=2, fontsize=10, frameon=False)
    return save_fig(fig, path_stem)


def soft_screen(rows, soft, event, t0_label, path_stem):
    """Fitted photon index per light-curve window with the screen's thresholds and its longest soft run."""
    apply_pub_style()
    fig, ax = plt.subplots(figsize=(9.0, 4.8))
    t = np.array([0.5 * (r['t0'] + r['t1']) for r in rows])
    xerr = np.array([0.5 * (r['t1'] - r['t0']) for r in rows])
    idx = np.array([r['index'] for r in rows])
    err = np.array([r['index_err'] for r in rows])
    run = soft.get('longest_soft_run') or {}
    if run.get('t_start') is not None:
        ax.axvspan(run['t_start'], run['t_stop'], color='#c0392b', alpha=0.12, lw=0, label='longest soft run')
    ax.errorbar(t, idx, xerr=xerr, yerr=err, fmt='o', color=COLORS['agent'], ms=5, lw=1.2, label='fitted index')
    c = soft.get('criteria') or {}
    if 'gamma_soft' in c:
        ax.axhline(c['gamma_soft'], color='k', ls='--', lw=1, label=rf"$\gamma_\mathrm{{soft}} = {c['gamma_soft']:g}$")
    if 'gamma_mean' in c:
        ax.axhline(c['gamma_mean'], color='k', ls=':', lw=1, label=rf"$\gamma_\mathrm{{mean}} = {c['gamma_mean']:g}$")
    ax.set_xscale('log')
    ax.set_xlabel(rf'$t - T_0$ [s]   ({t0_label})')
    ax.set_ylabel('photon index')
    ax.set_title(event, loc='left')
    ax.legend(loc='lower right', fontsize=11, ncol=2)
    return save_fig(fig, path_stem)
