"""Backed-up publication to the maintained clients, servers, sources and DBC editor."""
from contextlib import ExitStack
from datetime import datetime, timezone
from hashlib import sha1, sha256
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import time
from release import CLIENTS, DBC, IMAGE, REPO, ROOT, SERVERS, SOURCE_FILES, SQL, VIAL
from release import connect, digest, load, module, patch, save

delivery = module("well_revision_archive_writer", "apps/world-discoveries/deploy.py")
reader = module("well_revision_effective_reader", "apps/player-effect-bounds/prepare.py")
EDITOR = Path(r"G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor")


def sources():
    return SOURCE_FILES + [SQL.relative_to(REPO)] + [p.relative_to(REPO)
        for p in Path(__file__).parent.iterdir() if p.is_file()]


def processes():
    raw = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
        "@(Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
        "Select-Object ProcessId,ExecutablePath,CommandLine) | ConvertTo-Json -Compress"], text=True)
    value = json.loads(raw) if raw.strip() else []
    return value if isinstance(value, list) else [value]


def guard():
    build = load(ROOT / "Build/Receipt.json")
    assert build["passed"] and build["source_unchanged"]
    for name in ("Native", "SQL", "DBC"):
        assert load(ROOT / f"Verification/{name}.json")["passed"], name
    assert all(r["scoped_passed"] for r in load(ROOT / "Verification/Lint.json").values())
    commit = load(ROOT / "Reports/Commit.json")["commit"]
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip() == commit
    assert not subprocess.check_output(["git", "diff", "HEAD", "--", *map(str, sources())], cwd=REPO)
    assert all(digest(r["path"]) == r["sha256"] for r in build["products"])
    assert all(digest(r["path"]) == r["sha256"] for r in load(ROOT / "Build/Inputs.json")["files"])
    return build, commit


def protected(plan, after_install=False):
    settings = {str(client / "WTF/Config.wtf") for client in CLIENTS.values()}
    changed_settings = []
    for path, before in plan["protected"].items():
        if digest(path) != before:
            assert after_install and path in settings, path
            changed_settings.append(path)
    return changed_settings


def prepare():
    build, commit = guard()
    assert not (ROOT / "Plan.json").exists()
    plan = dict(commit=commit, files=[], archives=[], protected={}, installed=False)

    def file(label, target, content):
        staged, backup = ROOT / "Staged/Files" / label, ROOT / "Rollback/Files" / label
        assert all(r["target"] != str(target) and r["staged"] != str(staged) and r["backup"] != str(backup)
                   for r in plan["files"])
        staged.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, Path):
            shutil.copy2(content, staged)
        else:
            staged.write_bytes(content)
        before = digest(target) if target.exists() else None
        if before:
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            assert digest(backup) == before
        plan["files"].append(dict(target=str(target), staged=str(staged), backup=str(backup),
                                  before=before, after=digest(staged)))

    for key, client in CLIENTS.items():
        path = client / "Data/Patch-I.mpq"
        entries = []
        with reader.Effective(client) as current, delivery.Archive(path) as archive:
            for name in ("Spell", "SpellVisual"):
                member = "DBFilesClient\\" + name + ".dbc"
                raw, origin = current.read(member)
                assert raw == archive.read(member), (key, name, "Higher-priority override")
                staged = ROOT / "Staged/Archives" / key / (name + ".dbc")
                backup = ROOT / "Rollback/Archives" / key / (name + ".dbc")
                staged.parent.mkdir(parents=True, exist_ok=True)
                backup.parent.mkdir(parents=True, exist_ok=True)
                backup.write_bytes(raw)
                staged.write_bytes(patch(name, raw))
                entries.append(dict(member=member, path=str(staged), backup=str(backup),
                    before=digest(backup), after=digest(staged), previous_effective_archive=str(origin)))
        plan["archives"].append(dict(key=key, target=str(path), entries=entries,
                                     stamp=[path.stat().st_size, path.stat().st_mtime_ns]))
        for relative in ("Wow.exe", "Utils/WarcraftXL/WarcraftXL.dll", "WTF/Config.wtf"):
            target = client / relative
            if target.exists():
                plan["protected"][str(target)] = digest(target)
    for key, server in SERVERS.items():
        for name in ("Spell", "SpellVisual"):
            target = server / f"Data/dbc/{name}.dbc"
            file(key + "/dbc/" + name + ".dbc", target, patch(name, target.read_bytes()))
        for product in build["products"]:
            source = Path(product["path"])
            file(key + "/" + source.name, server / source.name, source)
        for source in sources():
            file(Path(key) / "Source/AzerothCore" / source, server / "Source/AzerothCore" / source, REPO / source)
        file(Path(key) / "SQL" / SQL.name, server / "Data/data/sql/updates/db_world" / SQL.name, SQL)
        for target in server.joinpath("configs").glob("*.conf*"):
            plan["protected"][str(target)] = digest(target)
        if server.joinpath("authserver.exe").exists():
            plan["protected"][str(server / "authserver.exe")] = digest(server / "authserver.exe")
    for directory in (EDITOR / "WoW Spell Editor/DBC_335_wotlk", EDITOR / "Export", EDITOR / "WoW Spell Editor/Export"):
        for name in ("Spell", "SpellVisual"):
            target = directory / (name + ".dbc")
            if target.exists():
                file(Path("editor") / target.relative_to(EDITOR), target, patch(name, target.read_bytes()))
    with connect() as db, db.cursor() as cursor:
        before = {}
        for table in load(ROOT / "Expected_Database.json"):
            cursor.execute(f"SELECT * FROM `{table}` ORDER BY 1,2,3")
            before[table] = list(cursor.fetchall())
        save(ROOT / "Rollback/Database.json", before)
        cursor.execute("SELECT name FROM updates WHERE name=%s", (SQL.name,))
        assert not cursor.fetchall()
    save(ROOT / "Plan.json", plan)
    print(json.dumps(dict(prepared=True, files=len(plan["files"]), archives=len(plan["archives"]))))


