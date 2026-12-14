"""Preserve EDX across the custom build-12340 CItem subclass lookup."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

ENTRY = 0x707250
LOOKUP = 0x70728C
CAVE = 0x7072A5
OLD_BRANCH = b"\xeb" + struct.pack("<b", LOOKUP - ENTRY - 2)
NEW_BRANCH = b"\xeb" + struct.pack("<b", CAVE - ENTRY - 2)
WRAPPER = b"\x52\xe8" + struct.pack("<i", LOOKUP - CAVE - 6) + b"\x5a\xc3"


class Image:
    def __init__(self, data):
        self.data = data
        if data[:2] != b"MZ":
            raise ValueError("Expected a PE executable")
        nt = struct.unpack_from("<I", data, 0x3C)[0]
        if data[nt:nt + 4] != b"PE\0\0" or struct.unpack_from("<H", data, nt + 4)[0] != 0x14C:
            raise ValueError("Expected an x86 PE executable")
        opt = nt + 24
        if struct.unpack_from("<H", data, opt)[0] != 0x10B:
            raise ValueError("Expected a PE32 executable")
        self.base = struct.unpack_from("<I", data, opt + 28)[0]
        if self.base != 0x400000:
            raise ValueError("Unexpected image base")
        sh = opt + struct.unpack_from("<H", data, nt + 20)[0]
        self.sections = []
        for i in range(struct.unpack_from("<H", data, nt + 6)[0]):
            header = sh + i * 40
            size, va, raw_size, raw = struct.unpack_from("<4I", data, header + 8)
            flags = struct.unpack_from("<I", data, header + 36)[0]
            self.sections.append((size, va, raw_size, raw, flags))

    def offset(self, address, count=1, executable=False):
        for size, va, raw_size, raw, flags in self.sections:
            relative = address - self.base - va
            if 0 <= relative and relative + count <= min(size, raw_size):
                if executable and not flags & 0x20000000:
                    raise ValueError("Patch address is not executable")
                return raw + relative
        raise ValueError(f"Address {address:08x} is outside a file-backed section")

    def read(self, address, count):
        offset = self.offset(address, count)
        return self.data[offset:offset + count]


def patch(data):
    image = Image(data)
    # Confirm both the existing lookup detour and the native caller's EDX dependency.
    guards = {
        ENTRY + 2: b"\xcc" * 4,
        LOOKUP: bytes.fromhex("8b41088d480ce9e91a0500"),
        0x70860B: bytes.fromhex("8bd083fa02740983fa040f858b000000"),
        0x70861B: bytes.fromhex("8bcee82eecffff8bca83e902"),
        CAVE - 5: b"\xe9" + struct.pack("<i", 0x5AB431 - CAVE),
    }
    for address, expected in guards.items():
        if image.read(address, len(expected)) != expected:
            raise ValueError(f"Unsupported client code at {address:08x}")
    entry = image.read(ENTRY, len(OLD_BRANCH))
    cave = image.read(CAVE, 11)
    if entry == NEW_BRANCH and cave == WRAPPER + b"\xcc" * 3:
        return data, "already_patched"
    if entry != OLD_BRANCH or cave != b"\xcc" * 11:
        raise ValueError("Unknown subclass patch or occupied alignment padding")
    result = bytearray(data)
    for address, code in ((ENTRY, NEW_BRANCH), (CAVE, WRAPPER)):
        offset = image.offset(address, len(code), executable=True)
        result[offset:offset + len(code)] = code
    allowed = {image.offset(ENTRY) + i for i in range(5)}
    allowed.update(image.offset(CAVE) + i for i in range(8))
    changed = {i for i, (old, new) in enumerate(zip(data, result)) if old != new}
    if len(result) != len(data) or changed - allowed or len(changed) != 9:
        raise ValueError("Unexpected executable change")
    return bytes(result), "patched"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error("Stage to a separate output; this tool never patches a live file in place")
    source = args.source.read_bytes()
    result, state = patch(source)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as output:
        output.write(result)
    if args.output.read_bytes() != result:
        raise OSError("Output verification failed")
    print(json.dumps({"state": state, "source": str(args.source), "output": str(args.output),
                      "before_sha256": hashlib.sha256(source).hexdigest(),
                      "after_sha256": hashlib.sha256(result).hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
