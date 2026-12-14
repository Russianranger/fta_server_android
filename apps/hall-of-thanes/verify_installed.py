"""Read back the final Hall registrations, assets, runtime data, configs and scoped source copies."""
import ast
import hashlib
import math
from pathlib import Path
import re

from common import (CLIENTS, FIX_MIGRATION, LEVEL_MIGRATION, MIGRATION, PORTAL_MIGRATION, REPO, ROOT, SERVERS,
                    query, save)
from finish_delivery import NATIVE
from publish import digest, load
from registration import parse
from trigger_order_delivery import CASES, native_hits


def registrations(reader, canonical):
    for table, rows in canonical.items():
        dbc = parse(table, reader(table))
        if table == "AreaTrigger":
            maps = [row["ContinentID"] for row in dbc.rows.values()]
            assert maps == sorted(maps), "Native client area-trigger map scan requires physical map ordering"
            for entry, map_id, point in CASES:
                hits = native_hits(dbc, map_id, point)
                assert hits and hits[0] == entry, (entry, hits)
        if table == "DungeonMapChunk":
            keys = [(row["MapID"], row["WmoGroupID"], row["MinZ"]) for row in dbc.rows.values()]
            assert keys == sorted(keys), "Native dungeon-floor lookup requires map/group/height ordering"
        for row in rows:
            actual = dbc.rows[row["ID"]]
            for key, value in row.items():
                if isinstance(value, float):
                    assert math.isclose(actual[key], value, rel_tol=0, abs_tol=.002), (table, key)
                else:
                    assert actual[key] == value, (table, key, actual[key], value)


