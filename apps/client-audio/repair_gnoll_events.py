"""Repair exact audited gnoll M2 baselines using a reviewed event-descriptor manifest."""
import argparse
import hashlib
import json
from pathlib import Path
import struct


def repair(raw, record):
    current_hash = hashlib.sha256(raw).hexdigest()
    if current_hash == record['payload_sha256']:
        return raw
    assert current_hash == record['baseline_sha256'], 'Unexpected model baseline'
    assert raw[:4] == b'MD20'
    changed = bytearray(raw)
    allowed = set()
    for edit in record['edits']:
        offset = edit['offset']
        assert edit['length'] == 8 and offset + 8 <= len(raw)
        assert list(struct.unpack_from('<II', raw, offset)) == edit['before']
        struct.pack_into('<II', changed, offset, *edit['after'])
        allowed.update(range(offset, offset + 8))
    assert all(a == b or index in allowed for index, (a, b) in enumerate(zip(raw, changed)))
    assert hashlib.sha256(changed).hexdigest() == record['payload_sha256']
    return bytes(changed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Extracted baseline directory containing Creature/')
    parser.add_argument('output', type=Path)
    parser.add_argument('manifest', type=Path)
    args = parser.parse_args()
    assert args.source.resolve() != args.output.resolve()
    manifest = json.loads(args.manifest.read_text(encoding='utf-8-sig'))
    for record in manifest['files']:
        relative = Path(*record['member'].replace('\\', '/').split('/'))
        assert not relative.is_absolute() and '..' not in relative.parts
        source, destination = args.source / relative, args.output / relative
        assert source.resolve() != destination.resolve()
        if destination.exists():
            assert not source.samefile(destination)
        raw = source.read_bytes()
        fixed = repair(raw, record)
        assert repair(fixed, record) == fixed
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(fixed)
        assert source.read_bytes() == raw and destination.read_bytes() == fixed
        print(record['member'], record['payload_sha256'])


if __name__ == '__main__':
    main()
