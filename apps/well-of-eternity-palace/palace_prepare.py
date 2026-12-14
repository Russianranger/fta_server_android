"""Prepare bounded palace data changes from each currently deployed DBC."""
from pathlib import Path
import struct
import json
from palace_audit import REPO, ROOT, common

RELATIVE = Path("data/sql/updates/pending_db_world/rev_20261010050000_well_palace_rays_outfits_zz_custom.sql")
BEAM = r"Spells\FTAWellOfEternity\GlacialRay.m2"
FIELDS = ("entry", "race", "gender", "skin", "face", "hair", "haircolor", "facialhair", "head", "shoulders",
          "body", "chest", "waist", "legs", "feet", "wrists", "hands", "back", "tabard")
CHANGES = {
    939125: {"Attributes": 2216755200 & ~0x04000000, "EffectAura[0]": 4, "EffectAuraPeriod[0]": 0,
             "EffectTriggerSpell[0]": 0, "SpellVisualID[0]": 939140},
    939127: {"ImplicitTargetA[1]": 6, "EffectRadiusIndex[0]": 0, "EffectRadiusIndex[1]": 0,
             "SpellVisualID[0]": 0},
}
TABLES = ("Spell", "SpellVisual", "SpellVisualKit", "CreatureModelData", "CreatureDisplayInfo")


def beam(raw):
    assert raw[:8] == b"MD20\x08\x01\0\0"
    count, start = struct.unpack_from("<II", raw, 296)
    assert count == 4 and struct.unpack_from("<I", raw, 60)[0] == 0
    output, spans = bytearray(raw), []
    ramp = (160., 230., 255., 60., 150., 235., 25., 70., 150.)
    for index in range(count):
        at = start + index * 476
        times, time_offset, keys, offset = struct.unpack_from("<4I", raw, at + 260)
        assert times == keys == 3 and offset + 36 <= len(raw)
        struct.pack_into("<9f", output, offset, *ramp)
        spans.append([offset, offset + 36])
    assert all(a == b or any(lo <= i < hi for lo, hi in spans) for i, (a, b) in enumerate(zip(raw, output)))
    path = ROOT / "Loose" / BEAM.replace("\\", "/")
    common.publisher.install_bytes(path, output)
    return dict(member=BEAM, path=str(path), sha256=common.sha(output),
        source_member=r"Spells\CthuneEyeAttack.m2", source_sha256=common.sha(raw),
        changed_rgb_spans=spans, native_alpha_emission_lifetime_size_and_direction_exact=True)


def changed_table(name, raw, label, kind, target):
    table = common.DBC(name, raw)
    if name == "Spell":
        for identity, changes in CHANGES.items():
            row = dict(table.rows[identity], **changes)
            assert row["Effect[1]"] == 2 if identity == 939127 else row["Effect[0]"] == 6
            table.put(row)
    elif name == "SpellVisual":
        row = dict(table.rows[950003], ID=939140, PrecastKit=0, StateKit=0, ChannelKit=939140, InstantAreaKit=0)
        assert 939140 not in table.rows or table.rows[939140] == row
        table.put(row)
    elif name == "SpellVisualKit":
        # Native channel animation only. No ported emitter, sounds, or model-attachment links.
        row = dict(table.rows[950008], ID=939140, SoundID=0)
        assert 939140 not in table.rows or table.rows[939140] == row
        table.put(row)
    elif name == "CreatureModelData":
        row = dict(table.rows[972814], ID=939140, ModelName=BEAM.replace(".m2", ".mdx"),
                   GeoBoxMinX=-2., GeoBoxMaxX=100., GeoBoxMinY=-5., GeoBoxMaxY=5.,
                   GeoBoxMinZ=-2., GeoBoxMaxZ=5.)
        assert 939140 not in table.rows or table.rows[939140] == row
        table.put(row)
    else:
        row = dict(table.rows[972814], ID=939140, ModelID=939140)
        assert 939140 not in table.rows or table.rows[939140] == row
        table.put(row)
    if name != "Spell":
        table.verify_preserved()
    result = table.encode()
    check = common.DBC(name, result)
    owned = set(CHANGES) if name == "Spell" else {939140}
    before = common.DBC(name, raw)
    assert all(check.rows[i] == r for i, r in before.rows.items() if i not in owned)
    path = ROOT / "DBCs" / (name + "_" + common.sha(result) + ".dbc")
    common.publisher.install_bytes(path, result)
    return dict(label=label, kind=kind, name=name, member="DBFilesClient\\" + name + ".dbc",
        path=str(path), target=str(target), sha256=common.sha(result), before_sha256=common.sha(raw),
        unrelated_records_exact=True, rows={i:check.rows[i] for i in owned})


