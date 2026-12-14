import struct
import tempfile
import unittest
from pathlib import Path

from world_inspector.dbc import DbcCatalog, DbcError, Table


class DbcTests(unittest.TestCase):
    def test_bad_layout_fails_before_interpreting_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.dbc"
            path.write_bytes(struct.pack("<4s4I", b"WDBC", 1, 2, 8, 1) + b"\0" * 9)
            with self.assertRaises(DbcError):
                Table(path, 3)

    def test_declared_string_pool_length_is_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.dbc"
            path.write_bytes(struct.pack("<4s4I", b"WDBC", 0, 1, 4, 9) + b"\0")
            with self.assertRaises(DbcError):
                Table(path, 1)

    def test_utf8_pool_and_invalid_offset(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "x.dbc"
            pool = "\0Badlands\0".encode()
            path.write_bytes(struct.pack("<4s4I", b"WDBC", 1, 1, 4, len(pool)) + struct.pack("<I", 1) + pool)
            table = Table(path, 1)
            self.assertEqual(table.string(1), "Badlands")
            with self.assertRaises(DbcError):
                table.string(999)

    def test_unresolved_wmo_context_does_not_claim_terrain_area_as_room(self):
        catalog = DbcCatalog.__new__(DbcCatalog)
        catalog.maps = {}
        catalog.areas = {1: {"id": 1, "flags": 0, "parent_zone_id": 0},
                         2: {"id": 2, "flags": 0, "parent_zone_id": 0}}
        catalog.wmo_areas = {(10, 20, 30): {"area_id": 2}}
        result = catalog.area_context(0, 1, {"source": "VMAP", "is_m2": False, "root_wmo_id": 10,
                                             "adt_id": 20, "group_id": 30, "wmo_context_valid": False})
        self.assertIsNone(result["area"])
        self.assertIsNone(result["outdoors"])
        self.assertEqual(result["terrain_area"]["id"], 1)
        self.assertEqual(result["wmo_area_candidate"]["id"], 2)

    def test_liquid_override_retains_dark_water_flag(self):
        catalog = DbcCatalog.__new__(DbcCatalog)
        catalog.areas = {}
        catalog.liquids = {1: {"type": 0, "name": "water"}, 2: {"type": 1, "name": "ocean"}}
        area = {"liquid_overrides": [2, 0, 0, 0], "parent_zone_id": 0}
        result = catalog.liquid_context(0, area, {"source": "MAP", "entry_id": 1, "type_flags": 17})
        self.assertEqual(result["entry_id"], 2)
        self.assertEqual(result["type_flags"], 18)

    def test_malformed_liquid_kind_does_not_allocate_a_huge_bitmask(self):
        catalog = DbcCatalog.__new__(DbcCatalog)
        catalog.areas = {}
        catalog.liquids = {1: {"type": 0xFFFFFFFF, "name": "malformed"}}
        result = catalog.liquid_context(0, None, {"source": "MAP", "entry_id": 1, "type_flags": 17})
        self.assertIsNone(result["type"])
        self.assertIn("type_error", result)


if __name__ == "__main__":
    unittest.main()
