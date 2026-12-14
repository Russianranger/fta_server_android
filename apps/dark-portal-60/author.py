"""Generate owned level-60 raid records and a narrow repeatable world migration."""
from copy import deepcopy
from pathlib import Path
import math
import sys

from raid60 import common, ROOT, REPO, SQL

MAP = 902
GARRISON_SLOTS = (0, 1, 3, 4, 6, 8, 10, 11, 12, 13, 14, 16)
SLOTS = (1, 3, 5, 9, 10, 6, 7, 8)
SLOT_NAMES = ("Helm", "Shoulders", "Vest", "Bracers", "Gloves", "Belt", "Leggings", "Boots")
WEAPONS = [
    # Donor appearance, native stat reference, name, role.
    (57929, 25952, "Dawnward's Resolve", "Agility sword"),
    (57927, 24464, "Ashtrail Shiv", "Agility dagger"),
    (57928, 31153, "Rift-Cleaver", "Strength axe"),
    (57865, 24378, "Light of the Vanguard", "Healing mace"),
    (61405, 24453, "Riftbinder's Thorn", "Caster dagger"),
    (62458, 25950, "Standard of the Last Watch", "Caster staff"),
    (63787, 25944, "Firststand Greatblade", "Strength greatsword"),
    (61414, 25953, "Gatewatch Longbow", "Agility bow"),
    (66920, 25939, "Cinderweave Wand", "Caster wand"),
    (67061, 28166, "Bulwark of the Vanguard", "Tank shield"),
    (63912, 25828, "Dawnward's Spellguard", "Caster shield"),
]
# Slot-by-slot allocations retain native stat economies; no sockets, resilience or inherited item procs.
STATS = {
    "Riftbinder": [
        [(7,20),(5,20),(45,28),(31,13)], [(7,16),(5,16),(45,22),(6,11)],
        [(7,20),(5,20),(45,28),(6,13)], [(7,11),(5,11),(45,16),(32,8)],
        [(7,16),(5,16),(45,22),(31,10)], [(7,16),(5,16),(45,22),(6,11)],
        [(7,20),(5,20),(45,28),(32,13)], [(7,16),(5,16),(45,22),(6,11)]],
    "Ashtrail": [
        [(7,25),(3,27),(38,42),(31,16)], [(7,19),(3,21),(38,32),(32,12)],
        [(7,25),(3,27),(38,42),(32,16)], [(7,13),(3,14),(38,24),(31,9)],
        [(7,18),(3,21),(38,32),(32,12)], [(7,19),(3,21),(38,32),(31,12)],
        [(7,25),(3,27),(38,42),(31,16)], [(7,19),(3,21),(38,32),(32,12)]],
    "Gatewatch": [
        [(7,23),(3,24),(5,16),(38,36),(31,12)], [(7,18),(3,18),(5,12),(38,28),(32,10)],
        [(7,23),(3,24),(5,16),(38,36),(32,12)], [(7,12),(3,13),(38,24),(31,9)],
        [(7,18),(3,18),(5,12),(38,28),(32,10)], [(7,18),(3,18),(5,12),(38,28),(31,10)],
        [(7,23),(3,24),(5,16),(38,36),(31,12)], [(7,18),(3,18),(5,12),(38,28),(32,10)]],
    "Firststand": [
        [(7,32),(4,24),(12,17),(31,12)], [(7,24),(4,18),(12,13),(32,10)],
        [(7,32),(4,24),(12,17),(32,12)], [(7,18),(4,13),(12,9),(31,7)],
        [(7,24),(4,18),(12,13),(32,10)], [(7,24),(4,18),(12,13),(31,10)],
        [(7,32),(4,24),(12,17),(31,12)], [(7,24),(4,18),(12,13),(32,10)]],
}
ARMOR_ANCHORS = {1: 24481, 2: 24455, 3: 24465, 4: 31152}
ARMOR_SLOT = {1: .8125, 3: .75, 5: 1., 9: .4375, 10: .625, 6: .5625, 7: .875, 8: .6875}
DURABILITY = {1: (50,60,70,80), 3: (50,60,70,80), 5: (80,100,120,135), 9: (30,35,40,45),
              10: (30,35,40,45), 6: (30,35,40,45), 7: (65,75,85,100), 8: (40,45,50,55)}


