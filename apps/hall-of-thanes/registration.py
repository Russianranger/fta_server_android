"""Stage native dungeon registrations as additive, per-destination DBC merges."""
import hashlib
import json
from pathlib import Path
import struct

from common import (ACCESS_ID, AREA_ID, CLIENTS, DBC, DIFFICULTY_ID, DIRECTORY, DUNGEON_CHUNK_BASE,
                    DUNGEON_MAP_ID, ENTRANCES, ENTRY_TRIGGER,
                    EXIT, EXIT_TRIGGER, INSIDE, LFG_ID, LOADING_SCREEN_ID, MAP_BOUNDS, MAP_ID, MIGRATION, OUTSIDE, REPO,
                    RETURN, ROOT, SERVERS, TARGET_LEVEL, MIN_LEVEL, MAX_QUEUE_LEVEL, TITLE, Archive, query, save)

TABLES = ("Map", "MapDifficulty", "AreaTable", "AreaTrigger", "WMOAreaTable", "LFGDungeons",
          "WorldSafeLocs", "WorldMapArea", "DungeonMap", "DungeonMapChunk", "LoadingScreens")


def parse(name, raw):
    return DBC({"LFGDungeons": "LfgDungeons", "WorldSafeLocs": "WorldSafelocs"}.get(name, name), raw)


def encode(name, dbc):
    if name not in ("AreaTrigger", "DungeonMapChunk"):
        return dbc.encode()
    # AreaTriggersInitialize (12340: 0x006D2F70) stops at the first higher map ID.
    # DungeonMapChunk's native search also requires contiguous map/group ranges, then ascending MinZ.
    # Retain record bytes; AreaTrigger retains the existing order within each map.
    raw = dbc.encode()
    def order(entry):
        row = dbc.rows[entry]
        return row["ContinentID"] if name == "AreaTrigger" else (row["MapID"], row["WmoGroupID"], row["MinZ"])
    records = sorted(dbc.records, key=order)
    end = 20 + len(dbc.records) * dbc.size
    return raw[:20] + b"".join(dbc.records[entry] for entry in records) + raw[end:]


def localized(row, field, value):
    for n in range(16):
        row[f"{field}[{n}]"] = value if n == 0 else ""


def blank(dbc):
    return {key: "" if kind == "string" else 0 for key, kind, _ in dbc.fields}


