"""Build role-specific ilvl-138 rewards from the live server's native TBC stat records."""

import math
from woe_loot import ROOT, common
from catalog import FAMILIES, SLOTS, WEAPONS, TRINKETS

NAMES = ("Helm", "Shoulders", "Vestments", "Bracers", "Gloves", "Belt", "Leggings", "Boots")


def stats(row):
    return {row[f"stat_type{i}"]: row[f"stat_value{i}"] for i in range(1, 11) if row[f"stat_value{i}"]}


def suitable(row, role):
    s = stats(row)
    if 35 in s or any(row.get(k, 0) for k in ("RandomProperty", "RandomSuffix", "ScalingStatDistribution")):
        return False
    if any(row[f"spellid_{i}"] for i in range(1, 6)):
        return False
    if role in ("caster", "healer"):
        return s.get(45, 0) > 0 and s.get(5, 0) > 0 and not any(k in s for k in (3, 4, 12, 13, 14, 15, 38, 48))
    if role == "agility":
        return (s.get(3, 0) > 0 or s.get(38, 0) > 0) and not any(k in s for k in (4, 12, 13, 14, 15, 45, 48))
    if role == "strength":
        return s.get(4, 0) > 0 and not any(k in s for k in (5, 6, 12, 13, 14, 15, 45, 48))
    return s.get(12, 0) > 0 and not any(k in s for k in (5, 6, 45))


def author():
    data = common.load(ROOT / "Audit/Database.json")
    references = {r["entry"]: r for r in data["references"]}
    existing = {r["entry"]: r for r in data["existing_items"]}
    appearances = {r["entry"]: r for r in data["candidates"]}
    bt = {r["entry"] for r in data["loot_items"] if r["entry"] < 60000}
    rows = []

    def make(identity, appearance, reference, name, role, family=None):
        old = reference
        row = dict(old)
        row.update(
            entry=identity,
            name=name,
            displayid=identity,
            Quality=4,
            ItemLevel=138,
            RequiredLevel=70,
            bonding=1,
            AllowableClass=-1,
            AllowableRace=-1,
            RequiredDisenchantSkill=300,
            DisenchantID=67,
            Flags=4096,
            FlagsExtra=0,
            flagsCustom=0,
            itemset=0,
            maxcount=0,
            stackable=1,
            BuyCount=1,
            RandomProperty=0,
            RandomSuffix=0,
            ScalingStatDistribution=0,
            ScalingStatValue=0,
            ItemLimitCategory=0,
            RequiredSkill=0,
            RequiredSkillRank=0,
            requiredspell=0,
            RequiredReputationFaction=0,
            RequiredReputationRank=0,
            requiredhonorrank=0,
            RequiredCityRank=0,
            area=0,
            Map=0,
            ScriptName="",
            description="",
            VerifiedBuild=12340,
            BuyPrice=0,
        )
        # Inventory class follows the installed donor model, not a differently shaped stat reference.
        for key in ("class", "subclass", "InventoryType", "Material", "sheath"):
            row[key] = appearance[key]
        # Imported modern one-handed models also fit native main-hand weapons.
        # Retain the TBC hand restriction and its spellpower budget.
        if appearance["InventoryType"] == 13 and old["InventoryType"] == 21:
            row["InventoryType"] = 21
        ratio = 138 / old["ItemLevel"]
        factor = ratio**1.5
        for i in range(1, 11):
            row[f"stat_value{i}"] = max(1, math.floor(old[f"stat_value{i}"] * factor)) if old[f"stat_value{i}"] else 0
        for key in ("armor", "block", "SellPrice"):
            row[key] = math.floor(old[key] * ratio)
        for key in ("dmg_min1", "dmg_max1", "dmg_min2", "dmg_max2"):
            row[key] = round(old[key] * ratio, 2)
        # Retain native sockets/bonuses: they already consume the reference item's stat budget.
        # Use proc-free references, including the former Illidan shield and healing-mace copies.
        # Lowering their displayed item level alone would retain the full signature proc power.
        if row["InventoryType"] != 12:
            for i in range(1, 6):
                assert row[f"spellid_{i}"] == 0, (identity, "Unexpected equip/use effect")
            assert all(v <= stats(old).get(k, 0) for k, v in stats(row).items()), identity
        assert row["dmg_max1"] <= old["dmg_max1"] and row["armor"] <= old["armor"]
        rows.append(
            dict(
                item=row,
                appearance=appearance["entry"],
                appearance_name=appearance["name"],
                reference=old["entry"],
                reference_name=old["name"],
                reference_level=old["ItemLevel"],
                reference_stats=stats(old),
                role=role,
                family=family,
                stat_scale=factor,
                reference_socket_bonus=old["socketBonus"],
            )
        )

    for family in FAMILIES:
        for identity, appearance_id, slot, label, role in zip(
            family["ids"], family["donors"], SLOTS, NAMES, family["roles"]
        ):
            if identity in existing:
                reference = existing[identity]
                name = reference["name"]
            else:
                candidates = [
                    r
                    for r in references.values()
                    if r["class"] == 4
                    and r["subclass"] == family["subclass"]
                    and r["InventoryType"] in ((5, 20) if slot == 5 else (slot,))
                    and r["ItemLevel"] >= 138
                    and suitable(r, role)
                ]

                def order(r):
                    s = stats(r)
                    return (
                        abs(r["ItemLevel"] - 141),
                        0 if r["entry"] in bt else 1,
                        0 if not r["itemset"] else 1,
                        0 if (role != "healer" or (6 in s or 43 in s)) else 1,
                        r["entry"],
                    )

                assert candidates, (family["name"], slot, role)
                reference = min(candidates, key=order)
                name = family["title"] + " " + label
            make(identity, appearances[appearance_id], reference, name, role, family["name"])
    for identity, donor, reference_id, name, role in WEAPONS:
        reference = existing.get(identity) or references[reference_id]
        title = name or reference["name"]
        if identity in (939209, 939210):
            reference = references[{939209: 30889, 939210: 30918}[identity]]
        make(identity, appearances[donor], reference, title, role)
    for identity, reference_id, title, role in TRINKETS:
        reference = references[reference_id]
        make(identity, reference, reference, title, role)
        rows[-1]["item"]["displayid"] = reference["displayid"]
        rows[-1]["item"]["Flags"] = (rows[-1]["item"]["Flags"] & ~0x1000) | 0x80000
        # Native trinket effects are reused, including their cooldowns and NPCBot support.
        # Only passive item stats are normalized; no duplicate spell definitions are introduced.
    assert len(rows) == 50 and len({r["item"]["entry"] for r in rows}) == 50
    common.save(ROOT / "Items.json", rows)
    for r in rows:
        i = r["item"]
        print(
            i["entry"],
            i["name"],
            "<-",
            r["reference"],
            r["reference_name"],
            r["reference_level"],
            r["role"],
            stats(i),
            "proc",
            [i[f"spellid_{n}"] for n in range(1, 6) if i[f"spellid_{n}"]],
        )


if __name__ == "__main__":
    author()