def blank(table, identity):
    return {name: identity if name == "ID" else "" if kind == "string" else 0
            for name,kind,_ in table.fields}


def localized(row, key, text):
    for i in range(16):
        row[f"{key}[{i}]"] = text if i == 0 else ""
    row[key + "_Mask"] = 16712190


def clear_spells(row):
    for i in range(1,6):
        for field in ("spellid", "spelltrigger", "spellcharges", "spellppmRate", "spellcategory"):
            row[f"{field}_{i}"] = 0
        row[f"spellcooldown_{i}"] = row[f"spellcategorycooldown_{i}"] = -1


def set_stats(row, values):
    for i in range(1,11):
        row[f"stat_type{i}"], row[f"stat_value{i}"] = values[i-1] if i<=len(values) else (0,0)


def base_item(reference, identity, name):
    row = dict(reference)
    row.update(entry=identity, name=name, displayid=identity, Quality=3, ItemLevel=95, RequiredLevel=60,
               bonding=1, AllowableClass=-1, AllowableRace=-1, RequiredDisenchantSkill=225,
               DisenchantID=50, Flags=0, FlagsExtra=0, flagsCustom=0, itemset=0, maxcount=0,
               stackable=1, RandomProperty=0, RandomSuffix=0, ScalingStatDistribution=0, ScalingStatValue=0,
               ItemLimitCategory=0, RequiredSkill=0, RequiredSkillRank=0, requiredspell=0,
               RequiredReputationFaction=0, RequiredReputationRank=0, requiredhonorrank=0, RequiredCityRank=0,
               area=0, Map=0, ScriptName="", description="", VerifiedBuild=12340)
    for i in range(1,4):
        row[f"socketColor_{i}"] = row[f"socketContent_{i}"] = 0
    row["socketBonus"] = row["GemProperties"] = 0
    clear_spells(row)
    return row


