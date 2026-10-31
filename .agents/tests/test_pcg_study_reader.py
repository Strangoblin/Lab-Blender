"""Small independent controls for the saved-study reader (run inside Blender).

Example: blender --background --factory-startup --python this_file.py
Only test-owned datablocks are created or removed; no file is opened or saved.
"""
from pathlib import Path
import sys
import unittest

import bpy


SCRIPTS = Path(__file__).resolve().parents[1] / "agents" / "blender-agent" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from pcg.qa.study_validate import mesh_audit, run_probe, support_contacts


# Independently written fixture: each face is outward for the positive cube.
VERTICES = (
    (-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1),
    (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1),
)
FACES = (
    (3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4),
    (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
)


class SavedStudyReaderControls(unittest.TestCase):
    def setUp(self):
        self.owned_objects = []
        self.owned_meshes = []
        self.owned_materials = []

    def tearDown(self):
        for obj in self.owned_objects:
            bpy.data.objects.remove(obj, do_unlink=True)
        for mesh in self.owned_meshes:
            bpy.data.meshes.remove(mesh)
        for material in self.owned_materials:
            bpy.data.materials.remove(material)

    def cube(self, *, vertices=VERTICES, faces=FACES, material=True):
        mesh = bpy.data.meshes.new("StudyReaderControl.Mesh")
        self.owned_meshes.append(mesh)
        mesh.from_pydata(vertices, [], faces)
        mesh.update(calc_edges=True)
        obj = bpy.data.objects.new("StudyReaderControl.Object", mesh)
        self.owned_objects.append(obj)
        if material:
            mat = bpy.data.materials.new("StudyReaderControl.Material")
            self.owned_materials.append(mat)
            mesh.materials.append(mat)
        return obj

    def test_closed_outward_cube_passes(self):
        audit, tree = mesh_audit(self.cube())
        self.assertTrue(audit["passed"], audit)
        self.assertTrue(audit["closed_outward"])
        self.assertEqual(audit["component_count"], 1)
        self.assertAlmostEqual(audit["signed_volume_range"][0], 8.0)
        self.assertIsNotNone(tree)

    def test_missing_face_is_rejected(self):
        audit, tree = mesh_audit(self.cube(faces=FACES[:-1]))
        self.assertFalse(audit["passed"])
        self.assertFalse(audit["closed_outward"])
        self.assertGreater(audit["topology_totals"]["nonmanifold"], 0)
        self.assertIsNone(tree)

    def test_all_faces_inward_are_rejected(self):
        audit, tree = mesh_audit(self.cube(faces=[tuple(reversed(face)) for face in FACES]))
        self.assertFalse(audit["passed"])
        self.assertLess(audit["signed_volume_range"][0], 0)
        self.assertIsNone(tree)

    def test_collapsed_faces_are_rejected(self):
        vertices = [(x, y, 0) for x, y, _z in VERTICES]
        audit, tree = mesh_audit(self.cube(vertices=vertices))
        self.assertFalse(audit["passed"])
        self.assertGreater(audit["topology_totals"]["degenerate"], 0)
        self.assertIsNone(tree)

    def test_probe_rejects_blocked_clear_and_absent_role(self):
        obj = self.cube()
        audit, tree = mesh_audit(obj)
        self.assertTrue(audit["passed"])
        objects, trees = {"body": [obj]}, {obj.name: tree}
        probe = {"name": "cross-cube", "origin": [-3, 0, 0],
                 "direction": [1, 0, 0], "distance": 6.0,
                 "roles": ["body"], "expect": "clear"}
        blocked = run_probe(probe, objects, trees)
        self.assertFalse(blocked["passed"])
        self.assertIsNotNone(blocked["nearest_hit"])
        hit = run_probe(dict(probe, expect="hit"), objects, trees)
        self.assertTrue(hit["passed"], hit)
        self.assertAlmostEqual(hit["nearest_hit"]["distance"], 2.0, places=5)
        clear = run_probe(dict(probe, origin=[-3, 2, 0]), objects, trees)
        self.assertTrue(clear["passed"], clear)
        absent = run_probe(dict(probe, roles=["essential"]), objects, trees)
        self.assertFalse(absent["passed"])
        self.assertIn("absent roles", absent["error"])

    def test_materialless_cube_is_rejected(self):
        audit, _tree = mesh_audit(self.cube(material=False))
        self.assertTrue(audit["closed_outward"])
        self.assertFalse(audit["passed"])
        self.assertEqual(audit["invalid_material_faces"], 6)

    def test_declared_contact_requires_actual_column_and_slab(self):
        column=self.cube(vertices=[(x*.2,y*.2,z+1) for x,y,z in VERTICES])
        slab=self.cube(vertices=[(x*2,y*2,z*.15+2.15) for x,y,z in VERTICES])
        metadata={'support_contacts':[{'center_xy':[0,0],'bottom_z':0,'top_z':2}]}
        result=support_contacts(metadata,{'essential':[column,slab]})
        self.assertTrue(result[0]['passed'],result)
        self.assertAlmostEqual(result[0]['gap_z'],0,places=5)
        for vertex in slab.data.vertices:
            vertex.co.z+=.2
        slab.data.update()
        separated=support_contacts(metadata,{'essential':[column,slab]})
        self.assertFalse(separated[0]['passed'],separated)
        missing=support_contacts(metadata,{'essential':[column]})
        self.assertFalse(missing[0]['passed'],missing)

    def test_hit_at_wrong_declared_height_is_rejected(self):
        obj=self.cube(); audit,tree=mesh_audit(obj)
        probe={'name':'ceiling','origin':[0,0,-3],'direction':[0,0,1],
               'distance':6,'expect':'hit','roles':['body'],'expected_hit_z':-1}
        self.assertTrue(run_probe(probe,{'body':[obj]},{obj.name:tree})['passed'])
        self.assertFalse(run_probe(dict(probe,expected_hit_z=1),{'body':[obj]},{obj.name:tree})['passed'])

    def test_identical_duplicate_solids_are_rejected(self):
        vertices=[*VERTICES,*VERTICES]
        faces=[*FACES,*[tuple(i+8 for i in f) for f in FACES]]
        audit,_=mesh_audit(self.cube(vertices=vertices,faces=faces))
        self.assertTrue(audit['closed_outward'])
        self.assertEqual(audit['coordinate_faces']['same_direction_groups'],6)
        self.assertFalse(audit['passed'])


if __name__ == "__main__":
    # Blender's own command-line arguments must not be passed to unittest.
    unittest.main(argv=[__file__], verbosity=2)
