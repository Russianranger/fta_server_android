"""Guarded semantic DBC merges, SQL publication and server restart for this scoped release."""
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
from release import CLIENTS, DBC, ENEMIES, REPO, ROOT, SERVERS, SOURCE_FILES, SQL
from release import connect, digest, load, module, patch_achievements, patch_spells, save

sys.path.insert(0, str(REPO / "apps/world-discoveries"))
delivery = module("portal_archive_delivery", "apps/world-discoveries/deploy.py")
effective = module("portal_effective_reader", "apps/player-effect-bounds/prepare.py")
EDITOR = Path(r"G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor")


def sources():
    return SOURCE_FILES + [SQL.relative_to(REPO)] + [path.relative_to(REPO)
        for path in Path(__file__).parent.iterdir() if path.is_file()]


def processes():
    raw = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
        "@(Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
        "Select-Object ProcessId,ExecutablePath,CommandLine) | ConvertTo-Json -Compress"], text=True)
    value = json.loads(raw) if raw.strip() else []
    return value if isinstance(value, list) else [value]


def check_protected(plan, permit_runtime_settings=False):
    changes = []
    settings = {str(client / "WTF/Config.wtf") for client in CLIENTS.values()}
    for path, before in plan["protected"].items():
        after = digest(path)
        if before != after:
            assert permit_runtime_settings and plan["installed"] and path in settings, path
            assert not any(row["target"] == path for row in plan["files"])
            changes.append(dict(path=path, before=before, after=after,
                                reason="Client settings changed after installation; retained without modification."))
    if changes:
        save(ROOT / "Reports/Runtime_Settings.json", changes)
    return changes


def guard(full=True):
    build = load(ROOT / "Build/Receipt.json")
    assert build["passed"] and load(ROOT / "Verification/Native.json")["passed"]
    assert load(ROOT / "Verification/SQL.json")["passed"] and load(ROOT / "Verification/DBC.json")["passed"]
    assert all(r["scoped_passed"] for r in load(ROOT / "Verification/Lint.json").values())
    commit = load(ROOT / "Reports/Commit.json")["commit"]
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip() == commit
    assert not subprocess.check_output(["git", "diff", "HEAD", "--", *map(str, sources())], cwd=REPO)
    assert all(digest(r["path"]) == r["sha256"] for r in build["products"])
    if full:
        assert all(digest(r["path"]) == r["sha256"] for r in load(ROOT / "Build/Inputs.json")["files"])
    return build, commit


