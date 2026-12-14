"""Append the Dragonslayer's Edge native item identity without changing existing Item.dbc rows."""
import argparse
from pathlib import Path
import struct

ENTRY, DISPLAY = 900960, 158092
ROW = (ENTRY, 2, 1, -1, 1, DISPLAY, 17, 1)


def append_item(raw):
    magic, count, fields, stride, strings = struct.unpack_from('<4s4I', raw)
    if magic != b'WDBC' or fields != 8 or stride != 32 or len(raw) != 20 + count * stride + strings:
        raise ValueError('Expected native build-12340 Item.dbc')
    wanted = struct.pack('<8i', *ROW)
    existing = [raw[at:at + stride] for at in range(20, 20 + count * stride, stride)
                if struct.unpack_from('<i', raw, at)[0] == ENTRY]
    if existing:
        if existing != [wanted]:
            raise ValueError('Item identity 900960 is already owned by a different row')
        return raw
    at = 20 + count * stride
    result = struct.pack('<4s4I', magic, count + 1, fields, stride, strings) + raw[20:at] + wanted + raw[at:]
    assert result[20:at] == raw[20:at] and result[at + stride:] == raw[at:]
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.input.resolve() == args.output.resolve():
        parser.error('Use a separate staged output')
    result = append_item(args.input.read_bytes())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists() and args.output.read_bytes() != result:
        raise FileExistsError(args.output)
    args.output.write_bytes(result)
    assert args.output.read_bytes() == result
    print('PASS: Item 900960, display 158092; existing records and strings unchanged')
