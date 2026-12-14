"""Snapshot discovery equipment and the installed Molten Core reference items."""
import argparse
import copy
import json
import math
from pathlib import Path
import struct
import sys

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import Archive, CLIENTS, REPO, SERVERS, digest, query, save

ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\Duskwood_Discovery_Balance_20261017")
WORKBOOK = Path(r"F:\Downloads\World_Discoveries_Placement_Google_Expanded (1).xlsx")
MIGRATION = "rev_20261017120000_discovery_equipment_native_budgets_zz_custom.sql"
RESISTS = ("holy_res", "fire_res", "nature_res", "frost_res", "shadow_res", "arcane_res")
WEIGHTS = {38: 0.5, 39: 0.5, 43: 2.5, 45: 0.86, 47: 0.8, 48: 0.65}


def typed(rows, columns):
    kinds = {c["Field"]: c["Type"].split("(")[0].split()[0] for c in columns}
    return [{k: (float(v) if kinds[k] in ("float", "double", "decimal") else int(v))
             if v is not None and kinds[k] in ("float", "double", "decimal", "tinyint", "smallint",
                                               "mediumint", "int", "bigint") else v
             for k, v in row.items()} for row in rows]


def stats(row):
    return {row[f"stat_type{n}"]: row[f"stat_value{n}"] for n in range(1, 11) if row[f"stat_value{n}"]}


def caster(row):
    return any(k in stats(row) for k in (5, 6, 43, 45)) and not any(k in stats(row) for k in (3, 4, 38, 39))


def category(row):
    slot = row["InventoryType"]
    if row["class"] == 2:
        if row["subclass"] == 19:
            return "wand"
        if slot in (15, 26):
            return "ranged"
        return ("two_hand" if slot == 17 else "one_hand") + ("_caster" if caster(row) else "_physical")
    if slot in (5, 20):
        slot = 5
    return f"armor_{row['subclass']}_{slot}"


def accessory(row):
    return row["class"] == 4 and row["InventoryType"] in (2, 11, 12, 23)


def budget(row):
    # A comparison norm, calibrated only to this server's installed reference values.
    values = [abs(v) * WEIGHTS.get(k, 1.0) for k, v in stats(row).items()]
    values += [(row.get(k) or 0) * 0.75 for k in RESISTS if (row.get(k) or 0) > 0]
    if accessory(row) and row["armor"]:
        values.append(row["armor"] * 0.06)
    return sum(v ** 1.5 for v in values) ** (2 / 3) if values else 0


def dps(row):
    return sum(row[k] for k in ("dmg_min1", "dmg_max1", "dmg_min2", "dmg_max2")) * 500 / row["delay"] \
        if row["delay"] else 0


def raid_anchor(row, stock):
    group = category(row)
    if group == "one_hand_caster":
        identity = {4: 17105, 15: 18878}.get(row["subclass"], 17103)
    elif group == "one_hand_physical":
        identity = 18805 if row["subclass"] == 15 else 18832
    elif group == "two_hand_caster":
        identity = 18803 if row["subclass"] == 5 else 18842
    elif group == "two_hand_physical":
        identity = 17074 if row["subclass"] == 6 else 18822
    elif group == "ranged":
        identity = 17072 if row["subclass"] == 3 else 17069
    elif group == "wand":
        identity = 17077
    elif row["InventoryType"] == 23:
        identity = 19142
    else:
        return None
    return stock[identity]


def local_cohort(row, stock):
    group = category(row)
    pool = [r for r in stock.values() if category(r) == group and r["Quality"] == min(3, row["Quality"])
            and not r["RandomProperty"] and not r["RandomSuffix"] and not r["ScalingStatDistribution"]
            and not r["RequiredSkill"] and not r["itemset"] and budget(r) > 0]
    if row["class"] == 2:
        same = [r for r in pool if r["subclass"] == row["subclass"]]
        if len(same) >= 4:
            pool = same
    if not pool:
        return []
    pool.sort(key=lambda r: (abs(r["ItemLevel"] - row["ItemLevel"]), r["entry"]))
    distance = max(3, abs(pool[min(7, len(pool) - 1)]["ItemLevel"] - row["ItemLevel"]))
    return [r for r in pool if abs(r["ItemLevel"] - row["ItemLevel"]) <= distance][:24]


def scaled(row, reference, exponent=1.25):
    return (row["ItemLevel"] / reference["ItemLevel"]) ** exponent


def upper_quartile(values):
    values = sorted(values)
    return values[math.ceil((len(values) - 1) * 0.75)]


