import struct
import unittest
from artifact_fx import chunks, reduce_emitters, tune_axe


class ArtifactFxTests(unittest.TestCase):
    def test_shared_alpha_keys_are_privatized(self):
        body = bytearray(0x130 + 2 * 0x1EC + 16)
        body[:4] = b'MD20'
        struct.pack_into('<2I', body, 0x128, 2, 0x130)
        leaf = len(body) - 4
        struct.pack_into('<2H', body, leaf, 32767, 0)
        for i in range(2):
            struct.pack_into('<4I', body, 0x130 + i * 0x1EC + 0x114, 0, 0, 2, leaf)
        body[0x130 + 0x28] = 7
        body[0x130 + 0x1EC + 0x28] = 2
        source = b'MD21' + struct.pack('<I', len(body)) + body + b'PFID' + struct.pack('<2I', 4, 123)
        result, proof = reduce_emitters(source)
        self.assertEqual(proof['emitters'], 2)
        self.assertEqual(result[8 + leaf:8 + leaf + 4], source[8 + leaf:8 + leaf + 4])
        self.assertEqual(result[-12:], source[-12:])
        for edit in proof['edits']:
            self.assertEqual(edit['after'], (16384, 0))
        self.assertNotEqual(proof['edits'][0]['private_offset'], proof['edits'][1]['private_offset'])
        self.assertEqual(result[8 + 0x130 + 0x28], 4)
        self.assertEqual(result[8 + 0x130 + 0x1EC + 0x28], 2)
        self.assertEqual([(e['blend_before'], e['blend_after']) for e in proof['edits']], [(7, 4), (2, 2)])

    def test_truncated_models_reject(self):
        with self.assertRaises(ValueError):
            reduce_emitters(b'MD21' + struct.pack('<I', 100))

    def test_axe_profile_is_scoped_to_known_fields(self):
        source = bytearray()
        for tag, size in ((b'BDY4', 96), (b'WLJ2', 112), (b'SHP2', 32)):
            data = bytearray(size)
            if tag == b'BDY4':
                struct.pack_into('<H', data, 48, 1)
            source.extend(tag[::-1] + struct.pack('<I', size) + data)
        output, proof = tune_axe(bytes(source))
        self.assertEqual(len(source), len(output))
        self.assertEqual(chunks(source, True), chunks(output, True))
        self.assertTrue(proof['geometry_mass_frames_gravity_angular_frequency_preserved'])
        self.assertEqual([e['after'] for e in proof['edits'] if 'critical_angular' in e['field']], [1.])


if __name__ == '__main__':
    unittest.main()
