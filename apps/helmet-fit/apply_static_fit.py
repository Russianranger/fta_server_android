"""Apply reviewed, hash-bound native M2 helm fits without changing shared character attachments.

This intentionally accepts only independently rooted, static native v264 helmets.
Animated/parented models require a separate authoring path, never guessed offsets.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np


def digest(data):
    return hashlib.sha256(data).hexdigest()


def vector_track(data, offset, default):
    _, global_sequence, times_count, times, keys_count, keys = struct.unpack_from('<Hh4I', data, offset)
    assert global_sequence == -1 and times_count == keys_count and times_count <= 1
    if not times_count:
        return np.array(default, dtype=float)
    time_count, time_offset = struct.unpack_from('<II', data, times)
    key_count, key_offset = struct.unpack_from('<II', data, keys)
    assert time_count == key_count and time_count <= 1
    if not time_count:
        return np.array(default, dtype=float)
    assert struct.unpack_from('<I', data, time_offset)[0] == 0
    return np.array(struct.unpack_from('<3f', data, key_offset))


def append_track(data, offset, value, sequence_count):
    # Descriptors must be independent: the native loader rebases them in place.
    times = len(data)
    values = times + sequence_count * 8
    stamp = values + sequence_count * 8
    vector = stamp + 4
    data.extend(b'\0' * (sequence_count * 16 + 16))
    for i in range(sequence_count):
        struct.pack_into('<II', data, times + i * 8, 1, stamp)
        struct.pack_into('<II', data, values + i * 8, 1, vector)
    struct.pack_into('<3f', data, vector, *value)
    struct.pack_into('<Hh4I', data, offset, 0, -1, sequence_count, times, sequence_count, values)


def fit(original, scale, translation):
    assert original[:4] == b'MD20' and struct.unpack_from('<I', original, 4)[0] == 264
    data = bytearray(original)
    scale, translation = np.array(scale), np.array(translation)
    count, offset = struct.unpack_from('<II', data, 44)
    sequence_count, sequence_offset = struct.unpack_from('<II', data, 28)
    assert count > 0 and sequence_count == 1
    allowed, roots, original_translation = set(), [], None
    for index in range(count):
        at = offset + index * 88
        assert struct.unpack_from('<h', data, at + 8)[0] == -1, 'Parented animation needs dedicated fitting'
        assert struct.unpack_from('<I', data, at + 40)[0] == 0, 'Rotated root needs dedicated fitting'
        pivot = np.array(struct.unpack_from('<3f', data, at + 76))
        before_t = vector_track(data, at + 16, [0, 0, 0])
        before_s = vector_track(data, at + 56, [1, 1, 1])
        if original_translation is None:
            original_translation = before_t
        assert np.array_equal(before_t, original_translation) and np.array_equal(before_s, [1, 1, 1])
        target_t = scale * before_t + translation + (scale - 1) * pivot
        append_track(data, at + 16, target_t, sequence_count)
        append_track(data, at + 56, scale * before_s, sequence_count)
        struct.pack_into('<I', data, at + 4, struct.unpack_from('<I', data, at + 4)[0] | 0x200)
        allowed.update(range(at + 4, at + 8))
        allowed.update(range(at + 16, at + 36))
        allowed.update(range(at + 56, at + 76))
        roots.append(dict(index=index, old_translation=before_t.tolist(), new_translation=target_t.tolist()))
    vertices, vertex_offset = struct.unpack_from('<II', original, 60)
    points = np.array([struct.unpack_from('<3f', original, vertex_offset + i * 48) for i in range(vertices)])
    final_points = (points + original_translation) * scale + translation
    for box in [160, sequence_offset + 32]:
        low = np.minimum(struct.unpack_from('<3f', original, box), final_points.min(0))
        high = np.maximum(struct.unpack_from('<3f', original, box + 12), final_points.max(0))
        radius = max(struct.unpack_from('<f', original, box + 24)[0],
                     float(np.linalg.norm(final_points, axis=1).max()))
        struct.pack_into('<7f', data, box, *low, *high, radius)
        allowed.update(range(box, box + 28))
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(original, data)))
    return bytes(data), roots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recipe', type=Path)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    recipe = json.loads(args.recipe.read_text(encoding='utf8'))
    assert args.input.resolve() != args.output.resolve(), 'Keep immutable preimages separate'
    records = []
    for row in recipe['models']:
        relative = Path(row['member'].replace('\\', '/'))
        assert not relative.is_absolute() and '..' not in relative.parts
        original = (args.input / relative).read_bytes()
        assert digest(original) == row['source_sha256'], f"Baseline changed: {row['member']}"
        data, roots = fit(original, row['scale'], row['translation'])
        if row.get('sha256'):
            assert digest(data) == row['sha256'], f"Reproduction differs: {row['member']}"
        target = args.output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        records.append(dict(member=row['member'], source_sha256=digest(original), sha256=digest(data), roots=roots))
    (args.output / 'fit-proof.json').write_text(json.dumps(dict(models=records), indent=2) + '\n')
    print(f'Reproduced {len(records)} hash-bound native fits. No production files changed.')


if __name__ == '__main__':
    main()
