import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import subprocess

from world_authoring import dungeon_validation as validation


def fixture_map():
    strings = b"\0Deadmines\0The Deadmines\0"
    row = [0] * 66
    row[0:3] = [36, 1, 1]
    row[5] = 11
    row[22], row[57], row[65] = 1581, 23, 5
    row[58] = struct.unpack("<I", struct.pack("<f", 1.0))[0]
    return struct.pack("<4s4I", b"WDBC", 1, 66, 264, len(strings)) + struct.pack("<66I", *row) + strings


def fixture_difficulty():
    row = [0] * 23
    row[0:3], row[20:23] = [10, 36, 0], [86400, 5, 0]
    return struct.pack("<4s4I", b"WDBC", 1, 23, 92, 1) + struct.pack("<23I", *row) + b"\0"


def audit_fixture(map_bytes=None, difficulty_bytes=None, database_status="measured"):
    maps = validation.inspect_map_dbc(map_bytes or fixture_map())
    difficulties = validation.inspect_mapdifficulty_dbc(difficulty_bytes or fixture_difficulty())
    client = {"id": "client-audit", "status": "measured", "sources": {"Map": [maps],
                                                                 "MapDifficulty": [difficulties]}}
    database = {"id": "database-audit", "status": database_status, "range": [900, 999],
                "tables": {"map_dbc": [], "mapdifficulty_dbc": [], "instance_template": []},
                "maximum_difficulty_record_id": 755}
    return validation.audit_map_registration(client, maps, difficulties, database, map_id=900,
                                             map_directory="CinderveinFoundry")


def chunk(name, payload):
    return name[::-1].encode("ascii") + struct.pack("<I", len(payload)) + payload


def fixture_wdt():
    return (chunk("MVER", struct.pack("<I", 18)) + chunk("MPHD", struct.pack("<8I", 1, *([0] * 7)))
            + chunk("MAIN", b"\0" * 32768) + chunk("MWMO", b"World\\wmo\\Custom\\test.wmo\0")
            + chunk("MODF", struct.pack("<2I12f4H", 0, 0xFFFFFFFF, *([0.0] * 6),
                                         -10, -10, -5, 10, 10, 5, 0, 0, 0, 0)))


