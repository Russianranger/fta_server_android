"""Restore explicitly reviewed empty native texture filenames without moving helmet geometry."""
import argparse
import hashlib
import json
import struct
from pathlib import Path


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def repair(raw, bindings):
    assert raw[:4] == b'MD20' and struct.unpack_from('<I', raw, 4)[0] == 264
    count, offset = struct.unpack_from('<II', raw, 80)
    assert offset + count * 16 <= len(raw)
    result = bytearray(raw)
    allowed, seen = set(), set()
    for binding in bindings:
        index, filename = binding['index'], binding['filename']
        assert 0 <= index < count and index not in seen
        seen.add(index)
        at = offset + index * 16
        kind, flags, length, position = struct.unpack_from('<4I', raw, at)
        assert kind == 0 and not raw[position:position+length].rstrip(b'\0')
        assert filename.lower().endswith('.blp') and not filename.startswith(('\\', '/'))
        assert ':' not in filename and '..' not in filename.replace('\\', '/').split('/')
        encoded = filename.encode('utf8') + b'\0'
        struct.pack_into('<II', result, at + 8, len(encoded), len(result))
        result.extend(encoded)
        allowed.update(range(at + 8, at + 16))
        assert struct.unpack_from('<II', result, at) == (kind, flags)
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(raw, result)))
    return bytes(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recipe', type=Path)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    assert args.input.resolve() != args.output.resolve()
    recipe = json.loads(args.recipe.read_text(encoding='utf8'))
    for row in recipe['models']:
        member = row['member']
        relative = Path(member.replace('\\', '/'))
        assert not relative.is_absolute() and '..' not in relative.parts and ':' not in member
        raw = (args.input / relative).read_bytes()
        assert digest(raw) == row['source_sha256'], member
        final = repair(raw, row['bindings'])
        assert digest(final) == row['sha256'], member
        target = args.output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(final)
    print(f"Reproduced {len(recipe['models'])} exact texture-binding repairs; no client archives changed.")


if __name__ == '__main__':
    main()
