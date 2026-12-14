"""Append native vehicle, visual, sound and spell records; all existing DBC rows stay byte exact."""
import json
from pathlib import Path
import sys

APP = Path(__file__).resolve().parent
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Lightforged_Warframe_20261012")
sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
from native_io import DBC
from validate_data import validate


def main():
    ref = json.loads((APP / "reference.json").read_text())
    graph = json.loads((ROOT / "Visual_Graph.json").read_text())
    shield = json.loads((ROOT / "Shield_Graph.json").read_text())
    for key in ("kit_effects", "attachments"):
        graph[key] += shield[key]
    tables, additions = {}, {}

    def table(name):
        if name not in tables:
            tables[name] = DBC(name, (ROOT / "Before/DBCs" / (name + ".dbc")).read_bytes())
            additions[name] = []
        return tables[name]

    def blank(name, identifier, **values):
        row = {key: "" if kind == "string" else 0 for key, kind, code in table(name).fields}
        row.update(ID=identifier, **values)
        return row

    def add(name, row):
        assert row["ID"] not in table(name).rows, (name, row["ID"])
        table(name).put(row)
        additions[name].append(row)
        return row["ID"]

    sounds = {}
    for index, kit in enumerate(sorted(ref["sound_kits"], key=lambda row: int(row["ID"]))):
        identifier = 977100 + index
        sounds[kit["ID"]] = identifier
        row = blank("SoundEntries", identifier, Name="LightforgedWarframe_" + kit["ID"],
            SoundType=int(kit["SoundType"]), Volumefloat=float(kit["VolumeFloat"]), Flags=int(kit["Flags"]),
            MinDistance=float(kit["MinDistance"]), DistanceCutoff=float(kit["DistanceCutoff"]),
            EAXDef=int(kit["EAXDef"]), DirectoryBase="Sound\\Custom\\LightforgedWarframe")
        files = [entry for entry in ref["sound_entries"] if entry["SoundKitID"] == kit["ID"]]
        assert 0 < len(files) <= 10
        for slot, entry in enumerate(files):
            row[f"File[{slot}]"] = entry["FileDataID"] + ".ogg"
            row[f"Freq[{slot}]"] = int(entry["Frequency"])
        add("SoundEntries", row)
    for index, source in enumerate(ref["footsteps"]):
        add("FootstepTerrainLookup", blank("FootstepTerrainLookup", 49010 + index,
            CreatureFootstepID=49010, TerrainSoundID=int(source["TerrainSoundID"]),
            SoundID=sounds[source["SoundID"]], SoundIDSplash=int(source["SoundIDSplash"])))
        if int(source["SoundIDSplash"]):
            assert int(source["SoundIDSplash"]) in table("SoundEntries").original_records
    sound = blank("CreatureSoundData", 49010)
    for key in sound:
        if key in ref["creature_sound"] and key not in ("ID", "SoundFootstepID"):
            source = ref["creature_sound"][key]
            sound[key] = (sounds[source] if source != "0" and "Sound" in key and not key.startswith("Fidget")
                          else float(source))
    sound["SoundFootstepID"] = 49010
    # Integer fields stay integers; the two fidget delays are float fields in the native schema.
    for key, kind, code in table("CreatureSoundData").fields:
        if kind != "float":
            sound[key] = int(sound[key])
    add("CreatureSoundData", sound)
    package = add("ObjectEffectPackage", blank("ObjectEffectPackage", 49010, Name="Lightforged Warframe"))
    groups = {value: 49010 + index for index, value in enumerate(sorted(
        {source["ObjectEffectGroupID"] for source in ref["object_effects"]}, key=int))}
    for source, identifier in groups.items():
        add("ObjectEffectGroup", blank("ObjectEffectGroup", identifier,
            Name="LightforgedWarframe_" + source))
    for index, source in enumerate(ref["object_effects"]):
        assert source["EffectRecType"] == "1" and source["ObjectEffectModifierID"] == "0"
        add("ObjectEffect", blank("ObjectEffect", 49010 + index, Name="LightforgedWarframe_" + source["ID"],
            ObjectEffectGroupID=groups[source["ObjectEffectGroupID"]], TriggerType=int(source["TriggerType"]),
            EventType=int(source["EventType"]), EffectRecType=1, EffectRecID=sounds[source["EffectRecID"]],
            Attachment=int(source["Attachment"]), OffsetX=float(source["Offset_1"]),
            OffsetY=float(source["Offset_2"]), OffsetZ=float(source["Offset_3"])))
    for index, source in enumerate(ref["object_packages"]):
        add("ObjectEffectPackageElem", blank("ObjectEffectPackageElem", 49010 + index,
            ObjectEffectPackageID=package, ObjectEffectGroupID=groups[source["ObjectEffectGroupID"]],
            StateType=int(source["StateType"])))
    model = blank("CreatureModelData", 49010, ModelName=
        "Creature\\Custom\\LightforgedWarframe\\LightforgedWarframe.mdx", SoundID=49010)
    for key, kind, code in table("CreatureModelData").fields:
        if key in ref["model_data"] and key not in ("ID", "SoundID"):
            model[key] = float(ref["model_data"][key]) if kind == "float" else int(ref["model_data"][key])
    for index, field in enumerate(("GeoBoxMinX", "GeoBoxMinY", "GeoBoxMinZ", "GeoBoxMaxX", "GeoBoxMaxY", "GeoBoxMaxZ")):
        model[field] = float(ref["model_data"][f"GeoBox_{index + 1}"])
    add("CreatureModelData", model)
    add("CreatureDisplayInfo", blank("CreatureDisplayInfo", 999130, ModelID=49010,
        CreatureModelScale=1.0, CreatureModelAlpha=255, ObjectEffectPackageID=package))
    # Native Wyrmrest Skytalon controls/camera; hide the pilot and preserve the Warframe's own locomotion.
    vehicle = dict(table("Vehicle").rows[220], ID=4900)
    vehicle["SeatID[0]"] = 49000
    add("Vehicle", vehicle)
    seat = dict(table("VehicleSeat").rows[2200], ID=49000, AttachmentID=0,
        Flags=table("VehicleSeat").rows[2200]["Flags"] | 0x4200,
        AttachmentOffsetX=0.0, AttachmentOffsetY=0.0, AttachmentOffsetZ=0.0,
        VehicleEnterAnim=-1, VehicleExitAnim=-1, VehicleRideAnimLoop=-1,
        EnterPreDelay=0.0, ExitPreDelay=0.0, CameraSeatZoomMin=5.0, CameraSeatZoomMax=30.0)
    add("VehicleSeat", seat)
    effects, kits, attachment_index = {}, {}, 49010

    def effect(identifier, scale):
        key = (identifier, scale)
        if key not in effects:
            source = next(row for row in ref["effects"] if row["ID"] == identifier)
            effects[key] = add("SpellVisualEffectName", blank("SpellVisualEffectName", 49010 + len(effects),
                Name="LightforgedWarframe_" + identifier + "_" + str(scale),
                FileName=source["member"][:-3] + ".mdx", AreaEffectSize=float(source["EffectRadius"]),
                Scale=float(source["Scale"]) * scale, MinAllowedScale=0.01, MaxAllowedScale=100.0))
        return effects[key]

    for source_id in ("85831", "85726", "85835", "87503", "87511", "87504", "87505",
                      "87014", "87514", "87515", "87518", "87545"):
        identifier = 49010 + len(kits)
        kits[source_id] = identifier
        kit = blank("SpellVisualKit", identifier, StartAnimID=-1, AnimID=-1)
        for index in range(4):
            kit[f"CharProc[{index}]"] = -1
        for part in graph["kit_effects"]:
            if part["RelationshipData"] != source_id:
                continue
            if part["EffectType"] == "5":
                kit["SoundID"] = sounds[part["Effect"]]
        if source_id in ("85831", "87515"):
            kit["AnimID"] = 124
        elif source_id == "87014":
            kit["AnimID"] = 51
        for source in graph["attachments"]:
            if source["RelationshipData"] != source_id:
                continue
            scale = float(source["Scale"]) * (1.4 if source_id == "85726" else 1.0)
            native_effect = effect(source["SpellVisualEffectNameID"], scale)
            if source_id == "85726":
                # The original area-trigger offset is carried by the server's moving orb origin.
                kit["BaseEffect"] = native_effect
                continue
            add("SpellVisualKitModelAttach", blank("SpellVisualKitModelAttach", attachment_index,
                ParentSpellVisualKitID=identifier, SpellVisualEffectNameID=native_effect,
                AttachmentID=int(source["AttachmentID"]), OffsetX=float(source["Offset_1"]),
                OffsetY=float(source["Offset_2"]), OffsetZ=float(source["Offset_3"]),
                Yaw=float(source["Yaw"]), Pitch=float(source["Pitch"]), Roll=float(source["Roll"])))
            attachment_index += 1
        add("SpellVisualKit", kit)
    visuals = {}
    for name, values in (
        ("Judgment", dict(CastKit=kits["85831"])),
        ("Orb", dict(StateKit=kits["85726"])),
        ("JudgmentImpact", dict(ImpactKit=kits["85835"])),
        ("Leap", dict(CastKit=kits["87503"], StateKit=kits["87511"])),
        ("LeapImpact", dict(ImpactKit=kits["87504"], ImpactAreaKit=kits["87505"])),
        ("Flame", dict(PrecastKit=kits["87014"], CastKit=kits["87514"], ChannelKit=kits["87515"])),
        ("FlameImpact", dict(ImpactKit=kits["87518"])),
        ("Vindication", dict(ChannelKit=kits["87545"]))):
        visuals[name] = add("SpellVisual", blank("SpellVisual", 49010 + len(visuals), **values))
    icons = {}
    for index, source in enumerate(ref["icons"]):
        icons[source["name"]] = add("SpellIcon", blank("SpellIcon", 49010 + index,
            TextureFilename=source["member"][:-4]))
    for identifier, duration in ((49010, 2500), (49011, 5000), (49012, 10000), (49013, 30000), (49014, 6000)):
        add("SpellDuration", blank("SpellDuration", identifier, Duration=duration, MaxDuration=duration))
    for identifier, radius in ((49010, 16.0), (49011, 15.0), (49012, 10.0)):
        add("SpellRadius", blank("SpellRadius", identifier, Radius=radius, RadiusMax=radius))
    add("SpellRange", blank("SpellRange", 49010, **{"RangeMin[0]": 10.0, "RangeMin[1]": 10.0,
        "RangeMax[0]": 60.0, "RangeMax[1]": 60.0, "DisplayName_Lang[0]": "10-60 yards"}))

    def spell(identifier, name, description="", **values):
        row = blank("Spell", identifier, CastingTimeIndex=1, RangeIndex=1, EquippedItemClass=-1,
            ProcChance=100, BaseLevel=1, SpellLevel=1, SchoolMask=2, SpellPriority=50, **values)
        row.update({"Name_Lang[0]": name, "Description_Lang[0]": description,
            "Name_Lang_Mask": 0xFF01, "Description_Lang_Mask": 0xFF01,
            "EffectChainAmplitude[0]": 1.0, "EffectChainAmplitude[1]": 1.0, "EffectChainAmplitude[2]": 1.0})
        return row

    def set_effect(row, index, kind, target=1, **values):
        row[f"Effect[{index}]"] = kind
        row[f"ImplicitTargetA[{index}]"] = target
        row[f"EffectDieSides[{index}]"] = 1
        for key, value in values.items():
            row[f"{key}[{index}]"] = value

    row = spell(250436, "Summon Lightforged Warframe", "Summon and pilot a Lightforged Warframe for 45 sec.",
        RecoveryTime=600000, SpellIconID=icons["Summon"])
    set_effect(row, 0, 3)
    add("Spell", row)
    row = spell(250433, "Judgment Blast", "Fire a blast of Holy energy forward, "
        "dealing $250889s1 Holy damage to enemies in its path.",
        RecoveryTime=1500, SpellIconID=icons["JudgmentBlast"], **{"SpellVisualID[0]": visuals["Judgment"]})
    set_effect(row, 0, 3)
    add("Spell", row)
    row = spell(250889, "Judgment Blast", AttributesExC=0x40000, AttributesExE=0x180,
        **{"SpellVisualID[0]": visuals["JudgmentImpact"]})
    set_effect(row, 0, 2, 6, EffectBasePoints=1599)
    row["RangeIndex"] = 13  # Native unlimited triggered damage range; the moving orb limits the actual reach.
    add("Spell", row)
    row = spell(251699, "Purifying Flame", "Bathe enemies in front of you in Holy flame, "
        "dealing $251700s1 Holy damage every 0.3 sec for $d.",
        AttributesEx=0x40, AttributesExE=0x1, AttributesExF=0x8000,
        DurationIndex=49010, RecoveryTime=6000,
        SpellIconID=icons["PurifyingFlame"], **{"SpellVisualID[0]": visuals["Flame"]})
    set_effect(row, 0, 6, 1, EffectAura=23, EffectAuraPeriod=300, EffectTriggerSpell=251700)
    add("Spell", row)
    row = spell(251700, "Purifying Flame", AttributesExC=0x40000, AttributesExE=0x180,
        **{"SpellVisualID[0]": visuals["FlameImpact"]})
    row["SchoolMask"] = 6  # Original Legion Holy/Fire school mask.
    set_effect(row, 0, 2, 24, EffectBasePoints=399, EffectRadiusIndex=49010)
    add("Spell", row)
    row = spell(250434, "Crusader Leap", "Leap to the target location, "
        "dealing $251691s1 Holy damage to nearby enemies and knocking them back.",
        DurationIndex=49012, RecoveryTime=10000, Targets=64, SpellIconID=icons["CrusaderLeap"],
        **{"SpellVisualID[0]": visuals["Leap"]})
    row["RangeIndex"] = 49010
    set_effect(row, 0, 122, 87, EffectMiscValue=50, EffectMiscValueB=120, EffectMultipleValue=2.0)
    set_effect(row, 1, 64, 1, EffectTriggerSpell=251691)
    set_effect(row, 2, 6, 1, EffectAura=4)
    add("Spell", row)
    row = spell(251691, "Crusader Leap", AttributesExC=0x40000, AttributesExE=0x180,
        **{"SpellVisualID[0]": visuals["LeapImpact"]})
    set_effect(row, 0, 2, 16, EffectBasePoints=1999, EffectRadiusIndex=49011)
    set_effect(row, 1, 144, 16, EffectBasePoints=149, EffectMiscValue=25, EffectRadiusIndex=49012)
    add("Spell", row)
    row = spell(251569, "Vindication", "Surround yourself with a shield of Holy light, reducing damage taken by $s3% "
        "and restoring $s1% of your maximum health every second for $d. "
        "You cannot move or attack while the shield is active.",
        DurationIndex=49014, RecoveryTime=30000, AttributesEx=0x40,
        SpellIconID=icons["Vindication"], **{"SpellVisualID[0]": visuals["Vindication"]})
    set_effect(row, 0, 6, 1, EffectAura=20, EffectBasePoints=4, EffectAuraPeriod=1000)
    set_effect(row, 1, 6, 1, EffectAura=26)
    set_effect(row, 2, 6, 1, EffectAura=87, EffectBasePoints=-51, EffectMiscValue=127)
    add("Spell", row)
    row = spell(977102, "Vindication", DurationIndex=49014, Attributes=0x180)
    set_effect(row, 0, 6, 1, EffectAura=60)
    add("Spell", row)
    # Native threat and attacker-crit auras apply to melee and all three damage abilities.
    row = spell(977103, "Lightforged Armor", Attributes=0x180, DurationIndex=21)
    set_effect(row, 0, 6, 1, EffectAura=10, EffectBasePoints=899, EffectMiscValue=127)
    set_effect(row, 1, 6, 1, EffectAura=197, EffectBasePoints=-101)
    add("Spell", row)
    row = spell(977100, "Judgment Blast", DurationIndex=49011, Attributes=0x180,
        AttributesEx=0x400, **{"SpellVisualID[0]": visuals["Orb"]})
    set_effect(row, 0, 6, 1, EffectAura=4)
    add("Spell", row)
    row = spell(977101, "Warframe Parachute", "Fall speed reduced.", DurationIndex=49013,
        Attributes=0x100, AuraInterruptFlags=0x02000000)
    set_effect(row, 0, 6, 1, EffectAura=105)
    add("Spell", row)

    def dependency(name):
        if name in tables:
            return tables[name]
        path = ROOT / "Before/DBCs" / (name + ".dbc")
        if not path.is_file():
            path = Path(r"F:\Desktop\Dinklepack\Data\dbc") / (name + ".dbc")
        return DBC(name, path.read_bytes())

    proof = validate(additions, dependency)
    (ROOT / "Reports/Data_Validation.json").write_text(json.dumps(proof, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    for name, data in tables.items():
        data.verify_preserved()
        target = ROOT / "Prepared/DBCs" / (name + ".dbc")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data.encode())
    (APP / "additions.json").write_text(json.dumps(additions, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(dict(tables=len(additions), records=sum(map(len, additions.values())), passed=True)))


if __name__ == "__main__":
    main()
