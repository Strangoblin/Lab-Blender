"""Classification and fresh-writer conflict tests; ordinary Python only."""
import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.agents/agents/blender-agent/scripts'))
from pcg.core.io import file_record, read_json
from pcg.pipeline.preflight_native import background_only
from pcg.registry.runtime_v2 import BASE, DAILY, resolve_recipe, validate_registry


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        research = read_json(ROOT / BASE)
        self.rows = []
        for row in research['recipes']:
            self.rows.append({**row, 'root_group': 'Native' + str(row['id']),
                'input_map': {name: name for name in DAILY},
                'candidate': {'sha256': str(row['id'])}, 'recovery': {'sha256': str(row['id'])}})
        self.registry = {'schema': 'pcg.runtime-registry/v2',
                         'research_registry': file_record(ROOT / BASE), 'recipes': self.rows}

    def test_every_route_and_family_bounds(self):
        validate_registry(self.registry, verify=False)
        for row in self.rows:
            actual, fallback = resolve_recipe(self.rows, row['type'], row['style'], row['typology'])
            self.assertEqual(actual['id'], row['id']); self.assertFalse(fallback)
        for family in {(r['type'], r['style']) for r in self.rows}:
            rows = sorted((r for r in self.rows if (r['type'], r['style']) == family), key=lambda r:r['typology'])
            self.assertEqual(resolve_recipe(self.rows, *family, -999), (rows[0], True))
            self.assertEqual(resolve_recipe(self.rows, *family, 999), (rows[-1], True))
        with self.assertRaises(TypeError): resolve_recipe(self.rows, 0, 0, True)
        with self.assertRaises(ValueError): resolve_recipe(self.rows, 8, 8, 0)

    def test_identity_coverage_and_recovery_corruption_rejected(self):
        for mutation in ('duplicate', 'classification', 'mapping', 'recovery', 'group'):
            data = copy.deepcopy(self.registry)
            if mutation == 'duplicate': data['recipes'][1] = copy.deepcopy(data['recipes'][0])
            if mutation == 'classification': data['recipes'][0]['typology'] = 9
            if mutation == 'mapping': data['recipes'][0]['input_map'].pop('Width')
            if mutation == 'recovery': data['recipes'][0]['recovery']['sha256'] = 'different'
            if mutation == 'group': data['recipes'][0]['root_group'] = data['recipes'][1]['root_group']
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                validate_registry(data, verify=False)

    def test_only_known_factory_workers_can_resolve_preflight(self):
        target = Path('Data/261006-PCG/candidates/Fresh.blend')
        valid = [
            '"C:/Blender/blender.exe" --background --factory-startup --python "C:/Repo/.agents/agents/blender-agent/scripts/pcg/pipeline/qa.py"',
            'blender.exe -b --factory-startup --python .agents/agents/blender-agent/scripts/pcg/qa/check.py',
        ]
        for command in valid:
            self.assertTrue(background_only([{'CommandLine': command}], [target]))
        invalid = [None, 'blender.exe', valid[0].replace('--factory-startup', ''),
            valid[0].replace('--background', '--backgroundish'), valid[0].replace('/pcg/', '/other/'),
            valid[0] + ' -- Fresh.blend']
        for command in invalid:
            self.assertFalse(background_only([{'CommandLine': command}], [target]))


if __name__ == '__main__': unittest.main()
