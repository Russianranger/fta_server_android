"""Read the deployed palace creatures, native appearances and ray definitions."""
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Well_Of_Eternity_Palace_20261009")
ENTRIES = (939002, 939021, 939022, 939023, 939024, 939035, 939036, 939037, 939038, 939039, 939040)


def main():
    ids = ",".join(map(str, ENTRIES))
    report = {}
    with common.connect() as connection, connection.cursor() as cursor:
        for name, query in {
            "templates": f"SELECT * FROM creature_template WHERE entry IN ({ids})",
            "models": f"SELECT * FROM creature_template_model WHERE CreatureID IN ({ids})",
            "outfits": f"SELECT * FROM mod_dress_npc_outfit WHERE entry IN ({ids})",
            "equipment": f"SELECT * FROM creature_equip_template WHERE CreatureID IN ({ids})",
            "spells": "SELECT * FROM spell_dbc WHERE ID IN (939125,939126,939127,950002,950003)",
            "bindings": "SELECT * FROM spell_script_names WHERE spell_id IN (939125,939126,939127)",
            "cones": "SELECT * FROM spell_cone WHERE ID IN (939127,26029)",
        }.items():
            cursor.execute(query)
            report[name] = cursor.fetchall()
    common.save(ROOT / "Database_Before.json", report)
    with common.Effective(common.CLIENTS["chromiecraft"]) as effective:
        def table(name):
            raw, source = effective.read("DBFilesClient\\" + name + ".dbc")
            return common.DBC(name, raw)
        displays, models, extras = (table(n) for n in ("CreatureDisplayInfo", "CreatureModelData", "CreatureDisplayInfoExtra"))
        appearances = {}
        for row in report["models"]:
            display = displays.rows[row["CreatureDisplayID"]]
            appearances[row["CreatureID"]] = dict(display=display, model=models.rows[display["ModelID"]],
                extra=extras.rows.get(display["ExtendedDisplayInfoID"]))
        spells = table("Spell")
        selected = {i: spells.rows.get(i) for i in (939125,939126,939127,950002,950003,26029,26134)}
        visuals = table("SpellVisual")
        selected_visuals = {r["SpellVisualID[0]"]: visuals.rows.get(r["SpellVisualID[0]"]) for r in selected.values() if r}
        kits = table("SpellVisualKit")
        effects = table("SpellVisualEffectName")
        common.save(ROOT / "Native_Audit.json", dict(appearances=appearances, spells=selected,
            visuals=selected_visuals, kits={i: kits.rows[i] for r in selected_visuals.values() if r for k,i in r.items()
                if "Kit" in k and isinstance(i,int) and i in kits.rows},
            effects={i:r for i,r in effects.rows.items() if i >= 950000},
            race=table("ChrRaces").rows[4]))
    print("Saved deployed palace database and native asset audit", flush=True)
    print([(r["entry"],r["name"]) for r in report["templates"]])
    print([(k,v["display"]["ExtendedDisplayInfoID"], v["model"]["ModelName"]) for k,v in appearances.items()])


if __name__ == "__main__":
    main()