def main():
    from common import Archive

    report = dict(passed=False, checks=[])
    maps = ROOT / "Reports/Registration_Rows_Maps.json"
    canonical = load(maps if maps.exists() else ROOT / "Reports/Registration_Rows_Entrances.json")
    assets = {p.relative_to(ROOT / "Payload/Assets").as_posix(): digest(p)
              for p in (ROOT / "Payload/Assets").rglob("*") if p.is_file()}
    for profile, root in dict(CLIENTS, native=NATIVE).items():
        with Archive(root / "Data/Patch-I.mpq") as archive, Archive(root / "Data/patch-ZC.mpq") as final:
            def table_bytes(table):
                member = f"DBFilesClient\\{table}.dbc"
                return (final if final.has(member) else archive).read(member)
            registrations(table_bytes, canonical)
        with Archive(root / "Data/patch-X.MPQ") as archive, Archive(root / "Data/patch-ZC.mpq") as final:
            for member, expected in assets.items():
                member = member.replace("/", "\\")
                assert hashlib.sha256((final if final.has(member) else archive).read(member)).hexdigest() \
                    == expected, member
        if maps.exists():
            from map_delivery import verify_profile
            verify_profile(profile)
        toc = (root / "Interface/AddOns/Questie-335/Questie-335.toc").read_text(encoding="utf-8-sig")
        assert "ServerBridge\\Bridge.lua" in toc
        report["checks"].append(dict(profile=profile, registration_tables=len(canonical),
                                     asset_members=len(assets), questie_bridge_toc=True))
        print("Verified client:", profile, flush=True)

    native = load(ROOT / "Reports/Native_Lighting_Fix/Native_Outputs.json")
    migrations = (MIGRATION, FIX_MIGRATION, PORTAL_MIGRATION, LEVEL_MIGRATION)
    settings = dict(re.findall(r"(?m)^([\w.]+)\s*=\s*([^\r\n]+)",
                              (REPO / "apps/hall-of-thanes/config/worldserver.conf.fragment").read_text()))
    apps = [p for p in (REPO / "apps/hall-of-thanes").rglob("*")
            if p.is_file() and "__pycache__" not in p.parts]
    for source in apps:
        if source.suffix == ".py":
            ast.parse(source.read_text(encoding="utf-8"))
    cpp = REPO / "src/server/scripts/Custom/HallOfThanes/instance_hall_of_thanes.cpp"
    for profile, root in SERVERS.items():
        registrations(lambda table: (root / "Data/dbc" / (table + ".dbc")).read_bytes(), canonical)
        for row in native:
            assert digest(root / row["relative"]) == row["sha256"], (profile, row["relative"])
        mirror = root / "Source/AzerothCore"
        for source in [*apps, cpp]:
            assert digest(mirror / source.relative_to(REPO)) == digest(source), (profile, source)
        for name in migrations:
            source = REPO / "data/sql/updates/pending_db_world" / name
            for target in (root / "Data/data/sql/updates/db_world" / name, mirror / source.relative_to(REPO)):
                assert digest(target) == digest(source), target
        for target in (root / "configs/worldserver.conf", root / "configs/worldserver.conf.dist",
                       mirror / "src/server/apps/worldserver/worldserver.conf.dist"):
            config = target.read_text(encoding="utf-8-sig")
            for key, value in settings.items():
                actual = re.findall(r"(?m)^\s*" + re.escape(key) + r"\s*=\s*([^\r\n]+)", config)
                assert len(actual) == 1 and actual[0].strip() == value.strip(), (target, key, actual)
        config = (root / "configs/modules/mod_easy_respawn.conf").read_text(encoding="utf-8-sig")
        assert "EasyRespawn.OverrideRespawnLocation.903 = 903,-100,0,11.045,0" in config
        mcr = (mirror / "src/server/scripts/Custom/Custom_NPC/MapCreatureRates.cpp").read_text()
        assert mcr.count('{ 903, "HallOfThanes",') == 1
        report["checks"].append(dict(profile=profile, native_files=len(native), settings=len(settings),
                                     migrations=len(migrations), source_files=len(apps) + 1))
        print("Verified server:", profile, flush=True)

    overrides = query("SELECT * FROM mcr_creature_override ORDER BY entry;")
    assert overrides == load(ROOT / "Reports/MCR_Overrides_Before.json")["rows"]
    placements = query("SELECT guid,id,map," + ",".join(f"CAST({field} AS DOUBLE) AS {field}" for field in
        ("position_x", "position_y", "position_z", "orientation", "rotation0", "rotation1", "rotation2", "rotation3"))
        + " FROM gameobject WHERE guid IN (9030001,9030002,9030003) ORDER BY guid;")
    assert placements == load(ROOT / "Reports/User_Portal_Placements_Exact.json")["rows"]
    applied = query("SELECT name,hash,state FROM updates WHERE name IN (" +
                    ",".join("'" + name + "'" for name in migrations) + ") ORDER BY name;")
    assert len(applied) == len(migrations)
    for row in applied:
        source = REPO / "data/sql/updates/pending_db_world" / row["name"]
        assert row["hash"].lower() == hashlib.sha1(source.read_bytes()).hexdigest(), row
    report.update(overrides_preserved=len(overrides), portal_placements=placements, applied_migrations=applied)

    coordinated = ROOT.parent / "World_Discoveries_Immediate_Refill_20261019"
    scale_release = ROOT.parent / "WXL_GameObject_Template_Scale_20261019"
    if (scale_release / "Installed.json").exists() and load(scale_release / "Installed.json").get("installed"):
        coordinated = scale_release
    build = load(coordinated / "Build.json")
    inputs = load(coordinated / "Build_Inputs.json")
    assert build["passed"] and build["inputs_unchanged"]
    for relative in (cpp.relative_to(REPO), Path("src/server/scripts/Custom/Custom_NPC/MapCreatureRates.cpp")):
        assert digest(REPO / relative) == inputs[str(relative)]
    for row in load(coordinated / "Installed.json")["files"]:
        assert digest(row["target"]) == row["after"], row["target"]
    log = (SERVERS["dinklepack"] / "logs/Server.log").read_text(encoding="utf-8", errors="replace")
    assert "MapCreatureRates (module): loaded 103 map entries" in log
    assert "MapCreatureRates: loaded 58 creature override rows." in log
    assert "Questie bridge ready:" in log and "(worldserver-daemon) ready..." in log
    runtime = load(ROOT / "Reports/Runtime.json")
    assert runtime["passed"] and runtime["cleanup_complete"]
    report.update(passed=True, build_commit=build["commit"], build_products=build["products"],
                  build_receipt=str(coordinated),
                  runtime_passed=True, startup_modules_verified=True)
    save(ROOT / "Reports/Final_Deployment_Readback.json", report)
    print("Final deployed assets, SQL, configs, build and live-check receipts verified", flush=True)


if __name__ == "__main__":
    main()