def author():
    audit = common.load(ROOT / "Audit/Database.json")
    extra = common.load(ROOT / "Audit/Additional.json")
    assert not audit["allocations"] and not extra["free_access"] and not extra["free_spawns"]
    baseline = common.SERVERS["dinklepack"] / "Data/dbc"
    names = ("Map", "MapDifficulty", "AreaTable", "WorldMapArea", "WorldStateUI", "Light",
             "Achievement", "Achievement_Criteria", "CharTitles", "Spell", "Item", "ItemDisplayInfo")
    tables = {n: common.DBC(n,(baseline / f"{n}.dbc").read_bytes()) for n in names}
    owned = {n: [] for n in names}

    def add(table, row):
        assert row["ID"] not in tables[table].rows, (table,row["ID"],"collision")
        tables[table].put(row)
        owned[table].append(row)

    maprow = dict(tables["Map"].rows[901], ID=MAP, Directory="FtaDarkPortalVanguard", AreaTableID=51900,
                  MaxPlayers=10, ExpansionID=0)
    localized(maprow,"MapName_Lang","Battle for the Dark Portal (Level 60)")
    add("Map",maprow)
    add("MapDifficulty",dict(tables["MapDifficulty"].rows[901],ID=MAP,MapID=MAP,MaxPlayers=10,
                             Difficultystring="RAID_DIFFICULTY_10PLAYER"))
    used_bits = {r["AreaBit"] for r in tables["AreaTable"].rows.values()}
    free_bits = [b for b in range(1,4096) if b not in used_bits][-20:]
    assert len(free_bits)==20
    for i in range(20):
        r = dict(tables["AreaTable"].rows[5100+i],ID=51900+i,ContinentID=MAP,
                 ParentAreaID=51900 if i else 0,AreaBit=free_bits[i],ExplorationLevel=60)
        if not i:
            localized(r,"AreaName_Lang","Dark Portal Vanguard")
        add("AreaTable",r)
    for i,r in enumerate([r for r in tables["WorldMapArea"].rows.values() if r["MapID"]==901]):
        add("WorldMapArea",dict(r,ID=19020+i,MapID=MAP,AreaID=r["AreaID"]+46800 if r["AreaID"] else 0))
    for i,r in enumerate([r for r in tables["WorldStateUI"].rows.values() if r["MapID"]==901]):
        r=dict(r,ID=9020+i,MapID=MAP)
        if i==2: localized(r,"Tooltip_Lang","Protect the eighteen coalition defenders.")
        add("WorldStateUI",r)
    for i,r in enumerate([r for r in tables["Light"].rows.values() if r["ContinentID"]==901]):
        add("Light",dict(r,ID=90200+i,ContinentID=MAP))

    achievements = [
        (60100,939,"Well of Eternity","Defeat Peroth'arn, Queen Azshara and Mannoroth in the Well of Eternity.",
         [(939001,"Peroth'arn"),(939002,"Queen Azshara"),(939003,"Mannoroth")],None),
        (60101,902,"Battle for the Dark Portal (10 player)",
         "Defeat the three Legion commanders in the level 60, 10-player Battle for the Dark Portal.",
         [(68101,"Wrath-Lord Drazkul"),(68102,"Infernus the Siege Breaker"),(68103,"Pit Commander Vorath")],None),
        (60102,901,"Battle for the Dark Portal (25 player)",
         "Defeat the three Legion commanders in the level 70, 25-player Battle for the Dark Portal.",
         [(68001,"Wrath-Lord Drazkul"),(68002,"Infernus the Siege Breaker"),(68003,"Pit Commander Vorath")],None),
        (60103,902,"Our Own Strength (10 player)",
         "Complete the level 60 Battle for the Dark Portal without calling Vindicator Seradus or Warlord Kargan.",
         [],"the Portal Warden"),
        (60104,901,"Our Own Strength (25 player)",
         "Complete the level 70 Battle for the Dark Portal without calling Vindicator Seradus or Warlord Kargan.",
         [],"the Legionbreaker"),
    ]
    criteria_id = 60100
    for ident,mapid,title,description,bosses,reward in achievements:
        row=blank(tables["Achievement"],ident)
        row.update(Faction=-1,Instance_Id=mapid,Category=tables["Achievement"].rows[686 if mapid==902 else 690]["Category"],
                   Points=10 if bosses else 20,Ui_Order=ident,IconID=tables["Achievement"].rows[690]["IconID"],
                   Minimum_Criteria=0 if bosses else 1)
        localized(row,"Title_Lang",title);localized(row,"Description_Lang",description)
        localized(row,"Reward_Lang","Title: "+reward if reward else "")
        add("Achievement",row)
        for boss,name in bosses:
            criterion=blank(tables["Achievement_Criteria"],criteria_id)
            criterion.update(Achievement_Id=ident,Type=0,Asset_Id=boss,Quantity=1,Ui_Order=criteria_id)
            localized(criterion,"Description_Lang",name)
            add("Achievement_Criteria",criterion);criteria_id+=1
        if reward:
            bit=188+ident-60103
            assert all(r["Mask_ID"] != bit for r in tables["CharTitles"].rows.values()) and bit<192
            title_row=blank(tables["CharTitles"],ident)
            title_row["Mask_ID"]=bit
            localized(title_row,"Name_Lang","%s "+reward);localized(title_row,"Name1_Lang","%s "+reward)
            add("CharTitles",title_row)

    # Every new damage/heal number lives in a private DBC spell. No spell_dbc copies are generated.
    spell_sources = [15284,29578,16727,31340,31618,33417,27128,15607,10917,900203,
                     939100,939104,939100,939104,31341]
    for i,source in enumerate(spell_sources):
        row=dict(tables["Spell"].rows[source],ID=902300+i,BaseLevel=60,SpellLevel=60,MaxLevel=0)
        for effect in range(3):row[f"EffectRealPointsPerLevel[{effect}]"]=0.
        amounts={0:(0,110),1:(0,160),2:(2,300),3:(0,400),4:(0,500),5:(0,220),6:(0,700),
                 7:(0,50),8:(0,950),9:(0,140),10:(0,2500),11:(0,2500),12:(0,1250),13:(0,1250),14:(0,125)}
        effect,value=amounts[i]
        row[f"EffectBasePoints[{effect}]"]=value-1;row[f"EffectDieSides[{effect}]"]=1
        if i==3:
            row["EffectTriggerSpell[1]"]=902314
        if i==6:row.update(ManaCost=100,ManaCostPct=0)
        if i==8:row.update(ManaCost=200,ManaCostPct=0)
        if i==9:
            row.update({"Effect[1]":3,"EffectBasePoints[1]":29,"EffectDieSides[1]":1,"ImplicitTargetA[1]":1})
            localized(row,"Description_Lang","Deals $s1 Fire damage, plus $s2 for each additional stack of Gathering Heat.")
        add("Spell",row)
    medical=dict(tables["Spell"].rows[901401],ID=902401,BaseLevel=60,SpellLevel=60)
    medical.update({"EffectBasePoints[0]":2999,"EffectDieSides[0]":1,"Effect[1]":3,
                    "EffectBasePoints[1]":2,"EffectDieSides[1]":1,"ImplicitTargetA[1]":1})
    localized(medical,"Name_Lang","Vanguard Medical Supplies")
    localized(medical,"Description_Lang","Restore $s1 health to up to $s2 wounded expedition defenders. "
              "The expedition shares five uses. May only be used by the raid leader in the level 60 battle.")
    add("Spell",medical)

    references={r["entry"]:r for r in audit["references95"]}
    plans=common.load(ROOT/"Art/Plan.json")
    items=[];design=[]
    def add_item(row,donor,role,boss,reference):
        display=dict(tables["ItemDisplayInfo"].rows[donor["displayid"]],ID=row["entry"])
        add("ItemDisplayInfo",display)
        add("Item",dict(ID=row["entry"],ClassID=row["class"],SubclassID=row["subclass"],
            Sound_Override_Subclassid=row["SoundOverrideSubclass"],Material=row["Material"],
            DisplayInfoID=row["entry"],InventoryType=row["InventoryType"],SheatheType=row["sheath"]))
        items.append(row)
        design.append(dict(id=row["entry"],name=row["name"],appearance=donor["entry"],role=role,
                           boss=boss,group=1 if row["entry"]<902140 else 2,reference=reference))
    for family in plans:
        donors={5 if r["InventoryType"]==20 else r["InventoryType"]:r for r in family["items"]}
        kind=family["index"]+1
        for i,slot in enumerate(SLOTS):
            donor=donors[slot]
            ident=902100+family["index"]*8+i
            reference=references[ARMOR_ANCHORS[kind]]
            row=base_item(reference,ident,family["name"]+" "+SLOT_NAMES[i])
            row.update(InventoryType=donor["InventoryType"],subclass=kind,
                       armor=round(reference["armor"]*ARMOR_SLOT[slot]*95/reference["ItemLevel"]),
                       MaxDurability=DURABILITY[slot][kind-1])
            set_stats(row,STATS[family["name"]][i])
            add_item(row,donor,{1:"Cloth caster/healer",2:"Leather agility",3:"Mail agility",4:"Plate tank"}[kind],
                     68101+(i%3),reference["entry"])
    donors={r["entry"]:r for r in audit["cata_blues"]}
    for i,(appearance,ref,name,role) in enumerate(WEAPONS):
        reference=references[ref];row=base_item(reference,902140+i,name)
        scale=95/reference["ItemLevel"]
        set_stats(row,[(reference[f"stat_type{n}"],max(1,round(reference[f"stat_value{n}"]*scale)))
                       for n in range(1,11) if reference[f"stat_value{n}"]])
        for field in ("dmg_min1","dmg_max1","dmg_min2","dmg_max2"):
            row[field]=round(float(reference[field])*scale,3)
        row["armor"]=round(reference["armor"]*scale)
        if appearance==63912:
            set_stats(row,[(7,18),(5,17),(45,20),(43,4)])
        add_item(row,donors[appearance],role,68101+i%3,ref)
    # A small accessory pool covers casters, healers, tanks and physical damage without diluting armor groups.
    for i,(ref,name) in enumerate([(24462,"Riftbinder's Pendant"),(24460,"Chain of the First Stand"),
                                  (25962,"Gatewatch Signet"),(32772,"Dawnward's Seal"),
                                  (24459,"Cloak of the Mending Watch"),(24454,"Ashtrail Drape")]):
        reference=references[ref];row=base_item(reference,902160+i,name)
        scale=95/reference["ItemLevel"]
        set_stats(row,[(reference[f"stat_type{n}"],max(1,round(reference[f"stat_value{n}"]*scale)))
                       for n in range(1,11) if reference[f"stat_value{n}"]])
        row["armor"]=round(reference["armor"]*scale)
        row["MaxDurability"]=0
        add_item(row,reference,"Accessory",68101+i%3,ref)
    supply=dict(next(r for r in audit["items70"] if r["entry"]==901401),entry=902401,
                name="Vanguard Medical Supplies",Map=902,spellid_1=902401,RequiredLevel=60)
    add("Item",dict(tables["Item"].rows[901401],ID=902401))
    items.append(supply)

    templates=[];tuning=[]
    base={(r["level"],r["class"]):r for r in extra["base"]}
    hp={68001:450000,68002:600000,68003:750000,68004:14000,68005:11000,
        68031:13000,68032:10000,68033:18000,68034:14000,68035:17000,68036:14000}
    damage={68001:12.,68002:13.,68003:14.,68004:3.,68005:1.5,68031:3.,68032:1.2,
            68033:3.5,68034:2.,68035:3.,68036:1.5}
    for original in audit["templates"]:
        entry=original["entry"]
        if entry==68028:continue  # The one shared external entrance NPC is unchanged.
        row=dict(original,entry=entry+100,minlevel=63 if entry in (68001,68002,68003) else 60,
                 maxlevel=63 if entry in (68001,68002,68003) else 60,exp=0)
        row["difficulty_entry_1"]=row["difficulty_entry_2"]=row["difficulty_entry_3"]=0
        # The DB loader treats zero curhealth literally when this is disabled.
        # Garrison AI turns regeneration off after the full-health spawn is initialized.
        if row["ScriptName"] == "npc_dark_portal_siege_garrison":
            row["RegenHealth"] = 1
        health=hp.get(entry,10000 if 68006<=entry<=68009 else 6000 if 68010<=entry<=68027 else 15000)
        if entry in (68037,68038):health=1
        row["HealthModifier"]=round(health/base[(row["minlevel"],row["unit_class"])]["basehp0"],6)
        row["DamageModifier"]=damage.get(entry,.7 if 68006<=entry<=68009 else .25 if 68010<=entry<=68027 else .8)
        row["ArmorModifier"]=1.
        row["lootid"]=row["entry"] if entry in hp else 0
        if entry not in (68001,68002,68003):row["lootid"]=0
        row["mingold"]=round(original["mingold"]*.25);row["maxgold"]=round(original["maxgold"]*.25)
        templates.append(row);tuning.append(dict(entry=row["entry"],name=row["name"],level=row["minlevel"],
                                              target_health=health,damage_modifier=row["DamageModifier"]))

    rows={"creature_template":templates}
    for table,key,source in [("creature_template_model","CreatureID","models"),
                             ("creature_equip_template","CreatureID","equipment"),
                             ("creature_template_addon","entry","addons"),
                             ("mod_dress_npc_outfit","entry","outfits")]:
        rows[table]=[dict(r,**{key:r[key]+100}) for r in audit[source] if r[key]!=68028]
    rows["creature"]=[]
    for r in audit["creatures"]:
        slot=r["guid"]-9100100
        if 0<=slot<18 and slot not in GARRISON_SLOTS:continue
        # Keep six ambient camp workers, plus the marshal, to reduce visual load without an empty camp.
        if 18<=slot<36 and slot not in (18,20,22,26,30,32):continue
        rows["creature"].append(dict(r,guid=r["guid"]+100000,id=r["id"]+100,map=902,curhealth=0,curmana=0))
    rows["creature_addon"]=[dict(r,guid=r["guid"]+100000) for r in audit["spawn_addons"]
                            if any(c["guid"]==r["guid"]+100000 for c in rows["creature"])]
    rows["gameobject"]=[dict(r,guid=r["guid"]+100000,map=902) for r in audit["objects"]]
    rows["instance_template"]=[dict(map=902,parent=530,script="instance_dark_portal_vanguard",allowMount=1)]
    rows["dungeon_access_template"]=[dict(audit["access"][0],id=202,map_id=902,min_level=60,
        comment="Battle for the Dark Portal - level 60, 10 combatants including NPCBots")]
    rows["achievement_reward"]=[dict(ID=i,TitleA=i,TitleH=i,ItemID=0,Sender=0,Subject="",Body="",MailTemplateID=0)
                                for i in (60103,60104)]
    rows["achievement_criteria_data"]=[dict(criteria_id=r["ID"],type=0,value1=0,value2=0,ScriptName="")
                                     for r in owned["Achievement_Criteria"]]
    rows["item_template"]=items
    rows["creature_loot_template"]=[dict(Entry=r["boss"],Item=r["id"],Reference=0,Chance=0,
        QuestRequired=0,LootMode=1,GroupId=r["group"],MinCount=1,MaxCount=1,Comment=r["name"]) for r in design]
    # Login fallback uses the same native server-only entrance/recovery route as the existing map.
    rows["areatrigger_teleport"]=[dict(audit["teleports"][0],ID=61002,target_map=902,
        Name="Dark Portal Vanguard - entrance")]
    rows["areatrigger_teleport"].append(dict(ID=61003,Name="Dark Portal Vanguard - graveyard exit",
        target_map=530,target_position_x=-249.765,target_position_y=1023.32,
        target_position_z=54.3254,target_orientation=1.57))
    rows["areatrigger"]=[dict(entry=61002,map=530,x=-264.77,y=964.45,z=84.36,
        radius=0,length=0,width=0,height=0,orientation=1.57),
        dict(entry=61003,map=902,x=-249.,y=1021.,z=54.32,
        radius=0,length=0,width=0,height=0,orientation=1.57)]
    rows["graveyard_zone"]=[dict(ID=1041,GhostZone=51900,Faction=0,
        Comment="Dark Portal Vanguard - Hellfire Peninsula, Dark Portal graveyard")]
    # Access/recovery schemas are validated below against the live server before writing SQL.
    with common.connect() as connection,connection.cursor() as cursor:
        schema={}
        for table,table_rows in rows.items():
            cursor.execute("SHOW COLUMNS FROM `"+table+"`")
            schema[table]=[r["Field"] for r in cursor.fetchall()]
            for row in table_rows:
                assert set(row)<=set(schema[table]),(table,set(row)-set(schema[table]))
    common.save(ROOT/"Owned_DBC_Rows.json",owned)
    common.save(ROOT/"Owned_SQL_Rows.json",rows)
    common.save(ROOT/"Loot_Design.json",design)
    common.save(ROOT/"Tuning.json",tuning)
    common.save(ROOT/"Schema.json",schema)
    print("Prepared",len(items)-1,"BoP rare rewards,",len(templates),"templates and five achievements",flush=True)


if __name__=="__main__":
    author()
