"""Offline fixtures; temporary files stay inside the test directory."""
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_CASES = ('GRB260226A', 'Banerjee2026_GRB260226A', 'GRB261029A')


def minimal_request():
    return {
        'event': {'name': 'synthetic', 't0_met': 1000, 'ra_deg': 10, 'dec_deg': 20},
        'data': {'ft1': 'events.fits', 'ft2': 'spacecraft.fits'},
        'analysis': {'binning': {'span': [1, 100]}},
    }


class FileCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='fixture_', dir=ROOT / 'tests')
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def write_request(self, value):
        path = self.base / 'request.json'
        path.write_text(json.dumps(value))
        return path
