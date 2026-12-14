"""Make Mark of the Illidari a WotLK currency without rewriting other records."""
import argparse
from pathlib import Path
import struct

ITEM_ID = 32897
CURRENCY_ID = 364
CATEGORY_ID = 23  # Existing Burning Crusade category.
BIT_INDEX = 53  # Reserved for Mark of the Illidari; never share with another item.


def records(data, fields):
    if len(data) < 20:
        raise ValueError("Truncated DBC header")
    magic, count, actual_fields, size, strings = struct.unpack_from("<4s4I", data)
    if (magic != b"WDBC" or actual_fields != fields or size != fields * 4
            or len(data) != 20 + count * size + strings):
        raise ValueError("Unexpected WotLK DBC layout")
    rows = list(struct.iter_unpack("<" + "I" * fields, data[20:20 + count * size]))
    if len({row[0] for row in rows}) != len(rows):
        raise ValueError("Duplicate DBC record ID")
    return rows, size


def patch_currency(data):
    rows, size = records(data, 4)
    marks = [(index, row) for index, row in enumerate(rows) if row[1] == ITEM_ID]
    if len(marks) > 1:
        raise ValueError("Multiple currency rows for Mark of the Illidari")
    if any(row[3] == BIT_INDEX and row[1] != ITEM_ID for row in rows):
        raise ValueError("Currency bit 53 is already owned by another item")
    replacement = struct.pack("<4I", CURRENCY_ID, ITEM_ID, CATEGORY_ID, BIT_INDEX)
    if marks:
        index, row = marks[0]
        if row[0] != CURRENCY_ID:
            raise ValueError("Mark of the Illidari uses an unexpected currency record ID")
        output = bytearray(data)
        output[20 + index * size:20 + (index + 1) * size] = replacement
        return bytes(output)
    if any(row[0] == CURRENCY_ID for row in rows):
        raise ValueError("Currency record 364 is already owned by another item")
    output = bytearray(data[:20 + len(rows) * size] + replacement + data[20 + len(rows) * size:])
    struct.pack_into("<I", output, 4, len(rows) + 1)
    return bytes(output)


def patch_item(data):
    rows, size = records(data, 8)
    marks = [index for index, row in enumerate(rows) if row[0] == ITEM_ID]
    if len(marks) != 1:
        raise ValueError("Expected exactly one Mark of the Illidari Item.dbc record")
    output = bytearray(data)
    struct.pack_into("<2I", output, 20 + marks[0] * size + 4, 10, 0)
    return bytes(output)


def verify(before, after, table):
    fields, key = (4, CURRENCY_ID) if table == "CurrencyTypes" else (8, ITEM_ID)
    old, size = records(before, fields)
    new, _ = records(after, fields)
    if [row for row in old if row[0] != key] != [row for row in new if row[0] != key]:
        raise ValueError("Unrelated DBC records changed")
    if before[20 + len(old) * size:] != after[20 + len(new) * size:]:
        raise ValueError("DBC string block changed")
    target = next(row for row in new if row[0] == key)
    if table == "CurrencyTypes":
        if target != (CURRENCY_ID, ITEM_ID, CATEGORY_ID, BIT_INDEX):
            raise ValueError("Incorrect currency definition")
        if any(row[3] == BIT_INDEX and row[1] != ITEM_ID for row in new):
            raise ValueError("Currency visibility bit collision")
    elif target[1:3] != (10, 0):
        raise ValueError("Incorrect currency item classification")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", choices=("CurrencyTypes", "Item"))
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    before = args.input.read_bytes()
    after = (patch_currency if args.table == "CurrencyTypes" else patch_item)(before)
    verify(before, after, args.table)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(after)