def plan():
    baseline = json.loads((ROOT / "Audit/Database.json").read_text(encoding="utf-8"))
    all_rows = typed(baseline["items"], baseline["columns"])
    workbook = json.loads((ROOT / "Audit/Workbook.json").read_text(encoding="utf-8"))
    workbook_ids = {int(r[0]) for s in workbook["sheets"] if s["name"] == "Custom items"
                    for r in s["rows"][5:] if r and isinstance(r[0], (int, float))}
    # The workbook also contains stock supply items; retain those as references.
    scope = [r for r in all_rows if r["class"] in (2, 4) and r["InventoryType"]
             and (r["entry"] >= 900000 or r["entry"] >= 50000 and r["entry"] in workbook_ids)]
    stock = {r["entry"]: r for r in typed(json.loads((ROOT / "Audit/Stock_Equipment.json").read_text(encoding="utf-8")),
                                        baseline["columns"]) if r["entry"] < 40000}
    records, updates = [], []
    for original in sorted(scope, key=lambda r: r["entry"]):
        row = copy.deepcopy(original)
        anchor = raid_anchor(row, stock) if row["Quality"] == 4 else None
        cohort = [anchor] if anchor else local_cohort(row, stock)
        if not cohort:
            records.append(dict(entry=row["entry"], name=row["name"], changed=False,
                                reason="No fixed-stat native comparison; retained", stats=stats(row)))
            continue
        quality = 1.1 if row["Quality"] == 4 and not anchor else 1
        limit = upper_quartile([budget(r) * scaled(row, r) for r in cohort]) * quality
        if 45 in stats(row):
            power = [r for r in cohort if stats(r).get(45, 0) > 0]
            if power:
                power_limit = upper_quartile([stats(r)[45] * scaled(row, r) for r in power]) * quality
                for n in range(1, 11):
                    if row[f"stat_type{n}"] == 45 and row[f"stat_value{n}"] > power_limit * 1.1 + 2:
                        row[f"stat_value{n}"] = max(1, math.floor(power_limit))
        minimum = copy.deepcopy(row)
        for n in range(1, 11):
            if minimum[f"stat_value{n}"] > 0:
                minimum[f"stat_value{n}"] = 1
        for key in RESISTS:
            if (minimum.get(key) or 0) > 0:
                minimum[key] = 0
        if accessory(minimum):
            minimum["armor"] = 0
        limit = max(limit, budget(minimum))
        # Retain tiny differences and starter bonuses instead of rounding every item down.
        if budget(row) > limit * 1.1 + 2:
            factor = limit / budget(row)
            for n in range(1, 11):
                key = f"stat_value{n}"
                if row[key] > 0:
                    row[key] = max(1, math.floor(row[key] * factor))
            for key in RESISTS:
                if (row.get(key) or 0) > 0:
                    row[key] = math.floor(row[key] * factor)
            if accessory(row):
                row["armor"] = math.floor(row["armor"] * factor)
        if row["class"] == 2:
            weapon_cohort = [r for r in cohort if r["delay"] and dps(r) > 0]
            damage_limit = upper_quartile([dps(r) * scaled(row, r, 1) for r in weapon_cohort]) * quality
            if dps(row) > damage_limit * 1.05 + 0.5:
                factor = damage_limit / dps(row)
                for key in ("dmg_min1", "dmg_max1", "dmg_min2", "dmg_max2"):
                    row[key] = math.floor(row[key] * factor * 100) / 100
        else:
            damage_limit = None
            for key in ("armor", "block"):
                values = [r[key] * scaled(row, r, 1) for r in cohort if r[key] > 0]
                if not accessory(row) and row[key] > 0 and values:
                    cap = upper_quartile(values) * quality
                    if row[key] > cap * 1.08 + 2:
                        row[key] = math.floor(cap)
        changes = {k: v for k, v in row.items() if v != original[k]}
        assert all(v <= original[k] for k, v in changes.items()), "This pass only reduces outliers"
        allowed = {f"stat_value{n}" for n in range(1, 11)} | set(RESISTS) | {
            "armor", "block", "dmg_min1", "dmg_max1", "dmg_min2", "dmg_max2"}
        assert set(changes) <= allowed
        record = dict(entry=row["entry"], name=row["name"], level=row["RequiredLevel"],
                      ilvl=row["ItemLevel"], quality=row["Quality"], category=category(row),
                      changed=bool(changes), changes=changes, references=[r["entry"] for r in cohort],
                      reference_names=[r["name"] for r in cohort], molten_core_anchor=bool(anchor),
                      before_stats=stats(original), after_stats=stats(row), before_dps=dps(original),
                      after_dps=dps(row), damage_limit=damage_limit, before_budget=budget(original),
                      after_budget=budget(row), budget_limit=limit, before=original, after=row)
        records.append(record)
        if changes:
            updates.append(record)
    sql = ["-- Discovery equipment: installed Molten Core anchors and local native slot/quality comparisons.",
           "-- Only raw stats, armor, block and weapon damage change. Spell effects and speeds are preserved.",
           "START TRANSACTION;"]
    rollback = ["-- Restore only the equipment fields changed by the 2026-10-17 balance pass.", "START TRANSACTION;"]
    for r in updates:
        sql += [f"-- {r['entry']}: {r['name']}", "UPDATE `item_template` SET"]
        rollback += [f"-- {r['entry']}: {r['name']}", "UPDATE `item_template` SET"]
        fields = list(r["changes"])
        for n, key in enumerate(fields):
            end = "," if n + 1 < len(fields) else ""
            sql.append(f"    `{key}` = {r['after'][key]}{end}")
            rollback.append(f"    `{key}` = {r['before'][key]}{end}")
        sql.append(f"WHERE `entry` = {r['entry']};")
        rollback.append(f"WHERE `entry` = {r['entry']};")
    sql.append("COMMIT;")
    rollback.append("COMMIT;")
    migration = REPO / "data/sql/updates/pending_db_world" / MIGRATION
    content = "\n".join(sql) + "\n"
    if migration.exists():
        assert migration.read_text(encoding="utf-8") == content, "Preserve the existing migration; use a new revision"
    else:
        migration.write_text(content, encoding="utf-8", newline="\n")
    target = ROOT / "Rollback/Equipment.sql"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_text("\n".join(rollback) + "\n", encoding="utf-8", newline="\n")
    save(ROOT / "Plan/Equipment.json", dict(reviewed=len(scope), changed=len(updates), records=records,
                                           migration=str(migration), sha256=digest(migration)))
    print("Reviewed", len(scope), "equipment rows; reductions:", len(updates))
    print("Level 55+ changes:", [(r["entry"], r["name"], r["after_stats"], round(r["after_dps"], 2))
                                 for r in updates if r["level"] >= 55])


