from copy import deepcopy
import hashlib
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from world_authoring.native_dungeon import (
    NativeOverlayReader, _chunk, _quaternion, build_native, build_wdt, chunks, export_dungeon, verify_native)


class Reader:
    archive_paths = ["immutable-stock-profile"]

    def read(self, member, max_bytes=128 * 1024 * 1024):
        return (member.encode("ascii"), {"member": member, "source": "immutable-test-archive"})


def design():
    return {"id": "authored-small-dungeon", "materials": [
        {"material_id": 0, "texture_member": "World/Textures/Floor.blp"},
        {"material_id": 1, "texture_member": "World/Textures/Wall.blp"}], "groups": [
            {"id": "floor", "vertices_server": [[0, 0, 0], [6, 0, 0], [6, 6, 0], [0, 6, 0]],
             "triangles": [[0, 1, 2], [0, 2, 3]], "triangle_material_ids": [1, 0],
             "uvs_blender": [[0, 0], [2, 0], [2, 2], [0, 2]]}], "placements": [
                 {"id": "native-crate", "kind": "M2", "asset_path": "World/Crates/Crate.m2",
                  "position": {"server": [2, 3, 0]}, "rotation": {"adt_euler_degrees": [0, 90, 0]},
                  "scale": 0.5}], "native_lights": [
                      {"id": "native-lantern", "position_server": [2, 2, 3], "color": [1, 0.5, 0.2],
                       "intensity": 1.5, "attenuation_start": 1, "attenuation_end": 10}]}


def changed_chunk(data, selected, change):
    return b"".join(_chunk(name, change(payload) if name == selected else payload)
                    for name, payload in chunks(data).items())


