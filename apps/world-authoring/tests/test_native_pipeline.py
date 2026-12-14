import struct
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from world_authoring.native_pipeline import (
    _dbc_projection, _mmap_generation_readback, _verified_export_design, model_collision_header,
    read_spawn_directory, validate_native_pipeline, verify_collision_delivery)


def dbc(ids, fields=66):
    rows = [struct.pack("<I", row) + bytes(fields * 4 - 4) for row in ids]
    return b"WDBC" + struct.pack("<4I", len(rows), fields, fields * 4, 1) + b"".join(rows) + b"\0"


def mmap_tile_bytes(*, empty=False):
    counts = (0,) * 9 if empty else (1, 3, 1, 1, 0, 1, 0, 0, 1)
    payload = struct.pack("<15i10f", 0x444E4156, 7, 0, 0, 0, 0, *counts,
                          2, .3, 1, -1, -1, -1, 2, 2, 2, 1)
    if not empty:
        payload += struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 0, 1)
        payload += struct.pack("<I12HHBB", 0xFFFFFFFF, 0, 1, 2, 0, 0, 0, *([0] * 6), 1, 3, 0)
        payload += bytes(16) + struct.pack("<IIBB2x4B", 0, 0, 0, 1, 0, 1, 2, 0)
    return struct.pack("<4I", 0x4D4D4150, 7, 20, len(payload)) + b"\x01" + bytes(39) + payload


