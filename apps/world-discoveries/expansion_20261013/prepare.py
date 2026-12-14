"""Prepare the sixty-object expansion without changing any installed archive or database row."""
import re
from pathlib import Path

import assets
from catalogue import catalogue
from support import (CLIENTS, DBC, FIRST, FIRST_SPELL, LAST, MIGRATION, REPO, ROOT, Effective,
                     blank, digest, insert, load, query, save)


def item_description(item, use=None):
    names = {3: "Agility", 4: "Strength", 5: "Intellect", 6: "Spirit", 7: "Stamina"}
    parts = []
    if item["class"] == 2:
        speed = item["delay"] / 1000
        parts.append(f"{item['dmg_min1']:g}-{item['dmg_max1']:g} damage. {speed:.2f} speed. "
                     f"{(item['dmg_min1'] + item['dmg_max1']) / 2 / speed:.1f} DPS.")
    if item["armor"]:
        parts.append(f"{item['armor']} armor.")
    if item["block"]:
        parts.append(f"{item['block']} block.")
    for i in range(1, 11):
        if item["stat_value" + str(i)]:
            parts.append(f"+{item['stat_value' + str(i)]} {names[item['stat_type' + str(i)]]}.")
    if use:
        parts.append("Use: " + use["description"] + " 2 min cooldown. Shares a 20 sec trinket cooldown.")
    return " ".join(parts)


def spell(additions, donor, reward, displays, tables):
    spec, identity = reward["use"], reward["spell"]
    row = blank(tables["Spell"])
    row.update(ID=identity, Category=1141, RecoveryTime=120000, CategoryRecoveryTime=20000,
               AttributesExB=0x20000000,
               CastingTimeIndex=1, RangeIndex=1, EquippedItemClass=-1, SchoolMask=1,
               BaseLevel=reward["level"], SpellLevel=reward["level"], ProcChance=100, SpellPriority=50,
               SpellIconID=identity, MaxTargets=1)
    # Fixed-value utility effects have no class family, spellbook entry or spell-power coefficient.
    row.update({"Effect[0]": spec["effect"], "EffectDieSides[0]": 1,
                "EffectBasePoints[0]": spec["amount"] - 1, "ImplicitTargetA[0]": 1,
                "EffectAura[0]": spec["aura"], "EffectMiscValue[0]": spec["misc"],
                "EffectMultipleValue[0]": 1.0})
    for i in range(3):
        row[f"EffectChainAmplitude[{i}]"] = 1.0
    if spec["duration"]:
        row["DurationIndex"] = identity
        duration = spec["duration"] * 1000
        additions["SpellDuration"].append(dict(ID=identity, Duration=duration,
                                               DurationPerLevel=0, MaxDuration=duration))
    row.update({"Name_Lang[0]": spec["name"], "Description_Lang[0]": spec["description"],
                "AuraDescription_Lang[0]": spec["description"] if spec["duration"] else ""})
    additions["Spell"].append(row)
    icon = displays.rows[donor["displayid"]]["InventoryIcon[0]"]
    additions["SpellIcon"].append(dict(ID=identity, TextureFilename="Interface\\Icons\\" + icon))
    reward["icon"] = icon


