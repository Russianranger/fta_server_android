"""Compile freestanding x86 helpers into bytes embedded in Wow.exe (never a runtime DLL)."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import pefile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--toolchain", type=Path, required=True, help="MSVC Hostx64/x86 binary directory")
    parser.add_argument("--output", type=Path, required=True, help="External build/evidence directory")
    parser.add_argument("--address", type=lambda value: int(value, 0), default=0xDFE000,
                        help="First address after the audited executable's current image")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    args.output.mkdir(parents=True, exist_ok=True)
    obj = args.output / "compositor.obj"
    linked = args.output / "compositor.dll"
    commands = [
        [str(args.toolchain / "cl.exe"), "/nologo", "/c", "/O2", "/GS-", "/Zl", "/arch:IA32",
         "/W4", "/WX", "/Brepro", f"/Fo{obj}", str(root / "compositor.c")],
        [str(args.toolchain / "link.exe"), "/nologo", "/DLL", "/NOENTRY", "/NODEFAULTLIB", "/FIXED:NO",
         "/BASE:0xE00000", "/DYNAMICBASE:NO", "/MACHINE:X86", "/OPT:REF", "/OPT:ICF", "/Brepro",
         "/MERGE:.rdata=.text", "/SECTION:.text,ER", f"/OUT:{linked}", str(obj)],
    ]
    for command in commands:
        subprocess.run(command, check=True, cwd=args.output)
    binary = pefile.PE(str(linked))
    assert binary.FILE_HEADER.Machine == 0x14C
    assert not binary.OPTIONAL_HEADER.DATA_DIRECTORY[1].Size, "Unexpected imports"
    assert all(s.Name.rstrip(b"\0") in (b".text", b".reloc") for s in binary.sections)
    section = binary.sections[0]
    assert section.Name.rstrip(b"\0") == b".text"
    new_base = args.address - section.VirtualAddress
    binary.relocate_image(new_base)
    # pefile leaves ImageBase unchanged when a fully relative helper has no relocation directory.
    binary.OPTIONAL_HEADER.ImageBase = new_base
    payload = section.get_data()[:section.Misc_VirtualSize]
    exports = {s.name.decode().lstrip("_"): binary.OPTIONAL_HEADER.ImageBase + s.address
               for s in binary.DIRECTORY_ENTRY_EXPORT.symbols}
    manifest = {
        "address": binary.OPTIONAL_HEADER.ImageBase + section.VirtualAddress,
        "exports": exports,
        "sha256": hashlib.sha256(payload).hexdigest(),
        "source_sha256": hashlib.sha256((root / "compositor.c").read_bytes()).hexdigest(),
        "commands": commands,
    }
    (args.output / "payload.bin").write_bytes(payload)
    (args.output / "payload.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "commands"}, indent=2))


if __name__ == "__main__":
    main()
