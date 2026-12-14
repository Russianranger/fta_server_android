"""Append Thermal Anvil rows without replacing any existing customized DBC records.

Uses the installed build-12340 WDBX schema helper. The deployment driver supplies
each server/client baseline separately so unrelated differences remain intact.
"""
from pathlib import Path
import copy
import json
import struct
import sys

sys.path.insert(0, r"G:\Codex_Workspace\SpellPorts_20260929")
from portlib import DBC, sha

ITEM = 811500
RECIPE = 811501
DEPLOY = 978100
CRAFT = 978101
DISPLAY = 978100
ANVIL = 900500
FORGE = 900501
SCROLL = 900502
TABLES = ("Spell", "SkillLineAbility", "Item", "ItemDisplayInfo", "GameObjectDisplayInfo")
MODEL = r"world\expansion04\doodads\engineering\tradeskill_engineering_anvil.m2"
TARGET_FLAG_DEST_LOCATION = 0x40
TARGET_DEST_DEST = 87
FLAMESTRIKE_SPELL = 2120
SUMMON_OBJECT_SLOT1 = 104
SUMMON_OBJECT_SLOT2 = 105


def blank(dbc):
    return {name: "" if kind == "string" else 0 for name, kind, code in dbc.fields}


def labels(row, name, description):
    for prefix in ("Name_Lang", "NameSubtext_Lang", "Description_Lang", "AuraDescription_Lang"):
        for locale in range(16):
            row[f"{prefix}[{locale}]"] = ""
    row["Name_Lang[0]"] = name
    row["Description_Lang[0]"] = description


def additions(base, model):
    tables = {name: DBC(name, (base / (name + ".dbc")).read_bytes()) for name in TABLES}
    rows = {name: [] for name in TABLES}
    spells = tables["Spell"]
    flamestrike = spells.rows[FLAMESTRIKE_SPELL]
    deploy = copy.deepcopy(spells.rows[6464])
    deploy.update(ID=DEPLOY, Category=0, Attributes=0, CastingTimeIndex=4, DurationIndex=5,
                  RangeIndex=4, RecoveryTime=0, CategoryRecoveryTime=0,
                  Targets=TARGET_FLAG_DEST_LOCATION, SpellIconID=335)
    deploy["SpellVisualID[0]"] = flamestrike["SpellVisualID[0]"]
    deploy["SpellVisualID[1]"] = 0
    summoned_objects = ((ANVIL, SUMMON_OBJECT_SLOT1), (FORGE, SUMMON_OBJECT_SLOT2))
    for i, (go, effect) in enumerate(summoned_objects):
        for key in ("Effect", "EffectDieSides", "EffectBasePoints", "ImplicitTargetA", "ImplicitTargetB",
                    "EffectRadiusIndex", "EffectAura", "EffectAuraPeriod", "EffectItemType",
                    "EffectMiscValue", "EffectMiscValueB", "EffectTriggerSpell"):
            deploy[f"{key}[{i}]"] = 0
        deploy[f"Effect[{i}]"] = effect
        deploy[f"EffectMiscValue[{i}]"] = go
        deploy[f"ImplicitTargetA[{i}]"] = TARGET_DEST_DEST
    labels(deploy, "Thermal Anvil", "Place a thermal anvil that serves as an anvil and forge for 5 minutes.")
    rows["Spell"].append(deploy)

    craft = copy.deepcopy(spells.rows[19791])
    craft.update(ID=CRAFT, SpellIconID=335, RequiresSpellFocus=1)
    craft["EffectItemType[0]"] = ITEM
    craft["EffectBasePoints[0]"] = 4
    craft["EffectDieSides[0]"] = 1
    for i in range(8):
        craft[f"Reagent[{i}]"] = 0
        craft[f"ReagentCount[{i}]"] = 0
    for i, (item, count) in enumerate(((12359, 10), (15994, 2), (10505, 2))):
        craft[f"Reagent[{i}]"] = item
        craft[f"ReagentCount[{i}]"] = count
    labels(craft, "Thermal Anvil", "Teaches you how to make a Thermal Anvil")
    rows["Spell"].append(craft)

    ability = blank(tables["SkillLineAbility"])
    ability.update(ID=CRAFT, SkillLine=202, Spell=CRAFT, MinSkillLineRank=300,
                   TrivialSkillLineRankLow=320, TrivialSkillLineRankHigh=340)
    rows["SkillLineAbility"].append(ability)

    item = copy.deepcopy(tables["Item"].rows[18232])
    item.update(ID=ITEM, ClassID=0, SubclassID=0, DisplayInfoID=DISPLAY)
    rows["Item"].append(item)
    recipe = copy.deepcopy(tables["Item"].rows[16047])
    recipe.update(ID=RECIPE)
    rows["Item"].append(recipe)

    icon = blank(tables["ItemDisplayInfo"])
    icon.update(ID=DISPLAY)
    icon["InventoryIcon[0]"] = "Trade_BlackSmithing"
    rows["ItemDisplayInfo"].append(icon)

    display = blank(tables["GameObjectDisplayInfo"])
    display.update(ID=DISPLAY, ModelName=MODEL)
    raw = model.read_bytes()
    assert raw[:4] == b"MD21" and raw[8:12] == b"MD20"
    # MD20 header's render bounding box; preserve the modern asset byte for byte.
    box = struct.unpack_from("<6f", raw, 8 + 0xA0)
    for key, value in zip(("GeoBoxMinX", "GeoBoxMinY", "GeoBoxMinZ",
                           "GeoBoxMaxX", "GeoBoxMaxY", "GeoBoxMaxZ"), box):
        display[key] = value
    rows["GameObjectDisplayInfo"].append(display)
    return rows


def build(base, output, rows):
    output.mkdir(parents=True, exist_ok=True)
    proof = {}
    for name in TABLES:
        original = (base / (name + ".dbc")).read_bytes()
        dbc = DBC(name, original)
        strings = bytes(dbc.strings)
        for row in rows[name]:
            if row["ID"] in dbc.records:
                raise ValueError(f"ID collision: {name}/{row['ID']}")
            dbc.put(row)
        dbc.verify_preserved()
        assert bytes(dbc.strings).startswith(strings)
        encoded = dbc.encode()
        parsed = DBC(name, encoded)
        for row in rows[name]:
            assert parsed.rows[row["ID"]] == row
        (output / (name + ".dbc")).write_bytes(encoded)
        proof[name] = dict(before_sha256=sha(original), sha256=sha(encoded),
                           appended_ids=[r["ID"] for r in rows[name]],
                           preserved_records=len(dbc.original_records), original_strings_preserved=True)
    (output / "validation.json").write_text(json.dumps(proof, indent=2) + "\n")
    return proof