def additions(tables):
    rows = {}
    row = dict(tables["Map"].rows[47])
    row.update(ID=MAP_ID, Directory=DIRECTORY, InstanceType=1, Flags=0, PVP=0, AreaTableID=AREA_ID,
               LoadingScreenID=LOADING_SCREEN_ID, CorpseMapID=0, CorpseX=OUTSIDE[0], CorpseY=OUTSIDE[1],
               TimeOfDayOverride=-1, ExpansionID=0, RaidOffset=0, MaxPlayers=5)
    localized(row, "MapName_Lang", TITLE)
    localized(row, "MapDescription0_Lang", "A level 13 dungeon for five players. Minimum level 10.")
    localized(row, "MapDescription1_Lang", "A level 13 dungeon for five players. Minimum level 10.")
    rows["Map"] = [row]
    row = next(dict(r) for r in tables["MapDifficulty"].rows.values() if r["MapID"] == 47)
    row.update(ID=DIFFICULTY_ID, MapID=MAP_ID, Difficulty=0, RaidDuration=0,
               MaxPlayers=5, Difficultystring="")
    localized(row, "Message_Lang", "")
    rows["MapDifficulty"] = [row]
    row = dict(tables["AreaTable"].rows[491])
    row.update(ID=AREA_ID, ContinentID=MAP_ID, AreaBit=3999, ExplorationLevel=TARGET_LEVEL,
               FactionGroupMask=0, AmbienceID=42, MinElevation=-600.0)
    assert not any(r["AreaBit"] == 3999 for r in tables["AreaTable"].rows.values())
    localized(row, "AreaName_Lang", TITLE)
    rows["AreaTable"] = [row]
    triggers = []
    for entry, map_id, pos in (*((entry, 0, pos) for entry, pos in ENTRANCES),
                               (EXIT_TRIGGER, MAP_ID, EXIT)):
        row = blank(tables["AreaTrigger"])
        row.update(ID=entry, ContinentID=map_id, X=pos[0], Y=pos[1], Z=pos[2], Radius=2.5)
        triggers.append(row)
    rows["AreaTrigger"] = triggers
    groups = json.loads((ROOT / "Reports/Groups.json").read_text())
    area_rows = []
    for group in groups:
        row = blank(tables["WMOAreaTable"])
        row.update(ID=60100 + group["index"], WMOID=20708, NameSetID=0,
                   WMOGroupID=group["group_id"], AreaTableID=AREA_ID)
        area_rows.append(row)
    assert not any(r["WMOID"] == 20708 for r in tables["WMOAreaTable"].rows.values())
    rows["WMOAreaTable"] = area_rows
    row = dict(tables["LFGDungeons"].rows[14])
    row.update(ID=LFG_ID, MinLevel=MIN_LEVEL, MaxLevel=MAX_QUEUE_LEVEL, Target_Level=TARGET_LEVEL,
               Target_Level_Min=TARGET_LEVEL, Target_Level_Max=MAX_QUEUE_LEVEL,
               MapID=MAP_ID, Difficulty=0, Flags=0, TypeID=1, Faction=-1,
               TextureFilename="HALL_OF_THANES", ExpansionLevel=0, Order_Index=TARGET_LEVEL, Group_Id=0)
    localized(row, "Name_Lang", TITLE)
    localized(row, "Description_Lang", "Level 13, five players. Minimum level 10. Encounters pending.")
    rows["LFGDungeons"] = [row]
    row = blank(tables["WorldSafeLocs"])
    row.update(ID=9030, Continent=0, LocX=RETURN[0], LocY=RETURN[1], LocZ=RETURN[2])
    localized(row, "AreaName_Lang", "Hall of Thanes entrance")
    rows["WorldSafeLocs"] = [row]
    row = blank(tables["WorldMapArea"])
    left, right, top, bottom = MAP_BOUNDS
    row.update(ID=903, MapID=MAP_ID, AreaID=AREA_ID, AreaName="HallOfThanes", LocLeft=left,
               LocRight=right, LocTop=top, LocBottom=bottom, DisplayMapID=-1,
               DefaultDungeonFloor=0, ParentWorldMapID=341)
    rows["WorldMapArea"] = [row]
    row = blank(tables["DungeonMap"])
    row.update(ID=DUNGEON_MAP_ID, MapID=MAP_ID, FloorIndex=1, MinX=right, MaxX=left,
               MinY=bottom, MaxY=top, ParentWorldMapID=341)
    rows["DungeonMap"] = [row]
    rows["DungeonMapChunk"] = [dict(ID=DUNGEON_CHUNK_BASE + i, MapID=MAP_ID, WmoGroupID=group["group_id"],
        DungeonMapID=DUNGEON_MAP_ID, MinZ=-10000.0) for i, group in enumerate(groups)]
    rows["LoadingScreens"] = [dict(ID=LOADING_SCREEN_ID, Name="Hall of Thanes",
        FileName="Interface\\Glues\\LoadingScreens\\FtaHallOfThanes.blp", HasWideScreen=1)]
    return rows


