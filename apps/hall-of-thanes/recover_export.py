"""Recover the export's missing WMO groups from wow.export's verified local cache."""
import bisect
import hashlib
import json
from pathlib import Path
import struct

from common import EXPORT, ROOT, save
from wotlkconv.casc.blte import decode
from wotlkconv.casc.root import RootTable

CACHE = Path(r"C:\Users\Randall\AppData\Local\wow.export\User Data\Default\casc")


def recover():
    raw = (EXPORT / "world/wmo/autogen-names/unknown/20708.wmo").read_bytes()
    offset, ids = 0, []
    while offset < len(raw):
        tag, size = struct.unpack_from("<4sI", raw, offset)
        if tag == b"DIFG":
            ids = list(struct.unpack_from("<" + "I" * (size // 4), raw, offset + 8))
        offset += size + 8
    assert len(ids) == 20
    wanted = set(ids) | {7732775}
    integrity = json.loads((CACHE / "cacheintegrity").read_text())
    builds = sorted((CACHE / "builds").iterdir(),
                    key=lambda p: json.loads((p / "manifest.json").read_text())["lastAccess"], reverse=True)
    for build in builds:
        print("Inspecting cached build", build.name, flush=True)
        root = RootTable.parse(decode((build / "root").read_bytes()))
        if not wanted.issubset(root.file_ids()):
            continue
        keys = {i: root.ckey_for(i) for i in wanted}
        del root
        data = decode((build / "encoding").read_bytes())
        version, ck, ek, page_kib, _, count, _, _, espec = struct.unpack_from(">BBBHHIIBI", data, 2)
        assert data[:2] == b"EN" and version == 1 and ck == ek == 16
        index_at = 22 + espec
        first_keys = [data[index_at + n * 32:index_at + n * 32 + 16] for n in range(count)]
        pages_at, page_size = index_at + count * 32, page_kib * 1024
        output, receipt = ROOT / "Recovered", []
        output.mkdir(parents=True, exist_ok=True)
        for file_id, ckey in keys.items():
            page = bisect.bisect_right(first_keys, ckey) - 1
            at, end = pages_at + page * page_size, pages_at + (page + 1) * page_size
            ekey = None
            while at + 22 <= end and data[at]:
                n = data[at]
                if data[at + 6:at + 22] == ckey:
                    ekey = data[at + 22:at + 38].hex()
                    break
                at += 22 + n * 16
            assert ekey, file_id
            source = CACHE / "data" / ekey
            encoded = source.read_bytes()
            assert hashlib.sha1(encoded).hexdigest() == integrity[str(source)], file_id
            decoded = decode(encoded)
            assert hashlib.md5(decoded).digest() == ckey, file_id
            if file_id == 7732775:
                assert decoded == raw, "Cached root must match the user's export exactly"
                continue
            target = output / f"{file_id}.wmo"
            if target.exists():
                assert target.read_bytes() == decoded
            else:
                target.write_bytes(decoded)
            receipt.append(dict(file_id=file_id, source=str(source), build=build.name,
                                ckey=ckey.hex(), sha256=hashlib.sha256(decoded).hexdigest(),
                                bytes=len(decoded), path=str(target)))
        assert len(receipt) == 20
        save(ROOT / "Reports/Recovered_Groups.json", receipt)
        print("Recovered and verified all 20 groups", flush=True)
        return
    raise RuntimeError("No cached build matches every referenced Hall of Thanes file")


if __name__ == "__main__":
    recover()
