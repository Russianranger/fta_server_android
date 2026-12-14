"""Append account-bound progression scrolls to each existing build-12340 DBC baseline."""
from pathlib import Path
import copy
import json
import sys

sys.path.insert(0, r"G:\Codex_Workspace\SpellPorts_20260929")
from portlib import DBC, sha

ITEM_BASE = 811600
SPELL_BASE = 978200
STAGES = {
    1: "Blackwing Lair and Onyxia",
    2: "Blackwing Lair",
    3: "Ahn'Qiraj Preparations",
    4: "The Ahn'Qiraj War",
    5: "Ahn'Qiraj",
    6: "Naxxramas 40",
    7: "Beyond Naxxramas",
    8: "Karazhan, Gruul's Lair and Magtheridon's Lair",
    9: "Serpentshrine Cavern and Tempest Keep",
    10: "Hyjal Summit and Black Temple",
    12: "Sunwell Plateau",
    13: "Naxxramas, the Eye of Eternity and the Obsidian Sanctum",
    14: "Ulduar",
    15: "Trial of the Crusader",
    16: "Icecrown Citadel",
    17: "The Ruby Sanctum",
    18: "All Progression Stages",
}
TABLES = ("Spell", "Item")


def name(stage):
    return "Scroll of " + STAGES[stage]


def description(stage):
    destination = "complete all progression stages" if stage == 18 else "reach " + STAGES[stage]
    return ("Advance your Individual Progression to " + destination
            + ", including every earlier stage. Does not change your character level. "
            "Cannot be used if you have already reached this stage.")


def build(baseline, output):
    output.mkdir(parents=True, exist_ok=True)
    proofs = {}
    for table in TABLES:
        dbc = DBC(table, (baseline / (table + ".dbc")).read_bytes())
        for stage in STAGES:
            row_id = (SPELL_BASE if table == "Spell" else ITEM_BASE) + stage
            if row_id in dbc.rows:
                raise ValueError(f"Existing {table} row {row_id}; do not overwrite it")
            row = copy.deepcopy(dbc.rows[47292 if table == "Spell" else 37118])
            row["ID"] = row_id
            if table == "Spell":
                row.update(CastingTimeIndex=5, SpellIconID=2630, Attributes=256 | 0x10000000)
                for prefix in ("Name_Lang", "NameSubtext_Lang", "Description_Lang", "AuraDescription_Lang"):
                    for locale in range(16):
                        row[f"{prefix}[{locale}]"] = ""
                row["Name_Lang[0]"] = name(stage)
                row["Description_Lang[0]"] = description(stage)
            dbc.put(row)
        dbc.verify_preserved()
        encoded = dbc.encode()
        check = DBC(table, encoded)
        for row_id, raw in dbc.original_records.items():
            assert check.records[row_id] == raw
        (output / (table + ".dbc")).write_bytes(encoded)
        proofs[table] = dict(before_sha256=sha(dbc.original), sha256=sha(encoded),
                             original_rows=len(dbc.original_records), added_rows=len(STAGES))
    return proofs


def sql():
    ids = ",\n    ".join(", ".join(str(ITEM_BASE + stage) for stage in list(STAGES)[offset:offset + 8])
                         for offset in range(0, len(STAGES), 8))
    spells = ",\n    ".join(", ".join(str(SPELL_BASE + stage) for stage in list(STAGES)[offset:offset + 8])
                            for offset in range(0, len(STAGES), 8))
    lines = ["-- Account-bound progression scrolls; effect text is supplied by Spell.dbc.",
             f"DELETE FROM `item_template` WHERE `entry` IN (\n    {ids});",
             "INSERT INTO `item_template` (`entry`, `class`, `subclass`, `name`, `displayid`, `Quality`,\n"
             "    `Flags`, `BuyCount`, `BuyPrice`, `SellPrice`, `AllowableClass`, `AllowableRace`, `ItemLevel`,\n"
             "    `RequiredLevel`, `stackable`, `bonding`, `Material`, `spellid_1`, `spelltrigger_1`,\n"
             "`spellcharges_1`, `spellcooldown_1`, `spellcategorycooldown_1`, `description`) VALUES"]
    rows = []
    for stage in STAGES:
        item_name = name(stage).replace("'", "''")
        rows.append(f"({ITEM_BASE + stage}, 0, 4, '{item_name}',\n    56317, 7, 134217792, "
                    f"1, 0, 0, -1, -1, 1, 0, 100, 1, 7, {SPELL_BASE + stage}, 0, -1, -1, -1, '')")
    lines.append(",\n".join(rows) + ";")
    lines.extend([f"DELETE FROM `spell_script_names` WHERE `spell_id` IN (\n    {spells})\n"
                  "AND `ScriptName` = 'spell_individual_progression_scroll';",
                  "INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`) VALUES",
                  ",\n".join(f"({SPELL_BASE + stage}, 'spell_individual_progression_scroll')"
                             for stage in STAGES) + ";"])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(json.dumps(build(Path(sys.argv[1]), Path(sys.argv[2])), indent=2))