def stop():
    guard()
    running = processes()
    assert len(running) == 1 and Path(running[0]["ExecutablePath"]) == SERVERS["dinklepack"] / "worldserver.exe"
    fixture = module("well_revision_native_shutdown", "apps/lightforged-warframe/class_native_validation.py")
    fixture.ROOT = ROOT
    fixture.REPORT["mode_name"] = "well_revision_shutdown"
    for source in (SERVERS["dinklepack"] / "Logs").glob("*.log"):
        target = ROOT / "Logs_Before_Restart" / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    with fixture.fixture(1, 1, "Wellstop") as (client, guid, spawn):
        client.command(".server shutdown 30")
    save(ROOT / "Reports/Shutdown.json", dict(command="server shutdown 30", cleanup=fixture.REPORT["cleanup"]))
    until = time.monotonic() + 55
    while processes():
        assert time.monotonic() < until, "Graceful shutdown did not finish"
        time.sleep(.5)
    print("Worldserver stopped gracefully; temporary shutdown character removed.", flush=True)


def install():
    guard()
    plan = load(ROOT / "Plan.json")
    assert not plan["installed"]
    delivery.idle()
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock", "server-dbc-write", "server-dbc-write.lock",
                     "client-archive-write", "client-archive-write.lock"):
            stack.enter_context(delivery.lease(name))
        delivery.idle()
        protected(plan)
        for row in plan["files"]:
            target = Path(row["target"])
            assert (digest(target) if target.exists() else None) == row["before"], target
            assert digest(row["staged"]) == row["after"]
        with connect() as db, db.cursor() as cursor:
            for table, before in load(ROOT / "Rollback/Database.json").items():
                cursor.execute(f"SELECT * FROM `{table}` ORDER BY 1,2,3")
                assert list(cursor.fetchall()) == before, table + " drifted since staging"
        for row in plan["archives"]:
            delivery.archive(ROOT, row)
            save(ROOT / "Plan.json", plan)
        for row in plan["files"]:
            target = Path(row["target"])
            staging = Path(target.drive + "\\Codex_AtomicDeployment\\WellRaidRevision")
            staging.mkdir(parents=True, exist_ok=True)
            assert staging.resolve().drive.upper() == target.resolve().drive.upper()
            temp = staging / (sha256(str(target).encode()).hexdigest() + ".stage")
            assert not temp.exists(), temp
            shutil.copy2(row["staged"], temp)
            assert digest(temp) == row["after"]
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(temp, target)
            assert digest(target) == row["after"]
        with connect() as db, db.cursor() as cursor:
            for statement in re.sub(r"(?m)^\s*--.*$", "", SQL.read_text()).split(";"):
                if statement.strip():
                    cursor.execute(statement)
            cursor.execute("INSERT INTO updates (name,hash,state,speed) VALUES (%s,%s,'RELEASED',0)",
                           (SQL.name, sha1(SQL.read_bytes()).hexdigest()))
            db.commit()
        protected(plan)
    plan.update(installed=True, installed_utc=datetime.now(timezone.utc).isoformat())
    save(ROOT / "Plan.json", plan)
    print("Installed all three clients, server packs, source mirrors and the DBC editor.", flush=True)


