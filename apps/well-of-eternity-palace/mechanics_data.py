"""Native Mannoroth spells and a spatial-only flip of the private Varo'then blade."""
from pathlib import Path
import itertools
import math
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Mechanics_20261010\Allies")
BLADE = r"Creature\FTAWellOfEternity\VarothenBlade\VarothenBlade.m2"
SKIN = BLADE[:-3] + "00.skin"
IDS = (939147, 939148, 939149, 939150, 939151, 939152, 939153)
BLADE_FIXED = {
    BLADE: "0a244a8b936de18a903131a5820be1a85a7258481711455bc3d2137db1d2c00c",
    SKIN: "af40d94d468951ff2f370bfa47646d65693e22fed74df2b747620079225eb942",
}


def author(name, raw):
    table = common.DBC(name, raw)
    if name == "GameObjectDisplayInfo":
        proof = common.load(ROOT / "Portal/Model.json")
        row = {key: "" if kind == "string" else 0.0 if kind == "float" else 0
               for key, kind, _ in table.fields}
        row.update(ID=939153, ModelName=r"Spells\FTAWell\FelPortal\FelPortal.mdx")
        for side, bound in (("Min", "min"), ("Max", "max")):
            for axis, value in zip("XYZ", proof["geometry"]["model_bounds_" + bound]):
                row["GeoBox" + side + axis] = value
        rows = [row]
    elif name == "SpellRadius":
        rows = [dict(ID=939147, Radius=125.0, RadiusPerLevel=0.0, RadiusMax=125.0)]
        assert table.rows[12]["Radius"] == table.rows[12]["RadiusMax"] == 100.0
        assert table.rows[8]["Radius"] == table.rows[8]["RadiusMax"] == 5.0
    elif name == "SpellVisual":
        rows = [dict(table.rows[976030], ID=939150, InstantAreaKit=939150)]
    elif name == "SpellVisualKit":
        rows = [dict(table.rows[976130], ID=939150, WorldEffect=939150)]
    elif name == "SpellVisualEffectName":
        scale = struct.unpack("<f", struct.pack("<f", 0.10))[0]
        rows = [dict(table.rows[976230], ID=939150, Name="Mannoroth_FelExplosion_10yd",
                     AreaEffectSize=5.0, Scale=scale, MinAllowedScale=scale, MaxAllowedScale=scale)]
    elif name == "Spell":
        # Start from the installed encounter blast, with the requested damage authored in the DBC.
        nova = dict(table.rows[939121], ID=939148, BaseLevel=70, SpellLevel=70,
                    AttributesExB=0x20000000, AttributesExC=0x20000000)
        nova.update({"EffectRadiusIndex[0]": 12, "EffectBasePoints[0]": 4499, "SpellVisualID[0]": 0,
                     "Name_Lang[0]": "Fel Fire Nova",
                     "Description_Lang[0]": "Inflicts $s1 Fire damage to all enemies within $a1 yards."})
        assert nova["EffectBasePoints[0]"] == 4499 and nova["EffectDieSides[0]"] == 1
        wound = {key: "" if kind == "string" else 0.0 if kind == "float" else 0
                 for key, kind, _ in table.fields}
        wound.update(ID=939147, AttributesExB=0x20000000, AttributesExC=0x20000000,
                     CastingTimeIndex=1, BaseLevel=70, SpellLevel=70, DurationIndex=21, RangeIndex=6,
                     CumulativeAura=22, EquippedItemClass=-1, SpellIconID=138, SchoolMask=4,
                     Name_Lang_Mask=16712190, Description_Lang_Mask=16712190, AuraDescription_Lang_Mask=16712190)
        wound.update({"Effect[0]": 6, "EffectDieSides[0]": 1, "EffectBasePoints[0]": -4,
                      "EffectAura[0]": 118, "EffectMiscValue[0]": 127,
                      "Effect[1]": 6, "EffectAura[1]": 226, "EffectAuraPeriod[1]": 1000,
                      "ImplicitTargetA[0]": 15, "ImplicitTargetA[1]": 15,
                      "EffectRadiusIndex[0]": 939147, "EffectRadiusIndex[1]": 939147,
                      "Name_Lang[0]": "Withering Flames",
                      "Description_Lang[0]": "Reduces healing received by $s1%. Stacks up to $u times.",
                      "AuraDescription_Lang[0]": "Healing received reduced by $s1%."})
        for i in range(3):
            wound[f"EffectChainAmplitude[{i}]"] = 1.0
        pierced = dict(wound, ID=939149, Attributes=0x04000000, DurationIndex=3,
                       CumulativeAura=0, SchoolMask=1)
        pierced.update({"EffectAura[0]": 87, "EffectBasePoints[0]": 99, "ImplicitTargetA[0]": 1,
                        "EffectRadiusIndex[0]": 0, "Effect[1]": 0, "EffectAura[1]": 0,
                        "EffectAuraPeriod[1]": 0, "ImplicitTargetA[1]": 0, "EffectRadiusIndex[1]": 0,
                        "Name_Lang[0]": "Pierced Armor",
                        "Description_Lang[0]": "Increases all damage taken by $s1% for $d.",
                        "AuraDescription_Lang[0]": "All damage taken increased by $s1%."})
        rows = [wound, nova, pierced]
        for spell_id, damage in ((939150, 5125), (939151, 6500)):
            blast = dict(nova, ID=spell_id, Targets=64, RangeIndex=13)
            blast.update({"EffectBasePoints[0]": damage - 1, "ImplicitTargetA[0]": 16,
                          "EffectRadiusIndex[0]": 8, "SpellVisualID[0]": 939150,
                          "Name_Lang[0]": "Fel Firestorm",
                          "Description_Lang[0]": "Inflicts $s1 Fire damage to enemies within $a1 yards."})
            rows.append(blast)
        # NPC ranged shoot supplies the native bow animation, ammo projectile and impact timing.
        shot = dict(table.rows[6660], ID=939152, BaseLevel=70, SpellLevel=70, RangeIndex=6, SchoolMask=64)
        shot.update({"EffectBasePoints[0]": 6499, "EffectDieSides[0]": 1,
                     "Name_Lang[0]": "Lunar Shot", "Description_Lang[0]": "Inflicts $s1 Arcane damage."})
        # A harmless explicit-GO channel keeps the native green beam on the real portal object.
        channel = dict(table.rows[40227], ID=939153, Targets=2048, Speed=0.0,
                       InterruptFlags=0, AuraInterruptFlags=0, ChannelInterruptFlags=0)
        channel.update({"Effect[0]": 3, "EffectAura[0]": 0, "ImplicitTargetA[0]": 23,
                        "Name_Lang[0]": "Seal the Nether Portal"})
        rows += [shot, channel]
    else:
        raise ValueError(name)
    for row in rows:
        existing = table.rows.get(row["ID"])
        if name == "Spell" and row["ID"] == 939149 and existing:
            old = dict(row, DurationIndex=18)
            old["EffectBasePoints[0]"] = 19
            assert existing in (old, row), "Pierced Armor changed outside the reviewed tuning"
        else:
            assert existing is None or existing == row, (name, row["ID"], "ID collision")
        if existing != row:
            table.put(row)
    output = table.encode()
    before, after = common.DBC(name, raw), common.DBC(name, output)
    assert all(after.records[i] == r for i, r in before.records.items() if not (name == "Spell" and i == 939149))
    assert after.strings.startswith(before.strings)
    assert all(after.rows[r["ID"]] == r for r in rows)
    return output, rows


