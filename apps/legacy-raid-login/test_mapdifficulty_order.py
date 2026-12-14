"""Regression coverage for legacy rows appended after unrelated MapDifficulty records."""

import struct
import unittest

from mapdifficulty_order import HEADER, RECORD, parse, repair, unreachable_pairs


def fixture(keys):
    rows = []
    for record_id, map_id, difficulty in keys:
        row = [0] * 23
        row[:3] = record_id, map_id, difficulty
        row[20:22] = 604800, 40
        rows.append(RECORD.pack(*row))
    return HEADER.pack(b'WDBC', len(rows), 23, RECORD.size, 1) + b''.join(rows) + b'\0'


def client_lookup(raw, wanted_map, wanted_difficulty):
    """Independent translation of the client's first-map-block lookup."""
    rows = parse(raw)[1]
    for index, row in enumerate(rows):
        if row[1] != wanted_map:
            continue
        for candidate in rows[index:]:
            if candidate[1] != wanted_map:
                return None
            if candidate[2] == wanted_difficulty:
                return candidate
        return None
    return None


class MapDifficultyOrderTests(unittest.TestCase):
    def test_legacy_and_stock_difficulties_are_restored(self):
        raw = fixture([(26, 249, 0), (46, 533, 0), (128, 533, 1),
                       (323, 249, 1), (754, 533, 2), (755, 249, 2), (901, 901, 0)])
        self.assertIsNone(client_lookup(raw, 249, 1))
        self.assertIsNone(client_lookup(raw, 249, 2))
        self.assertIsNone(client_lookup(raw, 533, 2))
        fixed = repair(raw)
        for row in parse(raw)[1]:
            self.assertEqual(client_lookup(fixed, row[1], row[2]), row)
        self.assertCountEqual(parse(raw)[0], parse(fixed)[0])
        self.assertEqual(parse(raw)[2], parse(fixed)[2])
        self.assertEqual(raw[:HEADER.size], fixed[:HEADER.size])
        self.assertEqual(repair(fixed), fixed)
        self.assertEqual(unreachable_pairs(fixed), [])

    def test_valid_grouped_table_is_unchanged(self):
        raw = fixture([(26, 249, 0), (323, 249, 1), (755, 249, 2),
                       (46, 533, 0), (128, 533, 1), (754, 533, 2)])
        self.assertEqual(repair(raw), raw)

    def test_rejects_malformed_or_ambiguous_input(self):
        raw = fixture([(26, 249, 0)])
        wrong_size = bytearray(raw)
        struct.pack_into('<I', wrong_size, 12, 88)
        bad_string = bytearray(raw)
        struct.pack_into('<I', bad_string, HEADER.size + 3 * 4, 4)
        for bad in (raw[:-1], raw + b'junk', bytes(wrong_size), bytes(bad_string),
                    fixture([(26, 249, 0), (26, 533, 0)]),
                    fixture([(26, 249, 0), (27, 249, 0)])):
            with self.subTest(raw=bad[:20]):
                with self.assertRaises(ValueError):
                    repair(bad)


if __name__ == '__main__':
    unittest.main()