def start():
    assert load(ROOT / "Plan.json")["installed"] and not processes()
    with (ROOT / "Reports/worldserver.stdout.log").open("ab", buffering=0) as stdout, \
            (ROOT / "Reports/worldserver.stderr.log").open("ab", buffering=0) as stderr:
        process = subprocess.Popen([str(SERVERS["dinklepack"] / "worldserver.exe"), "-c", "configs/worldserver.conf"],
            cwd=SERVERS["dinklepack"], stdin=subprocess.PIPE, stdout=stdout, stderr=stderr,
            creationflags=subprocess.CREATE_NO_WINDOW)
        save(ROOT / "Reports/Process.json", dict(pid=process.pid,
            executable=str(SERVERS["dinklepack"] / "worldserver.exe"),
            started_utc=datetime.now(timezone.utc).isoformat()))
        raise SystemExit(process.wait())


def refresh():
    """Publish checked source/binary follow-ups without reopening already-verified client archives."""
    build, commit = guard()
    plan = load(ROOT / "Plan.json")
    assert plan["installed"] and not processes()
    replacements = {}
    for server in SERVERS.values():
        for source in sources():
            replacements[str(server / "Source/AzerothCore" / source)] = REPO / source
        for row in build["products"]:
            source = Path(row["path"])
            replacements[str(server / source.name)] = source
    changed = []
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock"):
            stack.enter_context(delivery.lease(name))
        assert not processes()
        protected(plan, after_install=True)
        assert all(digest(row["target"]) == row["after"] for row in plan["files"])
        for row in plan["files"]:
            source = replacements.get(row["target"])
            if source is None or digest(source) == row["after"]:
                continue
            target = Path(row["target"])
            rollback = ROOT / "Rollback/First_Installation" / sha256(str(target).encode()).hexdigest()
            assert not rollback.exists()
            rollback.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, rollback)
            assert digest(rollback) == row["after"]
            shutil.copy2(source, row["staged"])
            temp = Path(target.drive + "\\Codex_AtomicDeployment\\WellRaidRevision") / "refresh.stage"
            assert not temp.exists()
            shutil.copy2(source, temp)
            assert digest(temp) == digest(source)
            os.replace(temp, target)
            changed.append(dict(path=str(target), before=row["after"], after=digest(target), rollback=str(rollback)))
            row["after"] = digest(target)
        plan["commit"] = commit
        save(ROOT / "Plan.json", plan)
        save(ROOT / "Reports/Refresh.json", dict(passed=True, commit=commit, files=changed,
                                                  client_archives_unchanged=True))
    print("Published verified source and binary follow-ups; client archives retained.", flush=True)


def verify():
    _, commit = guard()
    plan = load(ROOT / "Plan.json")
    assert plan["installed"] and len(processes()) == 1
    with socket.create_connection(("127.0.0.1", 8085), 5):
        pass
    assert all(digest(r["target"]) == r["after"] for r in plan["files"])
    settings = protected(plan, after_install=True)
    for row in plan["archives"]:
        with reader.Effective(CLIENTS[row["key"]]) as current:
            for entry in row["entries"]:
                raw, _ = current.read(entry["member"])
                assert sha256(raw).hexdigest() == entry["after"]
    with connect() as db, db.cursor() as cursor:
        for table, additions in load(ROOT / "Expected_Database.json").items():
            cursor.execute(f"SELECT * FROM `{table}` ORDER BY 1,2,3")
            after = list(cursor.fetchall())
            before = load(ROOT / "Rollback/Database.json")[table]
            owned = lambda r: r["CreatureID"] == 939002 and r["GroupID"] == 9 if table == "creature_text" \
                else r["entry" if table == "creature_template" else "CreatureID"] == IMAGE
            assert [r for r in after if owned(r)] == additions, table
            assert [r for r in after if not owned(r)] == [r for r in before if not owned(r)], table
        cursor.execute("SELECT ID FROM spell_dbc WHERE ID=939155")
        assert not cursor.fetchall()
        cursor.execute("SELECT hash FROM updates WHERE name=%s", (SQL.name,))
        assert cursor.fetchall()[0]["hash"].lower() == sha1(SQL.read_bytes()).hexdigest()
    save(ROOT / "Reports/Delivery.json", dict(passed=True, commit=commit, files=len(plan["files"]),
        clients=3, servers=3, protected_files=len(plan["protected"]), live_database_verified=True,
        runtime_settings_retained=settings, rendered_client_verified=False, runtime=processes()))
    print("PASS deployment hashes, effective client archives, live SQL and worldserver startup")


if __name__ == "__main__":
    globals()[sys.argv[1]]()
