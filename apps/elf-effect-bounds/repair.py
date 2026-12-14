"""Restore audited Wrath-sized global bounds in six HD elf player M2 files."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def repair(raw, entry):
    """Accept only the audited original or repaired file; preserve all other bytes."""
    if len(raw) < 0x130 or raw[:8] != b'MD20\x08\x01\x00\x00':
        raise ValueError('Expected a native version-264 MD20 model')
    if sha(raw) not in (entry['before_sha256'], entry['after_sha256']):
        raise ValueError('Model differs from the audited baseline; inspect it before applying this repair')
    replacement = bytes.fromhex(entry['wrath_bounds_hex'])
    if len(replacement) != 28:
        raise ValueError('Expected six bounding-box floats and one radius')
    result = raw[:0xA0] + replacement + raw[0xBC:]
    if sha(result) != entry['after_sha256']:
        raise ValueError('Repaired model does not match the reviewed output')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Extracted archive root containing Character/')
    parser.add_argument('output', type=Path, help='New output directory, never the source directory')
    args = parser.parse_args()
    manifest = json.loads(Path(__file__).with_name('manifest.json').read_text(encoding='utf-8'))
    if args.output.exists() or args.output.resolve() == args.source.resolve():
        parser.error('Output must be a new directory; existing assets are never overwritten')
    prepared = []
    for entry in manifest['models']:
        member = PurePosixPath(entry['member'])
        if member.is_absolute() or '..' in member.parts or member.parts[0] != 'Character':
            raise ValueError('Unsafe model path')
        path = args.source / member
        if not path.resolve().is_relative_to(args.source.resolve()):
            raise ValueError('Source resolves outside the extracted archive root')
        original = path.read_bytes()
        fixed = repair(original, entry)
        # Verify actual assets, including idempotence and the exact allowed byte range.
        assert len(fixed) == len(original)
        assert fixed[:0xA0] == original[:0xA0] and fixed[0xBC:] == original[0xBC:]
        assert repair(fixed, entry) == fixed
        count, offset = struct.unpack_from('<II', fixed, 0x3C)
        assert count and offset + count * 48 <= len(fixed)
        bounds = struct.unpack_from('<7f', fixed, 0xA0)
        for index in range(count):
            vertex = struct.unpack_from('<3f', fixed, offset + index * 48)
            assert all(bounds[axis] <= vertex[axis] <= bounds[axis + 3] for axis in range(3))
        prepared.append((member, fixed))
    args.output.mkdir(parents=True)
    for member, fixed in prepared:
        destination = args.output / member
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(fixed)
        assert destination.read_bytes() == fixed
    print(f'Verified {len(prepared)} models; only bytes 0xA0 through 0xBB may change in each file.')


if __name__ == '__main__':
    main()
