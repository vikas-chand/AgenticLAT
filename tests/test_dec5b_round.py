"""PI, 5 Dec 2026, second engine round: (1) a capped gttsmap map replaced by the PI's earlier profile_grid.run_map
(byte copy), (2) Bayesian blocks on all events of the request's event file, as s01h_lat_bb_parents.py, (3) the issue
report (summary.json issues, report/issues.md), with windows without exposure set aside. No Fermitools needed: the
Fermitools objects are fakes, and the run folders are synthetic.
"""
import contextlib
import hashlib
import io
import json
import math
import os
import sys
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

import numpy as np

from support import ROOT, FileCase, minimal_request

from agenticlat import binning, cli, issues, localize as loc, request

def _profile_grid_source():
    """The original of profile_grid.py (it lies outside the repository): the environment variable
    AGENTICLAT_PROFILE_GRID_SOURCE, else the key profile_grid_source of the git-ignored local/paths.json; None when
    neither names a path."""
    p = os.environ.get('AGENTICLAT_PROFILE_GRID_SOURCE')
    if not p:
        try:
            p = json.loads((ROOT / 'local' / 'paths.json').read_text()).get('profile_grid_source')
        except (OSError, ValueError, AttributeError):
            p = None
    return Path(p).expanduser() if p else None


PG_SOURCE = _profile_grid_source()
PG_COPY = ROOT / 'src' / 'agenticlat' / 'profile_grid.py'


def _fits():
    from astropy.io import fits
    return fits


def write_ft1(path, times, energies, T0, gti, dss=None, ra=None, dec=None):
    """Events at (ra, dec) per event; by default all at (10, 20), the position of support.minimal_request."""
    fits = _fits()
    n = len(times)
    cols = [fits.Column(name='TIME', format='D', array=np.asarray(times, float) + T0),
            fits.Column(name='ENERGY', format='E', array=np.asarray(energies, float)),
            fits.Column(name='RA', format='E', array=np.full(n, 10.0) if ra is None else np.asarray(ra, float)),
            fits.Column(name='DEC', format='E', array=np.full(n, 20.0) if dec is None else np.asarray(dec, float))]
    ev = fits.BinTableHDU.from_columns(cols, name='EVENTS')
    for k, (typ, val) in enumerate((dss or [('BIT_MASK(EVENT_CLASS,65544,P8R3)', '1:1'),
                                            ('POS(RA,DEC)', 'circle(10,20,12)')]), 1):
        ev.header[f'DSTYP{k}'] = typ
        ev.header[f'DSVAL{k}'] = val
    g = fits.BinTableHDU.from_columns([fits.Column(name='START', format='D', array=[a + T0 for a, _ in gti]),
                                       fits.Column(name='STOP', format='D', array=[b + T0 for _, b in gti])], name='GTI')
    fits.HDUList([fits.PrimaryHDU(), ev, g]).writeto(path)


def write_ft2(path, T0, t_lo, t_hi, zenith_of_t):
    """1-s spacecraft rows; the source sits at (0, 0) and the zenith at (zenith_of_t(t), 0), so its zenith angle is
    zenith_of_t(t)."""
    fits = _fits()
    st = np.arange(t_lo, t_hi, 1.0)
    cols = [fits.Column(name='START', format='D', array=st + T0), fits.Column(name='STOP', format='D', array=st + 1 + T0),
            fits.Column(name='RA_ZENITH', format='E', array=[zenith_of_t(t) for t in st]),
            fits.Column(name='DEC_ZENITH', format='E', array=np.zeros(len(st))),
            fits.Column(name='IN_SAA', format='L', array=np.zeros(len(st), bool)),
            fits.Column(name='DATA_QUAL', format='I', array=np.ones(len(st), int)),
            fits.Column(name='LAT_CONFIG', format='I', array=np.ones(len(st), int)),
            fits.Column(name='LIVETIME', format='D', array=np.full(len(st), 0.9))]
    fits.HDUList([fits.PrimaryHDU(), fits.BinTableHDU.from_columns(cols, name='SC_DATA')]).writeto(path)


# ------------------------------------------------------------------------------------------------ 1. profile_grid
class ProfileGridCopyTests(unittest.TestCase):
    def test_byte_copy_and_header(self):
        data = PG_COPY.read_bytes()
        head, body = data.split(b'\n', 7)[:7], data.split(b'\n', 7)[7]
        text = b'\n'.join(head).decode()
        self.assertIn("SOURCE: the PI's earlier analysis tools (profile_grid.py)", text)
        self.assertIn('72671d4179f2d0daf666eb663f5fef5f', text)          # md5 of the source
        self.assertEqual(hashlib.md5(body).hexdigest(), '99b38ff91e8be79ebf99e4c850ea2e22')
        listed = ROOT / 'notes' / 'release_forbidden.txt'           # git-ignored: present on the PI's machine only
        forbid = [x.strip() for x in listed.read_text().splitlines()
                  if x.strip() and not x.startswith('#')] if listed.is_file() else []
        for f in forbid:
            self.assertNotIn(f.encode(), data)

    @unittest.skipUnless(PG_SOURCE is not None and PG_SOURCE.is_file(),
                         'the original of profile_grid.py is not named here (AGENTICLAT_PROFILE_GRID_SOURCE or '
                         'local/paths.json) or not on this machine')
    def test_body_equals_source_lines_4_on(self):
        src = PG_SOURCE.read_bytes()
        self.assertEqual(hashlib.md5(src).hexdigest(), '72671d4179f2d0daf666eb663f5fef5f')
        self.assertEqual(src.split(b'\n', 3)[3], PG_COPY.read_bytes().split(b'\n', 7)[7])


