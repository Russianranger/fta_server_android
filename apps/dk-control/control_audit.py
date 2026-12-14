"""Read installed spell data and preserve the exact visual donors used by this release."""
from pathlib import Path
import importlib.util
import json
import sys

REPO = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("wraith_authoring", REPO / "apps/wraith-walk/prepare.py")
shared = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shared)
ROOT = Path(r"G:\WoW Stuff\Tools-master\DK_Control_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\DK_Control_20261009")


def main():
    names = ("Spell", "SpellVisual", "SpellVisualKit", "SpellVisualEffectName", "SpellIcon", "SpellRange", "SpellRadius")
    with shared.Effective(shared.CLIENTS["chromiecraft"]) as effective:
        tables = {name: shared.DBC(name, effective.read("DBFilesClient\\" + name + ".dbc")[0]) for name in names}
        spells = tables["Spell"].rows
        matches = {i: r for i, r in spells.items() if i in (49560, 49576, 57604, 979600, 100192, 301668, 55719)
                   or any(word in r["Name_Lang[0]"].lower() for word in ("gorefiend", "hookshot", "grappling hook", "gravehook"))}
        visual_ids = {r["SpellVisualID[0]"] for r in matches.values()}
        visuals = {i: tables["SpellVisual"].rows[i] for i in visual_ids if i}
        kit_ids = {value for row in visuals.values() for field, value in row.items() if "Kit" in field and value}
        kits = {i: tables["SpellVisualKit"].rows[i] for i in kit_ids if i in tables["SpellVisualKit"].rows}
        icons = {i: r for i, r in tables["SpellIcon"].rows.items()
                 if any(s in r["TextureFilename"].lower() for s in ("aoedeathgrip", "grappling", "hookshot", "deathgrip"))}
        ranges = {i: r for i, r in tables["SpellRange"].rows.items() if any(v in (30.0, 35.0) for v in r.values())}
        shared.save(ROOT / "Audit.json", dict(spells=matches, visuals=visuals, kits=kits, icons=icons,
                    ranges=ranges, effects=tables["SpellVisualEffectName"].rows))
        for i, row in matches.items():
            print(i, {k:v for k,v in row.items() if v and ("Lang" not in k or "[0]" in k)})
        print("ICONS", icons)
        print("RANGES", ranges)
        print("KITS", kits)
        print("VISUALS", visuals)
    print("DATABASE", shared.query("SELECT ID,Name_Lang_enUS FROM spell_dbc WHERE ID BETWEEN 979610 AND 979629 OR Name_Lang_enUS LIKE '%hook%' OR Name_Lang_enUS LIKE '%Gorefiend%'"))


if __name__ == "__main__":
    main()
