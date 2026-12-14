import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest

from world_authoring.dungeon_package import build_client_patch, isolated_path, payload_files, read_summary
from world_authoring.render_blender import AUTHORING_ROOT
from world_authoring.source_metrics import DEFAULT_STORMLIB


class DungeonPackageTests(unittest.TestCase):
    def setUp(self):
        self.base = AUTHORING_ROOT / "dungeon-lab" / "verification"
        self.base.mkdir(parents=True, exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix="package-test-", dir=self.base)
        self.root = Path(self.temporary.name).resolve()
        self.assertIn(AUTHORING_ROOT.resolve(), self.root.parents)
        self.addCleanup(self.temporary.cleanup)

    def test_active_client_output_is_rejected(self):
        with self.assertRaises(ValueError):
            isolated_path(r"G:\WoW Stuff\ChromieCraft_3.3.5a\Data\patch-9.MPQ")

    def test_identical_basenames_retain_distinct_native_paths(self):
        payload = self.root / "payload"
        payload.mkdir()
        (payload / "one").mkdir()
        (payload / "two").mkdir()
        (payload / "one" / "Map.dbc").write_bytes(b"one")
        (payload / "two" / "Map.dbc").write_bytes(b"two")
        files = payload_files(payload)
        self.assertEqual([row["member"] for row in files], ["one/Map.dbc", "two/Map.dbc"])

    def test_existing_archive_is_immutable(self):
        archive = self.root / "patch-9.MPQ"
        archive.write_bytes(b"keep original")
        with self.assertRaises(ValueError):
            build_client_patch(self.root, archive)
        self.assertEqual(archive.read_bytes(), b"keep original")

    def test_concise_overview_verifies_its_saved_checksum(self):
        overview = b'{"name":"Cindervein Foundry","runtime_reachable":"unknown"}'
        (self.root / "overview.json").write_bytes(overview)
        (self.root / "package-receipt.json").write_text(
            json.dumps({"overview_sha256": hashlib.sha256(overview).hexdigest()}), encoding="utf-8")
        self.assertEqual(read_summary(self.root)["runtime_reachable"], "unknown")
        (self.root / "overview.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            read_summary(self.root)

    @unittest.skipUnless(os.name == "nt" and DEFAULT_STORMLIB.is_file(), "installed native StormLib required")
    def test_native_mpq_preserves_member_hierarchy_and_readbacks(self):
        payload = self.root / "payload"
        member = payload / "World" / "Maps" / "CinderveinFoundry" / "CinderveinFoundry.wdt"
        member.parent.mkdir(parents=True)
        member.write_bytes(b"native path readback fixture\0" * 200)
        summary = build_client_patch(payload, self.root / "patch-9.MPQ")
        self.assertEqual(summary["member_count"], 1)
        self.assertTrue(summary["all_members_readback_verified"])
        receipt = json.loads((self.root / "patch-9.mpq-receipt.json").read_text(encoding="utf-8"))
        self.assertEqual(receipt["members"][0]["member"], "World/Maps/CinderveinFoundry/CinderveinFoundry.wdt")
        self.assertEqual(receipt["members"][0]["sha256"], receipt["members"][0]["readback_sha256"])


if __name__ == "__main__":
    unittest.main()
