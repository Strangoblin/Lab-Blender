"""Offline negative controls for release evidence readers and timing summaries."""
from copy import deepcopy
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'agents/blender-agent/scripts'
sys.path.insert(0, str(SCRIPTS))
from pcg.qa.release_validate import differences, replay_parameters, select_cases
from pcg.qa.profile_release import summarize_runs, timing_summary
from pcg.registry.runtime_v2 import OUTPUTS


def accepted_document():
    capture = {'record': {'geometry_sha256': 'geometry', 'nonmaterial_sha256': 'mesh',
        'semantic_sha256': 'legacy', 'core_semantic_sha256': 'core', 'finite': True,
        'materials_valid': False, 'material_slots': [None, 'wall']},
        'all_legacy_attributes_sha256': 'attributes', 'legacy_attribute_schema': {}}
    fixtures = [{'id': str(index) + ('/default' if index < 12 else '/variant'),
        'recipe_id': index % 12, 'route': 'Master', 'actual_parameters': {'Floors': 2},
        'outputs': {name: {'candidate': deepcopy(capture)} for name in OUTPUTS}}
        for index in range(152)]
    return {'schema': 'pcg.modular-package-independent-qa/v1', 'passed': True,
            'candidates': {'release': {'case_count': 152, 'fixtures': fixtures}}}


def profile_runs():
    return [{'schema': 'pcg.release-profile-process/v1', 'passed': True,
        'label': label, 'round': round_id, 'file_open_seconds': 1.0,
        'recipes': [{'recipe_id': recipe_id, 'first_seconds': 0.5,
            'warm_changes': [{'input': name, 'seconds': 0.2, 'changed': True}
                for name in ('Surface Seed', 'Structure Seed', 'Width', 'Depth', 'Floors')]}
            for recipe_id in range(12)]}
        for label, round_id in (('baseline', 1), ('candidate', 1), ('candidate', 2), ('baseline', 2))]


class ReleaseQaControls(unittest.TestCase):
    def test_replay_ids_round_trip_without_losing_inputs(self):
        obj = SimpleNamespace(name='roof', bl_rna=SimpleNamespace(identifier='Object'))
        material = SimpleNamespace(name='wall', bl_rna=SimpleNamespace(identifier='Material'))
        data = SimpleNamespace(objects={'roof': obj}, materials={'wall': material})
        raw = {'Roof': {'datablock': 'roof', 'type': 'Object'},
               'Wall': {'datablock': 'wall', 'type': 'Material'},
               'Floors': 2, 'Enabled': True, 'Geometry': None, 'Offset': [0.0, 1.0, 2.0]}
        restored = replay_parameters(raw, data)
        self.assertEqual(set(restored), set(raw))
        self.assertIs(restored['Roof'], obj)
        self.assertIs(restored['Wall'], material)
        self.assertIs(restored['Enabled'], True)
        self.assertEqual(restored['Offset'], [0.0, 1.0, 2.0])
        from pcg.core.rna import simple
        self.assertFalse(differences(raw, {name: simple(value) for name, value in restored.items()}))

    def test_replay_missing_wrong_type_and_malformed_ids_fail(self):
        wrong = SimpleNamespace(name='roof', bl_rna=SimpleNamespace(identifier='Material'))
        data = SimpleNamespace(objects={'roof': wrong}, materials={})
        invalid = [
            {'datablock': 'missing', 'type': 'Object'},
            {'datablock': 'roof', 'type': 'Object'},
            {'datablock': 'roof', 'type': 'Object', 'ignored': True},
            {'datablock': 'roof', 'type': 'Collection'},
            {'datablock': '', 'type': 'Material'},
            {'unrecognized': 'dictionary'},
        ]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                replay_parameters({'Part': value}, data)

    def test_complete_and_smoke_expectations(self):
        document = accepted_document()
        self.assertEqual(len(select_cases(document, 'release', 'full')), 152)
        self.assertEqual(len(select_cases(document, 'release', 'smoke')), 12)

    def test_failed_expectation_rejected(self):
        document = accepted_document()
        document['passed'] = False
        with self.assertRaises(ValueError):
            select_cases(document, 'release', 'full')

    def test_missing_or_duplicate_case_rejected(self):
        document = accepted_document()
        document['candidates']['release']['fixtures'][-1]['id'] = '0/default'
        with self.assertRaises(ValueError):
            select_cases(document, 'release', 'full')

    def test_missing_output_capture_rejected(self):
        document = accepted_document()
        del document['candidates']['release']['fixtures'][0]['outputs']['Hosts']
        with self.assertRaises(ValueError):
            select_cases(document, 'release', 'full')

    def test_missing_attribute_fingerprint_rejected(self):
        document = accepted_document()
        del document['candidates']['release']['fixtures'][0]['outputs']['Geometry']['candidate']['all_legacy_attributes_sha256']
        with self.assertRaises(ValueError):
            select_cases(document, 'release', 'full')

    def test_exact_typed_parameters(self):
        self.assertTrue(differences({'Floors': 2}, {'Floors': 2.0}))
        self.assertTrue(differences({'Flag': True}, {'Flag': 1}))
        self.assertTrue(differences({'nested': [2]}, {'nested': [2.0]}))
        self.assertFalse(differences({'Floors': 2}, {'Floors': 2}))

    def test_missing_and_added_attributes_rejected(self):
        self.assertEqual(differences({'old': 1}, {'new': 1}), ['new', 'old'])

    def test_same_name_shader_tamper_detected(self):
        old = {'materials': {'wall': {'node_tree': 'wall'}},
               'shader_trees': {'wall': {'Base Color': [0.1, 0.2, 0.3, 1.0]}}}
        new = deepcopy(old)
        new['shader_trees']['wall']['Base Color'][0] = 0.9
        self.assertEqual(differences(old, new), ['shader_trees/wall/Base Color/0'])


class ProfileControls(unittest.TestCase):
    def test_known_timing_statistics(self):
        summary = timing_summary([1.0, 2.0, 3.0, 8.0])
        self.assertEqual(summary['median'], 2.5)
        self.assertEqual(summary['mean'], 3.5)
        self.assertEqual(summary['count'], 4)
        for invalid in ([], [float('nan')], [float('inf')], [-0.1], [True]):
            with self.assertRaises(ValueError):
                timing_summary(invalid)

    def test_two_round_summary_preserves_scope(self):
        result = summarize_runs(profile_runs())
        self.assertEqual(result['by_file']['candidate']['warm_change_seconds']['count'], 120)
        self.assertEqual(result['baseline_over_candidate_median_ratio']['warm_change_seconds'], 1.0)

    def test_missing_round_or_recipe_rejected(self):
        runs = profile_runs()
        with self.assertRaises(ValueError):
            summarize_runs(runs[:3])
        runs[-1]['recipes'].pop()
        with self.assertRaises(ValueError):
            summarize_runs(runs)

    def test_failed_noop_or_nonfinite_samples_rejected(self):
        for mutation in ('failed', 'noop', 'nonfinite'):
            runs = profile_runs()
            if mutation == 'failed':
                runs[0]['passed'] = False
            elif mutation == 'noop':
                runs[0]['recipes'][0]['warm_changes'][0]['changed'] = False
            else:
                runs[0]['recipes'][0]['warm_changes'][0]['seconds'] = float('nan')
            with self.assertRaises(ValueError):
                summarize_runs(runs)


if __name__ == '__main__':
    unittest.main()
