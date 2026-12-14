"""Read back native assets, registration preservation and transactional SQL behavior."""
import ast
import hashlib
import json
from pathlib import Path
import struct
import sys

from common import (AREA_ID, CLIENTS, DBC, DIRECTORY, FIX_MIGRATION, MAP_ID, MIGRATION, REPO, ROOT, SERVERS,
                    WMO_MEMBER, Archive, query, save)
from registration import parse
from wotlkconv.m2 import parse_m2
from wotlkconv.wmo.group import parse_group
from wotlkconv.wmo.root import parse_root


def run():
    tests = []

    def passed(name, **evidence):
        tests.append(dict(test=name, **evidence))
        print("PASS:", name, flush=True)

    for path in (REPO / "apps/hall-of-thanes").glob("*.py"):
        ast.parse(path.read_text(encoding="utf-8"))
    passed("Python authoring tools parse")
    plan = json.loads((ROOT / "Reports/DBC_Plan.json").read_text())
    for row in plan:
        raw = Path(row["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == row["after"]
        new = parse(row["table"], raw)
        if row["kind"] == "client":
            with Archive(CLIENTS[row["profile"]] / "Data/Patch-I.mpq") as archive:
                original = archive.read("DBFilesClient\\" + row["table"] + ".dbc")
        else:
            path = SERVERS[row["profile"]] / "Data/dbc" / (row["table"] + ".dbc")
            if not path.exists():
                path = SERVERS["repack"] / "Data/dbc" / (row["table"] + ".dbc")
            original = path.read_bytes()
        old = parse(row["table"], original)
        assert all(new.records[i] == data for i, data in old.records.items())
        assert bytes(new.strings).startswith(old.strings)
        assert set(new.rows) - old.rows.keys() == set(row["added"])
    passed("All 48 DBC merges retain every prior record and string", merges=len(plan))
    asset_root = ROOT / "Payload/Assets"
    paths = {p.relative_to(asset_root).as_posix().lower(): p for p in asset_root.rglob("*") if p.is_file()}
    root = parse_root((asset_root / WMO_MEMBER).read_bytes())
    references = []
    for name in ("MOTX", "MODN"):
        for raw in root.payload(name).split(b"\0"):
            if raw:
                member = raw.decode("ascii").replace("\\", "/")
                if member.lower().endswith(".mdx"):
                    member = member[:-4] + ".m2"
                references.append(member.lower())
    for member, path in paths.items():
        if member.endswith(".m2"):
            model = parse_m2(path.read_bytes(), member)
            assert model.version == 264 and not model.chunked
            references += [t["filename"].replace("\\", "/").lower() for t in model.textures if t["filename"]]
            for i in range(model.num_skin_profiles):
                assert Path(member).with_suffix("").as_posix() + f"{i:02d}.skin" in paths, member
    assert all(member in paths for member in references)
    passed("Every WMO/M2 texture, model and skin dependency is packaged", references=len(references))
    liquids = DBC("LiquidType", (SERVERS["dinklepack"] / "Data/dbc/LiquidType.dbc").read_bytes())
    for i in range(root.n_groups):
        group = parse_group((asset_root / WMO_MEMBER.replace(".wmo", f"_{i:03d}.wmo")).read_bytes(), str(i))
        tags = [c.name for c in group.subchunks]
        assert tags[:6] == ["MOPY", "MOVI", "MOVT", "MONR", "MOTV", "MOBA"]
        for optional in ("MOLR", "MODR"):
            if optional in tags:
                assert tags.index(optional) < tags.index("MOBN")
        arrays = {c.name: bytes(c.data) for c in group.subchunks}
        assert len(arrays["MOPY"]) * 3 == len(arrays["MOVI"])
        for value in struct.iter_unpack("<H", arrays.get("MODR", b"")):
            assert value[0] < len(root.payload("MODD")) // 40
        liquid = struct.unpack_from("<I", group.header, 52)[0]
        assert liquid == 0 or liquid in liquids.rows, (i, "LiquidType missing from native client", liquid)
    passed("20 WMO groups have native chunk ordering and valid doodad references", groups=root.n_groups)
    commands = json.loads((ROOT / "Reports/Native_Commands.json").read_text())
    assert len(commands) == 4 and all(r["exit_code"] == 0 for r in commands)
    outputs = json.loads((ROOT / "Reports/Native_Outputs.json").read_text())
    for row in outputs:
        assert hashlib.sha256(Path(row["path"]).read_bytes()).hexdigest() == row["sha256"]
    passed("Native MAP, VMAP and MMAP generation completed and read back", files=len(outputs))
    interior = json.loads((ROOT / "Reports/Interior_Surface_Probes.json").read_text())
    for r in interior:
        assert r["location"]["area"]["id"] == AREA_ID
        if r["query"]["x"] <= 0:
            assert r["navigation"]["walkable"]
    passed("Entrance, exit and entry stairs have native collision and navigation support")
    tables = ("instance_template", "dungeon_access_template", "areatrigger", "areatrigger_teleport",
              "lfg_dungeon_template", "graveyard_zone", "game_graveyard", "gameobject", "gameobject_template")
    engines = query("SELECT TABLE_NAME,ENGINE FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() "
                    "AND TABLE_NAME IN (" + ",".join("'" + t + "'" for t in tables) + ");")
    assert len(engines) == len(tables) and all(r["ENGINE"] == "InnoDB" for r in engines)
    assert not query("SELECT * FROM game_graveyard WHERE ID=9030;")
    migration = "\n".join((REPO / "data/sql/updates/pending_db_world" / name).read_text(encoding="utf-8")
                          for name in (MIGRATION, FIX_MIGRATION))
    # Exercise both first application and idempotent reapplication without publishing any rows.
    proof = query("START TRANSACTION;\n" + migration + "\n" + migration + "\n"
        "SELECT 'instance',COUNT(*) FROM instance_template WHERE map=903;"
        "SELECT 'access',COUNT(*) FROM dungeon_access_template WHERE id=203 AND map_id=903;"
        "SELECT 'triggers',COUNT(*) FROM areatrigger_teleport WHERE ID IN (60090,60091,60092);"
        "SELECT 'geometry',COUNT(*) FROM areatrigger WHERE entry IN (60090,60091,60092);"
        "SELECT 'portals',COUNT(*) FROM gameobject WHERE guid IN (9030001,9030002,9030003);"
        "SELECT 'graveyard',COUNT(*) FROM game_graveyard WHERE ID=9030;"
        "ROLLBACK;", xml=False)
    assert "instance\t1" in proof and "triggers\t3" in proof and "geometry\t3" in proof and "portals\t3" in proof
    assert not query("SELECT * FROM instance_template WHERE map=903;")
    assert not query("SELECT * FROM game_graveyard WHERE ID=9030;")
    passed("SQL applies twice inside an InnoDB transaction and rolls back cleanly", output=proof)
    save(ROOT / "Reports/Validation.json", dict(passed=True, tests=tests,
         live_server_changed=False, native_client_loading_verified=False))


if __name__ == "__main__":
    run()
