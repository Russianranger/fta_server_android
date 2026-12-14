"""Reproduce explicit native MD20/MD21 fits without changing shared attachments.

Input hashes are mandatory. Existing root translation, rotation and scale tracks
are retained except for the narrowly supported static pitch correction.
"""
import argparse
import hashlib
import json
import math
import struct
from pathlib import Path

import numpy as np

from apply_static_fit import fit as static_fit, vector_track
from translate_roots import translate


def digest(data):
    return hashlib.sha256(data).hexdigest()


def body(raw):
    if raw[:4] == b'MD21':
        size = struct.unpack_from('<I', raw, 4)[0]
        assert 8 + size <= len(raw)
        return raw[8:8 + size]
    assert raw[:4] == b'MD20'
    return raw


def static_pitch(original, degrees):
    """Pitch a single static root about its existing posed pivot, preserving tilt intent."""
    data = bytearray(original)
    count, offset = struct.unpack_from('<II', data, 44)
    sequences, sequence_offset = struct.unpack_from('<II', data, 28)
    assert count == sequences == 1
    assert struct.unpack_from('<h', data, offset + 8)[0] == -1
    assert struct.unpack_from('<I', data, offset + 40)[0] == 0, 'Existing rotation is not static identity'
    assert np.array_equal(vector_track(data, offset + 56, [1, 1, 1]), [1, 1, 1])
    trans = vector_track(data, offset + 16, [0, 0, 0])
    pivot = np.array(struct.unpack_from('<3f', data, offset + 76))
    angle = math.radians(degrees)
    quaternion = [0, math.sin(angle / 2), 0, math.cos(angle / 2)]
    encoded = [round(v * 32767) + (32767 if v <= 0 else -32768) for v in quaternion]
    descriptors = len(data)
    data.extend(struct.pack('<IIII', 1, descriptors + 16, 1, descriptors + 20))
    data.extend(struct.pack('<I4h', 0, *encoded))
    struct.pack_into('<Hh4I', data, offset + 36, 0, -1, 1, descriptors, 1, descriptors + 8)
    c, s = math.cos(angle), math.sin(angle)
    rotation = np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
    vertices, at = struct.unpack_from('<II', data, 60)
    points = np.ndarray((vertices, 3), '<f4', data, at, strides=(48, 4)).copy()
    final = (points - pivot) @ rotation.T + pivot + trans
    allowed = set(range(offset + 36, offset + 56))
    for box in [160, sequence_offset + 32]:
        low = np.minimum(struct.unpack_from('<3f', data, box), final.min(0) - 1e-4)
        high = np.maximum(struct.unpack_from('<3f', data, box + 12), final.max(0) + 1e-4)
        radius = max(struct.unpack_from('<f', data, box + 24)[0], float(np.linalg.norm(final, axis=1).max()) + 1e-4)
        struct.pack_into('<7f', data, box, *low, *high, radius)
        allowed.update(range(box, box + 28))
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(original, data)))
    return bytes(data)


def apply(raw, scale, delta, previous_runtime_offset=(0, 0, 0), pitch_degrees=0):
    original = body(raw)
    data = bytearray(original)
    version = struct.unpack_from('<I', data, 4)[0]
    assert version in (264, 274)
    if raw[:4] == b'MD20':
        assert version == 264 and not any(previous_runtime_offset)
    struct.pack_into('<I', data, 4, 264)
    translation = np.array(delta) + np.array(previous_runtime_offset) * np.array(scale)
    result, roots = (translate(bytes(data), translation) if list(scale) == [1, 1, 1]
                     else static_fit(bytes(data), scale, translation))
    if pitch_degrees:
        assert list(scale) == [1, 1, 1] and not any(previous_runtime_offset)
        result = static_pitch(result, pitch_degrees)
    result = bytearray(result)
    struct.pack_into('<I', result, 4, version)
    if raw[:4] == b'MD21':
        result = struct.pack('<4sI', b'MD21', len(result)) + result + raw[8 + len(original):]
    return bytes(result), roots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('recipe', type=Path)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--restore-input', type=Path,
                        help='Exact earlier native preimages for reviewed restore operations')
    args = parser.parse_args()
    assert args.input.resolve() != args.output.resolve()
    assert args.restore_input is None or args.restore_input.resolve() != args.output.resolve()
    recipe = json.loads(args.recipe.read_text(encoding='utf8'))
    protections = Path(__file__).with_name('native_fit_protection_20261008.json')
    assert protections.exists(), 'The reviewed native fit protection manifest is required'
    protected = {row['id']: row['sha256'] for row in
                 json.loads(protections.read_text(encoding='utf8'))['models']}
    for row in recipe['models']:
        assert row['id'] not in protected or row['sha256'] == protected[row['id']], (
            'Recipe would overwrite a protected native fit', row['id'])
    for row in recipe['models']:
        relative = Path(row['member'].replace('\\', '/'))
        assert not relative.is_absolute() and '..' not in relative.parts and ':' not in row['member']
        original = (args.input / relative).read_bytes()
        assert digest(original) == row['source_sha256'], row['member']
        if row.get('operation', 'transform') == 'restore':
            assert args.restore_input is not None, 'A reviewed restoration requires --restore-input'
            data = (args.restore_input / relative).read_bytes()
            assert digest(data) == row['restore_sha256'], row['member']
            assert data[:4] == b'MD20' and struct.unpack_from('<I', data, 4)[0] == 264
        else:
            assert row.get('operation', 'transform') == 'transform'
            data, _ = apply(original, row['scale'], row['translation'], row['previous_runtime_offset'],
                            row.get('pitch_degrees', 0))
        assert digest(data) == row['sha256'], row['member']
        target = args.output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f"Reproduced {len(recipe['models'])} exact reviewed models; no client archives changed.")


if __name__ == '__main__':
    main()
