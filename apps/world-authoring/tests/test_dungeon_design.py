from copy import deepcopy
import json
import math
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from world_authoring import dungeon_design as design


def fixture_palette():
    members = ["DarkIronLight01.M2", "DarkIronCrate01.m2", "DarkIronKeg01.m2", "DarkIronAnvil.m2",
               "DarkIronNode.m2", "ElwynnMineCart.m2", "PICK.m2", "DarkIronForge.m2", "DarkIronBrazier.m2"]
    return {"assets": [{"id": "fixture-" + str(i), "asset_path": "World/Fixture/" + member,
                       "evidence_id": "fixture-source-" + str(i), "source": {"member_sha256": "a" * 64},
                       "static_vertex_bounds_model_local": {"minimum": [-.2, -.2, 0], "maximum": [.2, .2, 1]}}
                      for i, member in enumerate(members)]}


def fixture_materials():
    return [{"material_id": i, "texture_member": "Fixture/Texture" + str(i) + ".BLP",
             "source_sha256": "b" * 64, "evidence_ids": ["fixture-texture-" + str(i)]} for i in range(3)]


class DungeonDesignTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.palette = fixture_palette()
        cls.plan = design.create_dungeon_plan(cls.palette, fixture_materials())
        cls.mesh = design.build_dungeon_mesh(cls.plan)

    def test_union_is_exact_and_disconnected_floor_is_rejected(self):
        a = [[0, 0], [4, 0], [4, 4], [0, 4]]
        b = [[3, 1], [6, 1], [6, 3], [3, 3]]
        boundary = design.union_boundary([a, b])
        self.assertAlmostEqual(design._area(boundary), 20)
        self.assertAlmostEqual(sum(design._area(t) for t in design.triangulate(boundary)), 20)
        with self.assertRaises(ValueError):
            design.union_boundary([a, [[10, 0], [12, 0], [12, 2], [10, 2]]])

    def test_native_mesh_budget_winding_and_actual_entrance_gap(self):
        self.assertLess(self.mesh["summary"]["vertices"], 60000)
        for group in self.mesh["groups"]:
            self.assertEqual(len(group["vertices_server"]), len(group["uvs_blender"]))
            self.assertEqual(len(group["triangles"]), len(group["triangle_evidence_ids"]))
            if group["surface_role"] == "floor":
                self.assertTrue(all(normal[2] > .9 for normal in group["normals_server"]))
            elif group["surface_role"] == "roof":
                self.assertTrue(all(normal[2] < 0 for normal in group["normals_server"]))
            else:
                self.assertFalse(any(all(abs(group["vertices_server"][i][0] + 8) < 1e-8 for i in face)
                                     for face in group["triangles"]))

    def test_actual_mesh_change_changes_geometry_and_triangle_evidence_identity(self):
        original = design._floor_z
        with patch.object(design, "_floor_z", side_effect=lambda x, y: original(x, y) + .1):
            changed = design.build_dungeon_mesh(self.plan)
        self.assertNotEqual(changed["id"], self.mesh["id"])
        self.assertNotEqual(changed["groups"][0]["triangle_evidence_ids"],
                            self.mesh["groups"][0]["triangle_evidence_ids"])

    def test_reserved_route_is_connected_and_runtime_claims_stay_unknown(self):
        result = design.critique_dungeon(self.plan, self.mesh)
        self.assertEqual(result["findings"], [])
        self.assertIsNone(result["native_reachable"])
        self.assertIsNone(result["actor_reachable"])
        self.assertEqual(result["connected_floor_components"], 1)
        self.assertLess(result["floor_slope_max_degrees"], 8)
        self.assertTrue(all(sample["sample"] for sample in result["route_samples"]))

    def test_edited_pose_cannot_reuse_old_footprint_or_support(self):
        edited = deepcopy(self.plan)
        obj = edited["objects"][0]
        obj["position"]["server"][:2] = [5, 0]
        codes = {row["code"] for row in design.critique_dungeon(edited, self.mesh)["findings"]}
        self.assertIn("stale_pose_measurement", codes)
        self.assertIn("prop_route_overlap", codes)
        refreshed = design.refresh_dungeon_placements(edited, self.mesh, self.palette, ground=True)
        codes = {row["code"] for row in design.critique_dungeon(refreshed, self.mesh)["findings"]}
        self.assertNotIn("stale_pose_measurement", codes)
        self.assertIn("prop_route_overlap", codes)
        self.assertNotEqual(refreshed["objects"][0]["floor_support_samples"], obj["floor_support_samples"])

    def test_vertical_pose_edit_is_remeasured_against_roof_and_ground(self):
        edited = deepcopy(self.plan)
        edited["objects"][0]["position"]["server"][2] += 20
        codes = {row["code"] for row in design.critique_dungeon(edited, self.mesh)["findings"]}
        self.assertIn("prop_roof_envelope", codes)
        self.assertIn("prop_ground_gap", codes)

    def test_refresh_rejects_changed_source_identity_and_header_only_palette(self):
        palette = deepcopy(self.palette)
        palette["assets"][0]["source"]["member_sha256"] = "c" * 64
        with self.assertRaises(ValueError):
            design.refresh_dungeon_placements(self.plan, self.mesh, palette)
        palette = deepcopy(self.palette)
        palette["assets"][0].pop("static_vertex_bounds_model_local")
        with self.assertRaises(ValueError):
            design.create_dungeon_plan(palette, fixture_materials())

    def test_conforming_refinement_preserves_area_and_edge_budget(self):
        triangles = design._refine([[[0, 0], [12, 0], [0, 12]], [[12, 0], [12, 12], [0, 12]]], 3)
        self.assertAlmostEqual(sum(design._area(t) for t in triangles), 144)
        self.assertTrue(all(math.dist(a, b) <= 3 + 1e-8 for t in triangles for a, b in design._edges(t)))
        counts = {}
        for triangle in triangles:
            for a, b in design._edges(triangle):
                edge = tuple(sorted((design._key(a), design._key(b))))
                counts[edge] = counts.get(edge, 0) + 1
        self.assertTrue(all(count == 2 or any(all(abs(point[k] - boundary) < 1e-8 for point in edge)
            for k in (0, 1) for boundary in (0, 12)) for edge, count in counts.items()))

    def test_preparation_preserves_prior_revision_and_reports_static_findings(self):
        with tempfile.TemporaryDirectory() as directory:
            prepared = design.prepare_dungeon_scene(self.plan, self.mesh, directory)
            self.assertEqual(prepared["static_findings"], 0)
            path = Path(prepared["artifacts"]["plan"]["path"])
            saved = path.read_bytes()
            with self.assertRaises(FileExistsError):
                design.prepare_dungeon_scene(self.plan, self.mesh, directory)
            self.assertEqual(path.read_bytes(), saved)

    def test_publication_and_unattributed_materials_are_rejected(self):
        bad = deepcopy(self.plan)
        bad["publication_allowed"] = True
        with self.assertRaises(ValueError):
            design.validate_dungeon_plan(bad)
        bad = deepcopy(self.plan)
        bad["materials"][0]["source_sha256"] = ""
        with self.assertRaises(ValueError):
            design.validate_dungeon_plan(bad)


if __name__ == "__main__":
    unittest.main()
