"""Execute build 12340's actual selection-bounds gate before and after the prop repair.

Requires unicorn 2.1.4 in the supplied dependency directory. This exercises native x86
bounds selection and the rejection branch; it does not render the game or send mouse input.
"""
import argparse
import struct
import sys
from pathlib import Path

import repair_clickability as repair
import support as s

START, PASS, REJECT = 0x81D094, 0x81D0D8, 0x81D1DD
EXPECTED = bytes.fromhex(
    "83bed4020000038b4e2c8bb95001000074168b96940000000fb742488b4f20c1e0068d7c0820eb06"
    "81c7bc000000d94718d9e1d81d7ca29e00dfe0f6c4050f8b05010000")


def image_read(raw, address, size):
    nt = struct.unpack_from("<I", raw, 0x3C)[0]
    machine, count = struct.unpack_from("<HH", raw, nt + 4)
    optional_size = struct.unpack_from("<H", raw, nt + 20)[0]
    optional = nt + 24
    assert machine == 0x14C and struct.unpack_from("<H", raw, optional)[0] == 0x10B
    base = struct.unpack_from("<I", raw, optional + 28)[0]
    for i in range(count):
        at = optional + optional_size + i * 40
        _, rva, length, offset = struct.unpack_from("<4I", raw, at + 8)
        if base + rva <= address and address + size <= base + rva + length:
            return raw[offset + address - base - rva:offset + address - base - rva + size]
    raise ValueError(f"Not file-backed: {address:#x}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dependencies", type=Path)
    args = parser.parse_args()
    if args.dependencies:
        sys.path.insert(0, str(args.dependencies))
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EIP

    executable = s.CLIENTS["chromiecraft"] / "Wow.exe"
    client = executable.read_bytes()
    assert image_read(client, START, len(EXPECTED)) == EXPECTED, "Unsupported native picking implementation"
    plan = s.load(repair.ROOT / "Plan.json")
    cases = []
    for asset in plan["assets"]:
        for when, file in (("before", "original"), ("after", "path")):
            raw = Path(asset[file]).read_bytes()
            sequences = struct.unpack_from("<I", raw, 32)[0]
            for mode in range(4):
                cpu = Uc(UC_ARCH_X86, UC_MODE_32)
                for address in (0x81D000, 0x9EA000):
                    cpu.mem_map(address, 0x1000)
                    cpu.mem_write(address, image_read(client, address, 0x1000))
                instance, model, header, state, sequence = (0x2000000 + i * 0x1000 for i in range(5))
                cpu.mem_map(instance, 0x5000)
                cpu.mem_write(instance + 0x2D4, struct.pack("<I", mode))
                cpu.mem_write(instance + 0x2C, struct.pack("<I", model))
                cpu.mem_write(instance + 0x94, struct.pack("<I", state))
                cpu.mem_write(model + 0x150, struct.pack("<I", header))
                cpu.mem_write(header, raw[:304])
                cpu.mem_write(header + 32, struct.pack("<I", sequence))
                cpu.mem_write(sequence, raw[sequences:sequences + 64])
                cpu.reg_write(UC_X86_REG_ESI, instance)
                reached = []

                def stop(machine, address, size, user):
                    if address in (PASS, REJECT):
                        reached.append(address)
                        machine.emu_stop()

                cpu.hook_add(UC_HOOK_CODE, stop)
                cpu.emu_start(START, 0x81D300, count=100)
                expected = PASS if when == "after" or mode == 3 else REJECT
                assert reached == [expected] and cpu.reg_read(UC_X86_REG_EIP) == expected, (asset, when, mode)
                selected = header + 188 if mode == 3 else sequence + 32
                assert cpu.reg_read(UC_X86_REG_EDI) == selected
                cases.append(dict(entry=asset["entry"], state=when, native_mode=mode,
                                  selected_bounds="collision" if mode == 3 else "active_sequence",
                                  gate_passed=expected == PASS, actual_branch=hex(expected)))
    s.save(repair.ROOT / "Native_Selection_Check.json", dict(all_passed=True, cases=cases,
        assets=[{k: asset[k] for k in ("entry", "before_sha256", "sha256")} for asset in plan["assets"]],
        client=str(executable), client_sha256=s.sha(client), native_code_sha256=s.sha(EXPECTED),
        epsilon=struct.unpack("<f", image_read(client, 0x9EA27C, 4))[0],
        scope="Actual native x86 selection-bounds gate; controlled model pointers; no rendering or cursor test",
        rendered_client_tested=False))
    print(f"PASS: {len(cases)} native selection cases; all three originals rejected, repaired copies accepted.")


if __name__ == "__main__":
    main()
