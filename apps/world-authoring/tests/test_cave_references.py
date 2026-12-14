import hashlib
import math
import struct
import unittest

from world_authoring.cave_references import (
    build_cave_references, curated_palette, inspect_m2, inspect_wmo, reference_patterns,
)


def chunk(name, payload):
    return name[::-1].encode() + struct.pack("<I", len(payload)) + payload


def wmo_fixture():
    header = bytearray(64)
    struct.pack_into("<7I", header, 0, 1, 5, 2, 0, 1, 1, 1)
    struct.pack_into("<6f", header, 36, -10, -20, -2, 30, 40, 12)
    definition = struct.pack("<I3f4ffI", 0x01000000, 2, 3, 4, 0, 0, 0, 1, 1.5, 0xFFFFFFFF)
    return (chunk("MOHD", header) + chunk("MODN", b"World/Props/Cart.mdx\0") + chunk("MODD", definition)
            + chunk("MODS", struct.pack("<20sIII", b"Default", 0, 1, 0))
            + chunk("MOTX", b"Stone.blp\0Wood.blp\0"))


def m2_fixture():
    data = bytearray(240)
    data[:4] = b"MD20"
    struct.pack_into("<I", data, 4, 264)
    struct.pack_into("<6f", data, 160, -1, -2, -0.25, 3, 2, 2.75)
    struct.pack_into("<6f", data, 188, -0.5, -1, 0, 2, 1, 2)
    return bytes(data)


class CaveReferenceTests(unittest.TestCase):
    def test_embedded_doodad_ids_sets_and_bounds_are_measured(self):
        source = {"member_sha256": hashlib.sha256(wmo_fixture()).hexdigest()}
        report = inspect_wmo(wmo_fixture(), member_path="World/Cave.wmo", source=source)
        self.assertEqual(report["dimensions_yards"], [40, 60, 14])
        self.assertEqual(report["group_count"], 5)
        self.assertIsNone(report["theme"]["value"])
        doodad = report["embedded_doodads"][0]
        self.assertEqual(doodad["asset_path"], "World/Props/Cart.m2")
        self.assertEqual(doodad["position_wmo_local"], [2, 3, 4])
        self.assertEqual(doodad["flags"], 1)
        self.assertEqual(report["embedded_doodad_sets"][0]["doodad_ids"], [doodad["id"]])
        self.assertEqual(report["source"], source)
        self.assertEqual(report["evidence_id"], inspect_wmo(wmo_fixture(), member_path="world/cave.wmo")["evidence_id"])

    def test_malformed_doodad_tables_do_not_invent_records(self):
        for extra in (chunk("MODD", b"bad"), chunk("MODS", struct.pack("<20sIII", b"bad", 0, 2, 0))):
            with self.assertRaises(ValueError):
                inspect_wmo(wmo_fixture() + extra, member_path="World/Cave.wmo")

    def test_m2_bounds_are_header_envelopes_and_collision_is_separate(self):
        asset = inspect_m2(m2_fixture(), member_path="World/Cart.m2")
        self.assertEqual(asset["dimensions_yards"], [4, 4, 3])
        self.assertEqual(asset["bounds_model_local"]["minimum"][2], -0.25)
        self.assertIn("not runtime collision", asset["footprint_basis"])
        self.assertNotEqual(asset["collision_header_bounds"], asset["bounds_model_local"])

    def test_nonfinite_and_truncated_m2_rejected(self):
        data = bytearray(m2_fixture())
        struct.pack_into("<f", data, 160, math.nan)
        for bad in (bytes(data), m2_fixture()[:200]):
            with self.assertRaises(ValueError):
                inspect_m2(bad, member_path="World/Cart.m2")

    def test_static_source_vertices_have_bounds_separate_from_header(self):
        data = bytearray(m2_fixture())
        struct.pack_into("<2I", data, 60, 2, 240)
        for position in ((-0.5, -0.25, 0.05), (0.5, 0.25, 0.75)):
            vertex = bytearray(48)
            struct.pack_into("<3f", vertex, 0, *position)
            data.extend(vertex)
        asset = inspect_m2(bytes(data), member_path="World/Cart.m2")
        self.assertEqual(asset["static_vertex_count"], 2)
        self.assertAlmostEqual(asset["static_vertex_bounds_model_local"]["minimum"][2], 0.05)
        self.assertEqual(asset["bounds_model_local"]["minimum"][2], -0.25)
        struct.pack_into("<f", data, 240, math.nan)
        with self.assertRaises(ValueError):
            inspect_m2(bytes(data), member_path="World/Cart.m2")

    def test_patterns_distinguish_embedded_absence_from_visual_absence(self):
        reference = inspect_wmo(wmo_fixture(), member_path="World/Cave.wmo")
        patterns = reference_patterns([reference])["references"][0]
        self.assertEqual(patterns["categories"]["lights"]["inventory_status"], "not_present_in_embedded_MODD")
        self.assertEqual(patterns["categories"]["lights"]["visual_presence"], "unmeasured")
        self.assertIsNone(patterns["empty_space"]["area_yards2"])
        self.assertIsNone(patterns["overall_origin_spacing"]["mean_yards"])
        with self.assertRaises(ValueError):
            reference_patterns([reference], capture_reviews={reference["id"]: [
                {"basis": "asset_name_guess", "capture_evidence_ids": []}]})

    def test_unavailable_references_and_assets_stay_explicit(self):
        class Reader:
            def read(self, member, **kwargs):
                if member == "present.wmo":
                    return wmo_fixture(), {"member_sha256": "source"}
                raise FileNotFoundError(member)
        references = build_cave_references(Reader(), members=["present.wmo", "missing.wmo"])
        self.assertEqual(references["reference_count"], 1)
        self.assertEqual(len(references["missing"]), 1)
        palette = curated_palette(Reader(), selections={"cart": ["missing.m2"]})
        self.assertEqual(palette["assets"], [])
        self.assertEqual(palette["roles"]["cart"], [])
        self.assertEqual(len(palette["missing"]), 1)


if __name__ == "__main__":
    unittest.main()