class FakeParam:
    def __init__(self, v, lo, hi, scale=1.0):
        self.v, self.lo, self.hi, self.scale = v, lo, hi, scale

    def getValue(self):
        return self.v

    def getScale(self):
        return self.scale

    def getBounds(self):
        return (self.lo, self.hi)


class FakeGridLike:
    """The pyLikelihood calls profile_grid.row makes, with a TS surface 50 - 4.605 (r / 0.2 deg)^2."""

    def __init__(self, params):
        self.params, self.dir, self.null = params, (0., 0.), -100.0
        self.logLike = types.SimpleNamespace(value=lambda: self.null + 0.5 * (50 - 4.605 * (
            math.hypot(self.dir[0] - 10., self.dir[1] - 20.) / 0.2) ** 2))

    def addSource(self, src):
        self.dir = src.dir

    def optimize(self, **kw):
        pass

    def fit(self, **kw):
        pass

    def deleteSource(self, name):
        return types.SimpleNamespace(dir=self.dir, setDir=None)

    def __getitem__(self, name):
        return types.SimpleNamespace(funcs={'Spectrum': types.SimpleNamespace(getParam=lambda n: self.params[n])})


class FakeSrc:
    def __init__(self):
        self.dir = None

    def setDir(self, ra, dec, *a):
        self.dir = (ra, dec)


def fake_pl():
    return types.SimpleNamespace(NewMinuit=lambda logLike: types.SimpleNamespace(getRetCode=lambda: 0),
                                 PointSource_cast=lambda s: FakeSrc() if s.setDir is None else s)


class ProfileGridInterfaceTests(FileCase):
    def test_row_reads_powerlaw_prefactor_and_index(self):
        """The copied row() takes Prefactor and Index from the GRB spectrum: a PowerLaw works, the engine's PowerLaw2
        (Integral, Index) does not; hence write_profile_model."""
        from agenticlat import profile_grid as pg
        pl_params = dict(Prefactor=FakeParam(2.0, 1e-6, 1e4, 1e-9), Index=FakeParam(-2.3, -6, 0.01))
        like = FakeGridLike(pl_params)
        with mock.patch.object(pg, 'STATE', (like, FakeSrc(), like.null, fake_pl())):
            iy, vals, codes, pars, null = pg.row((4, [(10., 20.), (10.2, 20.)]))
        self.assertEqual((iy, codes, null), (4, [0, 0], like.null))
        self.assertAlmostEqual(vals[0], 50.0)
        self.assertAlmostEqual(vals[0] - vals[1], 4.605, places=2)
        self.assertAlmostEqual(pars[0][0], 2e-9)
        like2 = FakeGridLike(dict(Integral=FakeParam(1, 0, 1000, 1e-3), Index=FakeParam(-2.3, -6, 0.01)))
        with mock.patch.object(pg, 'STATE', (like2, FakeSrc(), like2.null, fake_pl())):
            with self.assertRaises(KeyError):
                pg.row((0, [(10., 20.)]))

    def test_powerlaw2_prefactor(self):
        for idx in (-2.4, -1.0, -3.1):
            pref = loc.powerlaw2_prefactor(2.5e-3, idx, 100., 1e5)
            e = np.geomspace(100., 1e5, 20001)
            f = pref * (e / 1000.) ** idx
            integral = float(np.sum(0.5 * (f[1:] + f[:-1]) * np.diff(e)))
            self.assertAlmostEqual(integral / 2.5e-3, 1.0, places=4)

    def _best_xml(self, index_free='1'):
        p = self.base / 'model_best.xml'
        p.write_text(f'''<?xml version="1.0" ?>
<source_library title="source library">
  <source name="GRB" type="PointSource">
    <spectrum type="PowerLaw2">
      <parameter name="Integral" free="1" value="2.5" scale="0.001" min="0" max="1000"/>
      <parameter name="Index" free="{index_free}" value="-2.4" scale="1" min="-6" max="0.01"/>
      <parameter name="LowerLimit" free="0" value="100" scale="1" min="20" max="200000"/>
      <parameter name="UpperLimit" free="0" value="100000" scale="1" min="20" max="500000"/>
    </spectrum>
    <spatialModel type="SkyDirFunction">
      <parameter free="0" max="360" min="-360" name="RA" scale="1" value="10"/>
      <parameter free="0" max="90" min="-90" name="DEC" scale="1" value="20"/>
    </spatialModel>
  </source>
  <source name="IsotropicTemplate" type="DiffuseSource">
    <spectrum file="iso.txt" type="FileFunction">
      <parameter free="1" max="10" min="0.1" name="Normalization" scale="1" value="1.3"/>
    </spectrum>
    <spatialModel type="ConstantValue"><parameter free="0" max="10" min="0" name="Value" scale="1" value="1"/></spatialModel>
  </source>
</source_library>''')
        return p

    def test_write_profile_model(self):
        out = self.base / 'att' / 'model_fitted.xml'
        out.parent.mkdir()
        spec = loc.write_profile_model(self._best_xml(), 10.3, 19.8, out)
        root = ET.parse(out).getroot()
        grb = [s for s in root.findall('source') if s.get('name') == 'GRB'][0]
        self.assertEqual(grb.find('spectrum').get('type'), 'PowerLaw')
        par = {p.get('name'): p.attrib for p in grb.find('spectrum').findall('parameter')}
        self.assertEqual(set(par), {'Prefactor', 'Index', 'Scale'})
        self.assertEqual((par['Prefactor']['scale'], par['Prefactor']['min'], par['Prefactor']['max']), ('1e-09', '1e-06', '10000'))
        self.assertEqual((par['Index']['min'], par['Index']['max'], par['Index']['free']), ('-6', '0.01', '1'))
        self.assertEqual(float(par['Scale']['value']), 1000.0)
        pref = loc.powerlaw2_prefactor(2.5e-3, -2.4, 100., 1e5)
        self.assertAlmostEqual(float(par['Prefactor']['value']) * 1e-9 / pref, 1.0, places=8)
        self.assertAlmostEqual(spec['prefactor_at_1GeV'] / pref, 1.0, places=8)
        pos = {p.get('name'): float(p.get('value')) for p in grb.find('spatialModel').findall('parameter')}
        self.assertEqual((pos['RA'], pos['DEC']), (10.3, 19.8))
        iso = [s for s in root.findall('source') if s.get('name') == 'IsotropicTemplate'][0]
        self.assertEqual(iso.find('spectrum').find('parameter').get('value'), '1.3')    # rest of the model unchanged
        spec2 = loc.write_profile_model(self._best_xml(index_free='0'), 10, 20, self.base / 'fixed.xml')
        self.assertFalse(spec2['index_free'])

    def test_profile_grid_map_glue(self):
        att = self.base / 'att'
        att.mkdir()
        calls = {}

        def fake_run_map(evfile, scfile, ltcube, expmap, srcmdl, out, ra, dec, side=2., binsz=.1):
            import localize_validated as lv
            calls.update(irf=lv.IRF, ltcube=ltcube, n=int(round(side / binsz)), model=Path(srcmdl).parent / 'model_fitted.xml',
                         center=(ra, dec))
            return ra, dec, 50.0
        with self.assertRaises(FileNotFoundError):
            loc.profile_grid_map('ev', 'sc', '', 'em', att / 'model_no_grb.xml', att / 'm.fits', 1, 2, 21, .1, 'IRF')
        (att / 'model_fitted.xml').write_text('<source_library/>')
        with self.assertRaises(ValueError):
            loc.profile_grid_map('ev', 'sc', '', 'em', att / 'model_no_grb.xml', att / 'm.fits', 1, 2, 20, .1, 'IRF')
        from agenticlat import profile_grid as pg
        sys.modules.pop('localize_validated', None)
        with mock.patch.object(pg, 'run_map', fake_run_map):
            for npix, binsz in ((21, 0.1122), (15, 0.0371), (21, 0.25)):
                r = loc.profile_grid_map('ev', 'sc', '', 'em', att / 'model_no_grb.xml', att / 'm.fits', 9.85, 34.2,
                                         npix, binsz, 'P8R3_TRANSIENT020E_V3')
                self.assertEqual(calls['n'], npix)                       # run_map builds the same grid
        self.assertEqual((calls['irf'], calls['ltcube'], calls['center']), ('P8R3_TRANSIENT020E_V3', '', (9.85, 34.2)))
        self.assertEqual(r, (9.85, 34.2, 50.0))
        self.assertNotIn('localize_validated', sys.modules)              # the stand-in is removed after the call
        real = types.ModuleType('localize_validated')
        real.IRF = 'OTHER'
        sys.modules['localize_validated'] = real
        try:
            with mock.patch.object(pg, 'run_map', fake_run_map):
                loc.profile_grid_map('ev', 'sc', '', 'em', att / 'model_no_grb.xml', att / 'm.fits', 1, 2, 21, .1, 'X')
            self.assertEqual(calls['irf'], 'X')
            self.assertIs(sys.modules['localize_validated'], real)       # and a module already there is restored
        finally:
            sys.modules.pop('localize_validated', None)


