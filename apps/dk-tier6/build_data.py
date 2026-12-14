"""Author live-database-derived DK T6 items, exact token exchanges, and private DBC rows."""
from pathlib import Path
import copy
import importlib.util
import json
import math
import re
from audit import ROOT, save, DBC, query

REPO = Path(__file__).resolve().parents[2]
SERVER_DBC = Path(r"F:\Desktop\Dinklepack\Data\dbc")
MIGRATION = REPO / "data/sql/updates/pending_db_world/rev_20261009080000_dk_tier6_gravebound_zz_custom.sql"
THEMES = ("Blood", "Frost", "Unholy")
NAMES = ("Crimson Revenant", "Hoarfrost Reaper", "Viridian Harbinger")
SLOTS = ("Helm", "Shoulders", "Chest", "Gloves", "Legs", "Bracers", "Belt", "Boots")
TOKENS = (31096, 31102, 31090, 31093, 31099, 34852, 34855, 34858)
COSTS = (1521, 1524, 1522, 1520, 1523, 2321, 2325, 2327)
DONORS = ((30974,30980,30976,30970,30978,34442,34547,34568),
          (30972,30979,30975,30969,30977,34441,34546,34569))
DISPLAYS = (161933,161935,161931,161932,161934,161936,161929,161930)
NPC_ENTRY = 931490
GRAVE_ROT_ICON_ID = 981305
DESCRIPTIONS = {
    970350: ("Crimson Court", "Your successful main-hand Death Strike heals you and the two most injured "
        "nearby group allies within 15 yards for 4% of your maximum health. Can occur once every 6 sec."),
    970351: ("Deathless Reign", "A lethal hit is fully absorbed and heals you for 35% of your maximum health. "
        "You then take 20% less damage for 6 sec. Can occur once every 90 sec."),
    970352: ("Rimeblade Rhythm", "Alternating successful main-hand Obliterate and Frost Strike within 8 sec. "
        "increases your Strength by 12% for 8 sec."),
    970353: ("Whiteout", "Your main-hand Obliterate critical strikes create a blizzard around you for 8 sec., "
        "dealing Frost damage equal to 30% of your attack power every 2 sec. to up to 5 enemies within 8 yards. "
        "Can occur once every 15 sec."),
    970354: ("Grave Rot", "Your successful main-hand Scourge Strike infects its living target with Grave Rot, "
        "a disease dealing Shadow damage equal to 10% of your attack power every 2 sec. for 8 sec."),
    970355: ("Contagion Crown", "Death Coil damage against a living target with your Grave Rot consumes that "
        "disease, deals its remaining damage immediately, and infects up to 4 other enemies within 8 yards "
        "with Grave Rot. Can occur once every 4 sec."),
    970356: ("Crimson Court", "Healing from Crimson Court."),
    970357: ("Deathless Reign", "Restores 35% of your maximum health."),
    970358: ("Deathless Reign", "Damage taken reduced by 20%."),
    970359: ("Deathless Repose", "Deathless Reign cannot rescue you again yet."),
    970360: ("Rimeblade Rhythm", "Strength increased by 12%."),
    970361: ("Obliterate Memory", ""),
    970362: ("Frost Strike Memory", ""),
    970363: ("Whiteout", "A blizzard damages up to 5 enemies within 8 yards every 2 sec."),
    970364: ("Whiteout", "Frost damage from Whiteout."),
    970365: ("Grave Rot", "Shadow damage every 2 sec."),
    970366: ("Contagion Crown", "The remaining damage of Grave Rot erupts immediately."),
}


