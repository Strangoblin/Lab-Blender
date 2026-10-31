"""Exercise command forwarding and exact-target save coordination without bpy."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / '.agents/agents/blender-agent/scripts'
sys.path.insert(0, str(SCRIPTS))
from pcg.pipeline import develop_v3 as entry


class LauncherControls(unittest.TestCase):
    def test_validate_forwards_source_candidate_and_pilot(self):
        for pilot in ('dogleg', 'slab'):
            with self.subTest(pilot=pilot), patch.object(entry, 'run_worker', return_value=17) as worker:
                status = entry.main(['--blender-exe', 'custom blender', 'validate-' + pilot,
                    '--source', 'source file.blend', '--candidate', 'candidate file.blend', '--report', 'qa.json'])
                self.assertEqual(status, 17)
                args = worker.call_args.args
                self.assertEqual(args[0], SCRIPTS / 'pcg/qa/validate_remaining_pilots.py')
                self.assertEqual(args[1], ['--pilot', pilot, '--source', 'source file.blend',
                    '--candidate', 'candidate file.blend', '--report', 'qa.json'])
                self.assertEqual(args[2], 'custom blender')

    def test_fresh_save_coordinates_exact_target_before_worker(self):
        events = []
        def coordinate(args, **kwargs):
            events.append(('preop', args, kwargs)); return 0
        def run(*args):
            events.append(('worker', args)); return 0
        with patch.object(entry.subprocess, 'call', side_effect=coordinate), patch.object(entry, 'run_worker', side_effect=run):
            entry.main(['build-dogleg', '--target', 'fresh target.blend', '--report', 'build.json'])
        self.assertEqual([e[0] for e in events], ['preop', 'worker'])
        self.assertEqual(events[0][1][-1], 'fresh target.blend')
        self.assertEqual(events[0][2]['cwd'], ROOT)
        self.assertEqual(events[1][1][1], ['--target', 'fresh target.blend', '--report', 'build.json', '--save'])

    def test_unsynchronized_target_stops_save(self):
        with patch.object(entry.subprocess, 'call', return_value=9), patch.object(entry, 'run_worker') as worker:
            self.assertEqual(entry.main(['build-slab', '--report', 'build.json']), 9)
            worker.assert_not_called()

    def test_trial_does_not_coordinate_or_save(self):
        with patch.object(entry.subprocess, 'call') as preop, patch.object(entry, 'run_worker', return_value=0) as worker:
            self.assertEqual(entry.main(['build-slab', '--trial-only', '--report', 'trial.json']), 0)
            preop.assert_not_called()
            self.assertNotIn('--save', worker.call_args.args[1])

    def test_preview_forwards_expected_group_and_two_read_paths(self):
        with patch.object(entry, 'run_worker', return_value=0) as worker:
            entry.main(['preview-slab', '--report', 'preview.json', '--output-dir', 'images'])
            args = worker.call_args.args[1]
            self.assertEqual(args[args.index('--candidate-group') + 1], 'PCG_Recipe_BR_Slab_v1')
            self.assertEqual(args[args.index('--pilot') + 1], 'slab')
            self.assertEqual(args[args.index('--candidate') + 1],
                             'Data/261006-PCG/candidates/refactor-step4c/PCG-Slab-v1.blend')

    def test_existing_commands_retain_frozen_launcher(self):
        with patch('pcg.pipeline.develop_v2.main', return_value=11) as previous:
            args = ['--blender-exe', 'custom blender', 'validate-terrace', '--report', 'qa.json']
            self.assertEqual(entry.main(args), 11)
            previous.assert_called_once_with(args)


if __name__ == '__main__':
    unittest.main(verbosity=2)