def paraboloid_map(path, npix, binsz, ra, dec, ts_max, r90, offset=(0., 0.)):
    """A TS map file as profile_grid writes it (AIT, primary image): TS = ts_max - 4.605 (r / r90)^2."""
    fits = _fits()
    from astropy.wcs import WCS
    w = WCS(naxis=2)
    w.wcs.ctype = ['RA---AIT', 'DEC--AIT']
    w.wcs.crval = [ra, dec]
    w.wcs.crpix = [(npix + 1) / 2, (npix + 1) / 2]
    w.wcs.cdelt = [-binsz, binsz]
    yy, xx = np.indices((npix, npix))
    rr, dd = w.all_pix2world(xx, yy, 0)
    from agenticlat.util import angsep_deg
    r = np.asarray(angsep_deg(rr, dd, ra + offset[0], dec + offset[1]), float)
    fits.PrimaryHDU(ts_max - 4.605 * (r / r90) ** 2, header=w.to_header()).writeto(path)
    return ra, dec, ts_max


class ProfileGridLoopTests(FileCase):
    capped = dict(tool='gttsmap', capped=True, npix=21, half_width_deg=1.0, valid=False)

    def test_closed_map_gives_the_radius(self):
        recs, warns = loc.profile_grid_loop(self.capped, 226.4, 9.85, 34.2, self.base,
                                            lambda p, n, b: paraboloid_map(p, n, b, 9.85, 34.2, 226.4, 0.3))
        self.assertEqual(len(recs), 1)
        self.assertTrue(recs[0]['valid'])
        self.assertEqual((recs[0]['tool'], recs[0]['status']), ('profile_grid', 'ok'))
        self.assertLess(abs(recs[0]['radii_deg']['0.9'] - 0.3), recs[0]['binsz_deg'])
        self.assertEqual(warns, [])
        r, src, ok, why = loc.select_radius(loc.findsrc_radii(0.1), dict(passed=False), recs[-1])
        self.assertEqual((src, ok), (loc.PROFILE_GRID_LABEL, True))
        self.assertEqual(src, "profile_grid (PI's earlier code)")
        self.assertIn('profile_grid map valid', why)

    def test_open_map_is_enlarged(self):
        recs, _ = loc.profile_grid_loop(self.capped, 226.4, 9.85, 34.2, self.base,
                                        lambda p, n, b: paraboloid_map(p, n, b, 9.85, 34.2, 226.4, 1.5))
        self.assertEqual([r['half_width_deg'] for r in recs], [1.0, 2.0])
        self.assertTrue(recs[0]['open']['0.9'])
        self.assertTrue(recs[-1]['valid'])

    def test_failure_is_recorded(self):
        def boom(p, n, b):
            raise AssertionError('Grid optimizer failed at 9.9,34.3: 156')
        recs, warns = loc.profile_grid_loop(self.capped, 226.4, 9.85, 34.2, self.base, boom)
        self.assertEqual(recs[0]['status'], 'failed')
        self.assertIn('Grid optimizer failed', recs[0]['error'])
        self.assertTrue(warns)
        r, src, ok, why = loc.select_radius(loc.findsrc_radii(0.1), dict(passed=False), recs[-1])
        self.assertEqual((src, ok), ('gtfindsrc', False))
        self.assertIn('profile_grid failed', why)

    def test_map_below_peak_is_not_used(self):
        recs, warns = loc.profile_grid_loop(self.capped, 226.4, 9.85, 34.2, self.base,
                                            lambda p, n, b: paraboloid_map(p, n, b, 9.85, 34.2, 180.0, 0.3))
        self.assertTrue(recs[0]['capped'])
        self.assertFalse(recs[0]['valid'])
        self.assertIn('map not used', warns[0])