def make_items(baseline):
    donors = {int(row["entry"]):row for row in baseline["tier6"]}
    items, plan, vendors = [], [], []
    for ti, theme in enumerate(THEMES):
        for si, slot in enumerate(SLOTS):
            donor = DONORS[0 if ti == 0 else 1][si]
            row = copy.deepcopy(donors[donor])
            identity = 931400 + ti*8 + si
            name = NAMES[ti] + " " + ("Pauldrons" if slot == "Shoulders" else
                "Battleplate" if slot == "Chest" else "Gauntlets" if slot == "Gloves" else
                "Legplates" if slot == "Legs" else "Girdle" if slot == "Belt" else
                "Greaves" if slot == "Boots" else slot)
            row.update(entry=identity, name=name, displayid=identity, itemset=9330+ti,
                AllowableClass=32, AllowableRace=-1, Flags=4096, FlagsExtra=0, BuyPrice=0,
                Quality=4, RequiredLevel=70, bonding=1, maxcount=0, stackable=1, BuyCount=1,
                description="", ScriptName="", RequiredSkill=0, RequiredSkillRank=0,
                requiredspell=0, RequiredReputationFaction=0, RequiredReputationRank=0,
                ScalingStatDistribution=0, ScalingStatValue=0, RandomProperty=0, RandomSuffix=0,
                ItemLimitCategory=0, VerifiedBuild=12340)
            stats = {}
            for i in range(1,11):
                stat, value = int(row[f"stat_type{i}"]), int(row[f"stat_value{i}"])
                if value:
                    stats[stat] = stats.get(stat,0)+value
                row[f"stat_type{i}"] = row[f"stat_value{i}"] = 0
            original_stats = dict(stats)
            if ti == 0:
                if 15 in stats:
                    stats[37] = stats.get(37,0) + stats.pop(15)  # Shield block rating -> expertise.
                if 48 in stats:
                    stats[4] = stats.get(4,0) + round(stats.pop(48)/3)  # Block-value budget -> strength.
            else:
                if 44 in stats:
                    target = (31,36,37,36,36,37,36,36)[si] if ti == 1 else 36
                    stats[target] = stats.get(target,0) + stats.pop(44)
                if ti == 2 and 32 in stats:
                    shift = stats[32]//3
                    stats[32] -= shift
                    stats[36] = stats.get(36,0) + shift
                if si >= 6:
                    shift = 12 if si == 6 else 14
                    stats[32] -= shift
                    stats[7] = stats.get(7,0)+shift*3//2
            assert not (set(stats) & {5,6,15,48}) and all(v>0 for v in stats.values())
            for i,(stat,value) in enumerate(stats.items(),1):
                row[f"stat_type{i}"] = stat
                row[f"stat_value{i}"] = value
            for i in range(1,6):
                for key in ("spellid", "spelltrigger", "spellcharges", "spellppmRate", "spellcategory"):
                    row[f"{key}_{i}"] = 0
                row[f"spellcooldown_{i}"] = row[f"spellcategorycooldown_{i}"] = -1
            items.append(row)
            plan.append(dict(theme=theme, set_name=NAMES[ti], slot=slot, donor=donor,
                item=row, original_stats=original_stats, stats=stats, token=TOKENS[si], cost=COSTS[si]))
            for vendor in ((23381,NPC_ENTRY) if si<5 else (25976,NPC_ENTRY)):
                vendors.append(dict(entry=vendor,slot=0,item=identity,maxcount=0,incrtime=0,
                    ExtendedCost=COSTS[si],VerifiedBuild=12340))
    return items, plan, vendors


