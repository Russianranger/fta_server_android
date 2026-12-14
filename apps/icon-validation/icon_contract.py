"""Strict native BLP2 inventory/spell icon validation and lossless mip promotion."""
from pathlib import Path
import hashlib
import struct
import sys

sys.path.insert(0, r"G:\WoW Stuff\WotLK_PNG_to_BLP_DXT5_Converter")
from wotlk_blp_decoder import _inspect_blp2, _decode_palette, _decode_dxt


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def inspect(raw, require_icon=True):
    meta = _inspect_blp2(raw)
    assert meta.encoding in (1, 2), "Expected native palette or DXT"
    assert meta.width == meta.height and meta.width & (meta.width - 1) == 0
    if require_icon:
        assert (meta.width, meta.height, meta.has_mips) == (64, 64, 1)
    if meta.encoding == 2:
        assert meta.alpha_depth in ((0, 1) if meta.alpha_encoding == 0 else (8,))
    offsets = struct.unpack_from("<16I", raw, 20)
    lengths = struct.unpack_from("<16I", raw, 84)
    levels = meta.width.bit_length()
    assert meta.mip_count == levels
    images, records = [], []
    cursor = offsets[0]
    for level in range(16):
        offset, size = offsets[level], lengths[level]
        if level >= levels:
            assert offset == size == 0
            continue
        side = max(1, meta.width >> level)
        pixels = side * side
        expected = (pixels + (pixels * meta.alpha_depth + 7) // 8 if meta.encoding == 1 else
                    ((side + 3) // 4) ** 2 * (8 if meta.alpha_encoding == 0 else 16))
        assert offset == cursor and size == expected and offset + size <= len(raw)
        header = bytearray(raw)
        struct.pack_into("<II", header, 12, side, side)
        struct.pack_into("<16I", header, 20, offset, *([0] * 15))
        struct.pack_into("<16I", header, 84, size, *([0] * 15))
        view = _inspect_blp2(header)
        image = (_decode_palette(header, view) if meta.encoding == 1 else _decode_dxt(header, view))
        assert image.size == (side, side)
        images.append(image)
        records.append(dict(level=level, dimensions=[side, side], offset=offset, bytes=size,
            payload_sha256=sha(raw[offset:offset + size]), rgba_sha256=sha(image.tobytes()),
            alpha_sha256=sha(image.getchannel("A").tobytes())))
        cursor = offset + size
    assert cursor == len(raw), "Trailing bytes"
    return dict(dimensions=[meta.width, meta.height], format=meta.format_label,
                header=list(raw[8:12]), mips=records), images


def normalize(raw):
    before, original = inspect(raw, require_icon=False)
    assert before["dimensions"] in ([64, 64], [128, 128])
    first = 1 if before["dimensions"] == [128, 128] else 0
    result = bytearray(raw[:before["mips"][0]["offset"]])
    result[11] = 1
    struct.pack_into("<II", result, 12, 64, 64)
    offsets, lengths = [], []
    for mip in before["mips"][first:]:
        offsets.append(len(result))
        lengths.append(mip["bytes"])
        result.extend(raw[mip["offset"]:mip["offset"] + mip["bytes"]])
    struct.pack_into("<16I", result, 20, *(offsets + [0] * (16 - len(offsets))))
    struct.pack_into("<16I", result, 84, *(lengths + [0] * (16 - len(lengths))))
    after, images = inspect(result)
    assert raw[148:before["mips"][0]["offset"]] == result[148:after["mips"][0]["offset"]]
    for old, new, original_image, image in zip(before["mips"][first:], after["mips"], original[first:], images):
        assert old["payload_sha256"] == new["payload_sha256"]
        assert original_image.tobytes() == image.tobytes()
    return bytes(result), dict(before=before, after=after, selected_source_mip=first,
                               retained_mip_payload_and_alpha_exact=True), images[0]
