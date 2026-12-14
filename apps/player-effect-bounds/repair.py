"""Repair the audited Night Elf and Tauren spell-effect bounds without resizing the characters."""
import argparse
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import struct


def sha(data):
    return hashlib.sha256(data).hexdigest()


def repair(data, entry):
    if len(data) != entry["bytes"] or data[:8] != b"MD20\x08\x01\x00\x00":
        raise ValueError("Expected the audited native version-264 M2")
    if sha(data) not in (entry["before_sha256"], entry["after_sha256"]):
        raise ValueError("Unexpected model revision; audit it before changing its bounds")
    replacement = bytes.fromhex(entry["after_bounds_hex"])
    if len(replacement) != 28:
        raise ValueError("Expected six bounding-box floats and one radius")
    bounds = struct.unpack("<7f", replacement)
    if not all(math.isfinite(value) for value in bounds) or bounds[6] <= 0:
        raise ValueError("Invalid render bounds")
    if not all(bounds[axis] < bounds[axis + 3] for axis in range(3)):
        raise ValueError("Inverted render bounds")
    count, offset = struct.unpack_from("<II", data, 0x3C)
    if not count or offset < 0x130 or offset + count * 48 > len(data):
        raise ValueError("Invalid vertex array")
    for index in range(count):
        vertex = struct.unpack_from("<3f", data, offset + index * 48)
        if not all(bounds[axis] <= vertex[axis] <= bounds[axis + 3] for axis in range(3)):
            raise ValueError("Replacement bounds do not contain the original mesh")
        if sum(value * value for value in vertex) > bounds[6] * bounds[6]:
            raise ValueError("Replacement radius does not contain the original mesh")
    result = data[:0xA0] + replacement + data[0xBC:]
    if sha(result) != entry["after_sha256"]:
        raise ValueError("Output differs from the audited repair")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Extracted archive root containing Character/")
    parser.add_argument("output", type=Path, help="New output directory")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output directory must not exist")
    manifest = json.loads(Path(__file__).with_name("manifest.json").read_text(encoding="utf-8"))
    prepared = []
    for entry in manifest["models"]:
        member = PurePosixPath(entry["member"])
        if member.is_absolute() or ".." in member.parts or member.parts[0] != "Character":
            raise ValueError("Unsafe archive path")
        source = args.source / member
        if not source.resolve().is_relative_to(args.source.resolve()):
            raise ValueError("Source resolves outside the extracted archive root")
        prepared.append((member, repair(source.read_bytes(), entry)))
    for member, data in prepared:
        target = args.output / member
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        if target.read_bytes() != data:
            raise OSError("Output readback mismatch")
    print(f"Verified {len(prepared)} models; only the 28-byte global render bounds region changes.")


if __name__ == "__main__":
    main()
