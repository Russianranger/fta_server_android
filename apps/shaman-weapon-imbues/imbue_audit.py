"""Audit the installed Shaman imbue graph and live database without changing either."""
from pathlib import Path
import json
import sys

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ROOT = Path(r"G:\WoW Stuff\Tools-master\Shaman_Weapon_Imbues_20261009")
DELIVERY = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Shaman_Weapon_Imbues_20261009")
NAMES = ("Flametongue", "Frostbrand", "Rockbiter", "Earthliving")


def main():
    table = common.DBC("Spell", (common.SERVERS["dinklepack"] / "Data/dbc/Spell.dbc").read_bytes())
    spells = {i: r for i, r in table.rows.items() if any(n.lower() in r["Name_Lang[0]"].lower() for n in NAMES)}
    with common.Effective(common.CLIENTS["chromiecraft"]) as effective:
        enchants = common.DBC("SpellItemEnchantment", effective.read(r"DBFilesClient\SpellItemEnchantment.dbc")[0])
    rows, enchantrows = [], {}
    for identity, row in spells.items():
        entry = dict(id=identity, name=row["Name_Lang[0]"], rank=row["NameSubtext_Lang[0]"],
            family=row["SpellClassSet"], itemclass=row["EquippedItemClass"],
            subclass=row["EquippedItemSubclass"], inventory=row["EquippedItemInvTypes"],
            effects=[row[f"Effect[{j}]"] for j in range(3)],
            triggers=[row[f"EffectTriggerSpell[{j}]"] for j in range(3)], enchant=[])
        for j in range(3):
            if row[f"Effect[{j}]"] == 54:
                key = row[f"EffectMiscValue[{j}]"]
                if key:
                    enchantrows[key] = enchants.rows[key]
                entry["enchant"].append(key)
        rows.append(entry)
    with common.connect() as connection, connection.cursor() as cursor:
        cursor.execute("SHOW COLUMNS FROM spell_dbc")
        columns = [r["Field"] for r in cursor.fetchall()]
        name_column = "Name_Lang_enUS"
        assert name_column in columns
        cursor.execute("SELECT * FROM spell_dbc WHERE " + " OR ".join(
            "`" + name_column + "` LIKE %s" for name in NAMES), tuple("%" + n + "%" for n in NAMES))
        overrides = list(cursor.fetchall())
        cursor.execute("SELECT * FROM spell_ranks WHERE first_spell_id IN "
                       "(8017,8024,8033,51730,10400,51940,8034,974,8232) ORDER BY first_spell_id,`rank`")
        ranks = list(cursor.fetchall())
        ids = set(spells) | {-i for i in spells}
        cursor.execute("SELECT * FROM spell_script_names WHERE spell_id IN (" +
                       ",".join(map(str, ids)) + ") ORDER BY spell_id,ScriptName")
        scripts = list(cursor.fetchall())
        cursor.execute("SELECT entry,name,class,subclass,InventoryType FROM item_template WHERE class=2 "
                       "AND (InventoryType IN (13,17,21,22) OR subclass IN (2,3,16,18,19)) ORDER BY entry")
        samples = {}
        for row in cursor.fetchall():
            samples.setdefault((row["subclass"], row["InventoryType"]), row)
        common.save(ROOT / "Audit_Overrides.json", overrides)
        common.save(ROOT / "Audit_Database.json", dict(ranks=ranks, scripts=scripts, spell_name_column=name_column))
        common.save(ROOT / "Audit_Items.json", list(samples.values()))
    common.save(ROOT / "Audit_Spells.json", spells)
    common.save(ROOT / "Audit_Enchants.json", enchantrows)
    common.save(ROOT / "Audit_Summary.json", rows)
    print(json.dumps(dict(spells=rows, overrides=[dict(id=r["ID"], name=r[name_column]) for r in overrides],
                          ranks=ranks, scripts=scripts), indent=2))


if __name__ == "__main__":
    main()