# ------------------------------------------------------------------------------------------- 2. Bayesian blocks
class BlocksInputTests(FileCase):
    T0 = 1000.0

    def _events(self):
        rng = np.random.default_rng(3)
        t = np.r_[rng.uniform(10, 12, 60), rng.uniform(12, 100, 40), rng.uniform(100, 400, 25)]
        e = rng.uniform(100, 5000, len(t))
        extra_t = np.r_[rng.uniform(10, 12, 5), [450., 460.], [-5.]]      # below 100 MeV; outside the good time
        extra_e = np.r_[rng.uniform(30, 99, 5), [500., 500.], [500.]]
        return t, e, np.r_[t, extra_t], np.r_[e, extra_e]

    def test_event_file_times_applies_only_the_s01h_cuts(self):
        t, e, t_all, e_all = self._events()
        f = self.base / 'ft1.fits'
        write_ft1(f, t_all, e_all, self.T0, [(-10, 440.)])
        tt, rec = binning.event_file_times([str(f)], self.T0, [(-10., 440.)], (0., 500.), 10., 20., 12.)
        self.assertEqual(len(tt), len(t))
        np.testing.assert_allclose(tt, np.sort(t), atol=1e-6)
        fr = rec['files'][0]
        self.assertEqual((fr['n_events_in_file'], fr['n_below_emin'], fr['n_outside_good_time']), (len(t_all), 5, 2))
        self.assertIn('BIT_MASK(EVENT_CLASS,65544,P8R3)', fr['file_selection'])
        self.assertTrue(any('100 MeV' in c for c in rec['cuts']))
        self.assertEqual(fr['n_outside_roi'], 0)

    def test_event_file_cut_to_the_analysis_roi(self):
        """PI, 5 Dec 2026: an event file wider than the analysis ROI (data-server files: 15 deg) is cut to roi_deg
        around the request position; every event class is kept."""
        t = np.linspace(1., 99., 50)
        sep = np.r_[np.linspace(0., 11.9, 30), np.linspace(12.2, 15., 20)]          # 30 inside 12 deg, 20 outside
        f = self.base / 'wide.fits'
        write_ft1(f, t, np.full(50, 500.), self.T0, [(0., 200.)], ra=np.full(50, 10.), dec=20. + sep,
                  dss=[('BIT_MASK(EVENT_CLASS,65544,P8R3)', '1:1'), ('POS(RA,DEC)', 'circle(10,20,15)')])
        tt, rec = binning.event_file_times([str(f)], self.T0, [(0., 200.)], (0., 100.), 10., 20., 12.)
        np.testing.assert_allclose(tt, t[:30], atol=1e-6)
        fr = rec['files'][0]
        self.assertEqual((fr['n_outside_roi'], fr['n_after_cuts']), (20, 30))
        self.assertAlmostEqual(fr['max_separation_deg'], 15.0, places=3)
        self.assertTrue(any('12 deg of RA 10, Dec 20' in c and 'all event classes' in c for c in rec['cuts']))
        tt2, _ = binning.event_file_times([str(f)], self.T0, [(0., 200.)], (0., 100.), 10., 20., 15.5)
        self.assertEqual(len(tt2), 50)                                       # roi_deg follows analysis.roi_deg

    def test_request_inputs(self):
        req = minimal_request()
        req['analysis']['binning']['scheme'] = 'bblocks'
        self.assertEqual(request.load(self.write_request(req))['analysis']['binning']['bb_input'], 'event_file')
        for given, resolved in (('analysis_class', 'analysis_class'), ('all_events', 'analysis_class'),
                                ('p_min_photons', 'p_min_photons')):
            req['analysis']['binning']['bb_input'] = given
            self.assertEqual(request.load(self.write_request(req))['analysis']['binning']['bb_input'], resolved)
        req['analysis']['binning']['bb_input'] = 'raw'
        with self.assertRaisesRegex(request.RequestError, 'event_file'):
            request.load(self.write_request(req))

    def _bin_run(self, bb_input):
        t, e, t_all, e_all = self._events()
        d = self.base / bb_input
        d.mkdir()
        ft1 = d / 'ft1.fits'
        write_ft1(ft1, t_all, e_all, self.T0, [(-10, 440.)])
        sel = d / 'selected.fits'
        keep = t[:-10]                                       # the analysis class holds fewer events
        write_ft1(sel, keep, np.full(len(keep), 500.), self.T0, [(-10, 440.)])
        req = minimal_request()
        req['event']['t0_met'] = self.T0
        req['data']['ft1'] = str(ft1)
        req['analysis']['binning'] = dict(span=[0, 500], scheme='bblocks', bb_input=bb_input)
        r = request.load(self.write_request(req))
        out = d / 'run'
        (out / 'prepare').mkdir(parents=True)
        (out / 'prepare' / 'prepare_summary.json').write_text(json.dumps(dict(
            gtis_relative_s=[[-10, 440.]], selected=dict(path=str(sel)), windows=[])))
        probs = (np.sort(keep), np.full(len(keep), 0.95), [dict(name='P01', TS=100, sha256='x')], [])
        with mock.patch('agenticlat.likelihood.fit_all', return_value=0), \
                mock.patch.object(binning, 'collect_parent_probabilities', return_value=probs), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(binning.run(r, out), 0)
        return json.loads((out / 'prepare' / 'binning.json').read_text()), t, keep

    def test_bin_step_uses_the_event_file(self):
        b, t, keep = self._bin_run('event_file')
        bb = b['bayesian_blocks']
        self.assertEqual((bb['input'], bb['n_input']), ('event_file', len(t)))
        np.testing.assert_allclose(bb['edges_raw'], binning.bayesian_block_edges(np.sort(t), 1e-3), atol=1e-9)
        self.assertEqual(len(b['windows']), len(bb['edges_raw']) - 1)
        self.assertEqual(bb['input_files'][0]['n_after_cuts'], len(t))
        b2, _, keep = self._bin_run('analysis_class')
        self.assertEqual((b2['bayesian_blocks']['input'], b2['bayesian_blocks']['n_input']), ('analysis_class', len(keep)))

    def test_grb260226a_windows_reproduced(self):
        """741 events of the trigger file give the nine windows of examples/GRB260226A/request.json exactly."""
        ft1 = ROOT / 'data' / 'GRB260226A' / 'gll_ft1_tr_bn260226443_v00.fit'
        if not ft1.is_file():
            self.skipTest('GRB 260226A trigger FT1 not on this machine')
        req = json.loads((ROOT / 'examples' / 'GRB260226A' / 'request.json').read_text())
        w = req['analysis']['windows']
        ref = [x['t0'] for x in w] + [w[-1]['t1']]
        an = req['analysis']
        tt, rec = binning.event_file_times([str(ft1)], 793795080.0, [[0.0, 1375.6000000238419]], (0.0, 2500.0),
                                           req['event']['ra_deg'], req['event']['dec_deg'], an['roi_deg'])
        self.assertEqual((len(tt), rec['files'][0]['n_outside_roi']), (741, 0))      # a 12 deg file: nothing cut
        self.assertEqual(binning.bayesian_block_edges(tt, 1e-3).tolist(), ref)


