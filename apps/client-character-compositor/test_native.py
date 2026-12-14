"""Execute the real client compositor and embedded x86 helpers in isolated guarded memory."""
import argparse
import json
from pathlib import Path
import struct
import time

import numpy as np
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
    UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP,
)

from patch_client import align, digest, patch

STACK = 0x2100000
DATA = 0x3000000
STOP = DATA + 0x100
RECTS = [(0, 0, 256, 128), (0, 128, 256, 128), (0, 256, 256, 64),
         (256, 0, 256, 128), (256, 128, 256, 64), (256, 192, 256, 128),
         (256, 320, 256, 128), (256, 448, 256, 64), (0, 320, 256, 64), (0, 384, 256, 128)]
REGISTERS = ((UC_X86_REG_EBX, 0x11223344), (UC_X86_REG_ESI, 0x22334455),
             (UC_X86_REG_EDI, 0x33445566), (UC_X86_REG_EBP, 0x44556677))


def synthetic_blp(width, height, alpha):
    header = bytearray(1172)
    struct.pack_into("<4sI4BII", header, 0, b"BLP2", 1, 1, alpha, 0, 1, width, height)
    palette = np.arange(256, dtype=np.uint32)
    colors = np.stack((palette, 255 - palette, (palette * 7) % 256, palette * 0), axis=1).astype("u1")
    header[148:1172] = colors.tobytes()
    data = bytearray(header)
    for mip in range(max(width, height).bit_length()):
        w, h = max(1, width >> mip), max(1, height >> mip)
        yy, xx = np.indices((h, w), dtype=np.uint32)
        indices = ((xx * 3 + yy * 5 + mip * 17) & 255).astype("u1").ravel()
        coverage = ((xx * 11 + yy * 7 + mip * 13) & 255).astype("u1").ravel()
        if alpha == 1:
            alpha_data = np.packbits(coverage >= 128, bitorder="little").tobytes()
        elif alpha == 4:
            values = coverage >> 4
            if len(values) & 1:
                values = np.append(values, np.uint8(0))
            alpha_data = (values[::2] | (values[1::2] << 4)).tobytes()
        elif alpha == 8:
            alpha_data = coverage.tobytes()
        else:
            alpha_data = b""
        part = indices.tobytes() + alpha_data
        struct.pack_into("<I", data, 20 + mip * 4, len(data))
        struct.pack_into("<I", data, 84 + mip * 4, len(part))
        data.extend(part)
    return bytes(data)


