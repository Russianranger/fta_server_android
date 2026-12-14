"""Convert the selected export into an isolated native 3.3.5 asset namespace."""
import hashlib
import json
from pathlib import Path
import struct

from common import EXPORT, PREFIX, ROOT, WMO_MEMBER, save
from wotlkconv.blp.convert import convert_blp
from wotlkconv.listfile import Listfile
from wotlkconv.m2 import convert_m2
from wotlkconv.options import Options, UnresolvedPolicy
from wotlkconv.resolve import AssetSource
from wotlkconv.wmo.convert import convert_wmo_root
from wotlkconv.wmo.group import parse_group
from wotlkconv.wmo.root import parse_root


def native_liquid(data):
    """Map this export's modern water to Wrath's existing Water record."""
    group = parse_group(data)
    liquid = struct.unpack_from("<I", group.header, 52)[0]
    if liquid != 1290:
        return data
    grid = next(bytes(c.data) for c in group.subchunks if c.name == "MLIQ")
    vx, vy, tx, ty = struct.unpack_from("<4I", grid)
    tiles = grid[30 + vx * vy * 8:]
    assert len(tiles) == tx * ty and all((flag & 15) in (0, 15) for flag in tiles)
    # MOHD's 0x4 flag selects direct LiquidType IDs. 1290 does not exist in 12340;
    # SI2::HandleWaterSounds dereferences its missing record at 0x004D2494.
    result = bytearray(data)
    struct.pack_into("<I", result, 20 + 52, 1)
    return bytes(result)


def native_batches(source, converted, material_count):
    """Restore modern wide batch material IDs before their bounding words are reused."""
    original = parse_group(source).by_name("MOBA")[0].data
    output = bytearray(converted)
    at = 20 + 68
    while at < len(output):
        tag, size = struct.unpack_from("<4sI", output, at)
        if tag == b"ABOM":
            assert size == len(original) and size % 24 == 0
            for offset in range(0, size, 24):
                flags = original[offset + 22]
                material = struct.unpack_from("<H", original, offset + 10)[0] if flags & 2 else original[offset + 23]
                assert material < min(material_count, 256), material
                # The modern 0x2 flag moves the material ID to bounding-box word 5.
                # Wrath reads the byte at 23; retaining zero paints the hall with material 0.
                output[at + 8 + offset + 22] = flags & ~2
                output[at + 8 + offset + 23] = material
            return bytes(output)
        at += 8 + size
    raise ValueError("Converted group has no MOBA render batches")


