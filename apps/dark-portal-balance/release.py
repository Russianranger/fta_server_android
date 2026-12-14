"""Reproducible, isolated Dark Portal enemy tuning and Warframe challenge eligibility."""
import importlib.util
from functools import lru_cache
import json
import math
import struct
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
PREVIOUS_ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Dark_Portal_Balance_Hardmode_20261012")
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Dark_Portal_Final_Tuning_20261012")
sys.path.insert(0, str(REPO / "apps/world-discoveries"))
from common import CLIENTS, DBC, SERVERS, digest, save, load
sys.path.insert(0, str(REPO / "apps/dk-tier6"))
from verify_database import connect

ENEMIES = tuple(range(68001, 68006)) + tuple(range(68031, 68037))
ENEMIES += tuple(i + 100 for i in ENEMIES)
DONORS = (15284, 29578, 16727, 31340, 31618, 33417, 66378, 900203, 939100, 939104)
VANGUARD = (902300, 902301, 902302, 902303, 902304, 902305, 66378, 902309,
            902310, 902311, 902312, 902313)
WARFRAME = (250889, 251700, 251691, 977105, 977107, 977109)
NEW_IDS = tuple(range(903300, 903313)) + tuple(range(903320, 903333))
WARFRAME_IDS = dict(zip(range(977110, 977116), (250433, 250889, 251699, 251700, 250434, 251691)))
SOURCE_FILES = [Path(p) for p in (
    "src/server/scripts/Custom/DarkPortalSiege.h", "src/server/scripts/Custom/dark_portal_siege.cpp",
    "src/server/scripts/Custom/lightforged_warframe.cpp", "src/server/scripts/Custom/LightforgedWarframeScaling.h",
    "conf/dist/lightforged_warframe.conf.dist", "apps/raid-challenge-rewards/dark_portal_test.cpp.in")]
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261012110000_dark_portal_warframe_tuning_zz_custom.sql"


def nearest(value):
    return math.floor(value + 0.5)


@lru_cache(maxsize=1)
def previous_spells():
    return DBC("Spell", (PREVIOUS_ROOT / "Data/Spell.dbc").read_bytes())