def snapshot():
    target = ROOT / "Audit/Database.json"
    if target.exists():
        raise FileExistsError("Retain the original database snapshot")
    book = openpyxl.load_workbook(WORKBOOK, read_only=True, data_only=True)
    sheets = []
    for sheet in book:
        rows = [list(row) for row in sheet.iter_rows(values_only=True)]
        sheets.append(dict(name=sheet.title, rows=rows))
        print(sheet.title, sheet.max_row, sheet.max_column, json.dumps(rows[:7], default=str))
    book.close()
    save(ROOT / "Audit/Workbook.json", dict(path=str(WORKBOOK), sha256=digest(WORKBOOK), sheets=sheets))
    # Resolve the raid through installed map-409 spawns, including nested reference loot.
    bosses = query("SELECT DISTINCT ct.entry,ct.name,ct.lootid FROM creature_template ct "
                   "LEFT JOIN creature c ON c.id=ct.entry WHERE (c.map=409 OR ct.entry=11502) AND ct.lootid<>0")
    loot = query("SELECT * FROM creature_loot_template WHERE Entry IN (" +
                 ",".join(sorted({r['lootid'] for r in bosses}, key=int)) + ")")
    objects = query("SELECT DISTINCT gt.entry,gt.name,gt.Data1 AS lootid FROM gameobject_template gt "
                    "JOIN gameobject g ON g.id=gt.entry WHERE g.map=409 AND gt.type=3 AND gt.Data1<>0")
    object_loot = query("SELECT * FROM gameobject_loot_template WHERE Entry IN (" +
                        (",".join(sorted({r['lootid'] for r in objects}, key=int)) or "0") + ")")
    references, seen = [], set()
    pending = {int(r["Reference"]) for r in loot + object_loot if int(r["Reference"])}
    while pending:
        found = query("SELECT * FROM reference_loot_template WHERE Entry IN (" +
                      ",".join(map(str, sorted(pending))) + ")")
        references.extend(found)
        seen.update(pending)
        pending = {int(r["Reference"]) for r in found if int(r["Reference"])} - seen
    raid_ids = {int(r["Item"]) for r in loot + object_loot + references if int(r["Item"])}
    discoveries = query("SELECT * FROM world_discovery_template ORDER BY entry")
    discovery_loot = query("SELECT l.* FROM gameobject_loot_template l "
                           "JOIN gameobject_template g ON g.Data1=l.Entry "
                           "JOIN world_discovery_template d ON d.entry=g.entry")
    workbook_ids = {int(row[0]) for s in sheets if s["name"] == "Custom items"
                    for row in s["rows"][5:] if row and isinstance(row[0], (int, float))}
    item_ids = raid_ids | workbook_ids | {int(r["Item"]) for r in discovery_loot if int(r["Item"])}
    columns = query("SHOW COLUMNS FROM item_template")
    items = query("SELECT * FROM item_template WHERE entry IN (" + ",".join(map(str, sorted(item_ids))) + ")")
    save(target, dict(columns=columns, bosses=bosses, objects=objects, raid_loot=loot,
                      raid_object_loot=object_loot, raid_references=references, raid_ids=sorted(raid_ids),
                      discoveries=discoveries, discovery_loot=discovery_loot, items=items))
    stock = query("SELECT * FROM item_template WHERE entry<100000 AND class IN (2,4) "
                  "AND InventoryType<>0 AND RequiredLevel BETWEEN 1 AND 60 AND ItemLevel<=90 "
                  "AND Quality IN (2,3,4) ORDER BY entry")
    save(ROOT / "Audit/Stock_Equipment.json", stock)
    print("Saved", len(items), "items;", len(raid_ids), "Molten Core loot IDs;", len(discoveries), "discoveries")