def display_rows():
    family = json.loads((ROOT/"Native_Audit/Effective_DBC_Families.json").read_text())
    texture_maps = json.loads((ROOT/"Visuals/Texture_Contract.json").read_text())["maps"]
    rows = []
    for ti, (theme,color) in enumerate(zip(THEMES,("red","blue","green"))):
        mapping = texture_maps[theme]
        for si, identity in enumerate(DISPLAYS):
            row = dict(family[str(identity)])
            row["ID"] = 931400+ti*8+si
            if SLOTS[si] == "Helm":
                row["HelmetGeosetVis[0]"] = 9330
                row["HelmetGeosetVis[1]"] = 9331
            for i in range(2):
                if row[f"ModelName[{i}]"]:
                    row[f"ModelName[{i}]"] = {
                        "Helm":f"DKT6_{theme}_Helm.mdx",
                        "Shoulders":f"DKT6_{theme}_"+("LShoulder" if i==0 else "RShoulder")+".mdx",
                        "Gloves":f"collections_dkt6_{theme}_vu_f.mdx",
                        "Belt":f"DKT6_{theme}_Buckle.mdx",
                        # Native family collections contain only 4xx glove sections, no boot geometry.
                        "Boots":"",
                    }[SLOTS[si]]
                    if SLOTS[si] == "Boots":
                        row[f"ModelTexture[{i}]"] = ""
                    else:
                        folder = {"Helm":"head","Shoulders":"shoulder","Gloves":"collections","Belt":"waist"}[SLOTS[si]]
                        old = f"item\\objectcomponents\\{folder}\\" + row[f"ModelTexture[{i}]"].replace("_blue", "_"+color)+".blp"
                        row[f"ModelTexture[{i}]"] = Path(mapping[old].replace("\\","/")).stem
            old_icon = "interface\\icons\\"+row["InventoryIcon[0]"].lower()+".blp"
            row["InventoryIcon[0]"] = Path(mapping[old_icon].replace("\\","/")).stem
            for i in range(8):
                if row[f"Texture[{i}]"]:
                    row[f"Texture[{i}]"] = row[f"Texture[{i}]"].replace("plate_raiddeathknight_s_01_blue_",f"DKT6_{theme}_")
            rows.append(row)
    return rows


def spell_rows():
    dbc = DBC("Spell", (SERVER_DBC/"Spell.dbc").read_bytes())
    result = []
    for identity,(name,description) in DESCRIPTIONS.items():
        row = dict(dbc.rows[600700])
        row.update(ID=identity, Attributes=448 if identity<=970355 else 0,
            DurationIndex=21 if identity<=970355 else 0, ProcTypeMask=0,ProcChance=100,ProcCharges=0,
            SpellClassSet=15 if identity<=970355 else 0, SchoolMask=1)
        row["EffectTriggerSpell[0]"] = 0
        row["EffectDieSides[0]"] = 1
        for locale in range(16):
            for stem in ("Name_Lang", "NameSubtext_Lang", "Description_Lang", "AuraDescription_Lang"):
                row[f"{stem}[{locale}]"] = ""
        row["Name_Lang[0]"] = name
        row["Description_Lang[0]"] = description
        row["AuraDescription_Lang[0]"] = description
        icon_donor = 49998 if identity in (970350,970351,970356,970357,970358,970359) else (
            49020 if identity in (970352,970353,970360,970361,970362,970363,970364) else 55078)
        row["SpellIconID"] = dbc.rows[icon_donor]["SpellIconID"]
        if identity in (970354, 970365):
            row["SpellIconID"] = GRAVE_ROT_ICON_ID
        if identity == 970351:
            row["EffectAura[0]"] = 69
            row["EffectMiscValue[0]"] = 127
        elif identity in (970356,970357):
            row.update(AttributesExC=0x10000, RangeIndex=4)
            row["Effect[0]"] = 10
            row["EffectAura[0]"] = 0
            row["ImplicitTargetA[0]"] = 21 if identity==970356 else 1
        elif identity == 970358:
            row.update(DurationIndex=32)
            row["EffectAura[0]"] = 87
            row["EffectBasePoints[0]"] = -21
            row["EffectMiscValue[0]"] = 127
        elif identity == 970359:
            row.update(DurationIndex=23,Attributes=0x80000000,AttributesExC=0x100000)
            row["EffectAura[0]"] = 4
        elif identity == 970360:
            row.update(DurationIndex=31,SchoolMask=16)
            row["EffectAura[0]"] = 137
            row["EffectBasePoints[0]"] = 11
            row["EffectMiscValue[0]"] = 0  # Strength.
        elif identity in (970361,970362):
            row.update(DurationIndex=31,Attributes=384)
            row["EffectAura[0]"] = 4
        elif identity == 970363:
            row.update(DurationIndex=31,SchoolMask=16)
            row["EffectAura[0]"] = 226
            row["EffectAuraPeriod[0]"] = 2000
        elif identity == 970365:
            row.update(DurationIndex=31,SchoolMask=32,RangeIndex=4,DispelType=3,Mechanic=22,
                Attributes=16,AttributesExC=0x10080,AttributesExD=0)
            row["EffectAura[0]"] = 3
            row["EffectAuraPeriod[0]"] = 2000
            row["ImplicitTargetA[0]"] = 6
        elif identity in (970364,970366):
            row.update(SchoolMask=16 if identity==970364 else 32,RangeIndex=4,AttributesExC=0x20010000)
            row["Effect[0]"] = 2
            row["EffectAura[0]"] = 0
            row["ImplicitTargetA[0]"] = 6
            if identity==970364:
                row["SpellVisualID[0]"] = dbc.rows[49184]["SpellVisualID[0]"]
        result.append(row)
    return result


