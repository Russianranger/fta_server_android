#!/usr/bin/env python3
"""Create a staging payload for existing Patch-I DBCs and patch-ZB visuals, with SHA256 readback."""

import argparse
import ctypes as c
import hashlib
import json
from pathlib import Path
import struct
import uuid


def sha256(data):
    return hashlib.sha256(data).hexdigest()


class Storm:
    def __init__(self, dll):
        self.lib = c.WinDLL(str(dll), use_last_error=True)
        specs = [
            ("SFileCreateArchive", [c.c_wchar_p, c.c_uint32, c.c_uint32, c.POINTER(c.c_void_p)]),
            ("SFileOpenArchive", [c.c_wchar_p, c.c_uint32, c.c_uint32, c.POINTER(c.c_void_p)]),
            ("SFileAddFileEx", [c.c_void_p, c.c_wchar_p, c.c_char_p, c.c_uint32, c.c_uint32, c.c_uint32]),
            ("SFileCloseArchive", [c.c_void_p]),
            ("SFileOpenFileEx", [c.c_void_p, c.c_char_p, c.c_uint32, c.POINTER(c.c_void_p)]),
            ("SFileReadFile", [c.c_void_p, c.c_void_p, c.c_uint32, c.POINTER(c.c_uint32), c.c_void_p]),
            ("SFileCloseFile", [c.c_void_p]),
        ]
        for name, args in specs:
            method = getattr(self.lib, name)
            method.argtypes, method.restype = args, c.c_bool
        self.lib.SFileGetFileSize.argtypes = [c.c_void_p, c.POINTER(c.c_uint32)]
        self.lib.SFileGetFileSize.restype = c.c_uint32

    def read(self, archive, name):
        handle = c.c_void_p()
        if not self.lib.SFileOpenFileEx(archive, name.encode(), 0, c.byref(handle)):
            raise OSError(c.get_last_error(), name)
        try:
            high = c.c_uint32()
            low = self.lib.SFileGetFileSize(handle, c.byref(high))
            size = low + (high.value << 32)
            if size > 100_000_000:
                raise ValueError("Unexpected archive member size")
            buffer, count = c.create_string_buffer(size), c.c_uint32()
            if not self.lib.SFileReadFile(handle, buffer, size, c.byref(count), None) or count.value != size:
                raise OSError(c.get_last_error(), name)
            return buffer.raw
        finally:
            self.lib.SFileCloseFile(handle)


def build(source, output, dll):
    source, output = source.resolve(), output.resolve()
    if output.name.lower() in {"patch-i.mpq", "patch-zb.mpq", "patch-zd.mpq"}:
        raise ValueError("Use a neutral staging filename outside client Data, such as glider-payload.mpq")
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing staging output: {output}")
    if source == output or source in output.parents:
        raise ValueError("Archive output must be outside the input asset tree")
    files = sorted(path for path in source.rglob("*") if path.suffix.lower() in (".dbc", ".m2", ".skin", ".blp"))
    if len(files) != 14:
        raise ValueError(f"Expected eight DBC tables and six visual assets; found {len(files)} files")
    model = (source / "Creature/DinkleGlider/DinkleGlider.m2").read_bytes()
    if model[:8] != b"MD20" + struct.pack("<I", 264):
        raise ValueError("The staging payload requires the validated native-v264 glider")
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + "." + uuid.uuid4().hex + ".pending")
    storm = Storm(dll)
    archive = c.c_void_p()
    if not storm.lib.SFileCreateArchive(str(temporary), 0x00300000, 64, c.byref(archive)):
        raise OSError(c.get_last_error(), "Create archive")
    receipt = []
    try:
        for path in files:
            name = str(path.relative_to(source)).replace("/", "\\")
            if not storm.lib.SFileAddFileEx(archive, str(path), name.encode(), 0x00000200, 2, 2):
                raise OSError(c.get_last_error(), name)
            data = path.read_bytes()
            receipt.append({"member": name, "bytes": len(data), "sha256": sha256(data),
                            "merge_target": "Data\\Patch-I.mpq" if path.suffix.lower() == ".dbc"
                            else "Data\\patch-ZB.mpq"})
    finally:
        if not storm.lib.SFileCloseArchive(archive):
            raise OSError(c.get_last_error(), "Close/flush archive")
    archive = c.c_void_p()
    if not storm.lib.SFileOpenArchive(str(temporary), 0, 0x100, c.byref(archive)):
        raise OSError(c.get_last_error(), "Reopen archive")
    try:
        for row in receipt:
            actual = storm.read(archive, row["member"])
            if len(actual) != row["bytes"] or sha256(actual) != row["sha256"]:
                raise ValueError(f"MPQ readback mismatch: {row['member']}")
            row["archive_readback_identical"] = True
        listing = storm.read(archive, "(listfile)").decode("utf-8").splitlines()
        payload = {name.lower() for name in listing if not name.startswith("(")}
        if payload != {row["member"].lower() for row in receipt}:
            raise ValueError("Unexpected/missing MPQ payload member")
    finally:
        storm.lib.SFileCloseArchive(archive)
    # This Windows-only tool uses rename so a newly appeared output is not replaced.
    temporary.rename(output)
    result = {"status": "staged; not installed", "archive": str(output), "bytes": output.stat().st_size,
              "sha256": sha256(output.read_bytes()), "members": receipt,
              "payload_role": "staging member bundle; split import into existing client archives",
              "merge_targets": {"dbc": "Data\\Patch-I.mpq", "visuals": "Data\\patch-ZB.mpq"},
              "install_as_standalone": False,
              "preserve_existing_archive": True,
              "priority": "Verify higher-priority archives do not shadow members; preserve patch-ZC.mpq",
              "archive_format": "Staging bundle only: MPQ v1, zlib, listfile and attributes"}
    output.with_suffix(".manifest.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path,
                        help="Staging path outside client Data, for example glider-payload.mpq")
    parser.add_argument("--stormlib", type=Path,
                        default=Path(r"G:\WoW Stuff\Tools-master\WDBXEditor\x64\StormLib.dll"))
    args = parser.parse_args()
    result = build(args.source, args.output, args.stormlib)
    print(json.dumps({key: result[key] for key in ("archive", "bytes", "sha256")}, indent=2))


if __name__ == "__main__":
    main()
