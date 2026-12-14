"""Narrow follow-up for raid presentation, garrison initialization and item budgets."""
from pathlib import Path
import json
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Raid_Presentation_Repair_20261011")
PRIOR = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_T6_20261010")
IDS = (939211, 939345, 939343, 939202, 901101, 901107, 902143, 939344, 564201)
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261011030000_dark_portal_garrison_health_zz_custom.sql"


def body(raw):
    return raw[8:8 + struct.unpack_from("<I", raw, 4)[0]] if raw[:4] == b"MD21" else raw


def array(raw, at, fmt):
    n, offset = struct.unpack_from("<II", raw, at)
    size = struct.calcsize("<" + fmt)
    assert n < 1000000 and offset + n * size <= len(raw), (at, n, offset, size, len(raw))
    return offset, [struct.unpack_from("<" + fmt, raw, offset + j * size) for j in range(n)]


def emitters(raw):
    b = body(raw)
    version = struct.unpack_from("<I", b, 4)[0]
    stride = 492 if version > 271 or struct.unpack_from("<I", b, 16)[0] & 0x200 else 476
    n, start = struct.unpack_from("<II", b, 296)
    assert start + n * stride <= len(b)
    result = []
    for index in range(n):
        at = start + index * stride
        flags = struct.unpack_from("<I", b, at + 4)[0]
        texture = struct.unpack_from("<H", b, at + 22)[0]
        r = dict(index=index, offset=at, flags=flags, position=struct.unpack_from("<3f", b, at + 8),
                 bone=struct.unpack_from("<H", b, at + 20)[0], packed_texture=texture,
                 texture=texture & 31 if flags & 0x10010000 else texture,
                 blend=b[at + 40], color_index=struct.unpack_from("<H", b, at + 42)[0],
                 particle_type=b[at + 44], head_tail=b[at + 45], tiles=struct.unpack_from("<HH", b, at + 48))
        for key, relative, fmt in (("color", 260, "3f"), ("alpha", 276, "h"), ("scale", 292, "2f"),
                                   ("head", 316, "H"), ("tail", 332, "H")):
            time_offset, times = array(b, at + relative, "H")
            offset, values = array(b, at + relative + 8, fmt)
            r[key] = dict(offset=offset, values=values, time_offset=time_offset, times=times)
        result.append(r)
    return result


def audit_models():
    assert not (ROOT / "Audit/Models.json").exists(), "Preserve the captured baseline"
    with common.connect() as con, con.cursor() as cur:
        cur.execute("SELECT * FROM item_template WHERE entry IN (" + ",".join(map(str, IDS)) + ")")
        items = list(cur.fetchall())
    models = []
    with common.Effective(common.CLIENTS["chromiecraft"]) as effective:
        displays = common.DBC("ItemDisplayInfo", effective.read(r"DBFilesClient\ItemDisplayInfo.dbc")[0])
        colors = common.DBC("ParticleColor", effective.read(r"DBFilesClient\ParticleColor.dbc")[0])
        for item in items:
            row = displays.rows[item["displayid"]]
            folder = "Shield" if item["InventoryType"] == 14 else "Weapon"
            member = "Item\\ObjectComponents\\" + folder + "\\" + row["ModelName[0]"].rsplit(".", 1)[0] + ".m2"
            raw, source = effective.read(member)
            assert raw
            path = ROOT / "Audit/assets" / member.replace("\\", "/")
            common.publisher.install_bytes(path, raw)
            b = body(raw)
            _, slots = array(b, 80, "4I")
            textures = []
            for index, (kind, flags, n, offset) in enumerate(slots):
                name = b[offset:offset + n].rstrip(b"\0").decode() if n else ""
                texture_path = None
                if name:
                    tex, _ = effective.read(name)
                    if tex:
                        texture_path = ROOT / "Audit/assets" / name.replace("\\", "/")
                        common.publisher.install_bytes(texture_path, tex)
                textures.append(dict(index=index, type=kind, flags=flags, name=name,
                                     path=str(texture_path) if texture_path else None))
            skins = []
            for index in range(struct.unpack_from("<I", b, 68)[0]):
                name = member[:-3] + f"{index:02d}.skin"
                skin, _ = effective.read(name)
                target = ROOT / "Audit/assets" / name.replace("\\", "/")
                common.publisher.install_bytes(target, skin)
                skins.append(dict(member=name, path=str(target), sha256=common.sha(skin)))
            model = dict(item=item, display=row, particle_color=colors.rows.get(row["ParticleColorID"]),
                         member=member, path=str(path), source=source, version=struct.unpack_from("<I", b, 4)[0],
                         particles=emitters(raw), textures=textures, skins=skins, sha256=common.sha(raw))
            models.append(model)
    common.save(ROOT / "Audit/Models.json", models)
    summarize_models()


def summarize_models():
    for m in common.load(ROOT / "Audit/Models.json"):
        print(m["item"]["entry"], m["item"]["name"], m["version"], "DBC", m["particle_color"])
        for p in m["particles"]:
            print(p["index"], "pos", p["position"], "blend", p["blend"], "flags", hex(p["flags"]),
                  "texture", p["texture"], m["textures"][p["texture"]]["name"], "colorIndex", p["color_index"],
                  "color", p["color"]["values"], "alpha", p["alpha"]["values"], "scale", p["scale"]["values"])


if __name__ == "__main__":
    globals()[sys.argv[1]]()
