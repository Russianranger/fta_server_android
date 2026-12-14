"""Prepare native Feral spell definitions and the exported Stampeding Roar visual."""
import json
from pathlib import Path
import struct
import subprocess

from feral_common import (ABSORB, ASSETS, DEBUFF, DBC, PRIMAL, READY, REPO, ROAR, ROOT, SERVERS,
                          SWIPES, THRASH, change, clone, digest, save, sha, world)

PREFIX = "Spells\\Custom\\DruidFeral\\"
MODEL = PREFIX + "StampedingRoar.m2"
CONVERTER = (Path(r"G:\Codex_Workspace\DeploymentArtifacts\Lightforged_Warframe_20261012") /
             "Tools/Converter-build/Release/warframe_converter.exe")


def new_spell(dbc, identity, name, values):
    assert identity not in dbc.rows, ("Spell ID collision", identity)
    row = world.blank(dbc)
    row.update(ID=identity, **{"Name_Lang[0]": name, "CastingTimeIndex": 1, "RangeIndex": 1,
        "EquippedItemClass": -1, "SchoolMask": 1, "SpellClassSet": 7, "ProcChance": 100})
    row.update(values)
    dbc.put(row)


def patch(name, raw):
    dbc = DBC(name, raw)
    changed = set()
    if name == "Spell":
        for identity, chance in zip(PRIMAL, (7, 14, 20)):
            change(dbc, identity, {"Effect[2]": 6, "EffectAura[2]": 4, "EffectDieSides[2]": 1,
                "EffectBasePoints[2]": chance - 1, "ImplicitTargetA[2]": 1,
                "ProcTypeMask": 20, "ProcChance": 100,
                "Description_Lang[0]": "Reduces the duration of Fear effects by $s1% and reduces all damage "
                    "taken while stunned by $s2% while in Cat Form. Your melee attacks in Bear or Dire Bear "
                    "Form have a $s3% chance to empower your next Maul, reducing the damage of the target's "
                    "next melee attack against you by 25%."})
        for identity in SWIPES:
            change(dbc, identity, {"Description_Lang[0]": "Swipe nearby enemies, dealing $s1 Physical damage "
                "and causing them to bleed for an additional 35% of the damage dealt over 12 sec. "
                "Subsequent Swipes refresh the duration. Damage increased by attack power."})
        changed.update((*PRIMAL, *SWIPES))
        common = {"Attributes": 0x10, "AttributesEx": 0x400, "AttributesExC": 0x40080,
                  "Effect[0]": 6, "EffectDieSides[0]": 1, "DurationIndex": 9,
                  "EffectChainAmplitude[0]": 1.0, "SpellIconID": 2253}
        new_spell(dbc, READY, "Tooth and Claw", {**common, "ImplicitTargetA[0]": 1, "EffectAura[0]": 4,
            "Description_Lang[0]": "Your next Maul reduces the damage of the target's next melee attack "
                "against you by 25%.",
            "AuraDescription_Lang[0]": "Your next Maul reduces the damage of the target's next melee "
                "attack against you by 25%."})
        new_spell(dbc, DEBUFF, "Tooth and Claw", {**common, "Attributes": 0x04000010, "RangeIndex": 6,
            "ImplicitTargetA[0]": 6, "EffectAura[0]": 4, "ProcTypeMask": 4,
            "EffectBasePoints[0]": 24, "AuraDescription_Lang[0]":
                "Damage of your next melee attack against the Druid reduced by 25%."})
        new_spell(dbc, ABSORB, "Tooth and Claw", {**common, "Attributes": 0x90,
            "AttributesEx": 0x10000400, "RangeIndex": 6, "ImplicitTargetA[0]": 25,
            "EffectAura[0]": 69, "EffectBasePoints[0]": 24, "EffectMiscValue[0]": 127})
        new_spell(dbc, THRASH, "Thrash", {**common, "Attributes": 0x90,
            "AttributesExC": 0x20040080, "AttributesExB": 0x20000000,
            "RangeIndex": 6, "ImplicitTargetA[0]": 6, "EffectAura[0]": 3,
            "EffectMechanic[0]": 15, "EffectAuraPeriod[0]": 3000, "DurationIndex": 29,
            "AuraDescription_Lang[0]": "$s1 Physical damage every $t1 sec."})
        new_spell(dbc, ROAR, "Stampeding Roar", {"Attributes": 0x40010,
            "ShapeshiftMask_Low": 145, "BaseLevel": 10, "SpellLevel": 10,
            "RecoveryTime": 60000, "DurationIndex": 32, "Effect[0]": 6,
            "EffectDieSides[0]": 1, "EffectBasePoints[0]": 59, "ImplicitTargetA[0]": 56,
            "EffectRadiusIndex[0]": 13, "EffectAura[0]": 31, "EffectChainAmplitude[0]": 1.0,
            "SpellVisualID[0]": ROAR, "SpellIconID": 24671,
            "StartRecoveryCategory": 133, "StartRecoveryTime": 1500,
            "Description_Lang[0]": "Let out a wild roar, increasing the movement speed of all party "
                "and raid members within 10 yards by $s1% for $d.",
            "AuraDescription_Lang[0]": "Movement speed increased by $s1%."})
    elif name == "SkillLineAbility":
        clone(dbc, 4969, ROAR, {"Spell": ROAR})
    elif name == "SpellVisual":
        clone(dbc, 3949, ROAR, {"CastKit": ROAR, "ImpactKit": 0})
    elif name == "SpellVisualKit":
        clone(dbc, 3372, ROAR, {"HeadEffect": ROAR, "BaseEffect": 0})
    elif name == "SpellVisualEffectName":
        clone(dbc, 377, ROAR, {"Name": "Stampeding Roar", "FileName": MODEL})
    else:
        raise ValueError(name)
    result = dbc.encode()
    check = DBC(name, result)
    assert all(check.records[i] == before for i, before in dbc.original_records.items() if i not in changed)
    if name == "Spell":
        for identity in SWIPES:
            old = DBC(name, raw).rows[identity]
            assert {k: v for k, v in check.rows[identity].items() if not k.startswith("Description_")} == {
                k: v for k, v in old.items() if not k.startswith("Description_")}
        assert [check.rows[i]["EffectBasePoints[2]"] + 1 for i in PRIMAL] == [7, 14, 20]
        assert check.rows[ROAR]["ManaCost"] == check.rows[ROAR]["ManaCostPct"] == 0
    return result, dict(unrelated_records_byte_exact=True, changed=sorted(changed),
                         added=sorted(check.rows.keys() - dbc.original_records.keys()))