def prepare():
    build, commit = guard()
    assert not (ROOT / "Plan.json").exists()
    plan = dict(commit=commit, files=[], archives=[], protected={}, installed=False)

    def file(label, target, raw):
        staged = ROOT / "Staged/Files" / label
        backup = ROOT / "Rollback/Files" / label
        assert all(row["target"] != str(target) and row["staged"] != str(staged)
                   and row["backup"] != str(backup) for row in plan["files"]), (label, target)
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        before = digest(target) if target.exists() else None
        if before is not None:
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            assert digest(backup) == before
        plan["files"].append(dict(target=str(target), staged=str(staged), backup=str(backup),
                                  before=before, after=digest(staged)))

    patches = {"Spell": patch_spells, "Achievement": patch_achievements}
    for key, client in CLIENTS.items():
        path = client / "Data/Patch-I.mpq"
        entries = []
        with effective.Effective(client) as current, delivery.Archive(path) as archive:
            for name, patch in patches.items():
                member = "DBFilesClient\\" + name + ".dbc"
                raw, origin = current.read(member)
                assert raw == archive.read(member), (key, name, "Higher-priority or loose override")
                staged = ROOT / "Staged/Archives" / key / (name + ".dbc")
                backup = ROOT / "Rollback/Archives" / key / (name + ".dbc")
                staged.parent.mkdir(parents=True, exist_ok=True)
                backup.parent.mkdir(parents=True, exist_ok=True)
                backup.write_bytes(raw)
                staged.write_bytes(patch(raw))
                assert patch(staged.read_bytes()) == staged.read_bytes()
                entries.append(dict(member=member, path=str(staged), backup=str(backup),
                    before=digest(backup), after=digest(staged), previous_effective_archive=str(origin)))
        plan["archives"].append(dict(key=key, target=str(path), entries=entries,
                                     stamp=[path.stat().st_size, path.stat().st_mtime_ns]))
        for relative in ("Wow.exe", "Utils/WarcraftXL/WarcraftXL.dll", "WTF/Config.wtf"):
            target = client / relative
            if target.exists():
                plan["protected"][str(target)] = digest(target)
    for key, server in SERVERS.items():
        for name, patch in patches.items():
            target = server / f"Data/dbc/{name}.dbc"
            file(key + "/dbc/" + name + ".dbc", target, patch(target.read_bytes()))
        for row in build["products"]:
            source = Path(row["path"])
            file(key + "/" + source.name, server / source.name, source.read_bytes())
        for source in sources():
            file(str(Path(key) / "Source/AzerothCore" / source),
                 server / "Source/AzerothCore" / source, (REPO / source).read_bytes())
        file(key + "/SQL/" + SQL.name, server / "Data/data/sql/updates/db_world" / SQL.name, SQL.read_bytes())
        for target in server.joinpath("configs").glob("*.conf*"):
            raw = target.read_bytes()
            if target.name == "lightforged_warframe.conf.dist":
                file(str(Path(key) / "configs" / target.name), target,
                     (REPO / "conf/dist/lightforged_warframe.conf.dist").read_bytes())
            elif b"LightforgedWarframe.Health =" in raw and target.suffix == ".conf":
                text = raw.decode("utf-8-sig")
                for option, value, allowed in (("Health", "24500", ("20000", "24500")),
                                               ("HealthAt60", "14000", ("12000", "14000")),
                                               ("HealthPerStamina", "2", ("10", "2"))):
                    pattern = rf"(?m)^(LightforgedWarframe\.{option}\s*=\s*)([0-9.]+)"
                    found = re.findall(pattern, text)
                    assert len(found) == 1 and found[0][1] in allowed, (target, option, found)
                    text = re.sub(pattern, lambda match: match[1] + value, text)
                text = text.replace("# Level-70 spell damage is defined in Spell.dbc.",
                    "# Health and ability damage scale to pilot level through their level 60 and 70 anchors.")
                file(str(Path(key) / "configs" / target.name), target, text.encode("utf-8"))
            else:
                plan["protected"][str(target)] = digest(target)
        if server.joinpath("authserver.exe").is_file():
            plan["protected"][str(server / "authserver.exe")] = digest(server / "authserver.exe")
    for directory in (EDITOR / "WoW Spell Editor/DBC_335_wotlk", EDITOR / "Export", EDITOR / "WoW Spell Editor/Export"):
        for name, patch in patches.items():
            target = directory / (name + ".dbc")
            if target.exists():
                file(str(Path("editor") / target.relative_to(EDITOR)), target, patch(target.read_bytes()))
    # Full before-state is retained externally for rollback and unrelated-data comparison.
    with connect() as db, db.cursor() as cursor:
        before = {}
        for table in ("creature_template", "creature_template_spell", "spell_script_names"):
            cursor.execute(f"SELECT * FROM `{table}` ORDER BY 1,2")
            before[table] = list(cursor.fetchall())
        save(ROOT / "Rollback/Database.json", before)
        cursor.execute("SELECT * FROM updates WHERE name=%s", (SQL.name,))
        assert not cursor.fetchall(), "Migration already applied"
    save(ROOT / "Plan.json", plan)
    print(json.dumps(dict(prepared=True, files=len(plan["files"]), client_archives=3)))


def stop():
    guard(full=False)
    assert len(processes()) == 1
    sys.path.insert(0, str(REPO / "apps/lightforged-warframe"))
    import class_native_validation as fixture
    fixture.ROOT = ROOT
    fixture.REPORT["mode_name"] = "dark_portal_shutdown"
    for source in (SERVERS["dinklepack"] / "Logs").glob("*.log"):
        target = ROOT / "Logs_Before_Restart" / source.name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    with fixture.fixture(1, 1, "Portalstop") as (client, guid, spawn):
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
        check_protected(plan)
        for row in plan["files"]:
            target = Path(row["target"])
            assert (digest(target) if target.exists() else None) == row["before"], target
            assert digest(row["staged"]) == row["after"]
        for row in plan["archives"]:
            delivery.archive(ROOT, row)
            save(ROOT / "Plan.json", plan)
        for row in plan["files"]:
            target = Path(row["target"])
            # Atomic replacement is staged outside deployment roots, on the target's own volume.
            staging = Path(target.drive + "\\Codex_AtomicDeployment\\DarkPortalBalance")
            staging.mkdir(parents=True, exist_ok=True)
            assert staging.resolve().drive.upper() == target.resolve().drive.upper()
            temp = staging / (sha256(str(target).encode()).hexdigest() + ".stage")
            assert not temp.exists(), temp
            shutil.copy2(row["staged"], temp)
            assert digest(temp) == row["after"]
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(temp, target)
            assert digest(target) == row["after"]
        before = load(ROOT / "Rollback/Database.json")
        with connect() as db, db.cursor() as cursor:
            for table, rows in before.items():
                cursor.execute(f"SELECT * FROM `{table}` ORDER BY 1,2")
                assert list(cursor.fetchall()) == rows, table + " changed concurrently"
            for statement in SQL.read_text().split(";"):
                if statement.strip():
                    cursor.execute(statement)
            cursor.execute("INSERT INTO updates (name,hash,state,speed) VALUES (%s,%s,'RELEASED',0)",
                           (SQL.name, sha1(SQL.read_bytes()).hexdigest()))
            db.commit()
        check_protected(plan)
    plan.update(installed=True, installed_utc=datetime.now(timezone.utc).isoformat())
    save(ROOT / "Plan.json", plan)
    print("Installed and verified all three server packs, three clients and the DBC editor.", flush=True)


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


