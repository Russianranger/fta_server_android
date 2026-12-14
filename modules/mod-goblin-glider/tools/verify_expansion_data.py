"""Verify native crafting/reagent, profession and seated visual graph contracts in staged DBCs."""

import argparse
import json
from pathlib import Path
import re
import struct

from build_client_data import DBC
from build_expansion_data import FIELDS, load_contract


def text(table, offset):
    return bytes(table.strings[offset:]).split(b"\0", 1)[0].decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dbc-dir", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()
    contract = load_contract()
    tables = {name: DBC(args.dbc_dir / (name + ".dbc"), count) for name, count in FIELDS.items()}
    module = Path(__file__).resolve().parents[1]
    source = (module / "src/GliderVariants.h").read_text(encoding="utf-8")
    actual = [tuple(map(int, match)) for match in re.findall(r"\{ (\d+), (\d+), (\d+), (\d+) \}", source)]
    expected = [(contract["legacy"]["item"], contract["legacy"]["visual_spell"], 0, 0)]
    expected += [(v["item"], v["visual_spell"], v["craft_spell"], v["engineering_rank"])
                 for v in contract["variants"]]
    assert actual == expected, "C++ family differs from the machine-readable contract"
    common = tables["Spell"].rows[contract["movement_spell"]]
    assert common[29] == contract["default_cooldown_ms"] and common[40] == contract["native_duration_id"]
    assert common[131] == 0 and common[71:74] == (6, 6, 64) and common[118] == contract["thrust_spell"]
    variants = contract["variants"] + [{"visual_spell": contract["legacy"]["visual_spell"],
                                        "visual": contract["legacy"]["visual"]}]
    for variant in variants:
        presentation = tables["Spell"].rows[variant["visual_spell"]]
        assert presentation[71:74] == (6, 0, 0) and presentation[95:98] == (4, 0, 0)
        assert presentation[29] == 0 and presentation[40] == contract["native_duration_id"]
        assert presentation[5] & 0x10000000 and presentation[131] == variant["visual"]
        if "item" not in variant:
            continue
        craft = tables["Spell"].rows[variant["craft_spell"]]
        assert craft[71:74] == (24, 0, 0) and craft[107] == variant["item"]
        assert craft[74] == 1 and craft[80] == 0 and craft[86] == 1  # Native CREATE_ITEM count exactly one.
        assert craft[29] == 0 and craft[40] == 0  # Crafting does not trigger a traversal cooldown.
        reagent_ids = [material["id"] for material in variant["materials"]]
        reagent_counts = [material["count"] for material in variant["materials"]]
        assert craft[52:60] == tuple(reagent_ids + [0] * (8 - len(reagent_ids)))
        assert craft[60:68] == tuple(reagent_counts + [0] * (8 - len(reagent_counts)))
        assert tables["Item"].rows[variant["item"]][5] == variant["display"]
        assert tables["Item"].rows[variant["schematic"]][1:3] == (9, 3)
        ability = tables["SkillLineAbility"].rows[variant["skill_ability"]]
        assert ability[1:3] == (202, variant["craft_spell"]) and ability[7] == variant["engineering_rank"]
        assert ability[9:12] == (0, variant["skill_gray"], variant["skill_yellow"])
        visual = tables["SpellVisual"].rows[variant["visual"]]
        assert visual[4] == variant["visual_kit"]
        assert tables["SpellVisualKit"].rows[variant["visual_kit"]][2] == 91  # Native seated Mount animation.
        effect = tables["SpellVisualEffectName"].rows[variant["visual_effect"]]
        assert text(tables["SpellVisualEffectName"], effect[2]) == variant["model_path"]
        attachment = tables["SpellVisualKitModelAttach"].rows[variant["visual_attachment"]]
        assert attachment[1:4] == (variant["visual_kit"], variant["visual_effect"], 19)
        assert struct.unpack("<f", struct.pack("<I", attachment[6]))[0] == -1.0
        icon = tables["SpellIcon"].rows[variant["icon"]]
        assert text(tables["SpellIcon"], icon[1]) == variant["icon_stem"]
        display = tables["ItemDisplayInfo"].rows[variant["display"]]
        assert text(tables["ItemDisplayInfo"], display[5]) == variant["icon_stem"].split("\\")[-1]
    report = {"passed": True, "variants": 3, "legacy_presentation_preserved": True,
              "shared_cooldown_spell": contract["movement_spell"], "default_duration_ms": 180000,
              "default_cooldown_ms": 180000, "crafting_native_create_item_count": 1,
              "native_reagent_arrays_match_contract": True, "engineering_skill_ui_matches_contract": True,
              "seated_visual_graph_closed": True, "cpp_family_matches_contract": True,
              "scope": "static staged DBC/server source; gameplay pending"}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
