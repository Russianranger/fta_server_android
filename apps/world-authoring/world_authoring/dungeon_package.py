"""Isolated native dungeon patches with complete StormLib member readback."""

import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import uuid

from .library import atomic_json, stable_id
from .render_blender import AUTHORING_ROOT
from .source_metrics import ClientAssetReader, DEFAULT_STORMLIB


def isolated_path(path):
    root, target = AUTHORING_ROOT.resolve(), Path(path).resolve()
    if target == root or root not in target.parents:
        raise ValueError("dungeon artifacts must stay beneath the isolated World Authoring directory")
    return target


def payload_files(directory):
    directory = isolated_path(directory)
    if not directory.is_dir():
        raise ValueError("native client payload directory does not exist")
    result, names, total = [], set(), 0
    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        resolved = path.resolve()
        if directory not in resolved.parents:
            raise ValueError("payload member escaped its isolated directory")
        member = path.relative_to(directory).as_posix()
        if any(part in ("", ".", "..") for part in member.split("/")) or ":" in member:
            raise ValueError("payload member is not a relative MPQ path")
        member.encode("ascii", "strict")
        if member.casefold() in names:
            raise ValueError("native payload contains duplicate case-insensitive member paths")
        names.add(member.casefold())
        size = path.stat().st_size
        if size > 128 * 1024 * 1024:
            raise ValueError("one native payload member exceeds 128 MiB")
        total += size
        result.append({"member": member, "path": str(resolved), "size_bytes": size,
                       "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    if not result or len(result) > 4096 or total > 512 * 1024 * 1024:
        raise ValueError("native payload must contain 1-4096 members and remain within 512 MiB")
    return result


def build_client_patch(payload_dir, output_path, *, stormlib_path=DEFAULT_STORMLIB):
    """Create a new MPQ, then independently reopen and hash every actual member.

    No archive is updated in place. Original client archives are never accepted
    as output paths. Native filenames retain their complete MPQ hierarchy.
    """
    output = isolated_path(output_path)
    if output.suffix.casefold() != ".mpq" or output.exists():
        raise ValueError("patch output must be a new .MPQ file; existing archives are immutable")
    if os.name != "nt":
        raise OSError("the installed native StormLib writer requires Windows")
    files = payload_files(payload_dir)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name("." + output.name + "." + uuid.uuid4().hex + ".mpq")
    dll_path = Path(stormlib_path).resolve()
    dll_hash = hashlib.sha256(dll_path.read_bytes()).hexdigest()
    dll = ctypes.WinDLL(str(dll_path), use_last_error=True)
    handle, uint = ctypes.c_void_p, ctypes.c_uint32
    dll.SFileCreateArchive.argtypes = [ctypes.c_wchar_p, uint, uint, ctypes.POINTER(handle)]
    dll.SFileCreateArchive.restype = ctypes.c_bool
    dll.SFileAddFileEx.argtypes = [handle, ctypes.c_wchar_p, ctypes.c_char_p, uint, uint, uint]
    dll.SFileAddFileEx.restype = ctypes.c_bool
    dll.SFileCloseArchive.argtypes = [handle]
    dll.SFileCloseArchive.restype = ctypes.c_bool
    archive = handle()
    closed = False
    try:
        # MPQ v1, native listfile, ordinary zlib compression. No encryption.
        if not dll.SFileCreateArchive(str(temporary), 0x00100000, max(16, len(files) * 2),
                                     ctypes.byref(archive)):
            raise OSError(ctypes.get_last_error(), "native MPQ creation failed")
        for record in files:
            source = Path(record["path"])
            if hashlib.sha256(source.read_bytes()).hexdigest() != record["sha256"]:
                raise ValueError("native payload changed before archive creation")
            encoded = record["member"].replace("/", "\\").encode("ascii")
            if not dll.SFileAddFileEx(archive, str(source), encoded, 0x00000200, 0x02, 0):
                raise OSError(ctypes.get_last_error(), "native MPQ member write failed: " + record["member"])
        closed = dll.SFileCloseArchive(archive)
        if not closed:
            raise OSError(ctypes.get_last_error(), "native MPQ finalization failed")
        with temporary.open("rb") as file:
            header = file.read(32)
        if len(header) != 32 or header[:4] != b"MPQ\x1a" or struct.unpack_from("<H", header, 12)[0] != 0:
            raise ValueError("native writer did not produce the requested MPQ v1 header")
        reader = ClientAssetReader(temporary.parent, archive_paths=[temporary], stormlib_path=dll_path)
        for record in files:
            data, _ = reader.read(record["member"], max_bytes=128 * 1024 * 1024)
            if hashlib.sha256(data).hexdigest() != record["sha256"]:
                raise ValueError("actual MPQ member differs from its staged native source")
            if hashlib.sha256(Path(record["path"]).read_bytes()).hexdigest() != record["sha256"]:
                raise ValueError("native payload changed during archive readback")
            record["readback_sha256"] = hashlib.sha256(data).hexdigest()
        if hashlib.sha256(dll_path.read_bytes()).hexdigest() != dll_hash:
            raise ValueError("StormLib dependency changed while packaging")
        # os.rename refuses a pre-existing target on Windows.
        os.rename(temporary, output)
    finally:
        if archive.value and not closed:
            dll.SFileCloseArchive(archive)
        temporary.unlink(missing_ok=True)
    receipt = {"schema_version": 1, "status": "native_patch_readback_verified", "path": str(output),
               "sha256": hashlib.sha256(output.read_bytes()).hexdigest(), "format": "MPQ v1 / zlib",
               "writer": {"path": str(dll_path), "sha256": dll_hash}, "members": files,
               "member_count": len(files), "all_members_readback_verified": True,
               "active_client_modified": False, "in_game_validated": False}
    receipt["id"] = stable_id("dungeon-patch", receipt)
    atomic_json(output.with_suffix(".mpq-receipt.json"), receipt)
    return {key: receipt[key] for key in ("id", "status", "path", "sha256", "member_count",
                                        "all_members_readback_verified", "in_game_validated")}


def read_summary(package_directory):
    directory = isolated_path(package_directory)
    receipt = json.loads((directory / "package-receipt.json").read_text(encoding="utf-8"))
    data = (directory / "overview.json").read_bytes()
    if hashlib.sha256(data).hexdigest() != receipt["overview_sha256"]:
        raise ValueError("dungeon overview checksum changed")
    return json.loads(data)