# ------------------------------------------------------------------------------------------ 3. the issue report
P07_ERROR = "RuntimeError('no optimiser converged: Minuit code 101; NewMinuit code 156; DRMNFB+NewMinuit code 156')"


class IssueFolder(FileCase):
    """A synthetic run folder: prepare, parents, bins, fit records."""
    T0 = 5000.0

    def make(self, lc, parents=(), extra_fits=None, gtis=((0., 31.5),), zenith=lambda t: 60. + t):
        out = self.base / 'run'
        for d in ('prepare', 'fits', 'logs', 'report'):
            (out / d).mkdir(parents=True, exist_ok=True)
        ft2 = self.base / 'ft2.fits'
        if not ft2.exists():
            write_ft2(ft2, self.T0, -20, 200, zenith)
        wins = [dict(bin=1, name='INT', tstart_s=0., tstop_s=100., n_events=50, good_time_s=31.5, status='ready')]
        (out / 'prepare' / 'prepare_summary.json').write_text(json.dumps(dict(
            windows=wins, gtis_relative_s=[list(g) for g in gtis], ft2_path=str(ft2), selected=dict(sha256='a', path='x'))))
        if parents:
            (out / 'prepare' / 'parents.json').write_text(json.dumps(dict(windows=list(parents))))
        (out / 'prepare' / 'binning.json').write_text(json.dumps(dict(windows=list(lc), params=dict(scheme='log_merge'),
                                                                      n_min_used=3, n_photons_P_gt_pmin=10)))
        for name, d in (extra_fits or {}).items():
            if d.get('_attempt'):
                a = out / 'fits' / f"{name}_20261205T103157Z_c6db32"
                a.mkdir()
                rec = {k: v for k, v in d.items() if k != '_attempt'}
                (a / 'attempt_result.json').write_text(json.dumps(rec))
            else:
                (out / 'fits' / f'{name}.json').write_text(json.dumps(d))
        req = minimal_request()
        req['event'].update(t0_met=self.T0, ra_deg=0.0, dec_deg=0.0)
        req['analysis'].update(roi_deg=10, zmax_deg=100)
        return out, request.load(self.write_request(req))