def prepare():
    mapping, files = {}, {}
    for manifest in sorted(EXPORT.rglob("*.manifest.json")):
        meta = json.loads(manifest.read_text())
        main = manifest.with_name(manifest.name.replace(".manifest.json", ".wmo"))
        if not main.is_file():
            main = manifest.with_name(manifest.name.replace(".manifest.json", ".m2"))
        assert main.is_file(), manifest
        mapping[meta["fileDataID"]] = main.relative_to(EXPORT).as_posix()
        files[meta["fileDataID"]] = main
        for kind in ("textures", "skins", "lodSkins", "animations", "skeletons"):
            for row in meta.get(kind, []):
                path = (manifest.parent / row["file"].replace("\\", "/")).resolve()
                if not path.is_file():
                    matches = list(EXPORT.rglob(Path(row["file"].replace("\\", "/")).name))
                    assert len(matches) == 1, (manifest, row)
                    path = matches[0].resolve()
                assert EXPORT in path.parents and path.is_file(), path
                mapping[row["fileDataID"]] = path.relative_to(EXPORT).as_posix()
                files[row["fileDataID"]] = path
    for file_id, path in files.items():
        if path.suffix.lower() == ".m2":
            member = Path(mapping[file_id])
            mapping[file_id] = str(member.with_name("FtaTh_" + member.name)).replace("\\", "/")
    for row in json.loads((ROOT / "Reports/Recovered_Groups.json").read_text()):
        files[row["file_id"]] = Path(row["path"])
    # MODI retains unused names as well as the 31 models actually placed by MODD.
    # Resolve those names without adding unused door/brazier assets to the dungeon.
    root = parse_root((EXPORT / mapping[7732775]).read_bytes())
    ids = struct.unpack("<" + "I" * (len(root.payload("MODI")) // 4), root.payload("MODI"))
    missing = set(ids) - mapping.keys()
    cache_listfile = Path(r"C:\Users\Randall\AppData\Local\wow.export\User Data\Default\casc"
                         r"\listfile\listfile.txt")
    with cache_listfile.open(encoding="utf-8") as stream:
        for line in stream:
            key, _, member = line.strip().partition(";")
            if key.isdecimal() and int(key) in missing:
                mapping[int(key)] = member
    assert missing.issubset(mapping)
    listfile = Listfile("Selected wow.export manifests")
    listfile.update(f"{i};{p}" for i, p in mapping.items())

    class SelectedSource(AssetSource):
        def by_file_id(self, file_id, extension=""):
            if file_id in files:
                return files[file_id].read_bytes()
            return super().by_file_id(file_id, extension)

    source = SelectedSource(listfile, [EXPORT, ROOT / "Recovered"])
    options = Options(unresolved=UnresolvedPolicy.FAIL, path_prefix=PREFIX.rstrip("/"),
                      max_texture_size=0)
    payload, reports, measurements = ROOT / "Payload/Assets", [], []

    def put(member, raw):
        assert raw, member
        target = payload / member.replace("\\", "/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)

    wmo = EXPORT / mapping[7732775]
    raw, result, groups = convert_wmo_root(wmo.read_bytes(), str(wmo), options,
                                          listfile, source, output_stem="HallOfThanes")
    reports.append(result.as_dict())
    save(ROOT / "Reports/WMO_Conversion.json", reports + [g.result.as_dict() for g in groups])
    assert result.ok and len(groups) == 20 and all(g.result.ok and g.data for g in groups), reports
    put(WMO_MEMBER, raw)
    native_root = parse_root(raw)
    source_groups = struct.unpack("<20I", root.payload("GFID"))
    for i, group in enumerate(groups):
        member = str(Path(WMO_MEMBER).parent / group.filename)
        data = native_batches(source.by_file_id(source_groups[i]), group.data,
                              len(native_root.payload("MOMT")) // 64)
        put(member, native_liquid(data))
        reports.append(group.result.as_dict())
        parsed = parse_group(group.data, member)
        names = native_root.payload("MOGN")
        name_at = struct.unpack_from("<I", parsed.header, 0)[0]
        measurements.append(dict(index=i, name=names[name_at:].split(b"\0", 1)[0].decode(),
                                 group_id=struct.unpack_from("<I", parsed.header, 56)[0],
                                 bounds_native=list(struct.unpack_from("<6f", parsed.header, 12))))
    for file_id, path in sorted(files.items()):
        if path.suffix.lower() not in (".m2", ".blp"):
            continue
        member = PREFIX + mapping[file_id]
        if path.suffix.lower() == ".m2":
            raw, result, companions = convert_m2(path.read_bytes(), str(path), options, listfile, source,
                                                output_stem="FtaTh_" + path.stem)
            assert result.ok, result.as_dict()
            put(member, raw)
            for companion in companions:
                assert companion.result.ok and companion.data, companion.result.as_dict()
                put(str(Path(member).parent / companion.filename), companion.data)
                reports.append(companion.result.as_dict())
        else:
            raw, result = convert_blp(path.read_bytes(), str(path), options)
        assert result.ok and raw, result.as_dict()
        put(member, raw)
        reports.append(result.as_dict())
    save(ROOT / "Reports/Conversion.json", reports)
    save(ROOT / "Reports/Groups.json", measurements)
    save(ROOT / "Reports/Asset_Manifest.json", [dict(member=p.relative_to(payload).as_posix(),
         sha256=hashlib.sha256(p.read_bytes()).hexdigest(), bytes=p.stat().st_size)
         for p in sorted(payload.rglob("*")) if p.is_file()])
    print("Converted", len(reports), "assets; groups:", json.dumps(measurements), flush=True)


if __name__ == "__main__":
    prepare()
