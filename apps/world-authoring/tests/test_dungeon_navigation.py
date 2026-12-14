import unittest
import struct

from world_authoring.dungeon_navigation import _mmap_params, _seam_candidates


def portal(identifier, grid, direction, points):
    return {"id": identifier, "grid": grid, "direction": direction, "vertices_server": points}


class SeamCandidateTests(unittest.TestCase):
    def test_actual_64_bit_poly_reference_capacity_keeps_signed_raw_bits(self):
        data = struct.pack("<5f2I", -533.3333, 0, -533.3333, 533.3333, 533.3333, 4, 0x80000000)
        result = _mmap_params(data)
        self.assertEqual(result["max_polys_raw_signed"], -2147483648)
        self.assertEqual(result["max_polys_uint32_bits"], 2147483648)
        self.assertEqual(result["polygon_reference_bits"], 64)
        for raw in (0, 0xFFFFFFFF, 0x80000001):
            with self.assertRaises(ValueError):
                _mmap_params(data[:24] + struct.pack("<I", raw))

    def test_opposite_adjacent_spans_keep_native_link_unknown(self):
        a = portal("edge-a", [31, 31], 0, [[1, 0, 0], [5, 0, 0]])
        b = portal("edge-b", [31, 32], 4, [[4, 0, 0.1], [2, 0, 0.1]])
        records = _seam_candidates([a, b], {(31, 31): 0.3, (31, 32): 0.3})
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["overlap_yards"], 2)
        self.assertTrue(records[0]["within_serialized_climb"])
        self.assertFalse(records[0]["native_link_verified"])
        self.assertFalse(records[0]["native_path_verified"])
        self.assertEqual(records[0]["evidence_ids"], ["edge-a", "edge-b"])

    def test_only_shared_corner_wrong_side_far_tile_and_offset_plane_rejected(self):
        a = portal("edge-a", [31, 31], 0, [[1, 0, 0], [5, 0, 0]])
        alternatives = [portal("corner", [31, 32], 4, [[5, 0, 0], [8, 0, 0]]),
                        portal("wrong-side", [31, 32], 0, [[1, 0, 0], [5, 0, 0]]),
                        portal("nonadjacent", [31, 33], 4, [[1, 0, 0], [5, 0, 0]]),
                        portal("offset", [31, 32], 4, [[1, 0.1, 0], [5, 0.1, 0]])]
        for other in alternatives:
            with self.subTest(edge=other["id"]):
                self.assertEqual(_seam_candidates([a, other], {(31, 31): 0.3, tuple(other["grid"]): 0.3}), [])

    def test_height_incompatible_span_is_not_claimed_walkable(self):
        a = portal("edge-a", [31, 31], 0, [[1, 0, 0], [5, 0, 0]])
        b = portal("edge-b", [31, 32], 4, [[1, 0, 4], [5, 0, 4]])
        record = _seam_candidates([a, b], {(31, 31): 0.3, (31, 32): 0.3})[0]
        self.assertFalse(record["within_serialized_climb"])
        self.assertEqual(record["maximum_height_delta_yards"], 4)


if __name__ == "__main__":
    unittest.main()