def dbc_contract(items):
    tables = {"Item":[], "ItemSet":[], "ItemDisplayInfo":display_rows(), "Spell":spell_rows(),
              "HelmetGeosetVisData":[], "SpellIcon":[dict(ID=GRAVE_ROT_ICON_ID,
                  TextureFilename=r"Interface\Icons\Spell_DK_GraveRot")]}
    visibility = DBC("HelmetGeosetVisData", (SERVER_DBC/"HelmetGeosetVisData.dbc").read_bytes())
    for identity, donor in ((9330,246), (9331,307)):
        row = dict(visibility.rows[donor], ID=identity)
        # Closed faceplate: hide Broken's facial tendrils, leaving other races' native masks exact.
        for group in (1,2,3):
            row[f"HideGeoset[{group}]"] |= 1 << 14
        tables["HelmetGeosetVisData"].append(row)
    save("DBCs/Helmet_Visibility.json", {str(r["ID"]):r for r in tables["HelmetGeosetVisData"]})
    item_donor = DBC("Item",(SERVER_DBC/"Item.dbc").read_bytes()).rows[931300]
    set_donor = DBC("ItemSet",(SERVER_DBC/"ItemSet.dbc").read_bytes()).rows[9320]
    for item in items:
        row = dict(item_donor)
        row.update(ID=item["entry"],ClassID=4,SubclassID=4,DisplayInfoID=item["displayid"],
            InventoryType=int(item["InventoryType"]),Material=int(item["Material"]),SheatheType=int(item["sheath"]))
        tables["Item"].append(row)
    for ti,name in enumerate(NAMES):
        row = dict(set_donor)
        row.update(ID=9330+ti)
        row["Name_Lang[0]"] = name+" Dreadplate"
        for i in range(17):
            row[f"ItemID[{i}]"] = 931400+ti*8+i if i<8 else 0
        for i in range(8):
            row[f"SetSpellID[{i}]"] = 970350+ti*2+i if i<2 else 0
            row[f"SetThreshold[{i}]"] = 2+i*2 if i<2 else 0
        tables["ItemSet"].append(row)
    for name,rows in tables.items():
        before = DBC(name,(SERVER_DBC/(name+".dbc")).read_bytes())
        for row in rows:
            assert row["ID"] not in before.rows, (name,row["ID"])
    save("DBCs/Owned_Rows.json", tables)
    return tables


def sql_literal(value, column):
    if value is None:
        return "NULL"
    if any(word in column["Type"] for word in ("char","text","blob")):
        assert "\\" not in str(value)
        return "'"+str(value).replace("'","''")+"'"
    assert re.fullmatch(r"-?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?",str(value)), value
    return str(value)


