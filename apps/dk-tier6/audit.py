"""Read-only live database and native non-mythic Tier 20 asset audit for DK Tier 6."""
from pathlib import Path
import importlib.util
import json
import sys

ROOT = Path(r"G:\WoW Stuff\Tools-master\DK_Tier6_Gravebound_20261009")
sys.path.insert(0, r"G:\WoW Stuff\Tools-master\SpellVisualAuthoring")
from native_io import Archive, CLIENT, DBC, query, sha

spec = importlib.util.spec_from_file_location("native_reader",
    r"G:\WoW Stuff\Tools-master\DK_Tier5_Necrotic_Boneplate_20261007\audit_native.py")
native = importlib.util.module_from_spec(spec)
spec.loader.exec_module(native)
native.ROOT = ROOT
native.HERE = ROOT / "Native_Audit"


def save(name, obj):
    dest = ROOT / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def audit_database():
    queries = {
        "tier6": "SELECT * FROM item_template WHERE name LIKE 'Onslaught%' OR name LIKE 'Lightbringer%'",
        "tokens": "SELECT * FROM item_template WHERE name LIKE '%Forgotten%' AND class=15",
        "tier45": "SELECT * FROM item_template WHERE entry BETWEEN 931200 AND 931323",
        "vendors": "SELECT DISTINCT ct.entry,ct.name,ct.subname,c.map,c.position_x,c.position_y,c.position_z "
            "FROM creature_template ct LEFT JOIN creature c ON c.id=ct.entry "
            "WHERE ct.name LIKE '%Tier 6%' OR ct.subname LIKE '%Tier 6%' OR ct.entry IN "
            "(SELECT entry FROM npc_vendor WHERE item IN (31007,30969,30970,34431,34485,34556))",
        "offers": "SELECT v.*,i.name FROM npc_vendor v JOIN item_template i ON i.entry=v.item "
            "WHERE i.name LIKE 'Onslaught%' OR i.name LIKE 'Lightbringer%'",
        "collisions": "SELECT entry,name,itemset FROM item_template WHERE entry BETWEEN 931400 AND 931499 "
            "OR itemset BETWEEN 9330 AND 9339",
        "spell_collisions": "SELECT Id FROM spell_dbc WHERE Id BETWEEN 970350 AND 970389",
        "bindings_collisions": "SELECT * FROM spell_script_names WHERE ABS(spell_id) BETWEEN 970350 AND 970389",
        "vendor_schema": "SHOW COLUMNS FROM npc_vendor",
        "proc_schema": "SHOW COLUMNS FROM spell_proc",
    }
    result = {key: query(sql) for key, sql in queries.items()}
    save("Database/Baseline.json", result)
    print(json.dumps({key: value if key in ("vendors", "collisions", "spell_collisions") else len(value)
                      for key, value in result.items()}, indent=2))


def audit_native():
    sources, _ = native.resolve([f"DBFilesClient/{name}.dbc" for name in
        ("ItemDisplayInfo", "Item", "ItemExtendedCost", "ParticleColor", "ItemSet")])
    display = DBC("ItemDisplayInfo", Path(sources["dbfilesclient\\itemdisplayinfo.dbc"]["path"]).read_bytes())
    rows = {str(i): row for i, row in display.rows.items()
            if any("raiddeathknight_s_01" in str(v).lower() for v in row.values())}
    save("Native_Audit/Effective_DBC_Families.json", rows)
    members = {}
    for path in sorted((CLIENT / "Data").glob("*.mpq"), key=native.priority, reverse=True):
        with Archive(path) as archive:
            if archive.has("(listfile)"):
                for line in archive.read("(listfile)").decode("utf-8", errors="replace").splitlines():
                    if "raiddeathknight_s_01" in line.lower():
                        members.setdefault(line.lower(), line)
    family, missing = native.resolve(members.values())
    sources.update(family)
    models = {}
    dependencies = set()
    for key, source in family.items():
        if key.endswith(".m2"):
            summary = native.model_summary(Path(source["path"]).read_bytes())
            summary["source"] = source
            models[key] = summary
            dependencies.update(t["filename"] for t in summary["textures"] if t["filename"])
    extra, missing_extra = native.resolve(dependencies, optional=True)
    sources.update(extra)
    save("Native_Audit/Inventory.json", dict(sources=sources, models=models, missing=missing+missing_extra))
    print(json.dumps(dict(rows=len(rows), models=len(models), files=len(sources), missing=missing+missing_extra,
        row_examples=list(rows.values())[:3], collection_models=[k for k in models if "collection" in k]), indent=2))


if __name__ == "__main__":
    if "--native" in sys.argv:
        audit_native()
    else:
        audit_database()