class RegistrationTests(unittest.TestCase):
    def test_append_map_preserves_original_records_strings_and_clears_donor_zone(self):
        original = fixture_map()
        staged, proof = validation.append_map_entry(original, map_id=900, map_directory="CinderveinFoundry",
                                                    title="Cindervein Foundry")
        self.assertEqual(staged[20:284], original[20:284])
        self.assertEqual(staged[548:548 + len(original[284:])], original[284:])
        entries = validation.inspect_map_dbc(staged)["entries"]
        self.assertEqual(entries[0], validation.inspect_map_dbc(original)["entries"][0])
        self.assertEqual(entries[1]["name_enUS"], "Cindervein Foundry")
        self.assertEqual(entries[1]["linked_area_id"], 0)
        self.assertTrue(proof["original_rows_byte_exact"])
        self.assertEqual(proof["source_sha256"], hashlib.sha256(original).hexdigest())

    def test_map_id_directory_and_wrong_template_conflicts_rejected(self):
        for kwargs in ({"map_id": 36, "map_directory": "CinderveinFoundry"},
                       {"map_id": 900, "map_directory": "deadmines"},
                       {"map_id": True, "map_directory": "CinderveinFoundry"},
                       {"map_id": 900, "map_directory": "../Custom"}):
            with self.assertRaises(ValueError):
                validation.append_map_entry(fixture_map(), title="Test", **kwargs)
        row = bytearray(fixture_map())
        struct.pack_into("<I", row, 28, 0)
        with self.assertRaises(ValueError):
            validation.append_map_entry(bytes(row), map_id=900, map_directory="CinderveinFoundry", title="Test")

    def test_difficulty_preserves_rows_and_normal_capacity(self):
        original = fixture_difficulty()
        staged, proof = validation.append_mapdifficulty_entry(original, map_id=900, record_id=940)
        self.assertEqual(original[20:112], staged[20:112])
        entry = validation.inspect_mapdifficulty_dbc(staged)["entries"][1]
        self.assertEqual(entry, dict(id=940, map_id=900, difficulty=0, reset_time=86400, max_players=5))
        self.assertEqual(proof["staged_record_count"], 2)

    def test_malformed_schema_size_string_and_duplicate_ids_rejected(self):
        original = fixture_map()
        variants = [original[:-1], original + b"x"]
        for offset, value in ((8, 65), (12, 260), (24, 99999)):
            altered = bytearray(original)
            struct.pack_into("<I", altered, offset, value)
            variants.append(bytes(altered))
        duplicate = struct.pack("<4s4I", b"WDBC", 2, 66, 264, len(original[284:]))
        variants.append(duplicate + original[20:284] * 2 + original[284:])
        for data in variants:
            with self.subTest(data_sha=hashlib.sha256(data).hexdigest()), self.assertRaises(ValueError):
                validation.inspect_map_dbc(data)

    def test_database_unknown_never_becomes_free_id(self):
        self.assertEqual(audit_fixture(database_status="unknown")["status"], "unknown")
        audit = audit_fixture()
        self.assertEqual(audit["status"], "unused_in_audited_sources")
        self.assertEqual(audit["next_difficulty_record_id"], 756)
        self.assertFalse(audit["deployment_reserved"])

    def test_database_existing_script_conflicts_even_if_dbc_unused(self):
        maps = validation.inspect_map_dbc(fixture_map())
        difficulty = validation.inspect_mapdifficulty_dbc(fixture_difficulty())
        client = {"id": "client", "status": "measured", "sources": {"Map": [maps],
                                                                     "MapDifficulty": [difficulty]}}
        database = {"id": "database", "status": "measured", "range": [900, 999],
                    "tables": {"instance_template": [{"map": 900, "parent": 0, "script": "existing"}]}}
        audit = validation.audit_map_registration(client, maps, difficulty, database, map_id=900,
                                                  map_directory="CinderveinFoundry")
        self.assertEqual(audit["status"], "conflict")
        self.assertEqual(audit["conflicts"][0]["entry"]["script"], "existing")

    def test_staged_files_exact_readback_and_immutable(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(validation, "DUNGEON_ROOT", Path(temporary)):
            directory = Path(temporary) / "stage"
            kwargs = dict(output_dir=directory, map_id=900, map_directory="CinderveinFoundry", title="Test",
                          difficulty_record_id=756, audit=audit_fixture())
            receipt = validation.stage_registration(fixture_map(), fixture_difficulty(), fixture_map(),
                                                     fixture_difficulty(), **kwargs)
            for item in receipt["files"]:
                self.assertEqual(hashlib.sha256(Path(item["path"]).read_bytes()).hexdigest(), item["sha256"])
            sql = (directory / "server-payload/registration-sql-proposal.txt").read_text()
            self.assertNotIn("DELETE FROM", sql)
            self.assertIn("WHERE NOT EXISTS", sql)
            self.assertEqual((directory / "rollback/client/Map.dbc").read_bytes(), fixture_map())
            self.assertEqual(json.loads((directory / "registration-receipt.json").read_text())["id"], receipt["id"])
            self.assertEqual(len({record["id"] for record in receipt["records"]}), 4)
            with self.assertRaises(ValueError):
                validation.stage_registration(fixture_map(), fixture_difficulty(), fixture_map(),
                                              fixture_difficulty(), **kwargs)

    def test_staging_rejects_unmeasured_changed_inputs_and_output_escape(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(validation, "DUNGEON_ROOT", Path(temporary)):
            kwargs = dict(output_dir=Path(temporary) / "stage", map_id=900, map_directory="CinderveinFoundry",
                          title="Test", difficulty_record_id=756, audit=audit_fixture())
            for alteration in ({"audit": audit_fixture(database_status="unknown")},
                               {"output_dir": Path(temporary).parent / "escaped"},
                               {"difficulty_record_id": 755}):
                with self.assertRaises(ValueError):
                    validation.stage_registration(fixture_map(), fixture_difficulty(), fixture_map(),
                                                  fixture_difficulty(), **(kwargs | alteration))
            changed = bytearray(fixture_map())
            struct.pack_into("<I", changed, 20 + 22 * 4, 999)
            with self.assertRaises(ValueError):
                validation.stage_registration(bytes(changed), fixture_difficulty(), fixture_map(),
                                              fixture_difficulty(), **kwargs)
            self.assertFalse((Path(temporary) / "stage").exists())

    def test_historical_receipt_rebind_validates_bytes_and_preserves_original(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(validation, "DUNGEON_ROOT", Path(temporary)):
            directory = Path(temporary) / "stage"
            validation.stage_registration(fixture_map(), fixture_difficulty(), fixture_map(), fixture_difficulty(),
                                          output_dir=directory, map_id=900, map_directory="CinderveinFoundry",
                                          title="Test", difficulty_record_id=756, audit=audit_fixture())
            source = directory / "registration-receipt.json"
            before = source.read_bytes()
            bound = validation.bind_registration_receipt(source, directory / "bound-receipt.json")
            self.assertEqual(source.read_bytes(), before)
            self.assertEqual(len({row["id"] for row in bound["records"]}), 4)
            self.assertEqual(bound["history"]["sha256"], hashlib.sha256(before).hexdigest())
            (directory / "client-payload/DBFilesClient/Map.dbc").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                validation.bind_registration_receipt(source, directory / "bad-receipt.json")

    def test_protected_root_rejected_even_if_dungeon_root_is_retargeted(self):
        with tempfile.TemporaryDirectory() as temporary:
            protected = Path(temporary)
            with patch.object(validation, "DUNGEON_ROOT", protected), patch.object(
                    validation, "PROTECTED_ROOTS", (protected,)):
                with self.assertRaises(ValueError):
                    validation._isolated(protected / "stage")

    def test_installed_layout_does_not_treat_tools_parent_as_source_repository(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            installed_file = root / "Tools/World Authoring/world_authoring/dungeon_validation.py"
            installed_file.parent.mkdir(parents=True)
            installed_file.write_bytes(Path(validation.__file__).read_bytes())
            spec = importlib.util.spec_from_file_location("world_authoring._installed_validation_test", installed_file)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            self.assertIsNone(module._SOURCE_REPOSITORY)
            module.DUNGEON_ROOT = root / "Tools/World Authoring/dungeon-lab"
            output = module.DUNGEON_ROOT / "stage"
            self.assertEqual(module._isolated(output), output.resolve())

    def test_mysql_audit_is_read_only_and_deletes_temporary_credentials(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(validation, "DUNGEON_ROOT", Path(temporary)):
            root = Path(temporary)
            config, executable = root / "worldserver.conf", root / "mysql.exe"
            config.write_text('WorldDatabaseInfo = "127.0.0.1;3306;test;secret-test-password;world"\n')
            executable.write_bytes(b"installed-cli-fixture")
            output = ("max_difficulty_id\t755\n" + "".join(
                f"schema\tinstance_template\t{column}\t{kind}\n" for column, kind in (
                    ("map", "smallint unsigned"), ("parent", "smallint unsigned"),
                    ("script", "varchar(128)"), ("allowMount", "tinyint unsigned"))))

            def run(arguments, **kwargs):
                defaults = Path(arguments[1].split("=", 1)[1])
                self.assertIn("secret-test-password", defaults.read_text())
                self.assertIn("START TRANSACTION READ ONLY", kwargs["input"])
                self.assertIn("ROLLBACK", kwargs["input"])
                self.assertNotIn("INSERT", kwargs["input"])
                return SimpleNamespace(returncode=0, stdout=output, stderr="")

            with patch.object(validation.subprocess, "run", side_effect=run):
                result = validation.audit_database_mysql(config, executable, output_dir=root / "audit",
                                                         map_directory="CinderveinFoundry")
            self.assertEqual(result["status"], "measured")
            self.assertEqual(result["maximum_difficulty_record_id"], 755)
            self.assertNotIn("secret-test-password", json.dumps(result))
            self.assertEqual(list((root / "audit").iterdir()), [])
            with patch.object(validation.subprocess, "run", side_effect=subprocess.TimeoutExpired("cli", 15)):
                result = validation.audit_database_mysql(config, executable, output_dir=root / "audit",
                                                         map_directory="CinderveinFoundry")
            self.assertEqual(result["status"], "unknown")
            self.assertEqual(list((root / "audit").iterdir()), [])


class WdtTests(unittest.TestCase):
    def test_stock_compatible_global_only_layout(self):
        result = validation.validate_global_wdt(fixture_wdt(), expected_wmo="World/wmo/Custom/test.wmo")
        self.assertEqual(result["terrain_tiles"], 0)
        self.assertEqual(result["placement"]["scale_raw"], 0)
        self.assertIsNone(result["native_reachability"])

    def test_bad_global_flag_missing_main_incomplete_modf_and_wrong_member_rejected(self):
        data = fixture_wdt()
        flags = bytearray(data)
        struct.pack_into("<I", flags, 20, 0)
        for altered in (bytes(flags), data[:-1], chunk("MVER", struct.pack("<I", 18)) + data[52:]):
            with self.assertRaises(ValueError):
                validation.validate_global_wdt(altered)
        with self.assertRaises(ValueError):
            validation.validate_global_wdt(data, expected_wmo="World/wmo/Custom/other.wmo")


if __name__ == "__main__":
    unittest.main()