def flip_blade(folder, output):
    # A rerun must not flip the already-corrected private model back upside down.
    current = {member: common.digest(folder / member.split("\\")[-1]) for member in BLADE_FIXED}
    if current == BLADE_FIXED:
        return {}
    assert current[BLADE] == "44bc3f834ad16eff1c3cb60721f8cbea5585d57468afc04b7d647c96109fdc32", \
        "Unexpected blade geometry; review before applying a rotation"
    sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualIntelligence")
    from native.inspector import inspect_model, model_summary
    from native_contract import model_contract
    path = folder / "VarothenBlade.m2"
    meta = inspect_model(path)
    assert meta["geometry"]["vertices"] == 181 and len(meta["bones"]) == 8
    assert not any(meta[k] for k in ("particles", "ribbons", "lights", "cameras", "texture_transforms"))
    assert all(not meta["header_arrays"][k]["count"] for k in ("collision_vertices", "collision_normals"))
    assert all(b["parent"] == -1 and b["flags"] == 0 and
               all(not b[k]["sequence_blocks"] for k in ("translation", "rotation", "scale"))
               for b in meta["bones"])
    raw, skin = bytearray(path.read_bytes()), bytearray(path.with_name("VarothenBlade00.skin").read_bytes())
    original, original_skin = bytes(raw), bytes(skin)
    allowed, allowed_skin = set(), set()
    low, high = meta["geometry"]["vertex_bounds_min"], meta["geometry"]["vertex_bounds_max"]
    assert abs(low[2]) < 1e-6 and high[2] > 1.8
    height = high[2]

    def point(v, translate=True):
        x, y, z = v
        return (-x, y, height - z if translate else -z)

    def write(buffer, offsets, at, value):
        assert all(math.isfinite(x) for x in value)
        struct.pack_into("<3f", buffer, at, *value)
        offsets.update(range(at, at + 12))

    def rotate(buffer, offsets, at, translate=True):
        write(buffer, offsets, at, point(struct.unpack_from("<3f", buffer, at), translate))

    def bounds(at):
        lo, hi = struct.unpack_from("<3f", raw, at), struct.unpack_from("<3f", raw, at + 12)
        corners = [point(v) for v in itertools.product(*zip(lo, hi))]
        write(raw, allowed, at, [min(v[i] for v in corners) for i in range(3)])
        write(raw, allowed, at + 12, [max(v[i] for v in corners) for i in range(3)])

    vertices = meta["header_arrays"]["vertices"]
    for i in range(vertices["count"]):
        at = vertices["data_offset"] + i * 48
        rotate(raw, allowed, at)
        rotate(raw, allowed, at + 20, False)
    for bone in meta["bones"]:
        rotate(raw, allowed, bone["offset"] + 76)
    for attachment in meta["attachments"]:
        rotate(raw, allowed, attachment["offset"] + 8)
    for event in meta["events"]:
        rotate(raw, allowed, event["offset"] + 12)
    bounds(160)
    for sequence in meta["sequences"]:
        bounds(sequence["offset"] + 32)
    submeshes = meta["skin"]["evidence"]["submeshes"]
    for i in range(submeshes["count"]):
        at = submeshes["data_offset"] + i * 48
        rotate(skin, allowed_skin, at + 20)
        rotate(skin, allowed_skin, at + 32)
    assert len(raw) == len(original) and len(skin) == len(original_skin)
    assert all(a == b for i, (a, b) in enumerate(zip(raw, original)) if i not in allowed)
    assert all(a == b for i, (a, b) in enumerate(zip(skin, original_skin)) if i not in allowed_skin)
    output.mkdir(parents=True, exist_ok=True)
    after_path = output / path.name
    after_skin = output / "VarothenBlade00.skin"
    after_path.write_bytes(raw)
    after_skin.write_bytes(skin)
    after = inspect_model(after_path)
    contract = model_contract({"path": str(after_path), "skin": str(after_skin)}, authored=False)
    assert contract["passed"] and not after["warnings"]
    assert abs(after["geometry"]["vertex_bounds_min"][2]) < 1e-6
    for key in ("vertices", "triangles", "submeshes", "batches", "model_radius", "collision_radius"):
        assert after["geometry"][key] == meta["geometry"][key]
    proof = dict(before=model_summary(meta), after=model_summary(after), contract=contract,
                 rotation="180 degrees about Y; same floor contact and height",
                 spatial_bytes_only=True, uv_material_alpha_topology_animation_preserved=True)
    common.save(output / "Proof.json", proof)
    return {BLADE: after_path, SKIN: after_skin}