def row(name, t0, t1, n=10, status='ready', bin_=2):
    return dict(bin=bin_, name=name, tstart_s=t0, tstop_s=t1, n_events=n, good_time_s=t1 - t0 if status == 'ready' else 0.,
                status=status)


class IssueCollectTests(IssueFolder):
    def test_failed_parent_window_old_record(self):
        p07 = row('P07', 316.22776601683796, 1000.0, n=19, bin_=907)
        out, req = self.make([row('A01', 0, 10)], parents=[row('P06', 100, 316.2, bin_=906), p07], extra_fits={
            'INT': dict(status='ok', row=row('INT', 0, 100)), 'P06': dict(status='ok', row=row('P06', 100, 316.2)),
            'A01': dict(status='ok', row=row('A01', 0, 10)),
            'P07': dict(_attempt=True, status='failed', error=P07_ERROR)})
        got = issues.collect(out, req, stages={'bin': 0, 'fit': 0})
        p = [i for i in got if i['kind'] == 'parent_window_failed']
        self.assertEqual(len(p), 1)
        p = p[0]
        self.assertEqual((p['step'], p['window'], p['needs_PI_action']), ('bin', 'P07', True))
        self.assertEqual([a['optimizer'] for a in p['attempts']], ['Minuit', 'NewMinuit', 'DRMNFB+NewMinuit'])
        self.assertEqual([a['return_code'] for a in p['attempts']], [101, 156, 156])
        self.assertIn('Parent window P07 (316–1000 s, 19 events) failed with all three optimisers', p['request'])
        self.assertIn('widen or split the window, or accept the partial run', p['request'])
        self.assertIn('run partial', p['handled'])
        md = issues.render_md(got, 'GRB 090510', 'partial', out)
        self.assertIn('Minuit (code 101); NewMinuit (code 156); DRMNFB+NewMinuit (code 156)', md)
        self.assertIn("## Needs the PI's action", md)

    def test_failed_lightcurve_window_structured_attempts(self):
        att = [dict(optimizer='Minuit', return_code=3), dict(optimizer='NewMinuit', error='boom'),
               dict(optimizer='DRMNFB+NewMinuit', return_code=156)]
        out, req = self.make([row('A01', 0, 10), row('A02', 10, 20)], extra_fits={
            'A01': dict(status='ok', row=row('A01', 0, 10)),
            'A02': dict(_attempt=True, status='failed', error="FitFailed('no optimiser converged: x')", fit_attempts=att)})
        got = issues.collect(out, req, stages={'fit': 1})
        w = [i for i in got if i['kind'] == 'window_failed'][0]
        self.assertEqual((w['step'], w['window'], w['attempts']), ('fit', 'A02', att))
        self.assertTrue(w['needs_PI_action'])
        self.assertFalse([i for i in got if i['kind'] == 'step_failed'])        # the window issue covers the step

    def test_no_exposure_window_set_aside_with_cause(self):
        lc = [row('W1', 0, 10), row('W2', 10, 20), row('W4', 40, 60, n=0, status='no_exposure')]
        out, req = self.make(lc, extra_fits={n: dict(status='ok', row=r) for n, r in (('W1', lc[0]), ('W2', lc[1]))} |
                             {'W4': dict(status='no_exposure', row=lc[2], TS=None)})
        got = issues.collect(out, req, stages={'fit': 0})
        w = [i for i in got if i['kind'] == 'window_no_exposure']
        self.assertEqual(len(w), 1)
        w = w[0]
        self.assertEqual((w['window'], w['needs_PI_action'], w['step']), ('W4', False, 'fit'))
        self.assertIn('no good time / no exposure in the window', w['error'])
        self.assertIn('the good time ends at 31.5 s', w['error'])
        self.assertIn('zenith limit', w['error'])
        self.assertEqual(w['handled'], 'window set aside (no flux, no upper limit); other windows analysed')

    def test_no_window_with_exposure_needs_action(self):
        lc = [row('W4', 40, 60, n=0, status='no_exposure')]
        out, req = self.make(lc, extra_fits={'W4': dict(status='no_exposure', row=lc[0])})
        w = [i for i in issues.collect(out, req) if i['kind'] == 'window_no_exposure'][0]
        self.assertTrue(w['needs_PI_action'])
        self.assertIn('No window of the request has exposure', w['request'])

    def test_informative_and_localization_issues(self):
        lc = [row('A01', 0, 10), row('A02', 10, 20), row('A03', 20, 30)]
        nf = dict(nuisance_at_bound=['IsotropicTemplate.Normalization'])
        out, req = self.make(lc, extra_fits={
            'A01': dict(status='ok', row=lc[0], null_fit=nf),
            'A02': dict(status='ok', row=lc[1], null_fit=nf, UL_method='pyLikelihood UpperLimits.bayesianUL (fallback: '
                        'UpperLimits.UpperLimit.compute failed: x)', UL_profile=dict(status='failed', error='E')),
            'A03': dict(status='upper_limit_failed', row=lc[2], UL_error='both failed')})
        (out / 'report' / 'localization.json').write_text(json.dumps(dict(
            window='INT', radius_reliable=False, radius_reason='parabolic check failed and profile_grid failed (x)',
            radius_source='gtfindsrc', gttsmap=dict(maps=[dict(exit_code=0, capped=True)]),
            profile_grid=dict(maps=[dict(status='failed', error='AssertionError()')]))))
        got = {i['kind']: i for i in issues.collect(out, req, stages={'fit': 0, 'localize': 0})}
        iso = got['null_fit_isotropic_at_bound']
        self.assertEqual((iso['windows'], iso['needs_PI_action']), (['A01', 'A02'], False))
        self.assertFalse(got['upper_limit_fallback']['needs_PI_action'])
        self.assertTrue(got['upper_limit_failed']['needs_PI_action'])
        lo = got['localization_radius_unreliable']
        self.assertEqual((lo['product'], lo['needs_PI_action']), ('report/localization.json', True))
        self.assertEqual([a['tool'] for a in lo['attempts']], ['gtfindsrc', 'gttsmap', 'profile_grid'])
        self.assertIn('capped', issues.fmt_attempts(lo['attempts']))

    def test_optional_step_failure(self):
        out, req = self.make([row('A01', 0, 10)], extra_fits={'A01': dict(status='ok', row=row('A01', 0, 10))})
        a = out / 'localization' / 'INT' / 'attempt_20261205T1Z_abc'
        a.mkdir(parents=True)
        (a / 'localization_failed.json').write_text(json.dumps(dict(step='gtfindsrc', exit_code=1)))
        s = {i['step']: i for i in issues.collect(out, req, stages={'fit': 0, 'localize': 1, 'timing': 0})}
        self.assertEqual(s['localize']['kind'], 'step_failed')
        self.assertIn('gtfindsrc exit code 1', s['localize']['error'])
        self.assertTrue(s['localize']['needs_PI_action'])
        self.assertNotIn('timing', s)

    def test_no_issues(self):
        out, req = self.make([row('A01', 0, 10)], extra_fits={'A01': dict(status='ok', row=row('A01', 0, 10))})
        got = issues.collect(out, req, stages={'fit': 0})
        self.assertEqual(got, [])
        self.assertIn('No issues', issues.render_md(got, 'x', 'complete'))


