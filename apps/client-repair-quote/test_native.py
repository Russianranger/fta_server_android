"""Run the real x86 repair and subclass routines against controlled item data."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

from unicorn import Uc, UC_ARCH_X86, UC_MODE_32, UC_HOOK_CODE
from unicorn.x86_const import (
    UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX,
    UC_X86_REG_EIP, UC_X86_REG_ESP, UC_X86_REG_ESI, UC_X86_REG_EDI, UC_X86_REG_EBP,
)
from patch_client import Image, ENTRY, CAVE, patch

FIXTURE = 0x3000000
STACK = 0x2100000
STOP = FIXTURE + 0xFFF0
PLAYER = FIXTURE + 0x40000
MERCHANT = FIXTURE + 0x44000
COST_PTRS = FIXTURE + 0x10000
COST_ROWS = FIXTURE + 0x12000
ITEM_PTRS = FIXTURE + 0x20000
TEMPLATES = FIXTURE + 0x22000
QUALITY_ROWS = FIXTURE + 0x30000


def rows(path, fmt):
    data = path.read_bytes()
    magic, count, fields, size, strings = struct.unpack_from("<4s4I", data)
    assert magic == b"WDBC" and size == struct.calcsize(fmt) and fields * 4 == size
    assert len(data) == 20 + count * size + strings
    return {r[0]: r for r in struct.iter_unpack(fmt, data[20:20 + count * size])}


class Fixture:
    def __init__(self, data, costs, qualities, items, cached=True, merchant=True):
        image = Image(data)
        self.cpu = Uc(UC_ARCH_X86, UC_MODE_32)
        self.cpu.mem_map(image.base, 0xC00000)
        for size, va, raw_size, raw, flags in image.sections:
            self.cpu.mem_write(image.base + va, data[raw:raw + raw_size])
        self.cpu.mem_map(STACK - 0x10000, 0x20000)
        self.cpu.mem_map(FIXTURE, 0x100000)
        self.costs, self.qualities = costs, qualities
        self.templates, self.inventory, self.quote = {}, {}, []
        self.cached, self.merchant = cached, merchant
        self.put(0xAD372C, min(costs))
        self.put(0xAD3728, max(costs))
        self.put(0xAD373C, COST_PTRS)
        for item_level, row in costs.items():
            address = COST_ROWS + item_level * 128
            self.cpu.mem_write(address, struct.pack("<30I", *row))
            self.put(COST_PTRS + (item_level - min(costs)) * 4, address)
        self.put(MERCHANT + 0xD0, MERCHANT + 0x1000)
        self.put(MERCHANT + 0x1000 + 0x130, 0x1000)
        self.put(0xBFA3E8, 999)
        self.put(0xBFA3EC, 0)
        self.put(0xAD3D5C, 1)
        self.put(0xAD3D58, 100)
        self.put(0xAD3D6C, ITEM_PTRS)
        self.put(0xAD3740 + 8, len(qualities))
        self.put(0xAD3740 + 0x1C, QUALITY_ROWS)
        self.cpu.mem_write(QUALITY_ROWS, b"".join(struct.pack("<If", *row) for row in qualities.values()))
        for index, item in enumerate(items):
            item_id = index + 1
            object_address = FIXTURE + 0x50000 + index * 0x4000
            fields = object_address + 0x1000
            item_fields = object_address + 0x2000
            template = TEMPLATES + index * 0x400
            self.templates[item_id] = template
            self.inventory[(PLAYER + 0x18F0, item.get("position", index))] = object_address
            self.put(object_address + 8, fields)
            self.put(fields + 8, 2)
            self.put(fields + 0xC, item_id)
            self.put(object_address + 0xD4, item_fields)
            self.put(item_fields + 0x3C, 8 if item.get("wrapped") else 0)
            self.put(item_fields + 0xD8, item["current"])
            self.put(item_fields + 0xDC, item["maximum"])
            self.put(template + 4, item["class"])
            self.put(template + 8, item["subclass"])
            self.put(template + 0x14, item["quality"])
            self.put(template + 0x34, item["level"])
            self.put(ITEM_PTRS + (item_id - 1) * 4, template)
        self.cpu.hook_add(UC_HOOK_CODE, self.hook)

    def put(self, address, value):
        self.cpu.mem_write(address, struct.pack("<I", value))

    def get(self, address):
        return struct.unpack("<I", self.cpu.mem_read(address, 4))[0]

    def returned(self, value, cleanup=0):
        sp = self.cpu.reg_read(UC_X86_REG_ESP)
        self.cpu.reg_write(UC_X86_REG_EAX, value)
        self.cpu.reg_write(UC_X86_REG_ESP, sp + 4 + cleanup)
        self.cpu.reg_write(UC_X86_REG_EIP, self.get(sp))

    def hook(self, cpu, address, size, _):
        sp = cpu.reg_read(UC_X86_REG_ESP)
        if address == STOP:
            cpu.emu_stop()
        elif address == 0x67CA30:
            item_id = self.get(sp + 4)
            # These arguments differ between the existing non-querying repair lookup
            # and the detoured category lookup. A known WDB row is returned to both.
            native_repair_lookup = self.get(sp) == 0x70856A
            result = self.templates.get(item_id, 0) if self.cached or native_repair_lookup else 0
            cpu.reg_write(UC_X86_REG_EDX, 0)
            self.returned(result, 20)
        elif address == 0x4D3790:
            cpu.reg_write(UC_X86_REG_EDX, 0)
            self.returned(2)
        elif address == 0x4D4DB0:
            mask = self.get(sp + 12)
            self.returned((MERCHANT if self.merchant else 0) if mask == 8 else PLAYER)
        elif address == 0x754390:
            container = cpu.reg_read(UC_X86_REG_ECX)
            self.returned(self.inventory.get((container, self.get(sp + 4)), 0), 4)
        elif address == 0x84E2A0:
            self.quote.append(struct.unpack("<d", cpu.mem_read(sp + 8, 8))[0])
            self.returned(0)
        elif address == 0x84E280:
            self.quote.append(None)
            self.returned(0)

    def run(self, address, arguments=(), ecx=0, edx=0x11223344):
        self.cpu.reg_write(UC_X86_REG_ESP, STACK)
        self.put(STACK, STOP)
        for i, argument in enumerate(arguments):
            self.put(STACK + 4 + i * 4, argument)
        self.cpu.reg_write(UC_X86_REG_ECX, ecx)
        self.cpu.reg_write(UC_X86_REG_EDX, edx)
        self.cpu.reg_write(UC_X86_REG_EBX, 0x12345678)
        self.cpu.reg_write(UC_X86_REG_ESI, 0x23456789)
        self.cpu.reg_write(UC_X86_REG_EDI, 0x3456789A)
        self.cpu.reg_write(UC_X86_REG_EBP, 0x456789AB)
        self.cpu.emu_start(address, STOP + 1, count=100000)
        for register, expected in ((UC_X86_REG_EBX, 0x12345678), (UC_X86_REG_ESI, 0x23456789),
                                   (UC_X86_REG_EDI, 0x3456789A), (UC_X86_REG_EBP, 0x456789AB)):
            assert self.cpu.reg_read(register) == expected, "Callee-saved register was corrupted"
        assert self.cpu.reg_read(UC_X86_REG_ESP) == STACK + 4, "Unbalanced stack"
        return self.cpu.reg_read(UC_X86_REG_EAX), self.cpu.reg_read(UC_X86_REG_EDX)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", type=Path)
    parser.add_argument("costs", type=Path)
    parser.add_argument("qualities", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    baseline = args.client.read_bytes()
    updated, state = patch(baseline)
    assert state == "patched", "Use an unmodified baseline to reproduce the regression"
    assert patch(updated) == (updated, "already_patched")
    occupied = bytearray(baseline)
    occupied[Image(baseline).offset(CAVE)] = 0
    try:
        patch(bytes(occupied))
    except ValueError:
        pass
    else:
        raise AssertionError("An occupied code cave was accepted")
    costs, qualities = rows(args.costs, "<30I"), rows(args.qualities, "<If")
    checks = []
    for item_class, subclass in ((4, 1), (4, 2), (4, 3), (4, 4), (2, 0), (2, 1),
                                 (2, 4), (2, 5), (2, 6), (2, 7), (2, 8), (2, 10), (2, 15)):
        item = {"class": item_class, "subclass": subclass, "quality": 4,
                "level": 146, "current": 70, "maximum": 100}
        before = Fixture(baseline, costs, qualities, [item])
        before.run(0x585990, [0x1234])
        after = Fixture(updated, costs, qualities, [item])
        after.run(0x585990, [0x1234])
        multiplier = costs[146][1 + (subclass if item_class == 2 else 21 + subclass)]
        # The native quality accessor uses a zero-based row ordinal, not a DBC ID.
        expected = int(30 * multiplier * list(qualities.values())[9][1] + 0.5)
        assert before.quote == [0.0, 1.0], before.quote
        assert after.quote == [float(expected), 1.0], (item, after.quote, expected)
        for cached in (True, False):
            lookup = Fixture(updated, costs, qualities, [item], cached=cached)
            result, preserved = lookup.run(ENTRY, ecx=FIXTURE + 0x50000)
            assert result == subclass and preserved == 0x11223344, (result, preserved)
        checks.append({"class": item_class, "subclass": subclass,
                       "before_quote": before.quote[0], "after_quote": after.quote[0],
                       "cached_and_dbc_fallback_preserve_edx": True})
    for quality in range(6):
        item = {"class": 2, "subclass": 8, "quality": quality, "level": 184,
                "current": 110, "maximum": 120, "position": 23}
        after = Fixture(updated, costs, qualities, [item])
        after.run(0x585990, [0x1234])
        expected = max(1, int(10 * costs[184][9] * list(qualities.values())[quality * 2 + 1][1] + 0.5))
        assert after.quote == [float(expected), 1.0], (item, after.quote, expected)
        checks.append({"case": "backpack_item", "quality": quality, "quote": after.quote[0]})
    for label, changes in (("undamaged", {"current": 100}), ("wrapped", {"wrapped": True}),
                           ("no_durability", {"maximum": 0, "current": 0}),
                           ("unsupported_level", {"level": 500}), ("not_at_merchant", {})):
        item = {"class": 4, "subclass": 4, "quality": 4, "level": 146,
                "current": 70, "maximum": 100, **changes}
        after = Fixture(updated, costs, qualities, [item], merchant=label != "not_at_merchant")
        after.run(0x585990, [0x1234])
        assert after.quote[0] == 0, (label, after.quote)
        checks.append({"case": label, "quote": after.quote})
    report = {"proof": "native_x86_emulation", "gameplay_verified": False,
              "baseline_sha256": hashlib.sha256(baseline).hexdigest(),
              "patched_sha256": hashlib.sha256(updated).hexdigest(), "checks": checks,
              "idempotence_and_unknown_code_rejection": True}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
