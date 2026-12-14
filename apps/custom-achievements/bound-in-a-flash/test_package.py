"""Run with Python; does not configure or compile the server."""

import struct
import unittest

from build_package import ACHIEVEMENT_ID, TITLE_BIT, TITLE_ID, append_row, read_dbc


def fixture(fields, rows, strings=b'\0Existing text\0'):
    return (struct.pack('<4s4I', b'WDBC', len(rows), fields, fields * 4, len(strings))
            + b''.join(struct.pack('<' + 'I' * fields, *row) for row in rows) + strings)


class PackageTests(unittest.TestCase):
    def test_achievement_preserves_existing_row_and_strings(self):
        donor = [0] * 62
        donor[0], donor[4], donor[38], donor[40], donor[42] = 686, 1, 14808, 23, 3819
        source = fixture(62, [donor])
        rows, strings = read_dbc(append_row(source))
        self.assertEqual(rows[0], donor)
        self.assertTrue(strings.startswith(b'\0Existing text\0'))
        self.assertEqual(rows[1][0], ACHIEVEMENT_ID)
        self.assertLessEqual(ACHIEVEMENT_ID, 65535)  # Character achievement loader uses uint16.
        self.assertEqual(rows[1][2], 409)
        self.assertEqual(rows[1][38], 14808)
        self.assertEqual(strings[rows[1][4]:].split(b'\0')[0], b'Bound in a Flash')
        self.assertEqual(append_row(source), append_row(source))

    def test_title_preserves_existing_row_and_uses_free_bit(self):
        donor = [0] * 37
        donor[0], donor[36] = 177, 142
        rows, strings = read_dbc(append_row(fixture(37, [donor]), title=True))
        self.assertEqual(rows[0], donor)
        self.assertEqual((rows[1][0], rows[1][36]), (TITLE_ID, TITLE_BIT))
        self.assertLess(TITLE_BIT, 192)
        for offset in (rows[1][2], rows[1][19]):
            self.assertEqual(strings[offset:].split(b'\0')[0], b'%s the Thunderbound')

    def test_id_and_title_bit_collisions_fail_closed(self):
        for ident, bit in [(TITLE_ID, 1), (1, TITLE_BIT)]:
            row = [0] * 37
            row[0], row[36] = ident, bit
            with self.assertRaises(ValueError):
                append_row(fixture(37, [row]), title=True)
        row = [0] * 62
        row[0] = ACHIEVEMENT_ID
        with self.assertRaises(ValueError):
            append_row(fixture(62, [row]))

    def test_malformed_input_is_rejected(self):
        with self.assertRaises(ValueError):
            read_dbc(fixture(37, [[0] * 37])[:-1])


if __name__ == '__main__':
    unittest.main()