def bridge_inventory():
    rows = []
    for path in sorted((CLIENTS["chromie"] / "Data").glob("*")):
        if path.suffix.lower() != ".mpq":
            continue
        with Archive(path) as archive:
            if not archive.has("(listfile)"):
                continue
            names = archive.read("(listfile)").decode("utf-8-sig", errors="replace").splitlines()
        selected = [n for n in names if any(x in n.lower() for x in ("bridge", "westfall", "duskwood"))]
        rows.append(dict(archive=str(path), members=selected))
        print(path.name, len(selected), json.dumps([n for n in selected if "bridge" in n.lower()][:35]))
    save(ROOT / "Audit/Bridge_Members.json", rows)


def priority(path):
    stem = path.stem.lower()
    return (2, stem[6:]) if stem.startswith("patch-") else (1, "") if stem == "patch" else (0, stem)


def bridge_sources():
    models = [r"World\AZEROTH\ELWYNN\BUILDINGS\Bridges\ElwynnFootbridge.m2",
              r"World\AZEROTH\DUSKWOOD\PASSIVEDOODADS\CHASMBRIDGE\DuskwoodChasmBridge.m2"]
    for folder, name in (("FootBridge", "ElwynnFootbridge"), ("WideBridge", "ElwynnWideBridge"),
                         ("ElwynnLakeBridge", "ElwynnLakeBridge")):
        models.append(r"World\wmo\Azeroth\Collidable Doodads\Elwynn" + "\\" + folder + "\\" + name + ".wmo")
    paths = sorted((CLIENTS["chromie"] / "Data").glob("*.mpq"), key=priority, reverse=True)
    textures, sources = set(), []
    for member in models:
        for path in paths:
            with Archive(path) as archive:
                if not archive.has(member):
                    continue
                raw = archive.read(member)
            names = []
            if raw[:4] == b"MD20":
                count, start = struct.unpack_from("<2I", raw, 80)
                for n in range(count):
                    kind, flags, length, offset = struct.unpack_from("<4I", raw, start + n * 16)
                    if length:
                        names.append(raw[offset:offset + length].rstrip(b"\0").decode())
            else:
                start = raw.index(b"XTOM")
                size = struct.unpack_from("<I", raw, start + 4)[0]
                names = [n.decode() for n in raw[start + 8:start + 8 + size].split(b"\0") if n]
            model = ROOT / "Audit/Bridge_Models" / member.replace("\\", "/")
            model.parent.mkdir(parents=True, exist_ok=True)
            model.write_bytes(raw)
            textures.update(names)
            sources.append(dict(member=member, archive=str(path), model_path=str(model), textures=names))
            print(member, path.name, names)
            break
    for member in sorted(textures):
        for path in paths:
            with Archive(path) as archive:
                if not archive.has(member):
                    continue
                raw = archive.read(member)
            target = ROOT / "Audit/Bridge_Textures" / path.name / member.replace("\\", "/")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
            sources.append(dict(member=member, archive=str(path), path=str(target), sha256=digest(target)))
            print("TEXTURE", member, path.name, len(raw))
    save(ROOT / "Audit/Bridge_Sources.json", sources)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("snapshot", "bridge-inventory", "bridge-sources", "plan"))
    args = parser.parse_args()
    {"snapshot": snapshot, "bridge-inventory": bridge_inventory,
     "bridge-sources": bridge_sources, "plan": plan}[args.command]()
