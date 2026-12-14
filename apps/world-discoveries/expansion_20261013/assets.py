"""Copy each prop and all of its dependencies into a private, collision-checked namespace."""
from pathlib import Path
import math
import re
import shutil
import struct

from support import CLIENTS, DBC, Effective, EXPORT, FIRST_DISPLAY, FIRST_FDID, PREFIX, ROOT, load, save, sha


def chunks(raw):
    cursor = 0
    while cursor < len(raw):
        tag, count = struct.unpack_from("<4sI", raw, cursor)
        assert cursor + 8 + count <= len(raw), "Truncated M2 chunk"
        yield tag, cursor + 8, count
        cursor += 8 + count
    assert cursor == len(raw)


def inspect_blp(raw):
    assert raw[:4] == b"BLP2", "Use a native BLP2 texture"
    width, height = struct.unpack_from("<II", raw, 12)
    assert width and height and not width & (width - 1) and not height & (height - 1)
    offsets = struct.unpack_from("<16I", raw, 20)
    lengths = struct.unpack_from("<16I", raw, 84)
    assert all((not offset and not length) or (offset >= 148 and offset + length <= len(raw))
               for offset, length in zip(offsets, lengths))
    return dict(width=width, height=height, mipmaps=sum(bool(v) for v in offsets), alpha_depth=raw[9])


