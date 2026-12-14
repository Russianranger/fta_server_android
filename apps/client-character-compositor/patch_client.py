"""Create a separate, signature-guarded 1024 character-compositor client. Never edits the input."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct

import pefile

BASELINE = "b5551ea77c1fa762947d60c03965eaa2116d48f255a19f5532f44d07bc25c81c"
SECTION = b".c1024\0\0"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def align(value, alignment):
    return (value + alignment - 1) & -alignment


def relative(opcode, address, target):
    return bytes([opcode]) + struct.pack("<i", target - address - 5)


def verify_windows_image(path):
    """Ask the Windows image loader to validate the PE without starting it or loading its DLLs."""
    if os.name != "nt":
        return
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                  ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    kernel.CreateFileW.restype = ctypes.c_void_p
    kernel.CreateFileMappingW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32,
                                         ctypes.c_uint32, ctypes.c_uint32, ctypes.c_wchar_p]
    kernel.CreateFileMappingW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.CreateFileW(str(path.resolve()), 0x80000000, 7, None, 3, 0, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        mapping = kernel.CreateFileMappingW(handle, None, 0x1000002, 0, 0, None)
        if not mapping:
            raise ctypes.WinError(ctypes.get_last_error())
        kernel.CloseHandle(mapping)
    finally:
        kernel.CloseHandle(handle)


def patch(data, payload, manifest):
    if digest(payload) != manifest["sha256"]:
        raise ValueError("Helper payload hash mismatch")
    if digest(data) == manifest.get("patched_sha256"):
        return data, {"state": "already_patched", "sha256": digest(data)}
    if digest(data) != BASELINE:
        raise ValueError("Unrecognized executable; audit the exact build before patching")
    image = pefile.PE(data=data)
    base = image.OPTIONAL_HEADER.ImageBase
    assert base == 0x400000 and image.FILE_HEADER.Machine == 0x14C
    assert not image.OPTIONAL_HEADER.DATA_DIRECTORY[5].Size
    assert not image.OPTIONAL_HEADER.DllCharacteristics & 0x40
    assert image.FILE_HEADER.Characteristics & 0x20, "Keep Large Address Aware enabled"
    assert max(s.PointerToRawData + s.SizeOfRawData for s in image.sections) == len(data)
    result = bytearray(data)
    changes = []

    def replace(address, expected, replacement):
        assert len(expected) == len(replacement)
        offset = image.get_offset_from_rva(address - base)
        if result[offset:offset + len(expected)] != expected:
            raise ValueError(f"Unexpected bytes at {address:08X}")
        result[offset:offset + len(expected)] = replacement
        changes.append({"address": f"0x{address:08X}", "offset": offset,
                        "before": expected.hex(), "after": replacement.hex()})

    exports = manifest["exports"]
    replace(0x402001, struct.pack("<I", 0x9E15EC), struct.pack("<I", exports["ComponentDefault"]))
    replace(0x4020C1, b"\x09", b"\x0a")
    replace(0x4020C7, struct.pack("<I", 9), struct.pack("<I", 10))
    replace(0x4F1A6B, b"\x09", b"\x0a")
    replace(0x4F1B4B, struct.pack("<I", 9), struct.pack("<I", 10))
    replace(0x4F1B6C, bytes.fromhex("8bc8a3f4b4b600"),
            relative(0xE9, 0x4F1B6C, exports["LayoutThunk"]) + b"\x90\x90")
    for address in (0x4F0851, 0x4F092A):
        replace(address, relative(0xE8, address, 0x4EF9D0), relative(0xE8, address, exports["Upscale"]))

    section_header = image.sections[-1].get_file_offset() + 40
    assert section_header + 40 <= image.OPTIONAL_HEADER.SizeOfHeaders
    assert result[section_header:section_header + 40] == bytes(40), "Occupied section header"
    raw_offset = align(len(result), image.OPTIONAL_HEADER.FileAlignment)
    raw_size = align(len(payload), image.OPTIONAL_HEADER.FileAlignment)
    rva = manifest["address"] - base
    assert rva % image.OPTIONAL_HEADER.SectionAlignment == 0
    assert rva == image.OPTIONAL_HEADER.SizeOfImage, "Windows requires contiguous image sections"
    result[section_header:section_header + 40] = struct.pack(
        "<8sIIIIIIHHI", SECTION, len(payload), rva, raw_size, raw_offset, 0, 0, 0, 0, 0x60000020)
    struct.pack_into("<H", result, image.FILE_HEADER.get_field_absolute_offset("NumberOfSections"),
                     image.FILE_HEADER.NumberOfSections + 1)
    struct.pack_into("<I", result, image.OPTIONAL_HEADER.get_field_absolute_offset("SizeOfCode"),
                     image.OPTIONAL_HEADER.SizeOfCode + raw_size)
    struct.pack_into("<I", result, image.OPTIONAL_HEADER.get_field_absolute_offset("SizeOfImage"),
                     align(rva + len(payload), image.OPTIONAL_HEADER.SectionAlignment))
    result.extend(bytes(raw_offset - len(result)))
    result.extend(payload)
    result.extend(bytes(raw_size - len(payload)))
    updated = pefile.PE(data=bytes(result))
    struct.pack_into("<I", result, updated.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum"),
                     updated.generate_checksum())
    updated = pefile.PE(data=bytes(result))
    assert updated.verify_checksum()
    assert updated.get_warnings() == image.get_warnings(), updated.get_warnings()
    # Existing section contents must differ only at the individually verified instruction sites.
    expected = bytearray(data)
    for change in changes:
        after = bytes.fromhex(change["after"])
        expected[change["offset"]:change["offset"] + len(after)] = after
    for section in image.sections:
        start, size = section.PointerToRawData, section.SizeOfRawData
        assert result[start:start + size] == expected[start:start + size]
    return bytes(result), {
        "state": "patched", "baseline_sha256": digest(data), "sha256": digest(result),
        "payload_sha256": digest(payload), "patches": changes,
        "section_address": manifest["address"], "section_size": len(payload),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("payload_directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    manifest = json.loads((args.payload_directory / "payload.json").read_text())
    data, report = patch(args.baseline.read_bytes(), (args.payload_directory / "payload.bin").read_bytes(), manifest)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as stream:
        stream.write(data)
    assert digest(args.output.read_bytes()) == report["sha256"]
    verify_windows_image(args.output)
    args.output.with_suffix(".receipt.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