def main():
    objects = catalogue()
    assert not (ROOT / "Reports/Data.json").exists(), "Keep the reviewed preparation baseline"
    required = {r["reward"]["donor"] for r in objects if r["reward"]}
    required |= {r["item"] for obj in objects for r in obj["supplies"]}
    stock = query("SELECT * FROM item_template WHERE entry IN (" + ",".join(map(str, sorted(required))) + ")")
    donors = {r["entry"]: r for r in stock}
    assert donors.keys() == required, required - donors.keys()
    save(ROOT / "Stock_Donors.json", stock)
    for table, key, lower, upper in (("item_template", "entry", FIRST, LAST),
                                    ("gameobject_template", "entry", FIRST, LAST),
                                    ("world_discovery_template", "entry", FIRST, LAST),
                                    ("spell_dbc", "ID", FIRST_SPELL, FIRST_SPELL + 5)):
        assert not query(f"SELECT `{key}` FROM `{table}` WHERE `{key}` BETWEEN {lower} AND {upper}"), table
    names = ["Spell", "SpellDuration", "SpellIcon", "Item", "GameObjectDisplayInfo", "ItemDisplayInfo"]
    with Effective(CLIENTS["chromiecraft"]) as client:
        tables = {}
        for name in names:
            raw, source = client.read("DBFilesClient\\" + name + ".dbc")
            baseline = ROOT / "Baseline" / (name + ".dbc")
            baseline.parent.mkdir(parents=True, exist_ok=True)
            baseline.write_bytes(raw)
            tables[name] = DBC(name, raw)
    assets.prepare(objects, donors)
    additions = {name: [] for name in names if name != "ItemDisplayInfo"}
    items, gameobjects, loot, discoveries, bonuses = [], [], [], [], []
    equipment_pool = [v for v in load(ROOT / "equipment_donors.json")
                      if v["entry"] < 100000 and v["Quality"] == 2 and v.get("DisenchantID", 0)]
    kinds = {1: "Head", 2: "Neck", 11: "Ring", 12: "Trinket", 14: "Shield", 17: "Two-Hand Weapon",
             13: "One-Hand Weapon", 21: "Main Hand"}
    for obj in objects:
        identity = obj["entry"]
        display = blank(tables["GameObjectDisplayInfo"])
        display.update(ID=obj["display"], ModelName=obj["member"].replace("/", "\\"))
        for i, axis in enumerate("XYZ"):
            display["GeoBoxMin" + axis], display["GeoBoxMax" + axis] = obj["bounds"][0][i], obj["bounds"][1][i]
        additions["GameObjectDisplayInfo"].append(display)
        gameobjects.append(dict(entry=identity, type=3, displayId=obj["display"], name=obj["name"],
                                castBarCaption="Search", size=obj["scale"], Data0=1689, Data1=identity,
                                Data2=0, Data3=1, Data9=0, Data12=1, Data15=0, VerifiedBuild=12340))
        discoveries.append(dict(entry=identity, min_xp=2, max_xp=12, enabled=1))
        reward = obj["reward"]
        if reward:
            donor = donors[reward["donor"]]
            item = dict(donor)
            for key in item:
                if re.match(r"^(stat_type|stat_value|dmg_min|dmg_max|dmg_type|spell|socket)", key):
                    item[key] = 0
            resets = dict(entry=identity, name=reward["name"], Quality=2, Flags=0, FlagsExtra=0,
                          BuyCount=1, BuyPrice=0, SellPrice=reward["level"] * 15, ItemLevel=reward["level"] + 5,
                          RequiredLevel=reward["level"], AllowableClass=-1, AllowableRace=-1,
                          RequiredSkill=0, RequiredSkillRank=0, requiredspell=0, requiredhonorrank=0,
                          RequiredCityRank=0, RequiredReputationFaction=0, RequiredReputationRank=0,
                          maxcount=0, stackable=1, ContainerSlots=0, ScalingStatDistribution=0,
                          ScalingStatValue=0, armor=reward.get("armor", 0), block=reward.get("block", 0),
                          holy_res=0, fire_res=0, nature_res=0, frost_res=0, shadow_res=0, arcane_res=0,
                          bonding=1, description="", PageText=0, LanguageID=0, PageMaterial=0,
                          startquest=0, lockid=0, RandomProperty=0,
                          RandomSuffix=0, itemset=0, area=0, Map=0, BagFamily=0, TotemCategory=0,
                          socketBonus=0, GemProperties=0, RequiredDisenchantSkill=1, FoodType=0,
                          ScriptName="", duration=0, ItemLimitCategory=0, HolidayId=0, flagsCustom=0,
                          ArmorDamageModifier=0, ammo_type=0, RangedModRange=0, minMoneyLoot=0, maxMoneyLoot=0,
                          VerifiedBuild=12340)
            assert not set(resets) - item.keys(), set(resets) - item.keys()
            item.update(resets)
            if reward.get("trinket"):
                item.update({"class": 4, "subclass": 0, "InventoryType": 12, "MaxDurability": 0, "delay": 0})
            elif item["class"] == 2:
                item.update(dmg_min1=reward["damage"][0], dmg_max1=reward["damage"][1],
                            delay=reward["delay"], MaxDurability=40)
            else:
                item["delay"] = 0
                item["MaxDurability"] = 35 if item["InventoryType"] in (1, 14) else 0
            for i, (kind, value) in enumerate(reward["stats"], 1):
                item["stat_type" + str(i)], item["stat_value" + str(i)] = kind, value
            options = [v for v in equipment_pool if v["class"] == item["class"]
                       and (v["ItemLevel"] <= 20) == (item["ItemLevel"] <= 20)]
            assert options, (identity, "No native disenchant bracket")
            reference = min(options, key=lambda v: (abs(v["ItemLevel"] - item["ItemLevel"]), v["entry"]))
            item["DisenchantID"] = reference["DisenchantID"]
            item["RequiredDisenchantSkill"] = reference["RequiredDisenchantSkill"]
            if "use" in reward:
                spell(additions, donor, reward, tables["ItemDisplayInfo"], tables)
                item.update(spellid_1=reward["spell"], spelltrigger_1=0, spellcharges_1=0,
                            spellcooldown_1=120000, spellcategory_1=1141, spellcategorycooldown_1=20000)
                bonuses.append(dict(entry=reward["spell"], direct_bonus=0, dot_bonus=0, ap_bonus=0,
                                    ap_dot_bonus=0, comments=reward["name"] + " - fixed discovery utility"))
            items.append(item)
            reward.update(description=item_description(item, reward.get("use")),
                          kind=kinds.get(item["InventoryType"], "Equipment"), display=item["displayid"])
            additions["Item"].append(dict(ID=identity, ClassID=item["class"], SubclassID=item["subclass"],
                                           Sound_Override_Subclassid=item["SoundOverrideSubclass"],
                                           Material=item["Material"], DisplayInfoID=item["displayid"],
                                           InventoryType=item["InventoryType"], SheatheType=item["sheath"]))
            loot.append(dict(Entry=identity, Item=identity, Reference=0, Chance=100, QuestRequired=0,
                             LootMode=1, GroupId=0, MinCount=1, MaxCount=1, Comment=obj["name"]))
        for supply in obj["supplies"]:
            item = donors[supply["item"]]
            assert item["RequiredLevel"] <= obj["level"], (identity, item["entry"], "Reward level mismatch")
            loot.append(dict(Entry=identity, Item=supply["item"], Reference=0, Chance=supply["chance"],
                             QuestRequired=0, LootMode=1, GroupId=0, MinCount=supply["low"],
                             MaxCount=supply["high"], Comment=obj["name"]))
    assert all(any(r["Chance"] == 100 for r in loot if r["Entry"] == obj["entry"]) for obj in objects)
    assert len({tuple((r["Item"], r["Chance"], r["MinCount"], r["MaxCount"])
                      for r in loot if r["Entry"] == obj["entry"]) for obj in objects}) == 60
    for name, rows in additions.items():
        for row in rows:
            assert set(row) <= {field[0] for field in tables[name].fields}, (name, "Unknown DBC field")
            assert row["ID"] not in tables[name].rows, (name, row["ID"], "DBC collision")
            tables[name].put(row)
        tables[name].verify_preserved()
        path = ROOT / "Payload/Client/DBFilesClient" / (name + ".dbc")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(tables[name].encode())
    sql = ["-- Sixty low-level World Discoveries: scenery, loose equipment and small statues.\n",
           "-- Additive templates only. Existing spawns, rewards and saved discovery claims are unchanged.\n",
           "-- Six item-use spells are defined in the DBCs, with no new spell_dbc overrides.\n",
           "START TRANSACTION;\n"]
    for table, rows, key in (("item_template", items, "entry"), ("spell_bonus_data", bonuses, "entry"),
                             ("gameobject_template", gameobjects, "entry"),
                             ("gameobject_loot_template", loot, "Entry"),
                             ("world_discovery_template", discoveries, "entry")):
        identities = sorted({r[key] for r in rows})
        for i in range(0, len(identities), 10):
            sql.append(f"DELETE FROM `{table}` WHERE `{key}` IN (" +
                       ", ".join(map(str, identities[i:i + 10])) + ");\n")
        sql.append(insert(table, rows))
    sql.append("COMMIT;\n")
    target = REPO / "data/sql/updates/pending_db_world" / MIGRATION
    target.write_text("".join(sql), encoding="utf-8", newline="\n")
    copy = ROOT / "Payload/Server/Data/data/sql/updates/db_world" / MIGRATION
    copy.parent.mkdir(parents=True, exist_ok=True)
    copy.write_bytes(target.read_bytes())
    save(ROOT / "Payload/DBC_Additions.json", additions)
    save(ROOT / "Reports/Data.json", dict(objects=objects, items=items, gameobjects=gameobjects,
                                         loot=loot, discoveries=discoveries, bonuses=bonuses,
                                         sql=str(target), sql_sha256=digest(target), permanent_spawns=0))
    print(f"Prepared {len(objects)} discoveries, {len(items)} uncommon items, six spells and {len(loot)} loot rows.")


if __name__ == "__main__":
    main()
