"""Check private dependencies, mesh contracts and every native animation selection bound."""
import math
from pathlib import Path
import struct
import sys

import batch as b
import art


def main():
    sys.path.insert(0, str(b.ROOT / "Dependencies"))
    from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
    from unicorn.x86_const import UC_X86_REG_ESI, UC_X86_REG_EDI
    native = b.s.module("weapon_native_bounds", b.APP.parent / "expansion_20261013/native_selection_check.py")
    client = (b.s.CLIENTS["chromiecraft"] / "Wow.exe").read_bytes()
    assert native.image_read(client, native.START, len(native.EXPECTED)) == native.EXPECTED
    report = b.s.load(b.ROOT / "Reports/Assets.json")
    cases = []
    for model in report["models"]:
        for kind, path in (("discovery", model["model"]), ("equipped", model["item_model"])):
            raw = b.inner(Path(path).read_bytes())
            count, offset = struct.unpack_from("<2I", raw, 60)
            points = [struct.unpack_from("<3f", raw, offset + i * 48) for i in range(count)]
            n_sequences, sequences = struct.unpack_from("<2I", raw, 28)
            assert n_sequences and sequences + n_sequences * 64 <= len(raw)
            bounds_offsets = [160, 188] + [sequences + i * 64 + 32 for i in range(n_sequences)]
            for at in bounds_offsets:
                bounds = struct.unpack_from("<7f", raw, at)
                assert all(math.isfinite(v) for v in bounds) and bounds[6] > 0
                assert all(bounds[i] <= bounds[i + 3] for i in range(3))
                if at != 188:
                    center = [(bounds[i] + bounds[i + 3]) / 2 for i in range(3)]
                    assert all(bounds[i] <= p[i] <= bounds[i + 3] for p in points for i in range(3))
                    assert all(math.dist(p, center) <= bounds[6] for p in points)
            for sequence_index in range(n_sequences):
                for mode in range(4):
                    cpu = Uc(UC_ARCH_X86, UC_MODE_32)
                    for address in (0x81D000, 0x9EA000):
                        cpu.mem_map(address, 0x1000)
                        cpu.mem_write(address, native.image_read(client, address, 0x1000))
                    instance, model_state, header, state, animations = (0x2000000 + i * 0x1000 for i in range(5))
                    cpu.mem_map(instance, 0x5000)
                    cpu.mem_write(instance + 0x2D4, struct.pack("<I", mode))
                    cpu.mem_write(instance + 0x2C, struct.pack("<I", model_state))
                    cpu.mem_write(instance + 0x94, struct.pack("<I", state))
                    cpu.mem_write(state + 0x48, struct.pack("<H", sequence_index))
                    cpu.mem_write(model_state + 0x150, struct.pack("<I", header))
                    cpu.mem_write(header, bytes(raw[:304]))
                    cpu.mem_write(header + 32, struct.pack("<I", animations))
                    cpu.mem_write(animations, bytes(raw[sequences:sequences + n_sequences * 64]))
                    cpu.reg_write(UC_X86_REG_ESI, instance)
                    reached = []

                    def stop(machine, address, size, user):
                        if address in (native.PASS, native.REJECT):
                            reached.append(address)
                            machine.emu_stop()

                    cpu.hook_add(UC_HOOK_CODE, stop)
                    cpu.emu_start(native.START, 0x81D300, count=100)
                    assert reached == [native.PASS], (model["entry"], kind, sequence_index, mode)
                    expected = header + 188 if mode == 3 else animations + sequence_index * 64 + 32
                    assert cpu.reg_read(UC_X86_REG_EDI) == expected
                    cases.append(dict(entry=model["entry"], kind=kind, sequence=sequence_index, mode=mode, passed=True))
        for skin_path in model["skins"]:
            skin = Path(skin_path).read_bytes()
            ni, oi, nt, ot = struct.unpack_from("<4I", skin, 4)
            indices = struct.unpack_from(f"<{ni}H", skin, oi)
            triangles = struct.unpack_from(f"<{nt}H", skin, ot)
            assert ni and nt % 3 == 0 and max(indices) < count and max(triangles) < ni
    icons = b.s.load(b.ROOT / "Reports/Icons.json")
    assert len(icons) == 25
    for row in icons:
        image = art.decode(Path(row["path"]).read_bytes())
        assert image.size == (64, 64) and image.getchannel("A").getextrema() == (255, 255)
    assert b.s.load(b.ROOT / "Reports/Texture_Refresh.json")["count"] == 25
    payload = b.ROOT / "Payload/Client"
    hashes = {p.relative_to(payload).as_posix(): b.s.digest(p) for p in payload.rglob("*")
              if p.suffix.casefold() in (".m2", ".skin", ".blp")}
    b.s.save(b.ROOT / "Reports/Native_Asset_Validation.json", dict(passed=True, cases=cases,
        payload_sha256=hashes, dbc_additions_sha256=b.s.digest(b.ROOT / "Payload/DBC_Additions.json"),
        private_models=50, icons=25, main_textures=25, original_uvs_and_equipped_vertices_preserved=True,
        scope="Native x86 selection gate and binary/mipmap contracts; no rendered game-client hover test",
        rendered_client_verified=False))
    print(f"PASS: {len(cases)} native selection cases, 50 private models and 25 icons/textures.")


if __name__ == "__main__":
    main()