class NativePipelineTests(unittest.TestCase):
    def test_saved_design_is_hash_verified_before_native_tools_or_output_creation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            export_dir = root / "export"
            export_dir.mkdir()
            design = export_dir / "authored-design.json"
            data = b'{"placements": [], "geometry_id": "accepted"}'
            design.write_bytes(data)
            receipt = {"design_path": str(design), "design_sha256": hashlib.sha256(data).hexdigest()}
            export_path = export_dir / "export-receipt.json"
            export_path.write_text(json.dumps(receipt), encoding="utf-8")
            with patch("world_authoring.native_pipeline.AUTHORING_ROOT", root):
                self.assertEqual(_verified_export_design(receipt, export_dir)["geometry_id"], "accepted")
                design.write_bytes(data.replace(b"accepted", b"changed"))
                with patch("world_authoring.native_pipeline._run") as run, self.assertRaisesRegex(
                        ValueError, "export SHA256"):
                    validate_native_pipeline(export_path, root / "unused.dbc", None, None,
                                             root / "proof", map_id=900)
                run.assert_not_called()
                self.assertFalse((root / "proof").exists())

    def test_saved_design_cannot_escape_authoring_root_or_reference_another_export(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            authoring = root / "authoring"
            export_dir = authoring / "export"
            export_dir.mkdir(parents=True)
            for design in (root / "outside.json", authoring / "other-export.json"):
                design.write_bytes(b'{"placements": []}')
                receipt = {"design_path": str(design),
                           "design_sha256": hashlib.sha256(design.read_bytes()).hexdigest()}
                with patch("world_authoring.native_pipeline.AUTHORING_ROOT", authoring), self.assertRaises(ValueError):
                    _verified_export_design(receipt, export_dir)

    def test_exit_zero_with_empty_mmap_output_cannot_be_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            server_data = root / "server-data"
            mmaps = server_data / "mmaps"
            mmaps.mkdir(parents=True)
            with patch("world_authoring.native_pipeline.AUTHORING_ROOT", root):
                with self.assertRaisesRegex(ValueError, "native params"):
                    _mmap_generation_readback(server_data, 900)
                (mmaps / "900.mmap").write_bytes(struct.pack("<5f2I", 0, 0, 0, 533.3333, 533.3333, 4, 0x80000000))
                with self.assertRaisesRegex(ValueError, "actual selected-map tiles"):
                    _mmap_generation_readback(server_data, 900)

    def test_mmap_success_requires_valid_versions_payload_and_nonempty_polygons(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            server_data = root / "server-data"
            mmaps = server_data / "mmaps"
            mmaps.mkdir(parents=True)
            (mmaps / "900.mmap").write_bytes(struct.pack("<5f2I", 0, 0, 0, 533.3333, 533.3333, 4, 0x80000000))
            tile = mmaps / "9003131.mmtile"
            valid = mmap_tile_bytes()
            tile.write_bytes(valid)
            with patch("world_authoring.native_pipeline.AUTHORING_ROOT", root):
                measured = _mmap_generation_readback(server_data, 900)
                self.assertEqual(measured["tile_count"], 1)
                self.assertEqual(measured["tiles"][0]["polygon_count"], 1)
                self.assertEqual(measured["tiles"][0]["sha256"], hashlib.sha256(valid).hexdigest())
                self.assertFalse(measured["runtime_reachability_verified"])
                wrong_wrapper = bytearray(valid)
                struct.pack_into("<I", wrong_wrapper, 8, 19)
                wrong_detour = bytearray(valid)
                struct.pack_into("<I", wrong_detour, 60, 6)
                for data in (wrong_wrapper, wrong_detour, valid[:-1], mmap_tile_bytes(empty=True)):
                    tile.write_bytes(data)
                    with self.subTest(size=len(data)), self.assertRaises(ValueError):
                        _mmap_generation_readback(server_data, 900)

    def test_only_selected_map_is_projected_and_string_block_is_retained(self):
        data = _dbc_projection(dbc([0, 36, 900]), 900)
        self.assertEqual(struct.unpack_from("<4I", data, 4), (1, 66, 264, 1))
        self.assertEqual(struct.unpack_from("<I", data, 20), (900,))
        self.assertEqual(data[-1:], b"\0")
        empty = _dbc_projection(dbc([1, 2], fields=6))
        self.assertEqual(struct.unpack_from("<4I", empty, 4), (0, 6, 24, 1))
        self.assertEqual(len(empty), 21)

    def test_ambiguous_absent_wrong_layout_and_truncated_map_dbc_fail(self):
        for data in (dbc([36]), dbc([900, 900]), dbc([900], fields=65), dbc([900])[:-1]):
            with self.subTest(length=len(data)), self.assertRaises(ValueError):
                _dbc_projection(data, 900)

    def test_native_collision_absence_is_measured_from_md20_header(self):
        model = b"MD20" + bytes(236)
        measured = model_collision_header(model)
        self.assertFalse(measured["source_has_collision"])
        self.assertEqual(measured["bounding_triangle_count"], 0)
        changed = bytearray(model)
        struct.pack_into("<2I", changed, 216, 3, 500)
        with self.assertRaises(ValueError):
            model_collision_header(changed)
        with self.assertRaises(ValueError):
            model_collision_header(b"unrelated asset")

    def test_native_global_spawn_positions_use_actual_float_midpoint(self):
        midpoint = struct.unpack("<f", struct.pack("<f", 533.33333 * 32))[0]
        name = b"Generated.wmo"
        payload = struct.pack("<4IHI7f6fI", 900, 65, 65, 6, 0, 1,
                              midpoint, midpoint, 0, 0, 0, 0, 1, -8, -3, 0, 100, 40, 8, len(name)) + name
        rows = read_spawn_directory(payload)
        self.assertEqual(rows[0]["position_server"], [0, 0, 0])
        self.assertEqual(rows[0]["tile"], [65, 65])
        self.assertEqual(rows[0]["name"], "Generated.wmo")
        with self.assertRaises(ValueError):
            read_spawn_directory(payload[:-1])

    def test_delivery_refuses_conflicting_shared_models_and_global_go_tree(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            generated, live = root / "generated/vmaps", root / "live/vmaps"
            generated.mkdir(parents=True)
            live.mkdir(parents=True)
            source = generated / "Stock.m2.vmo"
            source.write_bytes(b"actual native model")
            row = {"path": str(source), "sha256": hashlib.sha256(source.read_bytes()).hexdigest()}
            with patch("world_authoring.native_pipeline.AUTHORING_ROOT", root):
                self.assertEqual(verify_collision_delivery([row], root / "live")["status"], "compatible")
                target = live / source.name
                target.write_bytes(source.read_bytes())
                self.assertEqual(verify_collision_delivery([row], root / "live")["records"][0]["status"], "identical")
                target.write_bytes(b"different native model")
                result = verify_collision_delivery([row], root / "live")
                self.assertEqual(result["status"], "conflict")
                self.assertFalse(result["replacement_allowed"])
                self.assertEqual(target.read_bytes(), b"different native model")
                global_tree = generated / "GameObjectModels.dtree"
                global_tree.write_bytes(b"empty shared fixture tree")
                with self.assertRaises(ValueError):
                    verify_collision_delivery([{"path": str(global_tree),
                        "sha256": hashlib.sha256(global_tree.read_bytes()).hexdigest()}], root / "live")


if __name__ == "__main__":
    unittest.main()
