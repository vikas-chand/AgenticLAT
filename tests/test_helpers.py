import contextlib
import io
import json
import unittest
import xml.etree.ElementTree as ET

import numpy as np

from agenticlat import gates
from agenticlat.spectral import _swap_spectrum
from agenticlat.timing import _t_frac
from agenticlat.util import angsep_deg
from support import FileCase


class TimingTests(unittest.TestCase):
    def test_uniform_rate_percentiles(self):
        times = np.linspace(0., 1000., 10001)
        for fraction in (0.05, 0.95):
            with self.subTest(fraction=fraction):
                self.assertAlmostEqual(_t_frac(times, np.ones(len(times)), fraction),
                                       fraction * 1000, delta=0.11)


class SpectrumTests(unittest.TestCase):
    def test_only_grb_spectrum_is_replaced(self):
        other = '<source name="field" type="PointSource"><spectrum type="PowerLaw"><parameter name="Index" value="-2"/></spectrum><spatialModel type="SkyDirFunction"/></source>'
        grb = '<source name="GRB" type="PointSource"><spectrum type="PowerLaw2"><parameter name="Index" value="-3"/></spectrum><spatialModel type="SkyDirFunction"><parameter name="RA" value="10"/></spatialModel></source>'
        replacement = '<spectrum type="BrokenPowerLaw2"><parameter name="BreakValue" value="500"/></spectrum>'
        for sources in (other + grb, grb + other):
            with self.subTest(sources=sources):
                xml = '<source_library>' + sources + '</source_library>'
                changed = _swap_spectrum(xml, replacement)
                self.assertEqual(changed, xml.replace('<spectrum type="PowerLaw2"><parameter name="Index" value="-3"/></spectrum>', replacement))
                root = ET.fromstring(changed)
                self.assertEqual(len(root.findall('source')), 2)
                self.assertEqual(root.find("source[@name='GRB']/spectrum").get('type'), 'BrokenPowerLaw2')


class GateTests(FileCase):
    def setUp(self):
        super().setUp()
        self.opener = {key: 'test detail' for key in gates.OPENER_KEYS}
        self.product = self.base / 'product.txt'
        self.product.write_text('original')
        self.capture = contextlib.redirect_stdout(io.StringIO())
        self.capture.__enter__()
        self.addCleanup(self.capture.__exit__, None, None, None)

    def present(self):
        return gates.present(self.base, 'fit', self.opener, [self.product], by='test-agent')

    def test_missing_opener_key_refused(self):
        del self.opener[gates.OPENER_KEYS[0]]
        with self.assertRaisesRegex(SystemExit, 'opener is missing'):
            self.present()
        self.assertFalse((self.base / 'APPROVALS.json').exists())

    def test_unpresented_approval_refused(self):
        with self.assertRaisesRegex(SystemExit, 'has not been presented'):
            gates.approve(self.base, 'fit', by='test-reviewer')

    def test_changed_product_refused(self):
        self.present()
        self.product.write_text('modified')
        with self.assertRaisesRegex(SystemExit, 'products changed'):
            gates.approve(self.base, 'fit', by='test-reviewer')
        record = json.loads((self.base / 'APPROVALS.json').read_text())
        self.assertEqual(record['fit']['status'], 'PRESENTED')

    def test_missing_product_refused(self):
        self.present()
        self.product.unlink()
        with self.assertRaisesRegex(SystemExit, 'products changed'):
            gates.approve(self.base, 'fit', by='test-reviewer')

    def test_unchanged_product_approved(self):
        self.assertEqual(self.present(), 3)
        self.assertEqual(gates.approve(self.base, 'fit', by='test-reviewer'), 0)
        record = json.loads((self.base / 'APPROVALS.json').read_text())
        self.assertEqual(record['fit']['status'], 'APPROVED')


class AngularSeparationTests(unittest.TestCase):
    def test_symmetry(self):
        for a, b in (((13, -42), (279, 61)), ((359, 0), (1, 0)), ((1, 89), (181, -89))):
            self.assertAlmostEqual(angsep_deg(*a, *b), angsep_deg(*b, *a), places=12)

    def test_pole_and_equator(self):
        self.assertAlmostEqual(angsep_deg(0, 0, 0, 90), 90, places=12)
        self.assertAlmostEqual(angsep_deg(10, 0, 20, 0), 10, places=12)
