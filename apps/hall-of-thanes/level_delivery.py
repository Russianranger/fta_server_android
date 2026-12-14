"""Validate the Hall's level migration and reload the deployed level data through an idle restart."""
import argparse
from contextlib import ExitStack
import hashlib
from pathlib import Path
import socket
import time

from common import CLIENTS, LEVEL_MIGRATION, REPO, ROOT, SERVERS, query, save
from map_delivery import REPORTS, install_servers
from publish import digest, exclusive, lease, load, server_tools, start_world


def validate():
    source = REPO / "data/sql/updates/pending_db_world" / LEVEL_MIGRATION
    sql = source.read_text(encoding="utf-8")
    import json

    columns = ("id", "map_id", "difficulty", "min_level", "max_level", "min_avg_item_level", "comment")
    snapshot = "(SELECT JSON_ARRAYAGG(JSON_OBJECT(" + ",".join("'" + key + "',`" + key + "`"
                for key in columns) + ")) FROM dungeon_access_template)"
    result = query("START TRANSACTION;\nSET @hall_before=" + snapshot + ";\n" + sql
        + "SET @hall_first=" + snapshot + ";\n" + sql + "SET @hall_second=" + snapshot + ";\nROLLBACK;\n"
        + "SELECT @hall_before AS before_state,@hall_first AS first_state,@hall_second AS second_state,"
        + snapshot + " AS rolled_back_state;")
    assert len(result) == 1
    phases = {phase: sorted(json.loads(result[0][phase + "_state"]), key=lambda row: int(row["id"]))
              for phase in ("before", "first", "second", "rolled_back")}
    assert phases["before"] == phases["rolled_back"]
    assert phases["first"] == phases["second"]
    assert [row for row in phases["before"] if row["id"] != 203] \
        == [row for row in phases["first"] if row["id"] != 203]
    changed = [row for row in phases["first"] if row["id"] == 203]
    assert len(changed) == 1 and changed[0]["map_id"] == 903 and changed[0]["difficulty"] == 0
    assert changed[0]["min_level"] == 10 and changed[0]["max_level"] == 0
    save(REPORTS / "Level_SQL_Validation.json", dict(passed=True, idempotent=True, rollback_verified=True,
         migration=str(source), sha256=digest(source), snapshots=phases))
    print("Level migration applied twice and rolled back; unrelated access rows preserved", flush=True)


def install():
    receipt = load(REPORTS / "Level_SQL_Validation.json")
    assert receipt["passed"] and digest(receipt["migration"]) == receipt["sha256"]
    archives = load(REPORTS / "Archive_Plan.json")
    assert len(archives) == 12 and all(row["installed"] for row in archives)
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock"):
            stack.enter_context(lease(name))
        for folder in CLIENTS.values():
            exclusive(folder / "Data/Patch-I.mpq")
        assert not query("SELECT guid FROM acore_characters.characters WHERE online=1;")
        tools = server_tools()
        processes = tools.processes()
        world = [row for row in processes if row["Name"] == "worldserver.exe"]
        assert len(world) <= 1
        if world:
            assert Path(world[0]["ExecutablePath"]) == SERVERS["dinklepack"] / "worldserver.exe"
        source = Path(receipt["migration"])
        for folder in SERVERS.values():
            for target in (folder / "Data/data/sql/updates/db_world" / source.name,
                           folder / "Source/AzerothCore" / source.relative_to(REPO)):
                assert digest(target) == receipt["sha256"], target
        executable_hash = digest(SERVERS["dinklepack"] / "worldserver.exe")
        print("Gracefully restarting the idle server to load Hall levels 13 / minimum 10", flush=True)
        if world:
            tools.stop(world[0]["ProcessId"], occupied=False)
        installed = False
        try:
            install_servers(locked=True)
            installed = True
        finally:
            pid = start_world()
            save(REPORTS / "Level_Installed.json", dict(previous_processes=processes, pid=pid,
                 data_installed=installed, executable_unchanged=True, executable_sha256=executable_hash,
                 startup_verified=False))
    deadline = time.monotonic() + 240
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", 8085), timeout=1):
                break
        except OSError:
            time.sleep(2)
    else:
        raise TimeoutError("Worldserver did not open port 8085")
    applied = query("SELECT name,hash,state FROM updates WHERE name='" + LEVEL_MIGRATION + "';")
    assert len(applied) == 1 and applied[0]["hash"].lower() == hashlib.sha1(source.read_bytes()).hexdigest()
    access = query("SELECT * FROM dungeon_access_template WHERE id=203 AND map_id=903;")
    assert len(access) == 1 and access[0]["min_level"] == "10" and access[0]["max_level"] == "0"
    assert digest(SERVERS["dinklepack"] / "worldserver.exe") == executable_hash
    report = load(REPORTS / "Level_Installed.json")
    report.update(startup_verified=True, applied_migration=applied[0], access=access[0])
    save(REPORTS / "Level_Installed.json", report)
    print("Worldserver ready; level-10 access migration verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("validate", "install"))
    args = parser.parse_args()
    {"validate": validate, "install": install}[args.action]()
