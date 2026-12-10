"""Navigation and good time from the run's own FT2 file, computed READ-ONLY and only for presentation.

The run stores its good-time intervals (prepare/prepare_summary.json gtis_relative_s, made by gtmktime) but no curve of
the pointing history. This module reads the FT2 file the run used (path and sha256 from check_data.json) and draws
the source's boresight angle and zenith angle against time, the zenith limit, the SAA rows and the intervals that the
gtmktime filter and ROI cut would keep. Every number it returns is labelled presentation_only; the run's own GTIs
remain the analysis result and are shown beside it.
"""
import numpy as np

from .util import sha256


def _unit(ra_deg, dec_deg):
    ra, dec = np.radians(ra_deg), np.radians(dec_deg)
    return np.stack([np.cos(dec) * np.cos(ra), np.cos(dec) * np.sin(ra), np.sin(dec)], axis=-1)


def angle_deg(ra1, dec1, ra2, dec2):
    """Great-circle angle between two directions (arrays broadcast), from unit-vector dot products."""
    d = np.sum(_unit(ra1, dec1) * _unit(ra2, dec2), axis=-1)
    return np.degrees(np.arccos(np.clip(d, -1.0, 1.0)))


def intervals(t0, t1, mask, join_tol=1e-3):
    """Merge rows [t0, t1) where mask is true into contiguous intervals (rows that touch within join_tol s)."""
    out = []
    for a, b, m in zip(t0, t1, mask):
        if not m:
            continue
        if out and a - out[-1][1] <= join_tol:
            out[-1][1] = float(b)
        else:
            out.append([float(a), float(b)])
    return out


def clip(ivs, lo, hi):
    return [[max(a, lo), min(b, hi)] for a, b in ivs if min(b, hi) > max(a, lo)]


def compute(ft2_path, t0_met, span_s, ra_deg, dec_deg, roi_deg, zmax_deg, roicut=True, margin_s=0.0):
    """Curves and intervals over span_s (seconds from t0_met) from the FT2 rows that overlap it."""
    from astropy.io import fits
    with fits.open(ft2_path, memmap=True) as h:
        d = h['SC_DATA'].data
        start, stop = np.asarray(d['START'], float), np.asarray(d['STOP'], float)
        lo, hi = t0_met + span_s[0] - margin_s, t0_met + span_s[1] + margin_s
        sel = (stop > lo) & (start < hi)
        at0 = np.flatnonzero((start <= t0_met) & (stop > t0_met))     # the row that holds T0, also when the span starts later
        row0 = {c: float(d[c][at0[0]]) for c in ('RA_SCZ', 'DEC_SCZ', 'RA_ZENITH', 'DEC_ZENITH')} if len(at0) else None
        cols = {c: np.asarray(d[c])[sel] for c in ('RA_SCZ', 'DEC_SCZ', 'RA_ZENITH', 'DEC_ZENITH', 'LAT_GEO',
                                                    'LON_GEO', 'IN_SAA', 'DATA_QUAL', 'LAT_CONFIG', 'LIVETIME')}
        start, stop = start[sel], stop[sel]
    t_a, t_b = start - t0_met, stop - t0_met
    tm = 0.5 * (t_a + t_b)
    theta = angle_deg(cols['RA_SCZ'], cols['DEC_SCZ'], ra_deg, dec_deg)
    zeta = angle_deg(cols['RA_ZENITH'], cols['DEC_ZENITH'], ra_deg, dec_deg)
    saa = cols['IN_SAA'].astype(bool)
    flags = (cols['DATA_QUAL'] > 0) & (cols['LAT_CONFIG'] == 1) & ~saa & (cols['LIVETIME'] > 0)
    roi_ok = (zeta + roi_deg <= zmax_deg) if roicut else np.ones_like(flags)
    good = flags & roi_ok
    span = (float(span_s[0]), float(span_s[1]))
    cadence = float(np.median(t_b - t_a)) if len(t_a) else None
    theta0 = float(np.ravel(angle_deg(row0['RA_SCZ'], row0['DEC_SCZ'], ra_deg, dec_deg))[0]) if row0 else None
    zeta0 = float(np.ravel(angle_deg(row0['RA_ZENITH'], row0['DEC_ZENITH'], ra_deg, dec_deg))[0]) if row0 else None
    return {
        'presentation_only': True,
        'ft2': str(ft2_path), 'ft2_sha256': sha256(ft2_path),
        't0_met': t0_met, 'span_s': list(span), 'roi_deg': roi_deg, 'zmax_deg': zmax_deg, 'roicut': bool(roicut),
        'n_rows': int(len(t_a)), 'cadence_s': cadence,
        'theta_at_T0_deg': theta0,
        'zenith_at_T0_deg': zeta0,
        'theta_range_deg': [float(theta.min()), float(theta.max())] if len(theta) else None,
        'zenith_range_deg': [float(zeta.min()), float(zeta.max())] if len(zeta) else None,
        'saa_intervals_s': clip(intervals(t_a, t_b, saa), *span),
        'roi_beyond_zmax_intervals_s': clip(intervals(t_a, t_b, ~roi_ok), *span) if roicut else [],
        'flag_bad_intervals_s': clip(intervals(t_a, t_b, ~flags), *span),
        'good_intervals_s': clip(intervals(t_a, t_b, good), *span),
        'arrays': {'t_mid': tm, 'theta': theta, 'zenith': zeta, 'saa': saa, 'good': good,
                   'lat_geo': cols['LAT_GEO'].astype(float), 'lon_geo': cols['LON_GEO'].astype(float)},
    }


def gti_agreement(run_gtis, nav_gtis):
    """Largest difference (s) between matched interval edges of the run's GTIs and the presentation intervals, or None
    when the interval counts differ."""
    if len(run_gtis) != len(nav_gtis):
        return None
    if not run_gtis:
        return 0.0
    return float(max(max(abs(a - c), abs(b - d)) for (a, b), (c, d) in zip(run_gtis, nav_gtis)))
