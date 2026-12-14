"""Native identities for the matching Legionbreaker protection artifact pair."""
import struct

ROWS = ((900961, 2, 4, -1, 1, 155488, 13, 1), (900962, 4, 6, -1, 1, 157903, 14, 4))


def append_items(raw):
    magic, count, fields, stride, strings = struct.unpack_from('<4s4I', raw)
    if magic != b'WDBC' or fields != 8 or stride != 32 or len(raw) != 20 + count * stride + strings:
        raise ValueError('Expected native build-12340 Item.dbc')
    records = raw[20:20 + count * stride]
    tail = raw[20 + count * stride:]
    for row in ROWS:
        wanted = struct.pack('<8i', *row)
        found = [records[at:at + stride] for at in range(0, len(records), stride)
                 if struct.unpack_from('<i', records, at)[0] == row[0]]
        if found:
            if found != [wanted]:
                raise ValueError('Conflicting native item identity: ' + str(row[0]))
        else:
            records += wanted
            count += 1
    result = struct.pack('<4s4I', magic, count, fields, stride, strings) + records + tail
    assert result[20:len(raw) - strings] == raw[20:len(raw) - strings]
    return result