def main():
    baseline = common.load(ROOT / "Database_Before.json")
    native = common.load(ROOT / "Native_Audit.json")
    outfits, scales, plan, assets = [], {}, [], []
    with common.Effective(common.CLIENTS["chromiecraft"]) as effective:
        def table(name):
            return common.DBC(name, effective.read("DBFilesClient\\" + name + ".dbc")[0])
        gear, races, displays, sections, hair = (table(n) for n in
            ("ItemDisplayInfo", "ChrRaces", "CreatureDisplayInfo", "CharSections", "CharHairGeosets"))
        for entry, data in native["appearances"].items():
            extra = data["extra"]
            if extra is None:
                continue
            # These Highborne use current Night Elf player models, not legacy baked race 36.
            outfit = dict(zip(FIELDS, (int(entry), 4, extra["DisplaySexID"], extra["SkinID"], extra["FaceID"],
                extra["HairStyleID"], extra["HairColorID"], extra["FacialHairID"],
                *(extra[f"NPCItemDisplay[{i}]"] for i in range(11)))))
            for field in FIELDS[8:]:
                assert not outfit[field] or outfit[field] in gear.rows, (entry, field, outfit[field])
            # Prove the selected body, face and hairstyle exist for the active player model.
            for section, variation, color in ((0, 0, outfit["skin"]), (1, outfit["face"], outfit["skin"]),
                                               (3, outfit["hair"], outfit["haircolor"])):
                assert any((r["RaceID"],r["SexID"],r["BaseSection"],r["VariationIndex"],r["ColorIndex"])
                    == (4,outfit["gender"],section,variation,color) for r in sections.rows.values()), (entry,section)
            outfit_display = races.rows[4]["FemaleDisplayId" if outfit["gender"] else "MaleDisplayId"]
            model = next(r for r in baseline["models"] if r["CreatureID"] == int(entry))
            scales[int(entry)] = dict(display=outfit_display,
                scale=round(model["DisplayScale"] * data["display"]["CreatureModelScale"] /
                            displays.rows[outfit_display]["CreatureModelScale"], 6))
            outfits.append(outfit)
        assets.append(beam(effective.read(r"Spells\CthuneEyeAttack.m2")[0]))
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as effective:
            for name in TABLES:
                raw, source = effective.read("DBFilesClient\\" + name + ".dbc")
                assert Path(source).name.lower() == "patch-i.mpq", (name,source)
                plan.append(changed_table(name, raw, label, "client", root / "Data/Patch-I.mpq"))
    for label, root in common.SERVERS.items():
        for name in TABLES:
            path = root / "Data/dbc" / (name + ".dbc")
            source = path if path.exists() else common.SERVERS["dinklepack"] / "Data/dbc" / (name + ".dbc")
            row = changed_table(name, source.read_bytes(), label, "server", path)
            if not path.exists():
                row["before_sha256"] = None
            plan.append(row)
    sql = ["-- Palace humanoids use native dress-NPC clothing instead of incompatible baked character atlases.",
           "-- Preserve authored model size; no new spell_dbc rows. Existing ray overrides are updated in place.",
           "START TRANSACTION;"]
    ids = ", ".join(str(r["entry"]) for r in outfits)
    sql += [f"DELETE FROM `mod_dress_npc_outfit` WHERE `entry` IN ({ids});",
            "INSERT INTO `mod_dress_npc_outfit` (", "    " + ", ".join("`"+f+"`" for f in FIELDS[:8]) + ",",
            "    " + ", ".join("`"+f+"`" for f in FIELDS[8:]) + ") VALUES"]
    sql += ["(" + ", ".join(str(row[f]) for f in FIELDS) + ")" + (";" if n == len(outfits)-1 else ",")
            for n,row in enumerate(outfits)]
    for entry, record in scales.items():
        sql += [f"UPDATE `creature_template_model` SET `CreatureDisplayID` = {record['display']},",
                f"    `DisplayScale` = {record['scale']} WHERE `CreatureID` = {entry};"]
    sql += ["UPDATE `spell_dbc` SET `Attributes` = 2149646336, `EffectAura_1` = 4,",
            "    `EffectAuraPeriod_1` = 0, `EffectTriggerSpell_1` = 0, `SpellVisualID_1` = 939140 WHERE `ID` = 939125;",
            "UPDATE `spell_dbc` SET `ImplicitTargetA_2` = 6, `EffectRadiusIndex_1` = 0,",
            "    `EffectRadiusIndex_2` = 0, `SpellVisualID_1` = 0 WHERE `ID` = 939127;",
            "DELETE FROM `spell_script_names` WHERE `spell_id` = 939127",
            "    AND `ScriptName` = 'spell_fta_azshara_glacial_ray';",
            "DELETE FROM `spell_cone` WHERE `ID` = 939127;",
            "DELETE FROM `creature_model_info` WHERE `DisplayID` = 939140;",
            "INSERT INTO `creature_model_info` (`DisplayID`, `BoundingRadius`, `CombatReach`, `Gender`,",
            "    `DisplayID_Other_Gender`, `VerifiedBuild`) VALUES (939140, 0.1, 0, 2, 0, 12340);",
            "COMMIT;", ""]
    assert CHANGES[939125]["Attributes"] == 2149646336
    text = "\n".join(sql)
    assert all(len(line) <= 120 for line in text.splitlines())
    common.publisher.install_bytes(REPO / RELATIVE, text.encode())
    common.save(ROOT / "Plan.json", dict(tables=plan, assets=assets, outfits=outfits, scales=scales,
        sql=str(REPO / RELATIVE), sql_sha256=common.digest(REPO / RELATIVE)))
    print(f"Prepared {len(outfits)} outfits, {len(plan)} DBC destinations and private native beam", flush=True)


if __name__ == "__main__":
    main()
