"""Prepare private weapon assets and fixed low-level item/discovery definitions."""
import argparse
import math
from pathlib import Path
import re
import shutil
import statistics
import struct
import sys

APP = Path(__file__).resolve().parent
REPO = APP.parents[2]
sys.path.insert(0, str(APP.parent / "expansion_20261013"))
import support as s
import assets

spec = s.module("weapon_discovery_catalogue", APP / "catalogue.py")
ROOT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\World_Discoveries_Weapons_20261014")
PREFIX = "World/Custom/WorldDiscoveries/Weapons20261014/"
MIGRATION = "rev_20261014040000_world_discoveries_25_weapons_zz_custom.sql"
FIRST, LAST = 996160, 996184
INPUT = Path(r"F:\Downloads\World_Discoveries_Placement_Google_Expanded.xlsx")


def inner(raw):
    return bytearray(raw[8:8 + struct.unpack_from("<I", raw, 4)[0]]) if raw[:4] == b"MD21" else bytearray(raw)


def bounds(points):
    low = [min(p[i] for p in points) for i in range(3)]
    high = [max(p[i] for p in points) for i in range(3)]
    center = [(a + b) / 2 for a, b in zip(low, high)]
    # Enclose both the box-centered sphere and clients' origin-centered broad-phase checks.
    origin_radius = math.sqrt(sum(max(abs(a), abs(z)) ** 2 for a, z in zip(low, high)))
    radius = max(origin_radius, max(math.dist(p, center) for p in points)) * 1.00001
    assert radius > 0
    return (*low, *high, radius)


def selection_bounds(raw, source=None, translation=(0, 0, 0)):
    data = inner(raw)
    count, offset = struct.unpack_from("<2I", data, 60)
    points = [struct.unpack_from("<3f", data, offset + i * 48) for i in range(count)]
    n, at = struct.unpack_from("<2I", data, 224)
    collision = [struct.unpack_from("<3f", data, at + i * 12) for i in range(n)]
    n, at = struct.unpack_from("<2I", data, 28)
    assert n and at + n * 64 <= len(data)
    union = points + collision
    authored = inner(source) if source else data
    _, source_at = struct.unpack_from("<2I", authored, 28)
    sequences = []
    for i in range(n):
        value = struct.unpack_from("<7f", authored, source_at + i * 64 + 32)
        if all(math.isfinite(v) for v in value) and all(value[j] <= value[j + 3] for j in range(3)):
            # Keep any authored animation envelope as well as the actual translated geometry.
            union.extend(tuple(value[j + base] + translation[j] for j in range(3)) for base in (0, 3))
        sequences.append(at + i * 64 + 32)
    rendering = bounds(union)
    struct.pack_into("<7f", data, 160, *rendering)
    struct.pack_into("<7f", data, 188, *bounds(collision or points))
    for at in sequences:
        struct.pack_into("<7f", data, at, *rendering)
    if raw[:4] == b"MD21":
        return struct.pack("<4sI", b"MD21", len(data)) + bytes(data) + raw[8 + len(data):]
    return bytes(data)


def benchmark(row, pool):
    candidates = [v for v in pool if v["subclass"] == row["subclass"] and v["RequiredLevel"] <= row["level"]
                  and v["delay"] and v["dmg_min1"] > 0 and v["ItemLevel"] <= v["RequiredLevel"] + 5]
    assert candidates, row
    highest = max(v["RequiredLevel"] for v in candidates)
    candidates = [v for v in candidates if v["RequiredLevel"] == highest]
    score = lambda v: (v["dmg_min1"] + v["dmg_max1"]) * 500 / v["delay"]
    median = statistics.median(map(score, candidates))
    return min(candidates, key=lambda v: (abs(score(v) - median), v["entry"]))


