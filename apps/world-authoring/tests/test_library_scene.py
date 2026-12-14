from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest

from world_authoring.critique import critique_scene
from world_authoring.library import EnvironmentReferenceLibrary
from world_authoring.scene import SceneStore, create_exercise_plans, validate_camera, validate_scene


def catalog_fixture():
    return SimpleNamespace(taxis={}, graveyards={106: {
        "source": "WorldSafeLocs.dbc", "map_id": 0, "position": [-9339, 171, 62], "name": "Goldshire"}},
        sources=[{"path": "WorldSafeLocs.dbc", "sha256": "source-hash"}])


class LibraryTests(unittest.TestCase):
    def test_seeding_is_idempotent_and_selection_is_not_measured_style(self):
        with tempfile.TemporaryDirectory() as directory:
            library = EnvironmentReferenceLibrary(directory)
            result = library.seed(catalog_fixture())
            self.assertEqual(result["selected_count"], 1)
            self.assertEqual(library.seed(catalog_fixture())["added_ids"], [])
            reference = library.get_reference("ref-classic-goldshire")
            self.assertIsNone(reference["biome"]["value"])
            self.assertFalse(reference["full_zone_studied"])
            self.assertEqual(set(reference["studies"]), {"macro", "meso", "micro"})
            self.assertNotIn("studies", library.list_references()["items"][0])

    def test_stale_region_is_unknown_and_registered_evidence_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            library = EnvironmentReferenceLibrary(directory)
            library.seed(catalog_fixture())
            report = {"mode": "region", "query": {"map_id": 0}, "source_snapshot": {"stable": False}}
            artifact = library.ingest_region_report("ref-classic-goldshire", "micro", report)
            study = library.get_reference("ref-classic-goldshire", "micro")["study"]
            self.assertEqual(study["measurements"]["region"]["confidence"], "unknown")
            self.assertEqual(library.read_evidence("ref-classic-goldshire", artifact["id"]), report)
            Path(artifact["path"]).write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                library.read_evidence("ref-classic-goldshire", artifact["id"])

    def test_visual_observation_requires_real_registered_pixels(self):
        with tempfile.TemporaryDirectory() as directory:
            library = EnvironmentReferenceLibrary(directory)
            library.seed(catalog_fixture())
            with self.assertRaises(ValueError):
                library.record_observation("ref-classic-goldshire", "micro", "Beautiful style", "visual",
                                           "observed", ["invented-capture"])
            with self.assertRaises(ValueError):
                library.get_reference("../outside")

    def test_concise_source_summary_keeps_actual_placement_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            library = EnvironmentReferenceLibrary(directory)
            library.seed(catalog_fixture())
            metrics = {"status": "measured", "placement_summary": {"M2": 3}, "limits": {"bounded": True},
                       "placements": [{"id": "raw-source-placement"}], "chunks": [{"mesh": "raw-only"}]}
            artifact = library.ingest_source_metrics("ref-classic-goldshire", "micro", metrics)
            summary = library.get_reference("ref-classic-goldshire", "micro")["study"]
            summary = summary["measurements"]["source_adt"]["summary"]
            self.assertEqual(summary["placement_summary"], {"M2": 3})
            self.assertNotIn("placements", summary)
            self.assertEqual(library.read_evidence("ref-classic-goldshire", artifact["id"]), metrics)


class IntermediateSceneTests(unittest.TestCase):
    def test_independent_plans_preserve_approval_publication_boundary(self):
        scenes = create_exercise_plans()
        self.assertEqual(len(scenes), 3)
        with tempfile.TemporaryDirectory() as directory:
            store = SceneStore(directory)
            scene = scenes[0]
            first = store.create(scene)
            with self.assertRaises(FileExistsError):
                store.create(scene)
            revised = deepcopy(scene)
            revised["objects"][0]["position"][0] += 1
            second = store.save_revision(revised)
            self.assertNotEqual(first["path"], second["path"])
            self.assertEqual(store.load(scene["id"], first["id"])["objects"][0]["position"],
                             scene["objects"][0]["position"])
            approval = store.approve(scene["id"], second["id"], {"user_authorized": True, "approved_by": "user"})
            self.assertFalse(approval["publication_allowed"])

    def test_invalid_axes_and_publication_rejected(self):
        scene = create_exercise_plans()[0]
        camera = deepcopy(scene["cameras"][0])
        camera["coordinate_frame"] = "noggit_axes"
        with self.assertRaises(ValueError):
            validate_camera(camera)
        scene["publication_allowed"] = True
        with self.assertRaises(ValueError):
            validate_scene(scene)

    def test_artistic_hypotheses_are_not_measured_reference_comparisons(self):
        scene = create_exercise_plans()[0]
        critic = critique_scene(scene, {"elevation_range_yards": {
            "value": 10, "confidence": "possible", "evidence_ids": ["artist-hypothesis"]}})
        self.assertEqual(critic["reference_comparisons"], [])
        self.assertFalse(critic["visual_quality_verified"])
        self.assertFalse(critic["safe_to_apply_automatically"])


if __name__ == "__main__":
    unittest.main()
