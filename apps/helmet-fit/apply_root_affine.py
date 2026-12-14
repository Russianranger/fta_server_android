"""Compose a uniform scale and translation outside native root animation.

This preserves vertex/UV/weight, child animation, material and effect bytes.
Modern containers keep their original chunks; any existing compatibility offset
must be explicitly recorded and baked into the authored root translation.
"""
import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def compose_track(original, data, offset, sequences, factor, delta, default):
    interp, glob, nt, ot, nk, ok = struct.unpack_from('<Hh4I', original, offset)
    assert interp in (0, 1), 'Spline tracks need a separate tangent-aware path'
    assert nt == nk and nt in (0, 1, sequences)
    tracks = []
    for i in range(nt):
        tc, to = struct.unpack_from('<II', original, ot + i * 8)
        kc, ko = struct.unpack_from('<II', original, ok + i * 8)
        assert tc == kc and to + tc * 4 <= len(original) and ko + kc * 12 <= len(original)
        stamps = original[to:to + tc * 4]
        values = np.frombuffer(original, '<f4', kc * 3, ko).reshape(-1, 3).copy()
        if not tc:
            stamps, values = struct.pack('<I', 0), np.asarray(default).reshape(1, 3)
        tracks.append((stamps, values * factor + delta))
    fallback = np.asarray(default).reshape(1, 3) * factor + delta
    if glob == -1 and 0 < nt < sequences:
        tracks.extend((struct.pack('<I', 0), fallback) for _ in range(sequences - nt))
    if not nt:
        interp, glob = 0, -1
        tracks = [(struct.pack('<I', 0), fallback) for _ in range(sequences)]
    descriptors = len(data)
    data.extend(b'\0' * (len(tracks) * 16))
    keys = descriptors + len(tracks) * 8
    for i, (stamps, values) in enumerate(tracks):
        stamp_at = len(data)
        data.extend(stamps)
        value_at = len(data)
        data.extend(values.astype('<f4').tobytes())
        struct.pack_into('<II', data, descriptors + i * 8, len(values), stamp_at)
        struct.pack_into('<II', data, keys + i * 8, len(values), value_at)
    struct.pack_into('<Hh4I', data, offset, interp, glob, len(tracks), descriptors, len(tracks), keys)


def apply(raw, factor, translation, previous_runtime_offset=(0, 0, 0)):
    assert np.isfinite(factor) and 0 < factor <= 2
    translation, previous = np.asarray(translation, dtype=float), np.asarray(previous_runtime_offset, dtype=float)
    assert translation.shape == previous.shape == (3,) and np.isfinite(translation).all()
    assert np.isfinite(previous).all()
    modern = raw[:4] == b'MD21'
    length = struct.unpack_from('<I', raw, 4)[0] if modern else len(raw)
    original = raw[8:8 + length] if modern else raw
    assert original[:4] == b'MD20' and struct.unpack_from('<I', original, 4)[0] in (264, 274)
    if not modern:
        assert struct.unpack_from('<I', original, 4)[0] == 264 and not previous.any()
    data = bytearray(original)
    count, offset = struct.unpack_from('<II', original, 44)
    sequences, sequence_at = struct.unpack_from('<II', original, 28)
    assert 0 < count < 256 and 0 < sequences < 1000
    delta = translation + factor * previous
    allowed, roots = set(), []
    for i in range(count):
        at = offset + i * 88
        if struct.unpack_from('<h', original, at + 8)[0] >= 0:
            continue
        if previous.any():
            assert struct.unpack_from('<I', original, at + 20)[0] == 0
            assert struct.unpack_from('<I', original, at + 28)[0] == 0
        pivot = np.array(struct.unpack_from('<3f', original, at + 76))
        compose_track(original, data, at + 16, sequences, factor,
                      delta + (factor - 1) * pivot, [0, 0, 0])
        allowed.update(range(at + 16, at + 36))
        if factor != 1:
            compose_track(original, data, at + 56, sequences, factor, np.zeros(3), [1, 1, 1])
            allowed.update(range(at + 56, at + 76))
        struct.pack_into('<I', data, at + 4, struct.unpack_from('<I', original, at + 4)[0] | 0x200)
        allowed.update(range(at + 4, at + 8))
        roots.append(i)
    assert roots
    for box in [160] + [sequence_at + i * 64 + 32 for i in range(sequences)]:
        low = np.array(struct.unpack_from('<3f', original, box))
        high = np.array(struct.unpack_from('<3f', original, box + 12))
        radius = struct.unpack_from('<f', original, box + 24)[0]
        struct.pack_into('<7f', data, box, *np.minimum(low, low * factor + delta),
                         *np.maximum(high, high * factor + delta),
                         max(radius, radius * factor + float(np.linalg.norm(delta))))
        allowed.update(range(box, box + 28))
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(original, data)))
    output = bytes(data)
    if modern:
        output = struct.pack('<4sI', b'MD21', len(output)) + output + raw[8 + length:]
    return output, dict(roots=roots, original_bytes_preserved_except_root_tracks_and_bounds=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recipe', type=Path)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    assert args.input.resolve() != args.output.resolve()
    rows = json.loads(args.recipe.read_text(encoding='utf8'))['models']
    assert len({r['member'].lower() for r in rows}) == len(rows)
    originals = []
    for row in rows:
        relative = Path(row['member'].replace('\\', '/'))
        assert not relative.is_absolute() and '..' not in relative.parts and ':' not in row['member']
        raw = (args.input / relative).read_bytes()
        assert digest(raw) == row['source_sha256'], row['member']
        originals.append((row, relative, raw))
    for row, relative, raw in originals:
        if row.get('skeleton_repair'):
            from repair_duplicate_child_offset import apply as repair
            fix = row['skeleton_repair']
            raw, _ = repair(raw, fix['bones'], fix['expected_offset'])
        output, _ = apply(raw, row['factor'], row['translation'], row.get('previous_runtime_offset', [0, 0, 0]))
        assert digest(output) == row['sha256'], row['member']
        target = args.output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(output)
    print('Reproduced', len(rows), 'hash-bound helmet models; no deployment files changed.')


if __name__ == '__main__':
    main()