class RefusalTests(FileCase):
    def test_refusal_record_from_check_data(self):
        out = self.base / 'run'
        out.mkdir()
        (out / 'check_data.json').write_text(json.dumps(dict(status='refused', findings=[
            dict(level='ok', check='ft1', detail='fine'),
            dict(level='refuse', check='ft2 coverage', detail='windows span 0-100 s; FT2 covers 10.0-90.0 s')])))
        rec = issues.refusal_record('check-data', out, ['check-data  x  ->  REFUSED'])
        self.assertIn('ft2 coverage: windows span 0-100 s', rec['reason'])
        self.assertIn('spacecraft file that covers', rec['suggested_fix'])
        rec = issues.refusal_record('prepare', out, ['prepare: /x exists for a different request, settings or input '
                                                     'files; use a new --out folder'])
        self.assertIn('new --out folder', rec['suggested_fix'])

    def test_write_standalone_fresh_and_occupied_folders(self):
        out = self.base / 'fresh'
        rec = dict(step='request', reason='event.t0_met missing', suggested_fix=issues.suggested_fix('request', 'x'))
        path = issues.write_standalone(out, None, 'refused', {'request': 2}, refusal=rec)
        s = json.loads((out / 'summary.json').read_text())
        self.assertEqual((s['run_status'], s['issues'][0]['kind'], s['issues'][0]['step']), ('refused', 'refused', 'request'))
        self.assertEqual(path, out / 'report' / 'issues.md')
        self.assertEqual(s['products'][0]['sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertIn('Suggested fix', path.read_text())
        before = (out / 'summary.json').read_text()
        path2 = issues.write_standalone(out, None, 'refused', {'request': 2}, refusal=rec)
        self.assertEqual((out / 'summary.json').read_text(), before)        # another run's summary is never touched
        self.assertTrue(path2.name.startswith('issues_') and path2.parent == out)


class RunChainTests(FileCase):
    def _run(self, argv):
        with contextlib.redirect_stdout(io.StringIO()) as buf:
            code = cli.main(argv)
        return code, buf.getvalue()

    def test_refused_request(self):
        bad = minimal_request()
        del bad['event']['t0_met']
        out = self.base / 'run'
        code, text = self._run(['run', '--request', str(self.write_request(bad)), '--out', str(out)])
        self.assertEqual(code, 2)
        s = json.loads((out / 'summary.json').read_text())
        self.assertEqual(s['run_status'], 'refused')
        self.assertIn('event.t0_met missing', s['issues'][0]['error'])
        self.assertTrue((out / 'report' / 'issues.md').exists())
        self.assertIn('issue report', text)

    def test_check_data_refusal(self):
        out = self.base / 'run'

        def fake_check(req, o):
            Path(o).mkdir(parents=True, exist_ok=True)
            (Path(o) / 'check_data.json').write_text(json.dumps(dict(status='refused', findings=[
                dict(level='refuse', check='limb', detail='source zenith > 90 deg in every window')])))
            print('check-data  synthetic  ->  REFUSED')
            return 2
        with mock.patch('agenticlat.data.run', fake_check):
            code, _ = self._run(['run', '--request', str(self.write_request(minimal_request())), '--out', str(out)])
        self.assertEqual(code, 2)
        i = json.loads((out / 'summary.json').read_text())['issues'][0]
        self.assertEqual((i['kind'], i['step']), ('refused', 'check-data'))
        self.assertIn('limb option', i['suggested_fix'])

    def test_failed_lightcurve_window_does_not_stop_the_run(self):
        out = self.base / 'run'
        seen = {}

        def fake_report(req, o, run_status=None, stages=None):
            seen.setdefault('report', []).append(run_status)
            (Path(o) / 'summary.json').write_text(json.dumps(dict(status='incomplete', run_status=run_status,
                                                                  issues_counts=dict(n_issues=1, n_needs_PI_action=1),
                                                                  issues_file='x')))
            return 1 if run_status == 'running' else 0
        ok = mock.Mock(return_value=0)
        with mock.patch('agenticlat.data.run', ok), mock.patch('agenticlat.prepare.run', ok), \
                mock.patch('agenticlat.binning.run', ok), mock.patch('agenticlat.likelihood.lightcurve_names',
                                                                     return_value=['A01', 'A02']), \
                mock.patch('agenticlat.likelihood.fit_all', side_effect=lambda r, o, jobs=1, names=None:
                           0 if names == ['INT'] else 1), \
                mock.patch('agenticlat.report.run', fake_report), mock.patch('agenticlat.spectral.run', ok), \
                mock.patch('agenticlat.photons.run', ok), mock.patch('agenticlat.evolution.run', ok), \
                mock.patch('agenticlat.timing.run', ok), mock.patch('agenticlat.soft.run', ok), \
                mock.patch.object(cli, '_sub', return_value=0):
            out.mkdir()
            code, text = self._run(['run', '--request', str(self.write_request(minimal_request())), '--out', str(out)])
        self.assertEqual(code, 0)
        self.assertEqual(seen['report'], ['running', 'partial'])           # the optional steps ran, the run is partial
        self.assertIn('set aside, the run goes on', text)


class ReportNoExposureTests(IssueFolder):
    """A requested window with no exposure no longer fails the report (a v8 light curve of the PI's earlier
    single-burst analysis)."""

    def test_report_completes_with_the_window_set_aside(self):
        from agenticlat import report
        lc = [row('W1', 0, 10, bin_=1), row('W2', 10, 20, bin_=2), row('W4', 40, 60, n=0, status='no_exposure', bin_=3)]

        def ok(r, ts):
            return dict(status='ok', row=r, window=r['name'], TS=ts, index=-2.2, index_err=0.1, photon_flux=1e-4,
                        photon_flux_err=2e-5, energy_flux=1e-8, energy_flux_err=2e-9, n_events=r['n_events'],
                        good_time_s=r['good_time_s'], parameters=[dict(source='GRB', name='Index')], warnings=[],
                        is_upper_limit=False, TS_bkg_constrained=ts)
        fits_ = {'W1': ok(lc[0], 80.), 'W2': ok(lc[1], 40.),
                 'W4': dict(status='no_exposure', row=lc[2], window='W4', TS=None)}
        out, _ = self.make([], extra_fits=fits_)
        prep = json.loads((out / 'prepare' / 'prepare_summary.json').read_text())
        prep['windows'] = lc
        (out / 'prepare' / 'prepare_summary.json').write_text(json.dumps(prep))
        (out / 'prepare' / 'binning.json').unlink()
        req = minimal_request()
        req['event'].update(t0_met=self.T0, ra_deg=0.0, dec_deg=0.0)
        req['analysis'] = dict(roi_deg=10, zmax_deg=100, ts_detect=25,
                               windows=[dict(name=r['name'], t0=r['tstart_s'], t1=r['tstop_s']) for r in lc])
        r = request.load(self.write_request(req))
        with contextlib.redirect_stdout(io.StringIO()):
            code = report.run(r, out, run_status='complete', stages={'fit': 0, 'report': 0})
        self.assertEqual(code, 0)
        s = json.loads((out / 'summary.json').read_text())
        self.assertEqual((s['status'], s['run_status']), ('ok', 'complete'))
        self.assertEqual((s['headline']['failed'], s['headline']['no_exposure']), ([], ['W4']))
        w = [i for i in s['issues'] if i['kind'] == 'window_no_exposure'][0]
        self.assertEqual((w['window'], w['needs_PI_action']), ('W4', False))
        self.assertIn('zenith limit', w['error'])
        self.assertIn(str(out / 'report' / 'issues.md'), [p['path'] for p in s['products']])
        self.assertIn('W4', (out / 'report' / 'issues.md').read_text())
        from astropy.table import Table
        t = Table.read(out / 'report' / 'lightcurve.ecsv')
        w4 = t[t['name'] == 'W4'][0]
        self.assertEqual(w4['status'], 'no_exposure')
        self.assertTrue(np.isnan(w4['photon_flux']) and np.isnan(w4['photon_flux_ul']))
        from agenticlat import verify
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(verify.run(out), 0)


class ReportCardIssuesTests(FileCase):
    def test_issues_section(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        try:
            import report_card
        finally:
            sys.path.remove(str(ROOT / 'scripts'))
        s = dict(issues=[dict(kind='parent_window_failed', step='bin', window='P07', product=None, error='e',
                              attempts=[dict(optimizer='Minuit', return_code=101)], handled='set aside; run partial',
                              needs_PI_action=True, request='Please advise.'),
                         dict(kind='null_fit_isotropic_at_bound', step='fit', window='3 window(s)', error='e2',
                              attempts=[], handled='informative', needs_PI_action=False, request=None)])
        h = report_card.issues_html(s)
        self.assertIn("Needs the PI's action (1)", h)
        self.assertIn('Handled (informative) (1)', h)
        self.assertIn('Minuit (101)', h)
        self.assertIn('Please advise.', h)
        self.assertIn('None', report_card.issues_html(dict(issues=[])))
        out = self.base / 'refused'
        issues.write_standalone(out, None, 'refused', {'request': 2},
                                refusal=dict(step='request', reason='bad', suggested_fix='fix it'))
        page = report_card.card(out)                                    # a refused run has no headline
        self.assertIn('refused', page)
        self.assertIn('NOT VERIFIED', page)


if __name__ == '__main__':
    unittest.main()
