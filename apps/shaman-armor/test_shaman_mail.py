"""Verify native skill metadata while retaining Hunter and unrelated rows."""
from pathlib import Path
import struct
import unittest
from patch_shaman_mail import patch


def unpack(data):
    count = struct.unpack_from("<I", data, 4)[0]
    return [struct.unpack_from("<8I", data, 20 + i * 32) for i in range(count)]


class ShamanMailTests(unittest.TestCase):
    def test_live_layout_preserves_other_classes_and_strings(self):
        data = Path("F:/Desktop/Dinklepack/Data/dbc/SkillRaceClassInfo.dbc").read_bytes()
        baseline = Path("G:/WoW Stuff/Tools-master/Shaman_Mail_At_Creation_20261009/"
                        "client-0-original-SkillRaceClassInfo.dbc")
        if baseline.exists():
            original_data = baseline.read_bytes()
            self.assertEqual(data, patch(original_data))
            data = original_data
        before, after = unpack(data), unpack(patch(data))
        original = next(row for row in before if row[1] == 413 and row[3] & 64)
        hunter = next(row for row in after if row[0] == original[0])
        self.assertEqual(hunter, original[:3] + (original[3] & ~64,) + original[4:])
        shaman = next(row for row in after if row[1] == 413 and row[3] == 64)
        self.assertEqual(shaman[5], 1)
        self.assertEqual(shaman[2], original[2])
        self.assertEqual([r for r in before if r[0] != original[0]],
                         [r for r in after if r[0] not in (original[0], shaman[0])])
        self.assertEqual(data[20 + len(before) * 32:], patch(data)[20 + len(after) * 32:])
        self.assertEqual(patch(patch(data)), patch(data))

    def test_rejects_missing_or_ambiguous_mail(self):
        def fixture(rows):
            return struct.pack("<4s4I", b"WDBC", len(rows), 8, 32, 1) + b"".join(
                struct.pack("<8I", *r) for r in rows) + b"\0"
        with self.assertRaises(ValueError):
            patch(fixture([]))
        with self.assertRaises(ValueError):
            patch(fixture([(1, 413, 1, 64, 128, 40, 0, 0), (2, 413, 1, 64, 128, 40, 0, 0)]))


if __name__ == "__main__":
    unittest.main()
