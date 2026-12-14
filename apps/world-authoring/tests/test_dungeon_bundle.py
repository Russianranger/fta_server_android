import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from world_authoring.dungeon_bundle import package_dungeon, verified_delivery_zip
from world_authoring.dungeon_package import read_summary
from world_authoring.render_blender import AUTHORING_ROOT


class DungeonBundleTests(unittest.TestCase):
    def setUp(self):
        base = AUTHORING_ROOT / "dungeon-lab" / "verification"
        base.mkdir(parents=True, exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix="bundle-test-", dir=base)
        self.root = Path(self.temporary.name).resolve()
        self.assertIn(AUTHORING_ROOT.resolve(), self.root.parents)
        self.addCleanup(self.temporary.cleanup)

    def artifact(self, value):
        path = self.root / "plan.json"
        path.write_text(json.dumps(value), encoding="utf-8")
        return {"plan": {"path": str(path), "summary": {"room_count": 1}}}

    def test_native_file_checks_do_not_certify_gameplay(self):
        package_dungeon(self.root, self.artifact({"id": "plan-foundry", "rooms": [{"id": "room-forge"}]}),
                        {"native_map_files": "readback_verified", "actor_reachable": True})
        overview = read_summary(self.root)
        self.assertEqual(overview["validation"]["native_map_files"], "readback_verified")
        self.assertEqual(overview["validation"]["actor_reachable"], "unknown")
        self.assertEqual(overview["artifacts"]["plan"]["evidence_count"], 2)

    def test_conflicting_evidence_ids_are_rejected(self):
        artifacts = self.artifact({"rooms": [{"id": "room-forge", "area": 10},
                                             {"id": "room-forge", "area": 20}]})
        with self.assertRaises(ValueError):
            package_dungeon(self.root, artifacts, {})

    def test_changed_capture_cannot_be_presented_as_verified(self):
        image = self.root / "forge.png"
        image.write_bytes(b"new image")
        with self.assertRaises(ValueError):
            package_dungeon(self.root, self.artifact({"id": "plan-foundry"}), {},
                            [{"name": "forge", "path": str(image), "sha256": hashlib.sha256(b"old image").hexdigest()}])
        self.assertFalse((self.root / "package-receipt.json").exists())

    def test_shared_source_ids_retain_distinct_measurement_contexts(self):
        from world_authoring.cave_store import CaveStore
        sheet_capture = {"evidence_id": "capture-hash", "rectangle": [0, 1]}
        artifacts = self.artifact({"captures": [{"evidence_id": "capture-hash", "camera": [1, 2, 3]}],
                                   "contact_sheet": {"captures": [sheet_capture]}})
        result = package_dungeon(self.root, artifacts, {})
        evidence = CaveStore(self.root / "store").evidence(result["artifacts"]["plan"]["id"], "capture-hash")
        self.assertEqual(evidence["kind"], "contextual_evidence")
        self.assertEqual(len(evidence["occurrences"]), 2)
        self.assertEqual(evidence["occurrences"][0]["record"]["camera"], [1, 2, 3])

    def test_delivery_retains_paths_and_rejects_traversal(self):
        payload = self.root / "native.wdt"
        payload.write_bytes(b"staged native asset")
        with self.assertRaises(ValueError):
            verified_delivery_zip(self.root, self.root / "bad.zip", {"../outside.wdt": payload})
        result = verified_delivery_zip(self.root, self.root / "delivery.zip",
                                       {"Client/World/Maps/CinderveinFoundry/CinderveinFoundry.wdt": payload})
        with zipfile.ZipFile(result["path"]) as archive:
            self.assertEqual(archive.namelist(), ["Client/World/Maps/CinderveinFoundry/CinderveinFoundry.wdt"])
            self.assertEqual(archive.read(archive.namelist()[0]), payload.read_bytes())

    def test_authored_face_can_be_retrieved_directly_by_its_evidence_id(self):
        from world_authoring.cave_store import CaveStore
        group = {"id": "group-floor", "surface_role": "floor", "vertices_server": [[0, 0, 0], [1, 0, 0], [0, 1, 0]],
                 "triangles": [[0, 1, 2]], "triangle_evidence_ids": ["geometry-unique:floor:triangle:0"],
                 "triangle_material_ids": [0], "uvs_blender": [[0, 0], [1, 0], [0, 1]],
                 "normals_server": [[0, 0, 1]] * 3}
        result = package_dungeon(self.root, self.artifact({"groups": [group]}), {})
        store = CaveStore(self.root / "store")
        face = store.evidence(result["artifacts"]["plan"]["id"], "geometry-unique:floor:triangle:0")
        self.assertEqual(face["vertices_server"], group["vertices_server"])
        self.assertEqual(face["material_id"], 0)

    def test_content_layout_id_resolves_even_when_record_has_a_named_id(self):
        from world_authoring.cave_store import CaveStore
        source = {'id': 'foundry', 'id_evidence': 'layout-hash', 'evidence_id': 'measured-source-hash'}
        result = package_dungeon(self.root, self.artifact(source), {})
        store = CaveStore(self.root / 'store')
        evidence = store.evidence(result['artifacts']['plan']['id'], 'layout-hash')
        self.assertEqual(evidence['record']['id'], 'foundry')
        self.assertEqual(evidence['source_field'], 'id_evidence')
        self.assertEqual(store.evidence(result['artifacts']['plan']['id'], 'measured-source-hash')['record'], source)


if __name__ == "__main__":
    unittest.main()
