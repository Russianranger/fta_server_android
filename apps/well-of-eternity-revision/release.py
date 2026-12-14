"""Scoped Azshara split, alchemy scene, randomized soak and Dragon Soul fall release."""
import importlib.util
from functools import lru_cache
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Well_Azshara_Split_20261012")
sys.path.insert(0, str(REPO / "apps/world-discoveries"))
from common import CLIENTS, DBC, SERVERS, digest, insert, load, save
sys.path.insert(0, str(REPO / "apps/dk-tier6"))
from verify_database import connect

SQL = REPO / "data/sql/updates/pending_db_world/rev_20261012120000_well_azshara_image_zz_custom.sql"
SOURCE_FILES = [Path("src/server/scripts/Custom/WellOfEternity") / name for name in (
    "boss_fta_azshara.cpp", "boss_fta_mannoroth.cpp", "instance_fta_well_of_eternity.cpp",
    "well_of_eternity_raid.h")]
IMAGE, VIAL, SPLIT_SOUND = 939043, 939155, 26015


def module(name, relative):
    sys.path.insert(0, str((REPO / relative).parent))
    spec = importlib.util.spec_from_file_location(name, REPO / relative)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


@lru_cache(maxsize=10)
def patch(name, raw):
    table = DBC(name, raw)
    if name == "Spell":
        row = dict(table.rows[40225], ID=VIAL)
        row.update({"Name_Lang[0]": "Prepare Vial", "DurationIndex": 18, "RangeIndex": 1,
                    "BaseLevel": 0, "SpellLevel": 0, "ImplicitTargetA[0]": 1,
                    "SpellVisualID[0]": VIAL, "SchoolMask": 1, "SpellClassSet": 0,
                    "SpellClassMask[0]": 0, "SpellClassMask[1]": 0, "SpellClassMask[2]": 0})
        assert row["Effect[0]"] == 6 and row["EffectAura[0]"] == 4
        assert row["Effect[1]"] == row["Effect[2]"] == 0
        assert not any(row[f"Reagent[{i}]"] for i in range(8))
        assert row["AttributesEx"] & 4  # Retain the native dummy channel lifecycle.
    elif name == "SpellVisual":
        row = dict(table.rows[92], ID=VIAL)
        assert row["PrecastKit"] == 163  # Alchemy: UseStandingLoop and the two native potion objects.
        row.update(PrecastKit=0, ChannelKit=163)
        assert row["HasMissile"] == 0 and row["ImpactKit"] == row["StateKit"] == 0
    else:
        raise ValueError(name)
    assert VIAL not in table.rows or table.rows[VIAL] == row, (name, VIAL, "ID collision")
    if VIAL not in table.rows:
        table.put(row)
    table.verify_preserved()
    return table.encode()


def prepare_data():
    audit = load(ROOT / "Audit/Database.json")
    templates = {r["entry"]: r for r in audit["templates"]}
    assert IMAGE not in templates
    image = dict(templates[972800], entry=IMAGE, name="Image of Queen Azshara", subname="",
                 ScriptName="npc_fta_azshara_image", faction=templates[939002]["faction"],
                 minlevel=73, maxlevel=73)
    # Reuse the existing cosmetic carrier's non-attackable/not-selectable template contract.
    model = dict(next(r for r in audit["models"] if r["CreatureID"] == 939002), CreatureID=IMAGE)
    text = dict(next(r for r in audit["texts"] if r["GroupID"] == 5), GroupID=9, ID=0,
                Text="Such insolence. My temper grows short.", Emote=0, Sound=SPLIT_SOUND,
                comment="FTA WoE original Azshara split phase announcement")
    assert not any(r["GroupID"] == 9 for r in audit["texts"])
    expected = {"creature_template": [image], "creature_template_model": [model], "creature_text": [text]}
    clauses = ["-- The image uses the existing cosmetic carrier flags and Azshara's existing display.",
               "-- Split voice: original sound 26015 / vo_woe_azshara_event_02.ogg.",
               "-- Prepare Vial is supplied by Spell.dbc; no new spell_dbc override is required.\n"]
    for table, rows in expected.items():
        if table == "creature_template":
            # This release owns the new, previously unused template, as with the existing custom race clones.
            clauses.append(insert(table, rows).replace("INSERT INTO", "REPLACE INTO", 1).rstrip())
            continue
        where = "`CreatureID` = 939002 AND `GroupID` = 9" if table == "creature_text" else \
            f"`{'entry' if table == 'creature_template' else 'CreatureID'}` = {IMAGE}"
        clauses.extend([f"DELETE FROM `{table}` WHERE {where};", insert(table, rows).rstrip()])
    SQL.write_text("\n".join(clauses) + "\n", encoding="utf-8", newline="\n")
    save(ROOT / "Expected_Database.json", expected)
    for name in ("Spell", "SpellVisual"):
        target = ROOT / "Data" / (name + ".dbc")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(patch(name, (SERVERS["dinklepack"] / "Data/dbc" / target.name).read_bytes()))
        assert patch(name, target.read_bytes()) == target.read_bytes()
    print("Prepared two append-only DBC additions, one image template and the original Azshara voice line.")


if __name__ == "__main__":
    prepare_data()