def audit_and_prepare():
    conflicts, inventory = [], []
    trigger_ids = {entry for entry, _ in ENTRANCES} | {EXIT_TRIGGER}
    # Inspect every installed archive's registrations, including lower-priority patches.
    reserved = {"Map": {MAP_ID}, "MapDifficulty": {DIFFICULTY_ID}, "AreaTable": {AREA_ID},
                "AreaTrigger": trigger_ids, "WMOAreaTable": set(range(60100, 60120)),
                "LFGDungeons": {LFG_ID}, "WorldSafeLocs": {9030}, "WorldMapArea": {903},
                "DungeonMap": {DUNGEON_MAP_ID}, "DungeonMapChunk": set(range(DUNGEON_CHUNK_BASE,
                                                                           DUNGEON_CHUNK_BASE + 20)),
                "LoadingScreens": {LOADING_SCREEN_ID}}
    for profile, client in CLIENTS.items():
        archives = list((client / "Data").glob("*.mpq"))
        for locale in (client / "Data").iterdir():
            if locale.is_dir():
                archives += list(locale.glob("*.mpq"))
        for path in sorted(archives):
            with Archive(path) as archive:
                for name, ids in reserved.items():
                    member = f"DBFilesClient\\{name}.dbc"
                    if not archive.has(member):
                        continue
                    raw = archive.read(member)
                    try:
                        dbc = parse(name, raw)
                    except ValueError as error:
                        inventory.append(dict(profile=profile, archive=str(path), table=name,
                            sha256=hashlib.sha256(raw).hexdigest(), incompatible_schema=str(error)))
                        continue
                    overlapping = ids.intersection(dbc.rows)
                    if name == "Map":
                        overlapping |= {i for i, r in dbc.rows.items() if r["Directory"].lower() == DIRECTORY.lower()}
                    if name in ("MapDifficulty", "LFGDungeons", "WorldMapArea"):
                        overlapping |= {i for i, r in dbc.rows.items() if r["MapID"] == MAP_ID}
                    if overlapping:
                        conflicts.append(dict(profile=profile, archive=str(path), table=name, ids=sorted(overlapping)))
                    inventory.append(dict(profile=profile, archive=str(path), table=name,
                                          sha256=hashlib.sha256(raw).hexdigest(), rows=len(dbc.rows)))
    save(ROOT / "Reports/Registration_Archive_Audit.json", dict(sources=inventory, conflicts=conflicts))
    assert not conflicts, conflicts
    sql_scopes = {"instance_template": f"`map`={MAP_ID}", "map_dbc": f"`ID`={MAP_ID}",
                  "mapdifficulty_dbc": f"`ID`={DIFFICULTY_ID} OR `MapID`={MAP_ID}",
                  "dungeon_access_template": f"`id`={ACCESS_ID} OR `map_id`={MAP_ID}",
                  "lfg_dungeon_template": f"`dungeonId`={LFG_ID}",
                  "areatrigger": "`entry` IN (" + ",".join(map(str, sorted(trigger_ids))) + ")",
                  "areatrigger_teleport": "`ID` IN (" + ",".join(map(str, sorted(trigger_ids))) + ")",
                  "areatrigger_scripts": "`entry` IN (" + ",".join(map(str, sorted(trigger_ids))) + ")",
                  "graveyard_zone": f"`GhostZone`={AREA_ID} OR `ID`=9030",
                  "game_graveyard": "`ID`=9030",
                  "gameobject": "`guid` IN (9030001,9030002,9030003)",
                  "gameobject_template": "`entry`=903000"}
    db = {table: query(f"SELECT * FROM `{table}` WHERE {scope};") for table, scope in sql_scopes.items()}
    save(ROOT / "Reports/Registration_Database_Audit.json", db)
    assert not any(db.values()), db
    plan = []
    canonical = None
    for kind, destinations in (("client", CLIENTS), ("server", SERVERS)):
        for profile, destination in destinations.items():
            if kind == "client":
                with Archive(destination / "Data/Patch-I.mpq") as archive:
                    raw = {name: archive.read(f"DBFilesClient\\{name}.dbc") for name in TABLES}
            else:
                raw = {}
                for name in TABLES:
                    source = destination / f"Data/dbc/{name}.dbc"
                    if not source.exists() and profile == "repack_updates":
                        source = SERVERS["repack"] / f"Data/dbc/{name}.dbc"
                    raw[name] = source.read_bytes()
            tables = {name: parse(name, value) for name, value in raw.items()}
            rows = additions(tables)
            if canonical is None:
                canonical = rows
            assert canonical == rows, (kind, profile, "Registration donor definitions differ")
            for name, dbc in tables.items():
                for row in rows[name]:
                    assert row["ID"] not in dbc.rows, (kind, profile, name, row["ID"])
                    dbc.put(row)
                dbc.verify_preserved()
                target = ROOT / f"Payload/DBC/{kind}/{profile}/{name}.dbc"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(encode(name, dbc))
                before = hashlib.sha256(raw[name]).hexdigest()
                if kind == "server" and not (destination / f"Data/dbc/{name}.dbc").exists():
                    before = None
                plan.append(dict(kind=kind, profile=profile, table=name, path=str(target),
                    before=before, after=hashlib.sha256(target.read_bytes()).hexdigest(),
                    added=[r["ID"] for r in rows[name]], preserved=len(dbc.original_records)))
    save(ROOT / "Reports/Registration_Rows.json", canonical)
    save(ROOT / "Reports/DBC_Plan.json", plan)
    print("Staged", len(plan), "DBC merges; all existing records preserved", flush=True)


if __name__ == "__main__":
    audit_and_prepare()