def make_npc(baseline, vendors):
    template = dict(json.loads((ROOT/"Database/Halduron_Template.json").read_text())[0])
    template.update(entry=NPC_ENTRY, name="Veyra Dawnforged", subname="Tier 6 Armorer", npcflag=128,
        unit_class=1, unit_flags2=0, gossip_menu_id=0, ScriptName="", VerifiedBuild=12340)
    spawn = dict(json.loads((ROOT/"Database/Halduron_Spawn.json").read_text())[0])
    # Three yards to Halduron's left, with his orientation and visibility phase.
    theta = spawn["orientation"]+math.pi/2
    spawn.update(guid=NPC_ENTRY, id=NPC_ENTRY, equipment_id=0, position_x=spawn["position_x"]+3*math.cos(theta),
        position_y=spawn["position_y"]+3*math.sin(theta), VerifiedBuild=12340,
        Comment="DK Tier 6 armorer - female Eredar in helmet-free Onslaught armor")
    spatial = json.loads((ROOT/"Database/Vendor_Spatial_Inspection.json").read_text(encoding="utf-8-sig"))
    floors = [s for s in spatial["geometry"]["collision_surfaces"] if s["usable_floor"]
              and abs(s["z"]-spawn["position_z"])<1]
    assert len(floors)==1 and floors[0]["slope_degrees"]<5
    spawn.update(position_z=floors[0]["z"]+0.02, zoneId=4080, areaId=4094)
    model = dict(json.loads((ROOT/"Database/Halduron_Model.json").read_text())[0])
    race = DBC("ChrRaces", (SERVER_DBC/"ChrRaces.dbc").read_bytes()).rows[26]
    model.update(CreatureID=NPC_ENTRY, CreatureDisplayID=race["FemaleDisplayId"], VerifiedBuild=12340)
    outfit = dict(json.loads((ROOT/"Database/Existing_Eredar_Outfit.json").read_text())[0])
    outfit.update(entry=NPC_ENTRY, head=0, body=0, back=0, tabard=0)
    donor_items = {int(r["entry"]):r for r in baseline["tier6"]}
    # The later Sunwell T6 belt/boots use a different red/silver appearance. Dress the NPC
    # in the matching Black Temple offpieces from the native Onslaught visual family.
    donor_items.update({int(r["entry"]):r for r in json.loads(
        (ROOT/"Database/NPC_Offpiece_Donors.json").read_text())})
    equipment = {}
    for field, item in zip(("shoulders","chest","waist","legs","feet","wrists","hands"),
                           (30979,30975,32333,30977,32345,32232,30969)):
        outfit[field] = int(donor_items[item]["displayid"])
        equipment[field] = dict(item=item, name=donor_items[item]["name"], display=outfit[field])
    stock = json.loads((ROOT/"Database/Halduron_Stock_Before.json").read_text())
    assert len(stock)==164
    overflow = [{k:v for k,v in r.items() if k!="name"} for r in stock[150:]]
    assert len(overflow)==14
    vendors.extend(dict(r, entry=NPC_ENTRY) for r in overflow)
    save("Database/Vendor_Plan.json", dict(entry=NPC_ENTRY, name=template["name"], spawn=spawn,
        outfit=outfit, equipment=equipment, old_vendor=37527, original_stock=164, remaining_stock=150,
        overflow=overflow, moved_names=[r["name"] for r in stock[150:]], new_stock=38))
    return dict(creature_template=[template], creature_template_model=[model], creature=[spawn],
                mod_dress_npc_outfit=[outfit])


