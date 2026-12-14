"""Disposable, private-phase database fixtures loaded only during the authorized server restart."""
import hashlib
import json

from scale_common import load, query, save

ENTRY = 2999890
NAME = "WXL Scale Fixture 20261019"
SPAWNS = (9899901, 9899902, 9899903)
POINTS = ((0, -9513, -246, 60), (0, -9495, -246, 60), (903, -96, 0, 11.045))


def other_sizes():
    rows = query(f"SELECT entry,size FROM gameobject_template WHERE entry<>{ENTRY} ORDER BY entry;")
    return dict(rows=len(rows), sha256=hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest())


def prepare():
    assert not query(f"SELECT entry FROM gameobject_template WHERE entry={ENTRY};")
    assert not query("SELECT guid FROM gameobject WHERE guid IN (" + ",".join(map(str, SPAWNS)) + ");")
    donor = query("SELECT entry,type,displayId,size,ScriptName FROM gameobject_template WHERE entry=2558;")
    assert len(donor) == 1 and donor[0]["type"] == "5" and donor[0]["ScriptName"] == ""
    before = other_sizes()
    columns = [row["Field"] for row in query("SHOW COLUMNS FROM gameobject_template;")]
    special = dict(entry=str(ENTRY), name="'" + NAME + "'", size="1.36")
    save("Fixture.json", dict(entry=ENTRY, name=NAME, spawns=SPAWNS, other_sizes=before, cleaned=False))
    statements = ["INSERT INTO gameobject_template (" + ",".join("`" + key + "`" for key in columns)
          + ") SELECT " + ",".join(special.get(key, "`" + key + "`") for key in columns)
          + " FROM gameobject_template WHERE entry=2558;"]
    for spawn, (map_id, x, y, z) in zip(SPAWNS, POINTS):
        statements.append("INSERT INTO gameobject (guid,id,map,spawnMask,phaseMask,position_x,position_y,position_z,"
              "orientation,rotation0,rotation1,rotation2,rotation3,spawntimesecs,animprogress,state) VALUES "
              f"({spawn},{ENTRY},{map_id},1,32768,{x},{y},{z},0,0,0,0,1,300,255,1);")
    query("START TRANSACTION;\n" + "\n".join(statements) + "\nCOMMIT;", xml=False)
    save("Fixture.json", dict(entry=ENTRY, name=NAME, spawns=SPAWNS, other_sizes=before,
         template=query(f"SELECT * FROM gameobject_template WHERE entry={ENTRY};"),
         placements=query(f"SELECT * FROM gameobject WHERE id={ENTRY} ORDER BY guid;"), cleaned=False))


def cleanup_database():
    row = query(f"SELECT name FROM gameobject_template WHERE entry={ENTRY};")
    assert not row or row == [dict(name=NAME)]
    placements = query(f"SELECT guid FROM gameobject WHERE id={ENTRY};")
    assert all(int(item["guid"]) in SPAWNS for item in placements), placements
    query(f"DELETE FROM gameobject WHERE id={ENTRY} AND guid IN (" + ",".join(map(str, SPAWNS)) + ");",
          xml=False)
    if query("SHOW TABLES LIKE 'mod_warcraftxl_go_template_size_history';"):
        query(f"DELETE FROM mod_warcraftxl_go_template_size_history WHERE gameobject_entry={ENTRY};", xml=False)
    query(f"DELETE FROM gameobject_template WHERE entry={ENTRY} AND name='{NAME}';", xml=False)
    assert not query(f"SELECT guid FROM gameobject WHERE id={ENTRY};")
    assert not query(f"SELECT entry FROM gameobject_template WHERE entry={ENTRY};")
    fixture = load("Fixture.json")
    assert other_sizes() == fixture["other_sizes"], "An unrelated template size changed"
    fixture["cleaned"] = True
    save("Fixture.json", fixture)