@lru_cache(maxsize=4)
def patch_spells(raw):
    dbc = DBC("Spell", raw)
    required = set(DONORS + VANGUARD + WARFRAME + (902314, 250433, 251699, 250434, 251569))
    required |= set(range(977104, 977110))
    missing = required - dbc.rows.keys()
    if missing:
        # Older editor exports can predate the raid. Import only required missing records.
        reference = DBC("Spell", (PREVIOUS_ROOT / "Data/Spell.dbc").read_bytes())
        for identifier in sorted(missing):
            dbc.put(reference.rows[identifier])
    donors = (DONORS + (939100, 939104, 31341), VANGUARD + (902314,))
    for offset, source_ids in zip((0, 20), donors):
        factor = 1.0 if offset == 0 else 1.20
        for slot, donor in enumerate(source_ids):
            identifier = 903300 + offset + slot
            row = dict(dbc.rows[donor], ID=identifier)
            if offset == 0 and slot in (8, 9, 10, 11):
                row["EffectBasePoints[0]"] = (8000 if slot in (8, 9) else 4000) - 1
            if offset == 0 and slot == 7:
                # Preserve the existing per-heat increase and 25% level-70 pulse multiplier.
                row.update({"Effect[1]": 3, "EffectDieSides[1]": 1, "EffectBasePoints[1]": 74})
            for effect in range(3):
                kind, aura = row[f"Effect[{effect}]"], row[f"EffectAura[{effect}]"]
                # Cleave/Shivan Slash are percentages of weapon damage. Their template melee buff
                # already increases them: multiplying these percentages would apply the buff twice.
                if kind in (2, 58) or kind in (6, 27) and aura == 3 or slot == 7 and effect == 1:
                    bp, ds, growth = (f"{k}[{effect}]" for k in
                                     ("EffectBasePoints", "EffectDieSides", "EffectRealPointsPerLevel"))
                    minimum = nearest((row[bp] + (1 if row[ds] else 0)) * factor)
                    maximum = nearest((row[bp] + row[ds]) * factor)
                    row[bp] = minimum - (1 if row[ds] else 0)
                    row[ds] = maximum - minimum + 1 if row[ds] else 0
                    row[growth] *= factor
            if slot == 3:
                row["EffectTriggerSpell[1]"] = 903312 + offset
            for key, kind, code in dbc.fields:
                if kind == "float":
                    row[key] = struct.unpack("<f", struct.pack("<f", row[key]))[0]
            if identifier in dbc.rows and dbc.rows[identifier] != row:
                assert dbc.rows[identifier] == previous_spells().rows[identifier], f"Conflicting Spell/{identifier}"
            if identifier not in dbc.rows or dbc.rows[identifier] != row:
                dbc.put(row)
    for identifier, damage in ((977105, 1800), (977107, 700), (977109, 2300), (251569, 6)):
        row = dict(dbc.rows[identifier])
        assert row["EffectBasePoints[0]"] in ({977105: 1724, 977107: 649, 977109: 2249, 251569: 4}[identifier],
                                             damage - 1), f"Conflicting Spell/{identifier}"
        row["EffectBasePoints[0]"] = damage - 1
        if row != dbc.rows[identifier]:
            dbc.put(row)
    for identifier, donor in WARFRAME_IDS.items():
        row = dict(dbc.rows[donor], ID=identifier)
        if identifier in (977111, 977113, 977115):
            row["EffectBasePoints[0]"] = {977111: 1249, 977113: 324, 977115: 1399}[identifier]
        if identifier == 977112:
            row["EffectTriggerSpell[0]"] = 977113
        if identifier == 977114:
            row["EffectTriggerSpell[1]"] = 977115
        if identifier in dbc.rows:
            assert dbc.rows[identifier] == row, f"Conflicting Spell/{identifier}"
        else:
            dbc.put(row)
    for identifier in (250433, 977104, 977110, 251699, 977106, 977112, 250434, 977108, 977114):
        row = dict(dbc.rows[identifier])
        if identifier in (250433, 977104, 977110):
            text = "Hurl a blast of Holy energy forward, damaging enemies in its path. " \
                "Damage increases with your level."
        elif identifier in (251699, 977106, 977112):
            text = "Bathe enemies in front of you in Holy flame every 0.3 sec for $d. " \
                "Damage increases with your level. You cannot move while channeling."
        else:
            text = "Leap to the target location, dealing Holy damage and knocking back nearby enemies. " \
                "Damage increases with your level."
        row["Description_Lang[0]"] = text
        if row != dbc.rows[identifier]:
            dbc.put(row)
    owned = set(WARFRAME_IDS) | set(NEW_IDS) | {250433, 977104, 251699, 977106, 250434, 977108,
                                             977105, 977107, 977109, 251569}
    assert all(dbc.records[i] == record for i, record in dbc.original_records.items() if i not in owned)
    return dbc.encode()


@lru_cache(maxsize=4)
def patch_achievements(raw):
    dbc = DBC("Achievement", raw)
    missing = set(range(60103, 60107)) - dbc.rows.keys()
    if missing:
        reference = DBC("Achievement", (ROOT / "Data/Achievement.dbc").read_bytes())
        for identifier in sorted(missing):
            dbc.put(reference.rows[identifier])
    for identifier in range(60103, 60107):
        row = dict(dbc.rows[identifier])
        level = 60 if identifier % 2 else 70
        if identifier < 60105:
            text = f"Complete the level {level} Battle for the Dark Portal without calling " \
                "Vindicator Seradus or Warlord Kargan or piloting a Lightforged Warframe."
        else:
            text = f"Complete the level {level} Battle for the Dark Portal without calling either champion, " \
                "piloting a Lightforged Warframe, or losing a coalition defender during the expedition."
        row["Description_Lang[0]"] = text
        if row != dbc.rows[identifier]:
            dbc.put(row)
    assert all(dbc.records[i] == record for i, record in dbc.original_records.items()
               if i not in range(60103, 60107))
    return dbc.encode()


