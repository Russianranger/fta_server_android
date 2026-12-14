from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from world_authoring.cave_store import CaveStore


class CaveStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.store = CaveStore(self.temporary.name)

    def test_default_retrieval_uses_index_without_loading_geometry(self):
        row = self.store.save('analysis', {'vertices': list(range(10000))}, {'floor_count': 2})
        with patch.object(Path, 'read_bytes', side_effect=AssertionError('geometry reread')):
            concise = self.store.get(row['id'])
            self.assertEqual(concise['floor_count'], 2)
            self.assertFalse(concise['publication_allowed'])

    def test_evidence_seek_reads_only_requested_record(self):
        row = self.store.save('analysis', {'name': 'cave'}, {}, [
            {'id': 'entrance', 'position': [1, 2, 3]},
            {'id': 'chamber', 'purpose': 'combat space'},
        ])
        path = Path(row['snapshot_path']).with_name('evidence.jsonl')
        data = path.read_bytes()
        first_end = data.index(b'\n')
        path.write_bytes(b'X' * first_end + data[first_end:])
        self.assertEqual(self.store.evidence(row['id'], 'chamber')['purpose'], 'combat space')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            self.store.evidence(row['id'], 'entrance')

    def test_full_snapshot_rejects_changed_bytes(self):
        row = self.store.save('analysis', {'name': 'cave'}, {})
        Path(row['snapshot_path']).write_text('{}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            self.store.get(row['id'], full=True)

    def test_evidence_ids_are_scoped_to_artifact(self):
        one = self.store.save('scene', {'revision': 1}, {}, [{'id': 'focal', 'purpose': 'altar'}])
        two = self.store.save('scene', {'revision': 2}, {}, [{'id': 'focal', 'purpose': 'collapsed mine cart'}])
        self.assertEqual(self.store.evidence(one['id'], 'focal')['purpose'], 'altar')
        self.assertEqual(self.store.evidence(two['id'], 'focal')['purpose'], 'collapsed mine cart')

    def test_content_identity_is_stable(self):
        one = self.store.save('scene', {'cave': 'mine', 'revision': 1}, {}, [{'id': 'entrance'}])
        two = self.store.save('scene', {'revision': 1, 'cave': 'mine'}, {}, [{'id': 'entrance'}])
        self.assertEqual(one['id'], two['id'])
        self.assertEqual(len(self.store.list()['items']), 1)

    def test_resaving_same_content_returns_the_indexed_summary(self):
        one = self.store.save('scene', {'revision': 1}, {'label': 'first inspected proposal'})
        two = self.store.save('scene', {'revision': 1}, {'label': 'different later label'})
        self.assertEqual(one, two)
        self.assertEqual(two, self.store.get(two['id']))

    def test_unknown_artifact_is_not_reported_as_an_empty_evidence_index(self):
        with self.assertRaises(KeyError):
            self.store.evidence('analysis-does-not-exist')

    def test_duplicates_rejected(self):
        with self.assertRaisesRegex(ValueError, 'unique'):
            self.store.save('scene', {}, {}, [{'id': 'focal'}, {'id': 'focal'}])


if __name__ == '__main__':
    unittest.main()