def prepare(objects, donors):
    names = load(ROOT / "client_model_names.json")
    by_leaf = {}
    for name in names:
        by_leaf.setdefault(name.replace("\\", "/").split("/")[-1].casefold(), {})[name.casefold()] = name
    exports = {p.stem: p for p in EXPORT.glob("world/**/*.m2")}
    csv = CLIENTS["chromiecraft"] / "Utils/WarcraftXL/FileDataID.csv"
    file_paths = {int(a): b for a, b in (line.split(";", 1) for line in
                  csv.read_text(encoding="utf-8-sig").splitlines() if ";" in line) if a.isdigit()}
    assets, registry, textures = [], {}, []

    def write(member, raw):
        path = ROOT / "Payload/Client" / member
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            assert path.read_bytes() == raw, (member, "Prepared asset changed")
        else:
            path.write_bytes(raw)
        if member not in registry:
            registry[member] = FIRST_FDID + len(registry)
        return path

    def resolve(leaf):
        key = leaf.replace("\\", "/").split("/")[-1].casefold()
        if key.endswith(".mdx"):
            key = key[:-4] + ".m2"
        candidates = list(by_leaf.get(key, {}).values())
        if len(candidates) > 1 and "/" in leaf.replace("\\", "/"):
            normalized = leaf.replace("\\", "/").casefold()
            candidates = [v for v in candidates if normalized in v.replace("\\", "/").casefold()]
        assert len(candidates) == 1, (leaf, "Ambiguous or missing source model", candidates)
        return candidates[0]

    with Effective(CLIENTS["chromiecraft"]) as client:
        display_raw, _ = client.read(r"DBFilesClient\ItemDisplayInfo.dbc")
        displays = DBC("ItemDisplayInfo", display_raw)
        for index, obj in enumerate(objects):
            kind, selector = obj["asset"]
            stem = obj.get("asset_key") or "WD20X_" + re.sub(r"[^a-z0-9]+", "_", obj["name"].lower()).strip("_")
            member = PREFIX + stem + ".m2"
            texture_variation = None
            if kind == "export":
                source = exports[selector]
                raw = source.read_bytes()
                manifest = load(source.with_suffix(".manifest.json"))
                origin = str(source)
            else:
                if kind == "native":
                    source_member = resolve(selector)
                elif kind in ("necklace", "ring"):
                    source_member = resolve(f"JewelCraft_{kind.title()}{selector:02}.m2")
                else:
                    donor = donors[obj["reward"]["donor"]]
                    display = displays.rows[donor["displayid"]]
                    model = display["ModelName[0]"]
                    if donor["InventoryType"] == 1:
                        base = model[:-4] + "_HuM.m2"
                        source_member = resolve(base)
                    else:
                        source_member = resolve(model)
                    texture_variation = display["ModelTexture[0]"]
                raw, archive = client.read(source_member)
                assert raw, source_member
                origin = archive + " :: " + source_member
                source = Path(source_member.replace("\\", "/"))
                manifest = None

            baseline = ROOT / "Original/Assets" / stem
            baseline.mkdir(parents=True, exist_ok=True)
            (baseline / "source.m2").write_bytes(raw)
            modern = raw[:4] == b"MD21"
            base = 8 if modern else 0
            assert raw[base:base + 4] == b"MD20"
            version = struct.unpack_from("<I", raw, base + 4)[0]
            assert version in (264, 272, 273, 274), (obj["name"], version)
            count, offset = struct.unpack_from("<II", raw, base + 60)
            vertices = [struct.unpack_from("<3f4B4B3f2f2f", raw, base + offset + i * 48) for i in range(count)]
            assert vertices and all(math.isfinite(v) for row in vertices for v in (*row[:3], *row[11:]))
            low = [min(row[i] for row in vertices) for i in range(3)]
            high = [max(row[i] for row in vertices) for i in range(3)]
            extent = max(b - a for a, b in zip(low, high))
            assert extent > 0
            texture_count, texture_offset = struct.unpack_from("<II", raw, base + 80)
            inner_size = struct.unpack_from("<I", raw, 4)[0] if modern else len(raw)
            data = bytearray(raw[base:base + inner_size])
            skin_paths, texture_paths, texture_ids, changed, skin_map = [], [], [], set(), {}

            def texture(raw_texture, texture_index, original_name):
                proof = inspect_blp(raw_texture)
                name = PREFIX + stem + f"_texture{texture_index:02}.blp"
                path = write(name, raw_texture)
                texture_ids.append(registry[name])
                texture_paths.append(str(path))
                (baseline / f"texture{texture_index:02}.blp").write_bytes(raw_texture)
                textures.append(dict(member=name, source=original_name, sha256=sha(raw_texture),
                                     painted_pixels_and_alpha_exact=True, **proof))

            if modern and manifest is not None:
                assert texture_count == len(manifest["textures"])
                for group in ("skins", "lodSkins"):
                    for i, skin in enumerate(manifest.get(group, [])):
                        suffix = f"{i:02}" if group == "skins" else f"_lod{i + 1:02}"
                        name = PREFIX + stem + suffix + ".skin"
                        body = (source.parent / skin["file"]).read_bytes()
                        skin_paths.append(str(write(name, body)))
                        skin_map[skin["fileDataID"]] = registry[name]
                        (baseline / (suffix + ".skin")).write_bytes(body)
                for i, value in enumerate(manifest["textures"]):
                    p = source.parent / value["file"]
                    texture(p.read_bytes(), i, str(p))
            else:
                if modern:
                    sfid = next((raw[start:start + length] for tag, start, length in chunks(raw)
                                 if tag == b"SFID"), None)
                    assert sfid and len(sfid) % 4 == 0
                    skin_ids = list(struct.unpack("<" + "I" * (len(sfid) // 4), sfid))
                    source_skins = [(identity, file_paths[identity]) for identity in skin_ids if identity]
                else:
                    views = struct.unpack_from("<I", data, 68)[0]
                    source_skins = [(None, source_member[:-3] + f"{i:02}.skin") for i in range(views)]
                for i, (identity, name) in enumerate(source_skins):
                    body, archive = client.read(name)
                    assert body, (obj["name"], name)
                    destination = PREFIX + stem + f"{i:02}.skin"
                    skin_paths.append(str(write(destination, body)))
                    if identity:
                        skin_map[identity] = registry[destination]
                    (baseline / f"{i:02}.skin").write_bytes(body)
                for i in range(texture_count):
                    position = texture_offset + i * 16
                    replaceable, flags, length, start = struct.unpack_from("<4I", data, position)
                    if replaceable:
                        assert texture_variation, (obj["name"], "Unresolved replaceable texture", replaceable)
                        candidate = str(source.parent / (texture_variation + ".blp")).replace("/", "\\")
                    else:
                        assert length and start + length <= len(data)
                        candidate = bytes(data[start:start + length]).split(b"\0")[0].decode("utf-8")
                        if "\\" not in candidate and "/" not in candidate:
                            candidate = str(source.parent / candidate).replace("/", "\\")
                        if not candidate.lower().endswith(".blp"):
                            candidate += ".blp"
                    body, archive = client.read(candidate)
                    assert body, (obj["name"], candidate)
                    texture(body, i, str(archive) + " :: " + candidate)

            # Pin every texture to a private path, including replaceable equipment textures.
            for i in range(texture_count):
                position = texture_offset + i * 16
                flags = struct.unpack_from("<I", data, position + 4)[0]
                name = (PREFIX + stem + f"_texture{i:02}.blp").replace("/", "\\").encode() + b"\0"
                while len(data) % 4:
                    data.append(0)
                new_offset = len(data)
                data.extend(name)
                struct.pack_into("<4I", data, position, 0, flags, len(name), new_offset)
                changed.update(range(position, position + 16))

            translation = [0.0, 0.0, 0.0]
            if kind in ("item", "necklace", "ring"):
                # Equipped models use a hand/head pivot. Give the private scenery copy a ground-level pivot.
                translation = [-(low[0] + high[0]) / 2, -(low[1] + high[1]) / 2, -low[2]]

                def move(position):
                    value = struct.unpack_from("<3f", data, position)
                    struct.pack_into("<3f", data, position, *(v + d for v, d in zip(value, translation)))
                    changed.update(range(position, position + 12))

                for i in range(count):
                    move(offset + i * 48)
                for position in (160, 172, 188, 200):
                    move(position)
                collision_count, collision_offset = struct.unpack_from("<II", data, 224)
                for i in range(collision_count):
                    move(collision_offset + i * 12)
                bone_count, bone_offset = struct.unpack_from("<II", data, 44)
                assert bone_offset + bone_count * 88 <= inner_size
                for i in range(bone_count):
                    move(bone_offset + i * 88 + 76)
                low = [v + d for v, d in zip(low, translation)]
                high = [v + d for v, d in zip(high, translation)]
                radius = max(math.sqrt(sum((v[i] + translation[i]) ** 2 for i in range(3))) for v in vertices)
                for position in (184, 212):
                    struct.pack_into("<f", data, position, radius)
                    changed.update(range(position, position + 4))
            actual_changed = {i for i, (a, b) in enumerate(zip(raw[base:base + inner_size], data)) if a != b}
            assert actual_changed <= changed
            assert all(data[offset + i * 48 + 12:offset + (i + 1) * 48] == raw[
                       base + offset + i * 48 + 12:base + offset + (i + 1) * 48] for i in range(count)), \
                "Bone weights, normals and UVs changed"
            if modern:
                converted = bytearray()
                for tag, start, length in chunks(raw):
                    assert tag not in (b"AFID", b"SKID"), (obj["name"], "Unresolved external animation or skeleton")
                    chunk = bytearray(raw[start:start + length])
                    if tag == b"MD21":
                        chunk = data
                    elif tag in (b"SFID", b"TXID"):
                        assert length % 4 == 0
                        for position in range(0, length, 4):
                            previous = struct.unpack_from("<I", chunk, position)[0]
                            value = texture_ids[position // 4] if tag == b"TXID" else (
                                skin_map[previous] if previous else 0)
                            struct.pack_into("<I", chunk, position, value)
                    converted.extend(struct.pack("<4sI", tag, len(chunk)))
                    converted.extend(chunk)
                data = converted
            for skin_path in skin_paths:
                skin = Path(skin_path).read_bytes()
                assert skin[:4] == b"SKIN"
                ni, oi, nt, ot = struct.unpack_from("<4I", skin, 4)
                indices = struct.unpack_from("<" + "H" * ni, skin, oi)
                triangles = struct.unpack_from("<" + "H" * nt, skin, ot)
                assert ni and nt and nt % 3 == 0 and max(indices) < count and max(triangles) < ni
            model_path = write(member, bytes(data))
            obj.update(member=member, display=FIRST_DISPLAY + index,
                       scale=round(obj["extent"] / extent, 8), bounds=[low, high])
            assets.append(dict(entry=obj["entry"], key=stem, model=str(model_path), source=origin,
                               skins=skin_paths, textures=texture_paths, scale=obj["scale"], bounds=[low, high],
                               vertices=count, source_version=version, sha256=sha(bytes(data)),
                               uv_normals_weights_animations_materials_exact=True,
                               geometry_translation=translation, no_topology_changes=True))

    expected_paths = {k.replace("/", "\\").casefold() for k in registry}
    for label, client in CLIENTS.items():
        path = client / "Utils/WarcraftXL/FileDataID.csv"
        prior = [line.split(";", 1) for line in path.read_text(encoding="utf-8-sig").splitlines() if ";" in line]
        assert not {str(v) for v in registry.values()} & {v[0] for v in prior}, (label, "FileDataID collision")
        assert not expected_paths & {v[1].replace("/", "\\").casefold() for v in prior}, (label, "Path collision")
    csv = ROOT / "Payload/Client/WorldDiscoveries_Expansion20261013_FileDataID_append.csv"
    csv.write_text("".join(f"{value};{key.replace(chr(47), chr(92))}\n" for key, value in registry.items()),
                   encoding="utf-8")
    save(ROOT / "Reports/Assets.json", dict(models=assets, textures=textures, fdids=registry))
    return assets