def make_sql(items, plan, vendors, npc):
    bindings = [dict(spell_id=i,ScriptName="spell_dk_tier6_set_bonus") for i in (970350,970352,970353,970354,970355)]
    bindings += [dict(spell_id=i,ScriptName=name) for i,name in ((970351,"spell_dk_tier6_deathless"),
        (970363,"spell_dk_tier6_whiteout"),(970365,"spell_dk_tier6_rot"))]
    proc_cols = [x["Field"] for x in query("SHOW COLUMNS FROM spell_proc")]
    procs = [dict(zip(proc_cols,values)) for values in (
        (970350,0,15,16,0,0,16,1,2,0,0,0,0,100,6000,0),
        (970352,0,15,0,131076,0,16,1,2,0,0,0,0,100,0,0),
        (970353,0,15,0,131072,0,16,1,2,2,0,0,0,100,15000,0),
        (970354,0,15,0,134217728,0,16,1,2,0,0,0,0,100,0,0),
        (970355,0,15,8192,0,0,65536,1,2,0,2,0,0,100,4000,0),
    )]
    bonuses = [dict(entry=i,direct_bonus=0,dot_bonus=0,ap_bonus=0,ap_dot_bonus=0,
        comments="DK T6 - "+DESCRIPTIONS[i][0]+" - scripted amount") for i in (970356,970357,970364,970365,970366)]
    names = [dict(entry=i["entry"],name=i["name"],InventoryType=i["InventoryType"],VerifiedBuild=12340) for i in items]
    payload = dict(item_template=items,**npc,npc_vendor=vendors,item_set_names=names,
                   spell_script_names=bindings,spell_proc=procs,spell_bonus_data=bonuses)
    sql = ["-- DK Tier 6: eight pieces per spec, native non-mythic Dreadwake artwork, shared Vanquisher tokens.",
           "-- Existing T4/T5 data and unrelated vendor stock are preserved.","START TRANSACTION;",
           "DROP TEMPORARY TABLE IF EXISTS `_dk6_guard`;",
           "CREATE TEMPORARY TABLE `_dk6_guard` (`id` INT PRIMARY KEY) ENGINE=InnoDB;",
           "DELETE FROM `_dk6_guard`;", "INSERT INTO `_dk6_guard` VALUES (1);"]
    keys = {"item_template":["entry"],"npc_vendor":["entry","item","ExtendedCost"],"item_set_names":["entry"],
            "spell_script_names":["spell_id","ScriptName"],"spell_proc":["SpellId"],"spell_bonus_data":["entry"],
            "creature_template":["entry"], "creature_template_model":["CreatureID","Idx"],
            "creature":["guid"], "mod_dress_npc_outfit":["entry"]}
    selectors = {"item_template":"`entry` BETWEEN 931400 AND 931423", "npc_vendor":"`item` BETWEEN 931400 AND 931423",
        "item_set_names":"`entry` BETWEEN 931400 AND 931423", "spell_script_names":"ABS(`spell_id`) BETWEEN 970350 AND 970366",
        "spell_proc":"ABS(`SpellId`) BETWEEN 970350 AND 970366", "spell_bonus_data":"`entry` BETWEEN 970350 AND 970366",
        "creature_template":f"`entry`={NPC_ENTRY}", "creature_template_model":f"`CreatureID`={NPC_ENTRY}",
        "creature":f"(`guid`={NPC_ENTRY} OR `id`={NPC_ENTRY})", "mod_dress_npc_outfit":f"`entry`={NPC_ENTRY}"}
    selectors["npc_vendor"] = "("+selectors["npc_vendor"]+f" OR `entry`={NPC_ENTRY})"
    for table,rows in payload.items():
        columns = query("SHOW COLUMNS FROM `"+table+"`")
        stage = "_dk6_"+table
        assert all(set(r) == {c["Field"] for c in columns} for r in rows), table
        sql += [f"DROP TEMPORARY TABLE IF EXISTS `{stage}`;",
                f"CREATE TEMPORARY TABLE `{stage}` LIKE `{table}`;",f"DELETE FROM `{stage}`;",
                f"INSERT INTO `{stage}` ("+", ".join("`"+c["Field"]+"`" for c in columns)+") VALUES"]
        for i,row in enumerate(rows):
            sql.append("("+", ".join(sql_literal(row[c["Field"]],c) for c in columns)+")"+(";" if i==len(rows)-1 else ","))
        join = " AND ".join(f"`a`.`{k}`=`b`.`{k}`" for k in keys[table])
        equal = " AND ".join(f"`a`.`{c['Field']}` <=> `b`.`{c['Field']}`" for c in columns)
        qualified = re.sub(r"`([^`]+)`",r"`a`.`\1`",selectors[table])
        sql += ["DELETE FROM `_dk6_guard` WHERE `id`=2;", "INSERT INTO `_dk6_guard` (`id`)",
            f"SELECT 1 WHERE EXISTS (SELECT 1 FROM `{table}` AS `a` LEFT JOIN `{stage}` AS `b` ON {join}",
            f"WHERE {qualified} AND (`b`.`{keys[table][0]}` IS NULL OR NOT ({equal})));" ]
    sql += ["DELETE FROM `_dk6_guard` WHERE `id`=2;", "INSERT INTO `_dk6_guard` (`id`)",
            "SELECT 1 WHERE EXISTS (SELECT 1 FROM `spell_dbc` WHERE `Id` BETWEEN 970350 AND 970366);",
            "DELETE FROM `_dk6_guard` WHERE `id`=2;", "INSERT INTO `_dk6_guard` (`id`)",
            "SELECT 1 WHERE (SELECT COUNT(*) FROM `item_template` WHERE `entry` IN ("+",".join(map(str,TOKENS))+
            ") AND (`AllowableClass` & 1160)=1160)<>8;"]
    overflow = json.loads((ROOT/"Database/Vendor_Plan.json").read_text())["overflow"]
    moved_ids = ",".join(str(r["item"]) for r in overflow)
    def guard(condition):
        sql.extend(["DELETE FROM `_dk6_guard` WHERE `id`=2;", "INSERT INTO `_dk6_guard` (`id`)",
                    "SELECT 1 WHERE "+condition+";"])
    guard(f"(SELECT COUNT(*) FROM `npc_vendor` WHERE `entry`=37527 AND `item` NOT IN ({moved_ids}))<>150")
    guard(f"(SELECT COUNT(*) FROM `npc_vendor` WHERE `entry` IN (37527,{NPC_ENTRY}) AND `item` IN ({moved_ids}))<>14")
    guard(f"EXISTS (SELECT 1 FROM `npc_vendor` WHERE `entry` IN (37527,{NPC_ENTRY}) AND `item` IN ({moved_ids}) "
          "GROUP BY `item` HAVING COUNT(*)<>1)")
    fields = ("slot", "item", "maxcount", "incrtime", "ExtendedCost", "VerifiedBuild")
    equal = " AND ".join(f"`a`.`{k}` <=> `b`.`{k}`" for k in fields)
    guard(f"EXISTS (SELECT 1 FROM `npc_vendor` AS `a` LEFT JOIN `_dk6_npc_vendor` AS `b` "
          f"ON `b`.`entry`={NPC_ENTRY} AND `a`.`item`=`b`.`item` AND `a`.`ExtendedCost`=`b`.`ExtendedCost` "
          f"WHERE `a`.`entry`=37527 AND `a`.`item` IN ({moved_ids}) AND (`b`.`item` IS NULL OR NOT ({equal})))")
    sql += [f"DELETE FROM `npc_vendor` WHERE `entry`=37527 AND `item` IN ({moved_ids});"]
    for table in payload:
        sql += [f"DELETE FROM `{table}` WHERE {selectors[table]};",
                f"INSERT INTO `{table}` SELECT * FROM `_dk6_{table}`;"]
    sql += ["UPDATE `item_template` SET `AllowableClass`=`AllowableClass` | 32 WHERE `entry` IN ("+
            ",".join(map(str,TOKENS))+");", "COMMIT;"]
    spec = importlib.util.spec_from_file_location("sql_formatter",
        r"G:\WoW Stuff\Tools-master\DK_Tier5_Necrotic_Boneplate_20261007\Itemization\author_sql.py")
    formatter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(formatter)
    MIGRATION.write_text(formatter.wrap("\n".join(sql)),encoding="utf-8",newline="\n")
    save("Database/Payload.json",payload)
    save("Database/Item_Plan.json",plan)
    return {table:len(rows) for table,rows in payload.items()}


def main():
    baseline = json.loads((ROOT/"Database/Baseline.json").read_text())
    items,plan,vendors = make_items(baseline)
    npc = make_npc(baseline, vendors)
    tables = dbc_contract(items)
    sql_counts = make_sql(items,plan,vendors,npc)
    print(json.dumps(dict(sql=sql_counts,dbc={k:len(v) for k,v in tables.items()},migration=str(MIGRATION))))


if __name__ == "__main__":
    main()
