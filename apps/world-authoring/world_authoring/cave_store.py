"""Immutable cave studies with concise SQLite summaries and indexed evidence."""

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from .library import atomic_json, local_root


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def _immutable_bytes(path, data):
    if path.is_file():
        if path.read_bytes() != data:
            raise ValueError('immutable artifact bytes changed')
        return
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.cave-store-', delete=False) as file:
            temporary = Path(file.name)
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class CaveStore:
    def __init__(self, directory):
        self.directory = local_root(directory)
        self.index = self.directory / 'index.sqlite3'
        with self._connect() as db:
            db.executescript('''
                CREATE TABLE IF NOT EXISTS artifacts (
                    id TEXT PRIMARY KEY, kind TEXT NOT NULL, created_at TEXT NOT NULL,
                    summary TEXT NOT NULL, path TEXT NOT NULL, sha256 TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS evidence (
                    artifact_id TEXT NOT NULL, evidence_id TEXT NOT NULL,
                    path TEXT NOT NULL, offset INTEGER NOT NULL, length INTEGER NOT NULL,
                    sha256 TEXT NOT NULL, PRIMARY KEY(artifact_id, evidence_id)
                );
            ''')

    @contextmanager
    def _connect(self):
        db = sqlite3.connect(self.index)
        try:
            with db:
                yield db
        finally:
            db.close()

    def save(self, kind, value, summary, evidence=()):
        if not re.fullmatch(r'[a-z][a-z0-9-]{1,30}', kind):
            raise ValueError('artifact kind must contain lowercase letters, digits or dashes')
        encoded = canonical(value).encode('utf-8')
        digest = hashlib.sha256(encoded).hexdigest()
        identifier = kind + '-' + digest
        target = self.directory / 'artifacts' / identifier
        target.mkdir(parents=True, exist_ok=True)
        path = target / 'snapshot.json'
        _immutable_bytes(path, encoded)
        seen, blob, entries = set(), bytearray(), []
        for record in evidence:
            evidence_id = record['id']
            if not isinstance(evidence_id, str) or not evidence_id or evidence_id in seen:
                raise ValueError('evidence IDs must be nonempty and unique within an artifact')
            seen.add(evidence_id)
            data = canonical(record).encode('utf-8') + b'\n'
            entries.append((identifier, evidence_id, str(target / 'evidence.jsonl'), len(blob), len(data),
                            hashlib.sha256(data).hexdigest()))
            blob.extend(data)
        evidence_path = target / 'evidence.jsonl'
        _immutable_bytes(evidence_path, bytes(blob))
        concise = dict(summary, id=identifier, kind=kind, evidence_count=len(entries),
                       snapshot_path=str(path), publication_allowed=False,
                       detail_command=f'report --id {identifier} --full')
        if len(canonical(concise).encode('utf-8')) > 65536:
            raise ValueError('default summary exceeds 64 KiB; move details into evidence')
        with self._connect() as db:
            db.execute('INSERT OR IGNORE INTO artifacts VALUES (?, ?, ?, ?, ?, ?)',
                       (identifier, kind, datetime.now(timezone.utc).isoformat(),
                        canonical(concise), str(path), digest))
            db.executemany('INSERT OR IGNORE INTO evidence VALUES (?, ?, ?, ?, ?, ?)', entries)
            indexed = db.execute('SELECT summary FROM artifacts WHERE id=?', (identifier,)).fetchone()[0]
        return json.loads(indexed)

    def list(self, kind=None, limit=10):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError('limit must be an integer from 1 through 100')
        with self._connect() as db:
            if kind:
                rows = db.execute('SELECT summary FROM artifacts WHERE kind=? ORDER BY created_at DESC LIMIT ?',
                                  (kind, limit)).fetchall()
            else:
                rows = db.execute('SELECT summary FROM artifacts ORDER BY created_at DESC LIMIT ?', (limit,)).fetchall()
        return {'items': [json.loads(row[0]) for row in rows], 'limit': limit}

    def get(self, identifier, full=False):
        with self._connect() as db:
            row = db.execute('SELECT summary, path, sha256 FROM artifacts WHERE id=?', (identifier,)).fetchone()
        if row is None:
            raise KeyError(identifier)
        if not full:
            return json.loads(row[0])
        path = Path(row[1]).resolve()
        if self.directory not in path.parents:
            raise ValueError('snapshot path escaped the local store')
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != row[2]:
            raise ValueError('snapshot checksum changed')
        return json.loads(data)

    def evidence(self, identifier, evidence_id=None, limit=40, offset=0):
        with self._connect() as db:
            if db.execute('SELECT 1 FROM artifacts WHERE id=?', (identifier,)).fetchone() is None:
                raise KeyError(identifier)
            if evidence_id is None:
                if type(limit) is not int or not 1 <= limit <= 100 or type(offset) is not int or offset < 0:
                    raise ValueError('evidence index requires limit 1–100 and nonnegative offset')
                total = db.execute('SELECT COUNT(*) FROM evidence WHERE artifact_id=?', (identifier,)).fetchone()[0]
                rows = db.execute('''SELECT evidence_id FROM evidence WHERE artifact_id=? ORDER BY evidence_id
                                     LIMIT ? OFFSET ?''', (identifier, limit, offset)).fetchall()
                return {'artifact_id': identifier, 'evidence_ids': [row[0] for row in rows],
                        'total': total, 'offset': offset, 'truncated': offset + len(rows) < total}
            row = db.execute('SELECT path, offset, length, sha256 FROM evidence WHERE artifact_id=? AND evidence_id=?',
                             (identifier, evidence_id)).fetchone()
        if row is None:
            raise KeyError(evidence_id)
        path = Path(row[0]).resolve()
        if self.directory not in path.parents:
            raise ValueError('evidence path escaped the local store')
        with path.open('rb') as file:
            file.seek(row[1])
            data = file.read(row[2])
        if hashlib.sha256(data).hexdigest() != row[3]:
            raise ValueError('indexed evidence checksum changed')
        return json.loads(data)

    def export_index(self):
        return atomic_json(self.directory / 'index.json', self.list(limit=100))