def assets():
    source = Path(r"D:\wowexport\spells")
    manifest = json.loads((source / "druid_stampeding_roar_01.manifest.json").read_text())
    raw = (source / "druid_stampeding_roar_01.m2").read_bytes()
    blocks, at = {}, 0
    while at < len(raw):
        key, count = struct.unpack_from("<4sI", raw, at)
        blocks[key] = raw[at + 8:at + 8 + count]
        at += 8 + count
    assert at == len(raw) and set(blocks) == {b"MD21", b"SFID", b"TXID"}
    data = bytearray(blocks[b"MD21"])
    count, offset = struct.unpack_from("<II", data, 80)
    fdids = struct.unpack("<" + "I" * count, blocks[b"TXID"])
    textures = {v["fileDataID"]: v["file"] for v in manifest["textures"]}
    paths = []
    for index, fdid in enumerate(fdids):
        texture = source / textures[fdid]
        member = PREFIX + "Textures\\" + textures[fdid]
        target = ASSETS / member.replace("\\", "/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(texture.read_bytes())
        name = member.encode() + b"\0"
        data.extend(b"\0" * (-len(data) % 4))
        struct.pack_into("<II", data, offset + index * 16 + 8, len(name), len(data))
        data.extend(name)
        paths.append(dict(source=str(texture), member=member, sha256=digest(target)))
    staged = ROOT / "Prepared/StampedingRoar_Source.m2"
    staged.parent.mkdir(parents=True, exist_ok=True)
    staged.write_bytes(data)
    target = ASSETS / MODEL.replace("\\", "/")
    subprocess.run([str(CONVERTER), str(staged), str(target)], check=True, capture_output=True)
    converted = target.read_bytes()
    assert converted[:8] in (b"MD20\x08\x01\0\0", b"MD20\x08\x01\0\x40")
    particles, particle_offset = struct.unpack_from("<II", converted, 296)
    assert particles == 4
    for index in range(particles):
        assert not struct.unpack_from("<I", converted, particle_offset + 476 * index + 4)[0] & 0x10000000
    for index, skin in enumerate(manifest["skins"]):
        member = PREFIX + f"StampedingRoar{index:02d}.skin"
        output = ASSETS / member.replace("\\", "/")
        output.write_bytes((source / skin["file"]).read_bytes())
        paths.append(dict(source=str(source / skin["file"]), member=member, sha256=digest(output)))
    paths.append(dict(source=str(source / "druid_stampeding_roar_01.m2"), member=MODEL,
                      source_sha256=sha(raw), sha256=digest(target), particles=particles,
                      converter_sha256=digest(CONVERTER)))
    save(ROOT / "Prepared/StampedingRoar_Assets.json", paths)
    print("Prepared the exported roar model, its skin and four unchanged textures.", flush=True)


if __name__ == "__main__":
    assets()
    for name in ("Spell", "SkillLineAbility", "SpellVisual", "SpellVisualKit", "SpellVisualEffectName"):
        raw, proof = patch(name, (SERVERS["dinklepack"] / "Data/dbc" / (name + ".dbc")).read_bytes())
        path = ROOT / "Prepared/Reference" / (name + ".dbc")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        print(name, proof, flush=True)
