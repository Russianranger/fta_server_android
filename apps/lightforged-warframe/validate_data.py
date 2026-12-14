"""Check native DBC dependencies before WoW builds its startup effect graph."""
import json
from pathlib import Path
import sys

APP = Path(__file__).resolve().parent
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Lightforged_Warframe_20261012")
sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
from native_io import DBC


def validate(additions, table):
    checked = []

    def reference(name, row, field, target):
        value = row.get(field, 0)
        if value > 0:
            assert value in table(target).rows, f"{name}/{row['ID']}/{field}: missing {target}/{value}"
            checked.append(dict(table=name, id=row["ID"], field=field, target=target, value=value))

    for name, rows in additions.items():
        for row in rows:
            if name in ("ObjectEffect", "ObjectEffectPackageElem"):
                reference(name, row, "ObjectEffectGroupID", "ObjectEffectGroup")
            if name == "ObjectEffect":
                assert row["EffectRecType"] in (1, 2)
                assert row["TriggerType"] in (1, 2, 3, 4)
                reference(name, row, "EffectRecID", "SoundEntries" if row["EffectRecType"] == 1
                          else "SpellVisualEffectName")
                reference(name, row, "ObjectEffectModifierID", "ObjectEffectModifier")
            elif name == "ObjectEffectPackageElem":
                reference(name, row, "ObjectEffectPackageID", "ObjectEffectPackage")
            elif name == "FootstepTerrainLookup":
                reference(name, row, "SoundID", "SoundEntries")
                reference(name, row, "SoundIDSplash", "SoundEntries")
                reference(name, row, "TerrainSoundID", "TerraintypeSounds")
            elif name == "CreatureSoundData":
                footsteps = {r["CreatureFootstepID"] for r in table("FootstepTerrainLookup").rows.values()}
                assert row["SoundFootstepID"] in footsteps
                for field in row:
                    if "Sound" in field and field not in ("SoundFootstepID", "CreatureSoundDataIDPet"):
                        reference(name, row, field, "SoundEntries")
                reference(name, row, "CreatureSoundDataIDPet", "CreatureSoundData")
            elif name == "CreatureModelData":
                reference(name, row, "SoundID", "CreatureSoundData")
            elif name == "CreatureDisplayInfo":
                reference(name, row, "ModelID", "CreatureModelData")
                reference(name, row, "ObjectEffectPackageID", "ObjectEffectPackage")
            elif name == "Vehicle":
                for index in range(8):
                    reference(name, row, f"SeatID[{index}]", "VehicleSeat")
            elif name == "Spell":
                for field, target in (("CastingTimeIndex", "SpellCastTimes"), ("DurationIndex", "SpellDuration"),
                                      ("RangeIndex", "SpellRange"), ("SpellIconID", "SpellIcon"),
                                      ("ActiveIconID", "SpellIcon")):
                    reference(name, row, field, target)
                for index in range(3):
                    reference(name, row, f"EffectRadiusIndex[{index}]", "SpellRadius")
                    reference(name, row, f"EffectTriggerSpell[{index}]", "Spell")
                for index in range(2):
                    reference(name, row, f"SpellVisualID[{index}]", "SpellVisual")
            elif name == "SpellVisual":
                for field in row:
                    if field.endswith("Kit"):
                        reference(name, row, field, "SpellVisualKit")
                reference(name, row, "MissileModel", "SpellVisualEffectName")
                reference(name, row, "MissileSound", "SoundEntries")
                reference(name, row, "AnimEventSoundID", "SoundEntries")
            elif name == "SpellVisualKit":
                for field in row:
                    if "Effect" in field:
                        reference(name, row, field, "SpellVisualEffectName")
                reference(name, row, "SoundID", "SoundEntries")
            elif name == "SpellVisualKitModelAttach":
                reference(name, row, "ParentSpellVisualKitID", "SpellVisualKit")
                reference(name, row, "SpellVisualEffectNameID", "SpellVisualEffectName")
    return dict(passed=True, checked_references=checked, startup_effect_groups_checked=True)


def main():
    additions = json.loads((APP / "additions.json").read_text())
    tables = {}

    def table(name):
        if name not in tables:
            path = ROOT / "Prepared/DBCs" / (name + ".dbc")
            if not path.is_file():
                path = Path(r"F:\Desktop\Dinklepack\Data\dbc") / (name + ".dbc")
            tables[name] = DBC(name, path.read_bytes())
        return tables[name]

    proof = validate(additions, table)
    broken = dict(tables)
    broken["ObjectEffectGroup"] = DBC("ObjectEffectGroup",
        (ROOT / "Before/DBCs/ObjectEffectGroup.dbc").read_bytes())
    try:
        validate(additions, lambda name: broken[name] if name in broken else table(name))
    except AssertionError as error:
        assert "missing ObjectEffectGroup/49010" in str(error), error
        proof["missing_group_regression_rejected"] = True
    else:
        raise AssertionError("Missing startup group regression was accepted")
    (ROOT / "Reports/Data_Validation.json").write_text(json.dumps(proof, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    print(json.dumps(dict(passed=True, references=len(proof["checked_references"]),
                         missing_group_regression_rejected=True)))


if __name__ == "__main__":
    main()
