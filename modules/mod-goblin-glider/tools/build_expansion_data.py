"""Stage expansion glider crafting, item and visual DBC records from a current baseline.

Only Spell126389's visual, duration and recovery pointers are changed; every other existing record and all
existing string bytes remain identical. Does not modify source DBCs or deploy files.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct

from build_client_data import DBC


CONTRACT = Path(__file__).resolve().parents[1] / "data/variant-contract.json"
FIELDS = {"Spell": 234, "Item": 8, "ItemDisplayInfo": 25, "SkillLineAbility": 14,
          "SpellVisual": 32, "SpellVisualKit": 38, "SpellVisualEffectName": 7,
          "SpellVisualKitModelAttach": 10, "SpellIcon": 2}


def load_contract():
    data = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert len(data["variants"]) == 3
    for variant in data["variants"]:
        assert len(variant["materials"]) <= 8
    return data


def localized(table, row, name, description="", tooltip=""):
    for start, text in ((136, name), (153, ""), (170, description), (187, tooltip)):
        row[start:start + 16] = [0] * 16
        row[start] = table.string(text) if text else 0


def presentation(table, donor, spell_id, visual_id, name):
    row = list(donor)
    row[0] = spell_id
    row[4] = 0x10100  # Self presentation only; hidden helper and not shapeshifted.
    row[5] = 0x10000400  # Native NO_AURA_ICON and NO_THREAT.
    row[29] = 0
    row[40] = 25  # Native three-minute duration; runtime narrows to the actual granted remainder.
    row[71:131] = [0] * 60
    row[71] = 6  # APPLY_AURA.
    row[74] = 1
    row[86] = 1
    row[95] = 4  # DUMMY: presentation only, no movement permission.
    row[131] = visual_id
    localized(table, row, name + " Presentation")
    table.append(row)


def build(dbc_dir, output):
    dbc_dir, output = dbc_dir.resolve(), output.resolve()
    if output == dbc_dir or dbc_dir in output.parents:
        raise ValueError("Output must be outside the current baseline")
    contract = load_contract()
    tables = {name: DBC(dbc_dir / (name + ".dbc"), count) for name, count in FIELDS.items()}
    durations = DBC(dbc_dir / "SpellDuration.dbc", 4)
    if durations.rows[25] != (25, 180000, 0, 180000):
        raise ValueError("Native duration25 is not three minutes")
    spells = tables["Spell"]
    common = spells.rows[contract["movement_spell"]]
    if common[71:74] != (6, 6, 64) or common[95:98] != (105, 4, 0) \
            or common[118] != contract["thrust_spell"] or common[131] != contract["legacy"]["visual"]:
        raise ValueError("Common movement aura differs from the installed glider baseline")
    presentation(spells, common, contract["legacy"]["visual_spell"],
                 contract["legacy"]["visual"], "Goblin Glider")
    for variant in contract["variants"]:
        presentation(spells, common, variant["visual_spell"], variant["visual"], variant["name"])
        craft = list(spells.rows[19791])  # Native engineering CREATE_ITEM, tools and 3-second cast.
        craft[0] = variant["craft_spell"]
        craft[52:68] = [0] * 16
        for index, material in enumerate(variant["materials"]):
            craft[52 + index] = material["id"]
            craft[60 + index] = material["count"]
        craft[71:131] = [0] * 60
        craft[71], craft[74], craft[86] = 24, 1, 1  # CREATE_ITEM, exactly one reusable output.
        craft[107] = variant["item"]
        craft[133] = variant["icon"]
        article = "an " if variant["name"] == "Ironwing Glider" else "a "
        localized(spells, craft, variant["name"], "Creates " + article + variant["name"] + ".")
        spells.append(craft)
        items = tables["Item"]
        items.append([variant["item"], 15, 0, 0xFFFFFFFF, 4, variant["display"], 0, 0])
        items.append([variant["schematic"], 9, 3, 0xFFFFFFFF, 4, 1301, 0, 0])
        displays = tables["ItemDisplayInfo"]
        display = [0] * 25
        display[0] = variant["display"]
        display[5] = displays.string(variant["icon_stem"].split("\\")[-1])
        displays.append(display)
        tables["SkillLineAbility"].append([
            variant["skill_ability"], 202, variant["craft_spell"], 0, 0, 0, 0,
            variant["engineering_rank"], 0, 0, variant["skill_gray"], variant["skill_yellow"], 0, 0])
        visual = list(tables["SpellVisual"].rows[contract["legacy"]["visual"]])
        visual[0], visual[4] = variant["visual"], variant["visual_kit"]
        tables["SpellVisual"].append(visual)
        kit = list(tables["SpellVisualKit"].rows[contract["legacy"]["visual"]])
        kit[0] = variant["visual_kit"]
        tables["SpellVisualKit"].append(kit)
        effects = tables["SpellVisualEffectName"]
        effect = list(effects.rows[contract["legacy"]["visual"]])
        effect[0] = variant["visual_effect"]
        effect[1] = effects.string(variant["name"])
        effect[2] = effects.string(variant["model_path"])
        effects.append(effect)
        attaches = tables["SpellVisualKitModelAttach"]
        attachment = list(attaches.rows[contract["legacy"]["visual"]])
        attachment[0:3] = [variant["visual_attachment"], variant["visual_kit"], variant["visual_effect"]]
        attaches.append(attachment)
        icons = tables["SpellIcon"]
        icons.append([variant["icon"], icons.string(variant["icon_stem"])])

    receipts = []
    destination = output / "DBFilesClient"
    destination.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        existing = [list(row) for row in table.rows.values()]
        if name == "Spell":
            for row in existing:
                if row[0] == contract["movement_spell"]:
                    row[29] = 180000  # Advertised default; the runtime configuration owns the actual cooldown.
                    row[40] = 25
                    row[131] = 0  # The companion chooses one model; common aura remains the steering marker.
        records = b"".join(struct.pack("<" + "I" * table.fields, *row)
                           for row in existing + table.additions)
        result = struct.pack("<4s4I", b"WDBC", len(existing) + len(table.additions),
                             table.fields, table.fields * 4, len(table.strings)) + records + table.strings
        path = destination / (name + ".dbc")
        path.write_bytes(result)
        reread = DBC(path, table.fields)
        changed = []
        for row_id, original in table.rows.items():
            differences = [index for index, (before, after) in
                           enumerate(zip(original, reread.rows[row_id])) if before != after]
            if differences:
                changed.append({"id": row_id, "fields": differences})
        expected = [{"id": contract["movement_spell"], "fields": [29, 40, 131]}] if name == "Spell" else []
        assert changed == expected, f"Unexpected existing {name} record modification: {changed}"
        original_strings = table.original[20 + table.count * table.fields * 4:]
        assert bytes(reread.strings[:len(original_strings)]) == original_strings
        for added in table.additions:
            assert reread.rows[added[0]] == tuple(added)
        receipts.append({"file": path.name, "baseline_sha256": hashlib.sha256(table.original).hexdigest(),
                         "output_sha256": hashlib.sha256(result).hexdigest(), "added_ids":
                         [row[0] for row in table.additions], "existing_modified": changed,
                         "other_records_byte_identical": True, "original_string_prefix_identical": True})
    manifest = {"schema": 1, "contract": contract, "tables": receipts,
                "native_duration": {"id": 25, "duration_ms": 180000, "unchanged": True},
                "status": "staged only; startup and in-game crafting/visual verification pending"}
    (output / "expansion-dbc-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(output), "tables": receipts}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dbc-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    build(args.dbc_dir, args.output)
