import struct
import unittest
from item_dbc import append_item, ENTRY, ROW


class ItemTests(unittest.TestCase):
    def test_append_preserves_existing_record_and_strings(self):
        record = struct.pack('<8i', 128908, 2, 8, -1, 1, 158092, 17, 1)
        raw = struct.pack('<4s4I', b'WDBC', 1, 8, 32, 4) + record + b'abc\0'
        result = append_item(raw)
        self.assertEqual(result[20:52], record)
        self.assertEqual(result[-4:], b'abc\0')
        self.assertEqual(struct.unpack_from('<I', result, 4)[0], 2)
        self.assertEqual(result[52:84], struct.pack('<8i', *ROW))
        self.assertEqual(append_item(result), result)

    def test_conflicting_entry_is_not_overwritten(self):
        record = struct.pack('<8i', ENTRY, 2, 8, -1, 1, 99, 17, 1)
        raw = struct.pack('<4s4I', b'WDBC', 1, 8, 32, 1) + record + b'\0'
        with self.assertRaises(ValueError):
            append_item(raw)

    def test_non_native_table_is_rejected(self):
        with self.assertRaises(ValueError):
            append_item(struct.pack('<4s4I', b'WDC1', 0, 8, 32, 1) + b'\0')


if __name__ == '__main__':
    unittest.main()
