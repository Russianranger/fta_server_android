from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from world_authoring.cave_design import (
    _box_triangle_overlap, _place, _support, create_treatments, critique_treatment,
    make_contact_sheet, placement_footprint,
    render_treatment_revision, revise_treatment, visual_review, write_treatment_revision,
)
from world_authoring.cave_references import CURATED_STOCK_ASSETS
from world_authoring.library import stable_id


class FlatGeometry:
    report = {"id": "geometry:verified-test", "geometry_complete": True,
              "source": {"member_path": "World/Cave.wmo", "sha256": "unchanged-source"}}

    def floor_at(self, x, y, **kwargs):
        return {"id": stable_id("floor", [x, y]), "position_server": [x, y, 0], "floor_height_yards": 0,
                "floor_island_id": "floor-island", "evidence_ids": ["triangle:1"],
                "ceiling_clearance_yards": 20}

    def validate_footprint(self, center, radius, **kwargs):
        return {"geometry_plausible": True, "evidence_ids": ["triangle:1"], "native_reachable": None,
                "actor_reachable": None}


def palette_fixture():
    assets, roles = [], {}
    for role, members in CURATED_STOCK_ASSETS.items():
        roles[role] = []
        for member in members:
            identifier = stable_id("stock", member)
            assets.append({"id": identifier, "asset_path": member, "confidence": "measured_source",
                           "evidence_id": "source:" + identifier, "source": {"member_sha256": identifier},
                           "bounds_model_local": {"minimum": [-0.2, -0.3, -0.1], "maximum": [0.2, 0.3, 1]},
                           "dimensions_yards": [0.4, 0.6, 1.1]})
            roles[role].append(identifier)
    return {"assets": assets, "roles": roles}