def prepare():
    ROOT.mkdir(parents=True, exist_ok=True)
    dependencies = {}
    with common.Effective(common.CLIENTS["chromiecraft"]) as client:
        for member in (
            r"Item\ObjectComponents\Weapon\bow_1h_430nightelf_c_01.m2",
            r"Item\ObjectComponents\Weapon\bow_1h_430nightelf_c_0100.skin",
            r"Item\ObjectComponents\Weapon\bow_1h_430nightelf_c_01_silver.blp",
        ):
            raw, origin = client.read(member)
            assert raw, member
            path = ROOT / "Dependencies" / member.split("\\")[-1]
            common.publisher.install_bytes(path, raw)
            dependencies[member] = str(path)
    with common.connect() as connection, connection.cursor() as cursor:
        cursor.execute("SELECT * FROM spell_dbc WHERE ID IN (939147,939148,939149,939150,939151,939152,939153)")
        assert not cursor.fetchall(), "New native definitions must not have SQL overrides"
        cursor.execute("SELECT * FROM spell_dbc WHERE ID=977016")
        common.save(ROOT / "Existing_Visual_Override.json", cursor.fetchall())
    tables, assets, protected = [], [], []
    for kind, roots in (("client", common.CLIENTS), ("server", common.SERVERS)):
        for label, root in roots.items():
            effective = common.Effective(root) if kind == "client" else None
            try:
                if effective:
                    effective.__enter__()
                for name in ("Spell", "SpellRadius", "SpellVisual", "SpellVisualKit", "SpellVisualEffectName",
                             "GameObjectDisplayInfo"):
                    member = "DBFilesClient\\" + name + ".dbc"
                    if effective:
                        raw, source = effective.read(member)
                        assert Path(source).name.lower() == "patch-i.mpq"
                        target = root / "Data/Patch-I.mpq"
                    else:
                        target = root / "Data/dbc" / (name + ".dbc")
                        raw = target.read_bytes()
                    result, rows = author(name, raw)
                    path = ROOT / "DBCs" / (name + "_" + common.sha(result) + ".dbc")
                    common.publisher.install_bytes(path, result)
                    tables.append(dict(label=label, kind=kind, name=name, member=member, path=str(path),
                                       target=str(target), before_sha256=common.sha(raw), sha256=common.sha(result),
                                       rows=rows, unrelated_records_exact=True))
                for name in ("CreatureDisplayInfo", "CreatureModelData", "SpellDuration", "SpellIcon"):
                    member = "DBFilesClient\\" + name + ".dbc"
                    path = root / "Data/dbc" / (name + ".dbc")
                    raw = effective.read(member)[0] if effective else path.read_bytes()
                    protected.append(dict(kind=kind, label=label, member=member, path=str(path), sha256=common.sha(raw)))
                if effective:
                    portal = common.load(ROOT / "Portal/Proof.json")
                    assert portal["texture_bytes_and_alpha_exact"] and portal["contract"]["passed"]
                    for member, source_path in dict(portal["assets"], **dependencies).items():
                        try:
                            raw, origin = effective.read(member)
                        except FileNotFoundError:
                            raw = None
                        assert raw is None or common.sha(raw) == common.digest(source_path), member
                        assets.append(dict(label=label, member=member, path=source_path,
                                           target=str(root / "Data/patch-ZB.mpq"), sha256=common.digest(source_path),
                                           before_sha256=common.sha(raw) if raw is not None else None))
                    folder = ROOT / "Blade/Before" / label
                    for member in (BLADE, SKIN):
                        raw, source = effective.read(member)
                        assert Path(source).name.lower() == "patch-zb.mpq"
                        common.publisher.install_bytes(folder / member.split("\\")[-1], raw)
                    payloads = flip_blade(folder, ROOT / "Blade/After" / label)
                    if not payloads:
                        for member, digest in BLADE_FIXED.items():
                            protected.append(dict(kind=kind, label=label, member=member,
                                                  path="", sha256=digest))
                    for member, path in payloads.items():
                        assets.append(dict(label=label, member=member, path=str(path),
                                           target=str(root / "Data/patch-ZB.mpq"), sha256=common.digest(path),
                                           before_sha256=common.digest(folder / path.name)))
            finally:
                if effective:
                    effective.__exit__(None, None, None)
    common.save(ROOT / "Data_Plan.json", dict(tables=tables, assets=assets, protected=protected))
    print("Prepared native spell tuning, ally abilities and portal assets for all six deployments", flush=True)


if __name__ == "__main__":
    prepare()