def decode(raw, mip=0):
    width, height = struct.unpack_from("<II", raw, 12)
    w, h = max(1, width >> mip), max(1, height >> mip)
    offset = struct.unpack_from("<I", raw, 20 + 4 * mip)[0]
    indices = np.frombuffer(raw, dtype="u1", count=w * h, offset=offset)
    palette = np.frombuffer(raw, dtype="u1", count=1024, offset=148).reshape(256, 4)
    colors = palette[indices, :3].astype(np.uint32).reshape(h, w, 3)
    bits = raw[9]
    count = w * h
    packed = np.frombuffer(raw, dtype="u1", count=(count * bits + 7) // 8, offset=offset + count)
    if bits == 8:
        alpha = packed
    elif bits == 4:
        alpha = ((packed[np.arange(count) >> 1] >> ((np.arange(count) & 1) * 4)) & 15) * 17
    elif bits == 1:
        alpha = np.unpackbits(packed, bitorder="little")[:count] * 255
    else:
        alpha = np.full(count, 255, dtype="u1")
    return colors, alpha.astype(np.uint32).reshape(h, w)


def expected_top(raw, region, kind, background=73, edge=1024):
    x, y, width, height = region
    colors, alpha = decode(raw)
    src_h, src_w = alpha.shape
    if kind == "base":
        factor = edge // src_w
        colors = colors[y // factor:(y + height) // factor, x // factor:(x + width) // factor]
        alpha = alpha[y // factor:(y + height) // factor, x // factor:(x + width) // factor]
    else:
        factor = width // src_w
    source_h, source_w = alpha.shape
    xs, ys = np.arange(width), np.arange(height)
    x0, y0 = xs // factor, ys // factor
    x1, y1 = np.minimum(x0 + 1, source_w - 1), np.minimum(y0 + 1, source_h - 1)
    fx, fy = xs % factor, ys % factor
    result = np.zeros((height, width, 3), dtype=np.uint32)
    coverage = np.zeros((height, width), dtype=np.uint32)
    for sx, sy, wx, wy in ((x0, y0, factor - fx, factor - fy), (x1, y0, fx, factor - fy),
                           (x0, y1, factor - fx, fy), (x1, y1, fx, fy)):
        weight = wy[:, None] * wx[None, :]
        result += colors[sy[:, None], sx[None, :]] * weight[:, :, None].astype(np.uint32)
        coverage += alpha[sy[:, None], sx[None, :]] * weight.astype(np.uint32)
    result //= factor * factor
    coverage //= factor * factor
    if raw[9] == 1 and factor == 1 and kind != "base":
        result = np.where(coverage[:, :, None] != 0, result, background)
        out_alpha = np.where(coverage != 0, 255, background).astype("u1")
        return np.dstack((result.astype("u1"), out_alpha))
    if raw[9] and kind != "base":
        result = (result * coverage[:, :, None] + background * (255 - coverage[:, :, None])) >> 8
    return np.dstack((result.astype("u1"), np.full((height, width), 255, dtype="u1")))


class Fixture:
    def __init__(self, data, level):
        image = pefile.PE(data=data, fast_load=True)
        self.cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        self.cpu.mem_map(0x400000, 0xB00000)
        for section in image.sections:
            self.cpu.mem_write(0x400000 + section.VirtualAddress, section.get_data())
        self.cpu.mem_map(STACK - 0x10000, 0x20000)
        self.cpu.mem_map(DATA, 0x4000000)
        self.next = DATA + 0x1000
        self.guards = []
        self.level, self.edge = level, 1 << level
        self.put(0xB6B5FC, self.edge)
        self.put(0xB6B4F4, level)
        self.rects = [tuple(v * self.edge // 512 for v in rect) for rect in RECTS]
        self.cpu.mem_write(0xB6B928, struct.pack("<40I", *(v for rect in RECTS for v in rect)))
        self.cpu.mem_write(0xB6B888, struct.pack("<40I", *(v for rect in self.rects for v in rect)))
        self.dest = self.alloc(64)
        self.buffers = []
        for mip in range(level + 1):
            side = self.edge >> mip
            pointer = self.alloc(side * side * 4, 73)
            self.buffers.append((pointer, side))
            self.put(self.dest + mip * 4, pointer)

    def alloc(self, size, value=0):
        start = align(self.next, 16)
        pointer = start + 32
        self.cpu.mem_write(start, b"\xcd" * 32 + bytes([value]) * size + b"\xcd" * 32)
        self.next = pointer + size + 32
        assert self.next < DATA + 0x4000000
        self.guards.extend((start, pointer + size))
        return pointer

    def put(self, address, value):
        self.cpu.mem_write(address, struct.pack("<I", value))

    def get(self, address):
        return struct.unpack("<I", self.cpu.mem_read(address, 4))[0]

    def texture(self, raw):
        blob = self.alloc(len(raw))
        self.cpu.mem_write(blob, raw)
        cache = self.alloc(0xC0)
        width, height = struct.unpack_from("<II", raw, 12)
        mips = sum(bool(v) for v in struct.unpack_from("<16I", raw, 20))
        self.cpu.mem_write(cache + 0x1C, struct.pack("<HHBBH", width, height, mips, raw[9], 0))
        self.put(cache + 0xAC, blob)
        return cache

    def run(self, entry, args=(), end=STOP, eax=0):
        self.cpu.reg_write(UC_X86_REG_ESP, STACK)
        self.put(STACK, STOP)
        for index, arg in enumerate(args):
            self.put(STACK + 4 + index * 4, arg)
        for register, value in REGISTERS:
            self.cpu.reg_write(register, value)
        self.cpu.reg_write(UC_X86_REG_EAX, eax)
        self.cpu.emu_start(entry, end, timeout=30000000, count=300000000)
        assert self.cpu.reg_read(UC_X86_REG_EIP) == end, f"Execution did not finish at {end:x}"
        assert self.cpu.reg_read(UC_X86_REG_ESP) == STACK + (4 if end == STOP else 0)
        for register, value in REGISTERS:
            assert self.cpu.reg_read(register) == value, "Callee-saved register changed"
        self.check_guards()
        return self.cpu.reg_read(UC_X86_REG_EAX)

    def check_guards(self):
        for address in self.guards:
            assert self.cpu.mem_read(address, 32) == b"\xcd" * 32, f"Guard changed at {address:x}"

    def compose(self, raw, section, kind="overlay"):
        cache = self.texture(raw)
        self.run(0x4F07D0 if kind == "base" else 0x4F08A0, (section, cache, self.dest))

    def mip(self, mip):
        pointer, edge = self.buffers[mip]
        return np.frombuffer(self.cpu.mem_read(pointer, edge * edge * 4), dtype="u1").reshape(edge, edge, 4)

    def untouched_outside(self, section):
        x, y, w, h = self.rects[section]
        for mip in range(self.level + 1):
            data = self.mip(mip)
            allowed = np.zeros(data.shape[:2], dtype=bool)
            allowed[y:y + h, x:x + w] = True
            assert np.all(data[~allowed] == 73), f"Writes outside section {section}, mip {mip}"
            x, y, w, h = x >> 1, y >> 1, max(1, w >> 1), max(1, h >> 1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("payload", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--textures", type=Path, help="Optional JSON list of actual BLP fixture paths and sections")
    args = parser.parse_args()
    baseline = args.baseline.read_bytes()
    manifest = json.loads((args.payload / "payload.json").read_text())
    updated, receipt = patch(baseline, (args.payload / "payload.bin").read_bytes(), manifest)
    manifest["patched_sha256"] = digest(updated)
    assert patch(updated, (args.payload / "payload.bin").read_bytes(), manifest)[0] == updated
    corrupt = bytearray(baseline)
    corrupt[0x10000] ^= 1
    try:
        patch(corrupt, (args.payload / "payload.bin").read_bytes(), manifest)
    except ValueError:
        pass
    else:
        raise AssertionError("Unknown executable accepted")
    passed = []
    started = time.monotonic()

    def record(label):
        passed.append(label)
        print(f"PASS {label}", flush=True)

    for level in (6, 7, 8, 9, 10):
        fixture = Fixture(updated, level)
        fixture.run(0x4F1B6C, end=0x4F1D8F, eax=level)
        expected = struct.pack("<40I", *(v for rect in fixture.rects for v in rect))
        assert fixture.cpu.mem_read(0xB6B888, 160) == expected
        assert fixture.get(0xB6B5FC) == 1 << level and fixture.get(0xB6B4F4) == level
        record(f"all ten rectangles and atlas size at level {level}")

    for alpha in (0, 1, 4, 8):
        for width in (128, 256, 512):
            raw = synthetic_blp(width, width // 2, alpha)
            old, new = Fixture(baseline, 9), Fixture(updated, 9)
            old.compose(raw, 9)
            new.compose(raw, 9)
            for mip in range(10):
                assert np.array_equal(old.mip(mip), new.mip(mip))
            new.untouched_outside(9)
            record(f"512 mode unchanged: {width}-wide face, alpha {alpha}")

    for alpha in (0, 1, 4, 8):
        for width in (64, 128, 256, 512):
            raw = synthetic_blp(width, width // 2, alpha)
            fixture = Fixture(updated, 10)
            fixture.compose(raw, 9)
            x, y, w, h = fixture.rects[9]
            if width == 512 and alpha in (1, 4):
                # Native packed-alpha direct-copy behavior is deliberately untouched.
                reference = Fixture(baseline, 10)
                reference.compose(raw, 9)
                assert np.array_equal(fixture.mip(0), reference.mip(0)), (alpha, width)
            else:
                expected = expected_top(raw, fixture.rects[9], "overlay")
                assert np.array_equal(fixture.mip(0)[y:y + h, x:x + w], expected), (alpha, width)
            fixture.untouched_outside(9)
            # Lower 512 mip chain is the existing compositor result for sources >=128 wide.
            if width >= 128:
                lower = Fixture(baseline, 9)
                lower.compose(raw, 9)
                for mip in range(1, 11):
                    assert np.array_equal(fixture.mip(mip), lower.mip(mip - 1)), (alpha, width, mip)
            record(f"1024 face: {width}-wide source, alpha {alpha}, complete mip chain")

    for width in (128, 256, 512):
        raw = synthetic_blp(width, width, 8)
        for section in range(10):
            fixture = Fixture(updated, 10)
            fixture.compose(raw, section, "base")
            x, y, w, h = fixture.rects[section]
            assert np.array_equal(fixture.mip(0)[y:y + h, x:x + w],
                                  expected_top(raw, fixture.rects[section], "base")), (width, section)
            fixture.untouched_outside(section)
        record(f"1024 base skin: {width} square, every body section, opaque skin semantics")

    for section in range(10):
        x, y, w, h = RECTS[section]
        raw = synthetic_blp(w // 2, h // 2, 8)
        fixture = Fixture(updated, 10)
        fixture.compose(raw, section)
        dx, dy, dw, dh = fixture.rects[section]
        assert np.array_equal(fixture.mip(0)[dy:dy + dh, dx:dx + dw],
                              expected_top(raw, fixture.rects[section], "overlay")), section
        fixture.untouched_outside(section)
    record("classic armor, underwear, facial hair: all ten section positions and aspect ratios")

    # Execute the actual worker's base/overlay traversal, not a substitute implementation.
    fixture = Fixture(updated, 10)
    base_raw = synthetic_blp(256, 256, 0)
    face_raw = synthetic_blp(512, 256, 8)
    base_cache, face_cache = fixture.texture(base_raw), fixture.texture(face_raw)
    job, buffer = fixture.alloc(0x120), fixture.alloc(8)
    fixture.put(buffer, fixture.dest)
    fixture.put(job + 4, 5)
    fixture.put(job + 8, buffer)
    for section in range(10):
        fixture.put(job + 0xC + section * 4, base_cache)
    fixture.put(job + 0x34, 1)
    fixture.put(job + 0x38, face_cache)
    fixture.cpu.mem_write(job + 0xD8, b"\x09")
    fixture.run(0x4F0EE0, (job,))
    direct = Fixture(updated, 10)
    for section in range(10):
        direct.compose(base_raw, section, "base")
    direct.compose(face_raw, 9)
    for mip in range(11):
        assert np.array_equal(fixture.mip(mip), direct.mip(mip))
    record("native worker job matches direct composition for all mips")

    # Real allocation size and mip-pointer population; only the OS heap allocation is supplied.
    allocation_sizes = []

    def native_heap(cpu, address, size, _):
        sp = cpu.reg_read(UC_X86_REG_ESP)
        amount = fixture.get(sp + 4)
        allocation_sizes.append(amount)
        pointer = fixture.alloc(amount)
        cpu.reg_write(UC_X86_REG_EAX, pointer)
        cpu.reg_write(UC_X86_REG_ESP, sp + 20)
        cpu.reg_write(UC_X86_REG_EIP, fixture.get(sp))

    hook = fixture.cpu.hook_add(UC_HOOK_CODE, native_heap, begin=0x76E540, end=0x76E540)
    for format_id, expected_bytes in ((2, 5592404), (0, 699064)):
        pointers = fixture.run(0x6AB760, (format_id, 1024, 1024, 0, 0))
        mip_pointers = [fixture.get(pointers + mip * 4) for mip in range(11)]
        assert all(b > a for a, b in zip(mip_pointers, mip_pointers[1:]))
        assert allocation_sizes[-1] == expected_bytes + 11 * 4 + 16, allocation_sizes
    fixture.cpu.hook_del(hook)
    record("native 1024 allocation and eleven mip pointers, RGBA8 and DXT1")

    # Exercise both native CPU compression branches with guard bytes around each mip allocation.
    for cpu_features in (0, 0x14):
        compressed = fixture.alloc(64)
        compressed_buffers = []
        for mip in range(11):
            side = max(4, 1024 >> mip)
            pointer = fixture.alloc(side * side // 2, 0xAA)
            fixture.put(compressed + mip * 4, pointer)
            compressed_buffers.append((pointer, side * side // 2))

        def features(cpu, address, size, _):
            sp = cpu.reg_read(UC_X86_REG_ESP)
            cpu.reg_write(UC_X86_REG_EAX, cpu_features)
            cpu.reg_write(UC_X86_REG_ESP, sp + 4)
            cpu.reg_write(UC_X86_REG_EIP, fixture.get(sp))

        hook = fixture.cpu.hook_add(UC_HOOK_CODE, features, begin=0x86BB80, end=0x86BB80)
        fixture.run(0x4E9BA0, (fixture.dest, compressed))
        fixture.cpu.hook_del(hook)
        for pointer, size in compressed_buffers[:10]:
            assert fixture.cpu.mem_read(pointer, size) != bytes([0xAA]) * size
        record(f"native 1024 DXT1 compression, CPU feature mask {cpu_features}, bounds intact")

    if args.textures:
        for item in json.loads(args.textures.read_text()):
            raw = Path(item["path"]).read_bytes()
            fixture = Fixture(updated, 10)
            fixture.compose(raw, item["section"], item["kind"])
            x, y, w, h = fixture.rects[item["section"]]
            assert np.array_equal(fixture.mip(0)[y:y + h, x:x + w],
                                  expected_top(raw, fixture.rects[item["section"]], item["kind"]))
            fixture.untouched_outside(item["section"])
            record("actual asset " + item["name"])

    args.report.write_text(json.dumps({"baseline_sha256": digest(baseline), "patched_sha256": digest(updated),
                                      "passed": passed, "elapsed_seconds": time.monotonic() - started,
                                      "scope": "Native x86 emulation, not rendered gameplay"}, indent=2) + "\n")


if __name__ == "__main__":
    main()