def prepare_data():
    database = load(PREVIOUS_ROOT / "Audit/Database.json")
    lines = ["-- Restore level-70 enemy damage to its original value, keeping the existing health increase.",
             "-- Spell damage is supplied by isolated, per-raid Spell.dbc records, without new SQL overrides.\n"]
    expected = []
    for row in database["enemies"]:
        vanguard = row["entry"] >= 68100
        health = row["HealthModifier"] * (1.45 if row["entry"] == 68102 else 1.32 if vanguard else 1.10)
        damage = row["DamageModifier"] * (1.20 if vanguard else 1.0)
        if not vanguard:
            lines.append(f"UPDATE `creature_template` SET `DamageModifier` = {damage:.9f}\n"
                         f"WHERE `entry` = {row['entry']};\n")
        expected.append(dict(row, HealthModifier=health, DamageModifier=damage))
    SQL.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    save(ROOT / "Expected_Templates.json", expected)
    for name, patch in (("Spell", patch_spells), ("Achievement", patch_achievements)):
        raw = (SERVERS["dinklepack"] / f"Data/dbc/{name}.dbc").read_bytes()
        path = ROOT / f"Data/{name}.dbc"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(patch(raw))
        assert patch(path.read_bytes()) == path.read_bytes(), name + " patch must be idempotent"
    print(json.dumps({"templates": len(expected), "new_enemy_spells": len(NEW_IDS),
                      "updated_achievements": 4, "sql": str(SQL)}))


def module(name, relative):
    sys.path.insert(0, str((REPO / relative).parent))
    spec = importlib.util.spec_from_file_location(name, REPO / relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def audit():
    assert not (ROOT / "Audit/Database.json").exists(), "Keep the original live baseline"
    identifiers = ",".join(map(str, ENEMIES))
    spells = ",".join(map(str, set(DONORS + VANGUARD + WARFRAME + NEW_IDS + (251569,))))
    queries = {
        "enemies": "SELECT * FROM creature_template WHERE entry IN (" + identifiers + ") ORDER BY entry",
        "nearby_templates": "SELECT * FROM creature_template WHERE entry BETWEEN 68000 AND 68199 "
            "OR entry BETWEEN 999130 AND 999133 ORDER BY entry",
        "overrides": "SELECT * FROM spell_dbc WHERE ID IN (" + spells + ") ORDER BY ID",
        "coefficients": "SELECT * FROM spell_bonus_data WHERE entry IN (" + spells + ") ORDER BY entry",
        "spell_scripts": "SELECT * FROM spell_script_names WHERE spell_id IN (" + spells + ") ORDER BY spell_id",
        "spell_procs": "SELECT * FROM spell_proc WHERE SpellId IN (" + spells + ") ORDER BY SpellId",
        "spell_links": "SELECT * FROM spell_linked_spell WHERE spell_trigger IN (" + spells + ") "
            "OR spell_effect IN (" + spells + ")",
        "online": "SELECT guid,name,map FROM acore_characters.characters WHERE online=1",
    }
    database = {}
    with connect() as connection, connection.cursor() as cursor:
        for name, sql in queries.items():
            cursor.execute(sql)
            database[name] = list(cursor.fetchall())
    save(ROOT / "Audit/Database.json", database)
    dbc = DBC("Spell", (SERVERS["dinklepack"] / "Data/dbc/Spell.dbc").read_bytes())
    selected = {str(i): dbc.rows[i] for i in set(DONORS + VANGUARD + WARFRAME) if i in dbc.rows}
    save(ROOT / "Audit/Spells.json", selected)
    previous = DBC("Spell", (PREVIOUS_ROOT / "Data/Spell.dbc").read_bytes())
    assert all(dbc.rows[i] == previous.rows[i] for i in NEW_IDS), "Previously deployed raid spell changed"
    assert len(database["enemies"]) == 22
    print(json.dumps({
        "enemies": [{k: r[k] for k in ("entry", "name", "HealthModifier", "DamageModifier")}
                    for r in database["enemies"]],
        "spells": {i: {k: r[k] for k in r if k in ("Name_Lang[0]", "SpellLevel", "BaseLevel", "MaxLevel") or
                       any(k.startswith(p) for p in ("Effect[", "EffectBasePoints[", "EffectDieSides[",
                           "EffectRealPointsPerLevel[", "EffectAura[", "EffectTriggerSpell[",
                           "EffectBonusMultiplier["))}
                   for i, r in selected.items()},
        "overrides": [r["ID"] for r in database["overrides"]],
        "coefficients": database["coefficients"],
        "script_bindings": database["spell_scripts"],
        "procs": database["spell_procs"], "links": database["spell_links"],
    }, indent=2))


if __name__ == "__main__":
    {"audit": audit, "data": prepare_data}[sys.argv[1]]()