def prepare():
    assert not (ROOT / "Reports/Data.json").exists(), "Preserve the prepared baseline"
    objects = spec.catalogue()
    for table in ("item_template", "gameobject_template", "world_discovery_template"):
        assert not s.query(f"SELECT entry FROM `{table}` WHERE entry BETWEEN {FIRST} AND {LAST}"), table
    donors = s.query("SELECT * FROM item_template WHERE entry IN (" +
                     ",".join(str(o["donor"]) for o in objects) + ")")
    stock = {r["entry"]: r for r in donors}
    assert len(stock) == 25
    pool = s.load(ROOT / "Native_Green_Benchmarks.json")
    shutil.copy2(s.ROOT / "client_model_names.json", ROOT / "client_model_names.json")
    original = ROOT / "Original/World_Discoveries_Placement_Google.xlsx"
    original.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(INPUT, original)
    assets.ROOT, assets.PREFIX, assets.FIRST_DISPLAY, assets.FIRST_FDID = ROOT, PREFIX, 796160, 1991140000
    if not (ROOT / "Reports/Assets.json").exists():
        assets.prepare(objects, stock)
    else:
        prior = {r["entry"]: r for r in s.load(ROOT / "Reports/Assets.json")["models"]}
        for obj in objects:
            row = prior[obj["entry"]]
            obj.update(member=PREFIX + row["key"] + ".m2", display=796160 + obj["entry"] - FIRST,
                       scale=row["scale"], bounds=row["bounds"])
    asset_report = s.load(ROOT / "Reports/Assets.json")
    for row in asset_report["models"]:
        path = Path(row["model"])
        raw = path.read_bytes()
        source = (ROOT / "Original/Assets" / row["key"] / "source.m2").read_bytes()
        s.publisher.install_bytes(path, selection_bounds(raw, source, row["geometry_translation"]))
        row.update(sha256=s.digest(path), conservative_selection_bounds=True)
        data = inner(source)
        n, at = struct.unpack_from("<2I", data, 80)
        primary = [i for i in range(n) if struct.unpack_from("<I", data, at + i * 16)[0] == 2]
        assert len(primary) == 1, (row["entry"], "Require one primary painted weapon atlas")
        row["primary_texture"] = primary[0]
    s.save(ROOT / "Reports/Assets.json", asset_report)
    items, loot, gameobjects, discoveries = [], [], [], []
    with s.Effective(s.CLIENTS["chromiecraft"]) as client:
        tables = {}
        for name in ("Item", "ItemDisplayInfo", "GameObjectDisplayInfo"):
            raw, source = client.read("DBFilesClient\\" + name + ".dbc")
            tables[name] = s.DBC(name, raw)
            baseline = ROOT / "Baseline" / (name + ".dbc")
            baseline.parent.mkdir(parents=True, exist_ok=True)
            baseline.write_bytes(raw)
    additions = {name: [] for name in tables}
    for obj in objects:
        reference = benchmark(obj, pool)
        item = dict(reference)
        for key in item:
            if re.match(r"^(stat_type|stat_value|spell|socket|dmg_min|dmg_max|dmg_type)", key):
                item[key] = 0
        item.update(entry=obj["entry"], name=obj["name"], Quality=2, ItemLevel=obj["level"] + 5,
            RequiredLevel=obj["level"], displayid=796160 + obj["entry"] - FIRST, Flags=0, FlagsExtra=0,
            BuyCount=1, BuyPrice=0, SellPrice=obj["level"] * 20, AllowableClass=-1, AllowableRace=-1,
            RequiredSkill=0, RequiredSkillRank=0, requiredspell=0, requiredhonorrank=0, RequiredCityRank=0,
            RequiredReputationFaction=0, RequiredReputationRank=0, maxcount=0, stackable=1, bonding=1,
            RandomProperty=0, RandomSuffix=0, itemset=0, startquest=0, ScriptName="", description="",
            ScalingStatDistribution=0, ScalingStatValue=0, duration=0, HolidayId=0, ItemLimitCategory=0,
            ArmorDamageModifier=0, flagsCustom=0, VerifiedBuild=12340)
        item.update(dmg_min1=reference["dmg_min1"], dmg_max1=reference["dmg_max1"],
                    dmg_type1=2 if obj["subclass"] == 19 else reference["dmg_type1"], delay=reference["delay"])
        budget = max(3, (obj["level"] - 4) // 2) if item["InventoryType"] == 17 else max(1, (obj["level"] - 4) // 4)
        if obj["subclass"] in (2, 3, 19):
            budget = 1
        secondary = budget // 3
        item.update(stat_type1=obj["major"], stat_value1=budget - secondary)
        if secondary:
            item.update(stat_type2=obj["minor"], stat_value2=secondary)
        de = min((v for v in pool if v["DisenchantID"]),
                 key=lambda v: (abs(v["ItemLevel"] - item["ItemLevel"]), v["entry"]))
        item.update(DisenchantID=de["DisenchantID"], RequiredDisenchantSkill=de["RequiredDisenchantSkill"])
        items.append(item)
        obj["benchmark"] = dict(entry=reference["entry"], name=reference["name"], level=reference["RequiredLevel"],
                                dps=(item["dmg_min1"] + item["dmg_max1"]) * 500 / item["delay"])
        kinds = {0: "One-Handed Axe", 1: "Two-Handed Axe", 2: "Bow", 3: "Gun", 4: "One-Handed Mace",
                 5: "Two-Handed Mace", 6: "Polearm", 7: "One-Handed Sword", 8: "Two-Handed Sword",
                 10: "Staff", 15: "Dagger", 19: "Wand"}
        obj["reward"].update(entry=obj["entry"], name=obj["name"], level=obj["level"], kind=kinds[obj["subclass"]],
            display=item["displayid"], description=f"{item['dmg_min1']:g}-{item['dmg_max1']:g} damage. "
            f"{item['delay'] / 1000:.2f} speed. {obj['benchmark']['dps']:.1f} DPS. " +
            "; ".join(f"+{item['stat_value' + str(i)]} " +
                {3: "Agility", 4: "Strength", 5: "Intellect", 6: "Spirit", 7: "Stamina"}[item['stat_type' + str(i)]]
                for i in (1, 2) if item['stat_value' + str(i)]))
        display = s.blank(tables["GameObjectDisplayInfo"])
        display.update(ID=obj["display"], ModelName=obj["member"].replace("/", "\\"))
        for i, axis in enumerate("XYZ"):
            display["GeoBoxMin" + axis], display["GeoBoxMax" + axis] = obj["bounds"][0][i], obj["bounds"][1][i]
        additions["GameObjectDisplayInfo"].append(display)
        additions["Item"].append(dict(ID=item["entry"], ClassID=2, SubclassID=item["subclass"],
            Sound_Override_Subclassid=item["SoundOverrideSubclass"], Material=item["Material"],
            DisplayInfoID=item["displayid"], InventoryType=item["InventoryType"], SheatheType=item["sheath"]))
        appearance = dict(tables["ItemDisplayInfo"].rows[stock[obj["donor"]]["displayid"]])
        appearance["ID"] = item["displayid"]
        additions["ItemDisplayInfo"].append(appearance)
        gameobjects.append(dict(entry=obj["entry"], type=3, displayId=obj["display"], name=obj["name"],
            castBarCaption="Search", size=obj["scale"], Data0=1689, Data1=obj["entry"], Data2=0, Data3=1,
            Data9=0, Data12=1, Data15=0, VerifiedBuild=12340))
        discoveries.append(dict(entry=obj["entry"], min_xp=2, max_xp=12, enabled=1))
        loot.append(dict(Entry=obj["entry"], Item=obj["entry"], Reference=0, Chance=100, QuestRequired=0,
                         LootMode=1, GroupId=0, MinCount=1, MaxCount=1, Comment=obj["name"]))
    for name, rows in additions.items():
        assert all(row["ID"] not in tables[name].rows for row in rows), (name, "Rebase occupied display/item IDs")
    s.save(ROOT / "Stock_Donors.json", donors)
    s.save(ROOT / "Payload/DBC_Additions.json", additions)
    s.save(ROOT / "Reports/Data.json", dict(objects=objects, items=items, gameobjects=gameobjects,
        loot=loot, discoveries=discoveries, bonuses=[], sql=str(REPO / "data/sql/updates/pending_db_world" / MIGRATION),
        permanent_spawns=0))
    print("Prepared 25 green weapon/discovery definitions and their private model baselines.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare",))
    {"prepare": prepare}[parser.parse_args().action]()
