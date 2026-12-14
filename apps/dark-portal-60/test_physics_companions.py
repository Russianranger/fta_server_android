"""Check renamed donor companions, suffix aliases, absence and conflicting authoring inputs."""
from pathlib import Path
import struct
import tempfile
import unittest
from physics_companions import copy_companion, companion_asset


class CompanionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.files = {}

    def target(self, member):
        path = self.root / member.replace('\\', '/')
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def read(self, member):
        return self.files.get(member), 'test-source'

    def test_copy_and_idempotence(self):
        raw = b'SYHP' + struct.pack('<IH', 2, 5)
        self.files['item\\donor.phys'] = raw
        for _ in range(2):
            row = copy_companion('Item/Donor.MDX', 'Item\\Private.m2', self.target, self.read)
            self.assertEqual(row['member'], 'Item\\Private.phys')
            self.assertEqual(self.target(row['member']).read_bytes(), raw)

    def test_race_suffix(self):
        self.files['item\\donor_hu_f.phys'] = b'SYHP' + struct.pack('<IH', 2, 0)
        row = copy_companion('item\\donor_huf.m2', 'item\\copy_huf.m2', self.target, self.read)
        self.assertEqual(row['source'], 'item\\donor_hu_f.phys')

    def test_absent_stays_absent(self):
        self.assertIsNone(copy_companion('item\\static.m2', 'item\\copy.m2', self.target, self.read))
        self.assertEqual(list(self.root.rglob('*.phys')), [])

    def test_bad_input_rejected(self):
        for raw in (b'bad', b'SYHP' + struct.pack('<IH', 500, 5), b'SYHP' + struct.pack('<IH', 2, 7)):
            self.files['item\\donor.phys'] = raw
            with self.assertRaises(ValueError):
                copy_companion('item\\donor.m2', 'item\\copy.m2', self.target, self.read)

    def test_conflicting_payload_rejected(self):
        self.files['item\\donor.phys'] = b'SYHP' + struct.pack('<IH', 2, 5)
        self.target('item\\copy.phys').write_bytes(b'other')
        with self.assertRaises(ValueError):
            copy_companion('item\\donor.m2', 'item\\copy.m2', self.target, self.read)

    def test_companion_enters_verified_asset_plan(self):
        self.files['item\\donor.phys'] = b'SYHP' + struct.pack('<IH', 2, 5)
        physics = copy_companion('item\\donor.m2', 'item\\copy.m2', self.target, self.read)
        model = dict(member='item\\copy.m2', physics=physics)
        asset = companion_asset(model, self.root)
        self.assertEqual(asset['member'], 'item\\copy.phys')
        self.assertEqual(Path(asset['path']).read_bytes(), self.files['item\\donor.phys'])
        self.target(asset['member']).write_bytes(b'corrupt')
        with self.assertRaises(ValueError):
            companion_asset(model, self.root)

    def test_asset_plan_rejects_unrelated_companion(self):
        self.assertIsNone(companion_asset(dict(member='item\\static.m2'), self.root))
        with self.assertRaises(ValueError):
            companion_asset(dict(member='item\\copy.m2', physics=dict(member='item\\other.phys')), self.root)


if __name__ == '__main__':
    unittest.main()