class CaveDesignTests(unittest.TestCase):
    def setUp(self):
        self.geometry, self.palette = FlatGeometry(), palette_fixture()

    def test_capture_version_cannot_escape_isolated_output(self):
        scene = create_treatments(self.geometry, self.palette)[0]
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                render_treatment_revision(scene, None, "unused-baseline.json", directory,
                                          capture_version="../../active-client")
            self.assertFalse(list(Path(directory).iterdir()))

    def test_one_source_three_purposeful_treatments_keep_runtime_unknown(self):
        scenes = create_treatments(self.geometry, self.palette)
        self.assertEqual(len(scenes), 3)
        self.assertEqual({row["cave_source"]["source_sha256"] for row in scenes}, {"unchanged-source"})
        for scene in scenes:
            self.assertTrue(all(row["purpose"] and row["cluster_id"] and row["evidence_ids"]
                                for row in scene["placements"]))
            self.assertFalse(scene["publication_allowed"])
            self.assertFalse(scene["terrain_generation"])
            self.assertIsNone(scene["critique"]["actor_reachable"])
            self.assertFalse(scene["critique"]["visual_quality_verified"])
            self.assertGreaterEqual(len(scene["placements"]), 15)

    def test_actual_bound_min_z_sets_pivot_and_yaw_uses_central_transform(self):
        asset = self.palette["assets"][0]
        placement = _place(asset, "test-cart", "focal", "source-size cart", [10, 20], 90,
                           self.geometry, "cart")
        self.assertAlmostEqual(placement["position"]["server"][2], 0.1)
        footprint = placement_footprint(placement, asset)
        self.assertAlmostEqual(footprint["bounds_server"]["minimum"][2], 0)
        self.assertAlmostEqual(footprint["bounds_server"]["maximum"][0] -
                               footprint["bounds_server"]["minimum"][0], 0.6)
        self.assertAlmostEqual(footprint["bounds_server"]["maximum"][1] -
                               footprint["bounds_server"]["minimum"][1], 0.4)

    def test_actual_static_vertex_bounds_ground_props_instead_of_particle_header(self):
        asset = deepcopy(self.palette["assets"][0])
        asset["static_vertex_bounds_model_local"] = {"minimum": [-0.1, -0.1, 0.2],
                                                      "maximum": [0.1, 0.1, 0.8]}
        asset["static_vertex_count"] = 2
        placement = _place(asset, "test-static", "focal", "actual vertex grounding", [10, 20], 0,
                           self.geometry, "cart")
        self.assertAlmostEqual(placement["position"]["server"][2], -0.2)
        self.assertAlmostEqual(placement["footprint"]["bounds_server"]["minimum"][2], 0)
        self.assertEqual(placement["footprint"]["confidence"], "measured_static_vertex_envelope")

    def test_unsupported_asset_tilt_does_not_receive_upright_rectangle_validation(self):
        asset = self.palette["assets"][0]
        placement = _place(asset, "test-tilt", "focal", "test tilt", [10, 20], 0, self.geometry, "cart")
        placement["rotation"]["adt_euler_degrees"][0] = 20
        with self.assertRaises(ValueError):
            placement_footprint(placement, asset)

    def test_deliberate_scale_uses_scaled_vertex_grounding_and_survives_revision(self):
        asset = self.palette["assets"][0]
        with self.assertRaises(ValueError):
            _place(asset, "small-forge", "focal", "compact workshop forge", [10, 20], 0,
                   self.geometry, "forge", scale=0.25)
        placement = _place(asset, "small-forge", "focal", "compact workshop forge", [10, 20], 0,
                           self.geometry, "forge", scale=0.25, scale_intent="quarter scale cave work furnace")
        self.assertAlmostEqual(placement["position"]["server"][2], 0.025)
        self.assertAlmostEqual(placement["footprint"]["height_yards"], 0.275)
        scene = create_treatments(self.geometry, self.palette)[0]
        scene["placements"] = [placement]
        scene["wmo_material_overrides"] = {"0": {"texture_local_path": "isolated-beam.png", "sha256": "b" * 64}}
        updated = revise_treatment(scene, self.geometry, self.palette)
        self.assertEqual(updated["placements"][0]["scale"], 0.25)
        self.assertEqual(updated["placements"][0]["scale_intent"], placement["scale_intent"])
        self.assertEqual(updated["wmo_material_overrides"], scene["wmo_material_overrides"])
        self.assertIsNot(updated["wmo_material_overrides"], scene["wmo_material_overrides"])
        history = updated["revision_history"][-1]
        self.assertEqual(history["source_critique"]["id"], history["critique_id"])
        self.assertEqual(history["source_critique"], critique_treatment(scene, self.geometry))

    def test_highest_probe_seating_is_measured_and_keeps_runtime_unknown(self):
        class SlopedGeometry(FlatGeometry):
            def floor_at(self, x, y, **kwargs):
                sample = super().floor_at(x, y, **kwargs)
                sample["floor_height_yards"] = x * .1
                sample["position_server"][2] = x * .1
                return sample

        placement = _place(self.palette["assets"][0], "seated-forge", "focal", "seat a compact work pad",
                           [10, 20], 0, SlopedGeometry(), "forge", grounding_strategy="highest_footprint_probe")
        self.assertEqual(len(placement["support_floor_samples"]), 9)
        self.assertAlmostEqual(min(placement["validation"]["ground_gap_yards"]), .01)
        self.assertTrue(placement["validation"]["geometry_plausible"])
        self.assertIsNone(placement["validation"]["native_reachable"])

    def test_artist_pose_preserves_derived_surface_attribution(self):
        scene = create_treatments(self.geometry, self.palette)[0]
        placement = _place(self.palette["assets"][0], "marked-chest", "focal", "faction marked supply chest",
                           [10, 20], 0, self.geometry, "crate")
        placement["material_override"] = {"texture_local_path": "isolated-panel.png", "sha256": "a" * 64}
        placement["uv_transform"] = {"scale": [1, 1], "offset": [0, 0], "rotation_degrees": 0, "pivot": [.5, .5]}
        placement["derived_asset_provenance"] = {"donor_evidence_id": placement["evidence_ids"][0]}
        scene["placements"] = [placement]
        review = {"basis": "direct_render_inspection", "capture_evidence_ids": ["capture:reviewed-fixture"],
                  "proposals": [{"action": "pose", "placement_id": placement["id"],
                                 "position_server_xy": [10.5, 20], "yaw_degrees": 15,
                                 "reason": "turn the reviewed faction face toward the camera"}]}
        moved = revise_treatment(scene, self.geometry, self.palette, visual_review=review)["placements"][0]
        for key in ("material_override", "uv_transform", "derived_asset_provenance"):
            self.assertEqual(moved[key], placement[key])
        self.assertNotEqual(moved["position"], placement["position"])

    def test_route_and_combat_intrusions_are_measured_and_revision_preserves_original(self):
        scene = create_treatments(self.geometry, self.palette)[0]
        asset = self.palette["assets"][0]
        scene["placements"] = [_place(asset, "test-blocker", "focal", "test obstruction", [46, 25], 0,
                                         self.geometry, "cart")]
        before = deepcopy(scene)
        critique = critique_treatment(scene, self.geometry)
        self.assertIn("route-encroachment", {row["code"] for row in critique["findings"]})
        self.assertIn("combat-encroachment", {row["code"] for row in critique["findings"]})
        revised = revise_treatment(scene, self.geometry, self.palette, critique)
        self.assertEqual(scene, before)
        self.assertEqual(revised["revision_number"], 2)
        self.assertFalse(revised["revision_history"][-1]["aesthetic_improvement_proven"])
        self.assertEqual(revised["cave_source"], scene["cave_source"])

    def test_partial_geometry_and_unverified_palette_rejected(self):
        geometry = deepcopy(self.geometry)
        geometry.report = {**geometry.report, "geometry_complete": False}
        with self.assertRaises(ValueError):
            create_treatments(geometry, self.palette)
        self.palette["assets"][0]["confidence"] = "suggested_by_name"
        with self.assertRaises(ValueError):
            create_treatments(self.geometry, self.palette)

    def test_all_missing_support_is_false_and_unresolved_is_a_finding(self):
        scene = create_treatments(self.geometry, self.palette)[0]
        class MissingGeometry(FlatGeometry):
            def floor_at(self, *args, **kwargs):
                return None
        placement = scene["placements"][0]
        support = _support(placement, placement["footprint"], MissingGeometry())
        self.assertIs(support["geometry_plausible"], False)
        self.assertIsNone(support["floor_variation_yards"])
        self.assertEqual(support["support_samples"], 0)
        geometry = FlatGeometry()
        geometry.report = {**geometry.report, "geometry_complete": False}
        critique = critique_treatment(scene, geometry)
        self.assertIn("unresolved-placement", {row["code"] for row in critique["findings"]})

    def test_oriented_box_static_triangle_crossing_and_separation(self):
        asset = self.palette["assets"][0]
        placement = _place(asset, "test-box", "focal", "test", [0, 0], 90, self.geometry, "cart")
        crossing = [[-1, -1, 0.5], [1, -1, 0.5], [0, 1, 0.5]]
        outside = [[2, -1, 0.5], [3, -1, 0.5], [2, 1, 0.5]]
        self.assertTrue(_box_triangle_overlap(placement, asset, crossing))
        self.assertFalse(_box_triangle_overlap(placement, asset, outside))

    def test_artist_changes_require_capture_evidence_and_do_not_assert_geometry(self):
        scene = create_treatments(self.geometry, self.palette)[0]
        with self.assertRaises(ValueError):
            revise_treatment(scene, self.geometry, self.palette, visual_review={"proposals": []})
        review = {"basis": "direct_render_inspection", "capture_evidence_ids": ["capture:verified"],
                  "observations": ["Focal light overwhelms the props."], "proposals": [
                      {"action": "light-power", "name": "focal", "power": 100,
                       "reason": "Actual render crops show a dominant light patch."}]}
        revision = revise_treatment(scene, self.geometry, self.palette, visual_review=review)
        self.assertEqual(next(row for row in revision["lights"]["fixtures"] if row["name"] == "focal")["power"], 100)
        self.assertFalse(revision["critique"]["visual_quality_verified"])

    def test_immutable_files_and_publication_boundary(self):
        scene = create_treatments(self.geometry, self.palette)[0]
        with tempfile.TemporaryDirectory() as directory:
            first = write_treatment_revision(scene, directory)
            self.assertEqual(first, write_treatment_revision(scene, directory))
            revision = revise_treatment(scene, self.geometry, self.palette)
            second = write_treatment_revision(revision, directory)
            self.assertNotEqual(first["path"], second["path"])
            self.assertEqual(json.loads(Path(first["path"]).read_text())["revision_number"], 1)
            Path(first["path"]).write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                write_treatment_revision(scene, directory)
            scene["publication_allowed"] = True
            with self.assertRaises(ValueError):
                write_treatment_revision(scene, directory)

    def test_contact_pixels_and_review_hashes_are_traceable(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "capture.png"
            Image.new("RGB", (32, 20), "red").save(path)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            capture = {"view": "focal", "path": str(path), "sha256": digest, "evidence_id": "capture:" + digest}
            receipt = {"captures": [capture], "revision_id": "revision-test"}
            sheet = make_contact_sheet([capture], Path(directory) / "sheet.png", title="diagnostic")
            self.assertEqual(sheet["captures"][0]["sha256"], digest)
            self.assertEqual(visual_review(receipt, ["Red rectangle visible."])["confidence"], "artist_judgment")
            first_review = visual_review(receipt, ["Solid rectangle visible."])
            Image.new("RGB", (32, 20), "blue").save(path)
            new_digest = hashlib.sha256(path.read_bytes()).hexdigest()
            recapture = deepcopy(receipt)
            recapture["captures"][0].update(sha256=new_digest, evidence_id="capture:" + new_digest)
            second_review = visual_review(recapture, ["Solid rectangle visible."])
            self.assertNotEqual(first_review["id"], second_review["id"])
            self.assertEqual(second_review["capture_evidence_ids"], ["capture:" + new_digest])
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                visual_review(receipt, ["Previous pixels."])


if __name__ == "__main__":
    unittest.main()
