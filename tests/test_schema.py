import copy
import json
import unittest

from agenticlat.request import BINNING, DEFAULTS
from support import PUBLIC_CASES, ROOT, minimal_request

try:
    import jsonschema
except ImportError:
    jsonschema = None


@unittest.skipIf(jsonschema is None, 'optional jsonschema is not installed')
class SchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schema = json.loads((ROOT / 'schemas/request.schema.json').read_text())
        jsonschema.Draft7Validator.check_schema(cls.schema)
        cls.validator = jsonschema.Draft7Validator(cls.schema)

    def test_public_examples_validate(self):
        for case in PUBLIC_CASES:
            paths = sorted((ROOT / 'examples' / case).glob('request*.json'))
            self.assertTrue(paths)
            for path in paths:
                with self.subTest(request=str(path.relative_to(ROOT))):
                    self.validator.validate(json.loads(path.read_text()))

    def test_documented_defaults_match_loader(self):
        analysis = self.schema['properties']['analysis']['properties']
        self.assertEqual({k: v['default'] for k, v in analysis.items()}, DEFAULTS)
        binning = self.schema['definitions']['binning']['properties']
        self.assertEqual({k: binning[k]['default'] for k in BINNING}, BINNING)

    def test_auto_and_explicit_windows_validate(self):
        for windows in ('auto', None, [[1, 2]], [{'t0': 1, 't1': 2}]):
            with self.subTest(windows=windows):
                req = minimal_request()
                req['analysis']['windows'] = windows
                self.validator.validate(req)
        req = minimal_request()
        req['analysis'] = {'windows': [[1, 2]]}
        self.validator.validate(req)

    def test_structural_refusals(self):
        base = minimal_request()
        variants = []
        for key in ('name', 't0_met', 'ra_deg', 'dec_deg'):
            req = copy.deepcopy(base)
            del req['event'][key]
            variants.append(req)
        for key, value in (('diffuse', 'unsupported'), ('windows', [])):
            req = copy.deepcopy(base)
            req['analysis'][key] = value
            variants.append(req)
        for patch in ({'span': None}, {'scheme': 'unsupported'}, {'min_photons': 0}):
            req = copy.deepcopy(base)
            req['analysis']['binning'].update(patch)
            variants.append(req)
        req = copy.deepcopy(base)
        del req['analysis']['binning']
        variants.append(req)
        for i, req in enumerate(variants):
            with self.subTest(variant=i), self.assertRaises(jsonschema.ValidationError):
                self.validator.validate(req)