def sync_sources():
    """Publish final verification helpers and distributed defaults without replacing running binaries."""
    _, commit = guard()
    plan = load(ROOT / "Plan.json")
    assert plan["installed"]
    targets = []
    for key, server in SERVERS.items():
        for source in sources():
            targets.append((server / "Source/AzerothCore" / source, (REPO / source).read_bytes(),
                            Path(key) / "Source/AzerothCore" / source))
        source = REPO / "conf/dist/lightforged_warframe.conf.dist"
        targets.append((server / "configs" / source.name, source.read_bytes(), Path(key) / "configs" / source.name))
    with ExitStack() as stack:
        for name in ("server-publish", "server-publish.lock"):
            stack.enter_context(delivery.lease(name))
        check_protected(plan, permit_runtime_settings=True)
        for target, raw, label in targets:
            row = next((r for r in plan["files"] if r["target"] == str(target)), None)
            current = digest(target) if target.exists() else None
            if row:
                assert current == row["after"], target
            else:
                assert current == plan["protected"][str(target)], target
                backup = ROOT / "Rollback/Files" / label
                assert not backup.exists(), backup
                backup.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, backup)
                assert digest(backup) == current
                row = dict(target=str(target), staged=str(ROOT / "Staged/Files" / label),
                           backup=str(backup), before=current, after=current)
                plan["files"].append(row)
                del plan["protected"][str(target)]
            staged = Path(row["staged"])
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(raw)
            row["after"] = digest(staged)
            staging = Path(target.drive + "\\Codex_AtomicDeployment\\DarkPortalBalance")
            staging.mkdir(parents=True, exist_ok=True)
            assert staging.resolve().drive.upper() == target.resolve().drive.upper()
            temp = staging / (sha256(str(target).encode()).hexdigest() + ".stage")
            assert not temp.exists(), temp
            shutil.copy2(staged, temp)
            assert digest(temp) == row["after"]
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(temp, target)
            assert digest(target) == row["after"]
            save(ROOT / "Plan.json", plan)
        plan["commit"] = commit
        save(ROOT / "Plan.json", plan)
    print("Published final source mirrors and Warframe configuration defaults to all three server packs.")


def verify():
    guard(full=False)
    plan = load(ROOT / "Plan.json")
    assert plan["installed"] and len(processes()) == 1
    with socket.create_connection(("127.0.0.1", 8085), 5):
        pass
    assert all(digest(r["target"]) == r["after"] for r in plan["files"])
    settings_changes = check_protected(plan, permit_runtime_settings=True)
    for row in plan["archives"]:
        with effective.Effective(CLIENTS[row["key"]]) as current:
            for entry in row["entries"]:
                raw, origin = current.read(entry["member"])
                assert sha256(raw).hexdigest() == entry["after"]
    before = load(ROOT / "Rollback/Database.json")
    with connect() as db, db.cursor() as cursor:
        cursor.execute("SELECT * FROM creature_template ORDER BY 1,2")
        actual = list(cursor.fetchall())
        assert [{k: v for k, v in r.items() if k not in ("HealthModifier", "DamageModifier")}
                for r in actual if r["entry"] in ENEMIES] == [
                    {k: v for k, v in r.items() if k not in ("HealthModifier", "DamageModifier")}
                    for r in before["creature_template"] if r["entry"] in ENEMIES]
        assert [r for r in actual if r["entry"] not in ENEMIES] == [
            r for r in before["creature_template"] if r["entry"] not in ENEMIES]
        for row, expected in zip([r for r in actual if r["entry"] in ENEMIES], load(ROOT / "Expected_Templates.json")):
            assert abs(row["HealthModifier"] / expected["HealthModifier"] - 1) < 1e-5
            assert abs(row["DamageModifier"] / expected["DamageModifier"] - 1) < 1e-5
        cursor.execute("SELECT ID FROM spell_dbc WHERE ID BETWEEN 903300 AND 903332 "
                       "OR ID BETWEEN 977110 AND 977115 OR ID=251569")
        assert not cursor.fetchall(), "Unexpected SQL spell override"
    save(ROOT / "Reports/Delivery.json", dict(passed=True, commit=plan["commit"], files=len(plan["files"]),
        clients=3, servers=3, protected_files=len(plan["protected"]), live_database_verified=True,
        unrelated_templates_preserved=True, retained_runtime_settings_changes=settings_changes,
        rendered_client_verified=False, runtime=processes()))
    print("PASS installed hashes, effective archive readback, live SQL and worldserver startup")


if __name__ == "__main__":
    globals()[sys.argv[1]]()