class NativeDungeonTests(unittest.TestCase):
    def setUp(self):
        self.root, self.group, self.receipt = build_native(design(), Reader())
        self.wdt = build_wdt("World/wmo/Custom/Test/Test.wmo", self.receipt["bounds_native"])

    def test_binary_collision_and_material_batch_readback(self):
        measured = verify_native(self.root, self.group, self.wdt)
        self.assertEqual(measured["triangle_count"], 2)
        self.assertEqual(measured["native_doodad_count"], 1)
        self.assertEqual(measured["native_light_count"], 1)
        group = chunks(chunks(self.group)["MOGP"][68:])
        self.assertEqual(group["MOPY"], bytes((0x28, 0, 0x28, 1)))
        self.assertEqual(group["MOBR"], struct.pack("<2H", 0, 1))
        self.assertEqual(self.receipt["faces"][0]["source_triangle_index"], 1)

    def test_server_native_geometry_and_uv_roundtrip(self):
        group = chunks(chunks(self.group)["MOGP"][68:])
        points = list(struct.iter_unpack("<3f", group["MOVT"]))
        self.assertEqual([[-point[0], -point[1], point[2]] for point in points],
                         design()["groups"][0]["vertices_server"])
        self.assertEqual([[uv[0], 1 - uv[1]] for uv in struct.iter_unpack("<2f", group["MOTV"])],
                         design()["groups"][0]["uvs_blender"])
        self.assertEqual(list(struct.iter_unpack("<3f", group["MONR"])), [(0, 0, 1)] * 4)

    def test_client_chunk_contract_rejects_id_valid_but_positionally_wrong_arrays(self):
        payload = chunks(self.group)["MOGP"]
        subchunks = chunks(payload[68:])
        # Reproduce the crash-producing export: light/doodad references followed vertex colors.
        order = ["MOPY", "MOVI", "MOVT", "MONR", "MOTV", "MOBA", "MOBN", "MOBR", "MOCV",
                 "MOLR", "MODR"]
        wrong = payload[:68] + b"".join(_chunk(name, subchunks[name]) for name in order)
        bad = changed_chunk(self.group, "MOGP", lambda _: wrong)
        with self.assertRaisesRegex(ValueError, "chunk order"):
            verify_native(self.root, bad, self.wdt)
        wrong_flags = bytearray(payload)
        struct.pack_into("<I", wrong_flags, 8, struct.unpack_from("<I", payload, 8)[0] & ~0x200)
        with self.assertRaisesRegex(ValueError, "flags disagree"):
            verify_native(self.root, changed_chunk(self.group, "MOGP", lambda _: bytes(wrong_flags)))

    def test_client_optional_array_order_with_and_without_lights_and_doodads(self):
        for has_lights in (False, True):
            for has_doodads in (False, True):
                candidate = design()
                if not has_lights:
                    candidate["native_lights"] = []
                if not has_doodads:
                    candidate["placements"] = []
                with self.subTest(lights=has_lights, doodads=has_doodads):
                    root, group, _ = build_native(candidate, Reader())
                    verify_native(root, group)
                    self.assertEqual(list(chunks(chunks(group)["MOGP"][68:])),
                        ["MOPY", "MOVI", "MOVT", "MONR", "MOTV", "MOBA"] +
                        (["MOLR"] if has_lights else []) + (["MODR"] if has_doodads else []) +
                        ["MOBN", "MOBR", "MOCV"])

    def test_native_face_ids_follow_exact_content_and_retain_source_triangle_ids(self):
        edited = design()
        edited["groups"][0]["triangle_evidence_ids"] = ["authored-face-one", "authored-face-two"]
        _, group, measured = build_native(edited, Reader())
        self.assertEqual(group, self.group)
        self.assertEqual(measured["faces"][0]["id"], self.receipt["faces"][0]["id"])
        self.assertEqual(measured["faces"][0]["evidence_ids"], ["authored-face-two"])
        edited["groups"][0]["vertices_server"][1][0] = 7
        _, _, changed = build_native(edited, Reader())
        self.assertNotEqual(changed["faces"][0]["id"], measured["faces"][0]["id"])
        self.assertEqual(changed["faces"][0]["source_group_id"], "floor")

    def test_global_wdt_has_no_adt_and_matches_non_symmetric_bounds(self):
        measured = chunks(self.wdt)
        self.assertEqual(measured["MAIN"], bytes(32768))
        self.assertEqual(struct.unpack_from("<6f", measured["MODF"], 32), (-6, 0, -6, 0, 0, 0))
        self.assertEqual(struct.unpack_from("<6f", measured["MODF"], 8), (0,) * 6)
        self.assertEqual(struct.unpack_from("<4H", measured["MODF"], 56), (0, 0, 0, 0))

    def test_native_doodad_quaternion_preserves_requested_yaw(self):
        source = struct.unpack("<I3f4ff4B", chunks(self.root)["MODD"])
        self.assertEqual(source[1:4], (-2, -3, 0))
        self.assertAlmostEqual(source[6], 2 ** -0.5, places=6)
        self.assertAlmostEqual(source[7], 2 ** -0.5, places=6)
        self.assertEqual(source[8], 0.5)
        self.assertEqual(_quaternion([0, 0, 0]), [0, 0, 0, 1])

    def test_invalid_mesh_indices_nonfinite_degenerate_and_uvs_are_rejected(self):
        changes = (
            ("triangles", [[0, 1, 999], [0, 2, 3]]),
            ("triangles", [[0, 0, 0], [0, 2, 3]]),
            ("vertices_server", [[float("nan"), 0, 0], [6, 0, 0], [6, 6, 0], [0, 6, 0]]),
            ("triangle_material_ids", [2, 0]), ("uvs_blender", [[0, 0]]),
        )
        for key, value in changes:
            candidate = design()
            candidate["groups"][0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                build_native(candidate, Reader())

    def test_dependency_hash_path_escape_and_material_selectors_are_rejected(self):
        for key, value in (("texture_member", "../escaped.blp"), ("source_sha256", "0" * 64),
                           ("material_id", 4), ("material_id", True)):
            candidate = design()
            candidate["materials"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                build_native(candidate, Reader())

    def test_group_refs_and_binary_collision_corruption_are_rejected(self):
        payload = chunks(self.group)["MOGP"]
        for name, replacement in (("MOVI", struct.pack("<6H", 999, 2, 3, 0, 1, 2)),
                                  ("MOPY", bytes((0, 0, 0x28, 1))), ("MOBR", bytes(4)),
                                  ("MODR", struct.pack("<h", 4)), ("MOLR", struct.pack("<h", 3))):
            changed = payload[:68] + changed_chunk(payload[68:], name, lambda _: replacement)
            bad = changed_chunk(self.group, "MOGP", lambda _: changed)
            with self.subTest(name=name), self.assertRaises(ValueError):
                verify_native(self.root, bad, self.wdt)

    def test_truncated_duplicate_chunks_rejected(self):
        for bad in (self.root[:-1], self.root + _chunk("MVER", struct.pack("<I", 17)), b"abc"):
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                chunks(bad)

    def test_export_isolated_new_directory_and_loose_readback(self):
        with tempfile.TemporaryDirectory() as directory:
            allowed = Path(directory)
            output = allowed / "native-result"
            unchanged = design()
            snapshot = deepcopy(unchanged)
            with patch("world_authoring.native_dungeon.AUTHORING_ROOT", allowed):
                receipt = export_dungeon(unchanged, Reader(), output)
                with self.assertRaisesRegex(ValueError, "new directory"):
                    export_dungeon(unchanged, Reader(), output)
                with self.assertRaisesRegex(ValueError, "new directory"):
                    export_dungeon(unchanged, Reader(), allowed.parent / "escaped")
            self.assertEqual(unchanged, snapshot)
            reader = NativeOverlayReader(receipt["payload_root"], Reader())
            data, source = reader.read(receipt["wmo_member"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), receipt["binary_readback"]["root_sha256"])
            self.assertEqual(source["kind"], "authored-native-overlay")
            stock, _ = reader.read("World/Textures/Floor.blp")
            self.assertEqual(stock, b"World/Textures/Floor.blp")
            with self.assertRaises(ValueError):
                reader.read("../escaped.wmo")


if __name__ == "__main__":
    unittest.main()
