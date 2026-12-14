import struct
import unittest
from legion_items import append_items, ROWS


class PairTests(unittest.TestCase):
    def test_preserve_and_repeat(self):
        old = struct.pack('<8i', 900960, 2, 1, -1, 1, 158092, 17, 1)
        raw = struct.pack('<4s4I', b'WDBC', 1, 8, 32, 1) + old + b'\0'
        result = append_items(raw)
        self.assertEqual(result[20:52], old)
        self.assertEqual(struct.unpack_from('<I', result, 4)[0], 3)
        self.assertEqual(result[52:-1], b''.join(struct.pack('<8i', *r) for r in ROWS))
        self.assertEqual(append_items(result), result)

    def test_collision_rejected(self):
        wrong = struct.pack('<8i', ROWS[0][0], 1, 1, -1, 1, 1, 1, 1)
        raw = struct.pack('<4s4I', b'WDBC', 1, 8, 32, 1) + wrong + b'\0'
        with self.assertRaises(ValueError):
            append_items(raw)


if __name__ == '__main__':
    unittest.main()
