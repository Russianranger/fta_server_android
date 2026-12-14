"""Publish Wraith Walk under shared leases; preserve unrelated archive and runtime content."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
import prepare as task
from verify_database import connect


def local_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(filename))
    value = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(value)
    return value


build = local_module("wraith_build", "build.py")
verify = local_module("wraith_verify", "verify.py")

CURRENT = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
CLIENT_CPP = Path("scripts/wxl-character-animation-lab/src/CharacterAnimationLab.cpp")
SERVER_CPP = Path("src/server/scripts/Custom/dk_wraith_walk.cpp")
LOADER = Path("src/server/scripts/Custom/custom_script_loader.cpp")
CHARGE_LOADER = Path("src/server/game/Spells/SpellMgr.cpp")
ORIGINAL_RUN = subprocess.run


def run(*args, **kwargs):
    if "stdin" not in kwargs and "input" not in kwargs:
        kwargs["stdin"] = subprocess.DEVNULL
    return ORIGINAL_RUN(*args, **kwargs)


subprocess.run = run


def digest(path):
    return task.publisher.digest(path)


def copy(source, target):
    source, target = Path(source), Path(target)
    expected = digest(source)
    if not target.exists() or digest(target) != expected:
        temporary = target.with_name(target.name + ".wraith-install-tmp")
        assert not temporary.exists(), temporary
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, temporary)
        assert digest(temporary) == expected
        os.replace(temporary, target)
    assert digest(target) == expected
    return dict(path=str(target), sha256=expected)


def ready():
    plan = task.load(task.ROOT / "Plan.json")
    tests = task.load(task.ROOT / "Verification/data.json")
    callbacks = task.load(task.ROOT / "Verification/callbacks.json")
    assert tests["data"]["passed"] and tests["sql"]["passed"] and callbacks["passed"]
    assert digest(task.REPO / SERVER_CPP) == callbacks["source_sha256"]
    assert task.sha((task.REPO / CHARGE_LOADER).read_text().encode()) == callbacks["loader_sha256"]
    server = task.load(build.SERVER_BUILD / "Receipt.json")
    assert server["passed"] and server["source_unchanged"]
    inputs = task.load(build.SERVER_BUILD / "Inputs.json")["files"]
    assert all(digest(row["path"]) == row["sha256"] for row in inputs), "Server source drift"
    for product in server["products"].values():
        assert digest(product["path"]) == product["sha256"]
    client = task.load(build.CLIENT_OUT / "build-receipt.json")
    assert client["passed"] and digest(client["path"]) == client["sha256"]
    manifest = task.load(build.CLIENT_OUT / "source-manifest.json")
    expected = next(r for r in manifest["files"]["WarcraftXL"] if r["path"] == CLIENT_CPP.as_posix())
    assert digest(build.CLIENT_SOURCE / CLIENT_CPP) == expected["sha256"]
    if "initial_plan" in plan:
        hover = task.load(task.ROOT / "Verification/hover.json")
        assert hover["passed"] and digest(build.CLIENT_SOURCE / CLIENT_CPP) == hover["source_sha256"]
    assert digest(task.MIGRATION) == plan["sql_sha256"]
    return plan, server, client, manifest


def current_candidate(row, raw, source):
    if task.sha(raw) in (row["before_sha256"], row["sha256"]):
        return row
    # Another completed release may have added unrelated rows since preparation.
    owned = task.load(task.ROOT / "Owned_Rows.json")[row["table"]]
    return task.merge(row["label"], row["table"], raw, owned, source, row["target"], row["kind"])


def clients():
    plan, _, client_build, manifest = ready()
    rows, receipts, files, protected = [], [], [], []
    with task.lease("client-archive-write"), task.lease("wxl-runtime-write"):
        task.publisher.closed(("WoW", "WarcraftXLHost"))
        current_bytes = CURRENT.read_bytes()
        current = task.load(CURRENT)
        assert current["source_manifest_sha256"] == manifest["baseline_source_manifest_sha256"]
        for label, root in task.CLIENTS.items():
            assert digest(root / "WarcraftXL.dll") in (current["core_sha256"], client_build["sha256"])
            assert digest(root / "Utils/WarcraftXLHost.exe") == client_build["retained_host_sha256"]
            for relative in ("d3d9.dll", "Utils/WarcraftXLHost.exe", "WarcraftXL.cfg", "WTF/Config.wtf",
                             "Utils/WarcraftXL/visuals/WarcraftXLVisuals.dll",
                             "Utils/WarcraftXL/backends/dxvk/d3d9.dll", "WTF/WXL/Environment.ini"):
                path = root / relative
                if path.is_file():
                    protected.append(dict(path=str(path), sha256=digest(path)))
            with task.Effective(root) as effective:
                for row in [r for r in plan["tables"] if r["kind"] == "client" and r["label"] == label]:
                    raw, source = effective.read(row["member"])
                    assert Path(source).name.lower() == "patch-i.mpq"
                    rows.append(current_candidate(row, raw, source))
                for row in [r for r in plan["protected"] if r["label"] == label]:
                    raw, source = effective.read(row["member"])
                    assert raw
                    protected.append(dict(label=label, member=row["member"], source=source, sha256=task.sha(raw)))
        task.save(task.DELIVERY / "Client_Plan.json", dict(tables=rows, protected=protected))
        task.publisher.ROOT = task.DELIVERY
        task.publisher.save = lambda name, value: task.save(task.DELIVERY / name, value)
        for label, root in task.CLIENTS.items():
            assets = [r for r in rows if r["label"] == label]
            receipts.append(task.publisher.publish_archive(label, root / "Data/Patch-I.mpq", assets))
            files.append(copy(client_build["path"], root / "WarcraftXL.dll"))
            with task.Effective(root) as effective:
                for row in assets + [r for r in protected if r.get("label") == label]:
                    raw, _ = effective.read(row["member"])
                    assert task.sha(raw) == row["sha256"]
        for row in protected:
            if "path" in row:
                assert digest(row["path"]) == row["sha256"]
        for server in list(task.SERVERS.values())[1:]:
            files.append(copy(build.CLIENT_SOURCE / CLIENT_CPP, server / "Source/WarcraftXL" / CLIENT_CPP))
        files.append(copy(build.CLIENT_SOURCE / CLIENT_CPP, task.ROOT / "Source/WarcraftXL" / CLIENT_CPP))
        assert CURRENT.read_bytes() == current_bytes
        task.publisher.install_bytes(task.DELIVERY / "Client_Previous_Release.json", current_bytes)
        receipt = dict(passed=True, archives=receipts, files=files, protected=protected,
            core_sha256=client_build["sha256"], source_commit=manifest["source_commit_after"],
            build_receipt=str(build.CLIENT_OUT / "build-receipt.json"), gameplay_verified=False)
        task.save(task.DELIVERY / "Clients.json", receipt)
        current["previous_wraith_walk_release"] = {key:current.get(key) for key in
            ("commit", "core_sha256", "receipt", "source_manifest", "source_manifest_sha256", "gameplay_status")}
        current.update(utc=datetime.now(timezone.utc).isoformat(), commit=manifest["source_commit_after"],
            core_sha256=client_build["sha256"], receipt=str(task.DELIVERY / "Clients.json"),
            receipt_sha256=digest(task.DELIVERY / "Clients.json"),
            source_manifest=str(build.CLIENT_OUT / "source-manifest.json"),
            source_manifest_sha256=digest(build.CLIENT_OUT / "source-manifest.json"),
            build_receipt=str(build.CLIENT_OUT / "build-receipt.json"),
            build_receipt_sha256=digest(build.CLIENT_OUT / "build-receipt.json"),
            status="Wraith Walk hover mapping deployed and readback verified in all three clients",
            gameplay_verified=False, gameplay_scope="Wraith Walk; prior feature acceptance retained in release history",
            gameplay_status="Pending fresh-client Wraith Walk/Levitate visual and movement checks",
            gameplay_report=str(task.DELIVERY / "Clients.json"))
        task.save(CURRENT, current)
    print("Wraith Walk DBCs and WarcraftXL verified in all three clients", flush=True)


def sources():
    files = []
    owned = [p for p in Path(__file__).parent.iterdir() if p.suffix in (".py", ".md", ".in")]
    owned += [task.REPO / SERVER_CPP, task.MIGRATION]
    for server in task.SERVERS.values():
        for source in owned:
            files.append(copy(source, server / "Source/AzerothCore" / source.relative_to(task.REPO)))
        target = server / "Source/AzerothCore" / LOADER
        raw = target.read_bytes()
        newline = b"\r\n" if b"\r\n" in raw else b"\n"
        for old, new in ((b"void AddSC_dk_tier6_sets();", b"void AddSC_dk_wraith_walk();"),
                         (b"    AddSC_dk_tier6_sets();", b"    AddSC_dk_wraith_walk();")):
            assert raw.count(old) == 1
            if new not in raw:
                raw = raw.replace(old, old + newline + new)
            assert raw.count(new) == 1
        task.publisher.install_bytes(target, raw)
        files.append(dict(path=str(target), sha256=digest(target)))
        files.append(copy(task.MIGRATION, server / "Data/data/sql/updates/pending_db_world" / task.MIGRATION.name))
        target = server / "Source/AzerothCore" / CHARGE_LOADER
        raw = target.read_bytes()
        old = b"if (info->IsPassive() || info->IsChanneled() || info->IsCooldownStartedOnEvent() ||"
        new = (b"// Mobile channels spend their charge at activation, like instant spells.\n"
               b"                // Keep ordinary stationary channels excluded from charge pools.\n"
               b"                if (info->IsPassive() || (info->IsChanneled() && !info->IsActionAllowedChannel()) ||\n"
               b"                    info->IsCooldownStartedOnEvent() ||")
        if b"\r\n" in raw:
            new = new.replace(b"\n", b"\r\n")
        if old in raw:
            assert raw.count(old) == 1
            raw = raw.replace(old, new)
        assert new in raw
        task.publisher.install_bytes(target, raw)
        files.append(dict(path=str(target), sha256=digest(target)))
    for source in owned + [task.REPO / LOADER, task.REPO / CHARGE_LOADER]:
        files.append(copy(source, task.ROOT / "Source/AzerothCore" / source.relative_to(task.REPO)))
    files.append(copy(Path(__file__).with_name("README.md"), task.ROOT / "Findings.md"))
    return files


def database():
    selectors = dict(spell_dbc=f"ID={task.SPELL}", spell_script_names=f"spell_id={task.SPELL}",
                     spell_charge_cooldowns=f"spell={task.SPELL}",
                     playercreateinfo_spell_custom=f"Spell={task.SPELL} AND classmask=32")
    with connect() as connection, connection.cursor() as cursor:
        before = {}
        for table, where in selectors.items():
            cursor.execute(f"SELECT * FROM `{table}` WHERE {where}")
            before[table] = cursor.fetchall()
        task.save(task.DELIVERY / "Database_Preimage.json", before)
        assert all(not rows for rows in before.values()), "Private Wraith Walk rows already exist; inspect before replay"
        try:
            for statement in verify.statements():
                if statement != "COMMIT":
                    cursor.execute(statement)
            after = {}
            for table, where in selectors.items():
                cursor.execute(f"SELECT * FROM `{table}` WHERE {where}")
                after[table] = cursor.fetchall()
                assert len(after[table]) == 1
            assert after["spell_charge_cooldowns"][0]["maxCharges"] == 2
            assert after["spell_charge_cooldowns"][0]["recoveryTimeMs"] == 60000
            assert after["spell_dbc"][0]["DurationIndex"] == 35
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
    task.save(task.DELIVERY / "Database.json", dict(passed=True, rows=after, migration_sha256=digest(task.MIGRATION)))


def servers(database_already_applied=False):
    plan, server_build, _, _ = ready()
    with task.lease("server-publish"), task.lease("server-dbc-write"):
        task.publisher.closed(("worldserver",))
        task.save(task.DELIVERY / "Runtime_Before.json", dict(already_stopped=True,
            executable_sha256=digest(task.SERVERS["dinklepack"] / "worldserver.exe"),
            utc=datetime.now(timezone.utc).isoformat()))
        rows, files, protected = [], [], []
        for row in [r for r in plan["tables"] if r["kind"] == "server"]:
            rows.append(current_candidate(row, Path(row["target"]).read_bytes(), row["target"]))
        for root in task.SERVERS.values():
            for name in ("CreatureDisplayInfo.dbc", "ItemDisplayInfo.dbc", "SpellIcon.dbc"):
                path = root / "Data/dbc" / name
                protected.append(dict(path=str(path), sha256=digest(path)))
        task.save(task.DELIVERY / "Server_Plan.json", dict(tables=rows, protected=protected))
        for row in rows:
            files.append(copy(row["path"], row["target"]))
        files += sources()
        if database_already_applied:
            # This revision changes only visual kits and C++; never replay an applied migration.
            with connect() as connection, connection.cursor() as cursor:
                cursor.execute(f"SELECT maxCharges,recoveryTimeMs FROM spell_charge_cooldowns WHERE spell={task.SPELL}")
                assert cursor.fetchall() == [{"maxCharges":2, "recoveryTimeMs":60000}]
        else:
            database()
        for root in task.SERVERS.values():
            for suffix, product in server_build["products"].items():
                files.append(copy(product["path"], root / ("worldserver." + suffix)))
        assert all(digest(row["path"]) == row["sha256"] for row in protected)
        task.save(task.DELIVERY / "Servers.json", dict(passed=True, files=files, protected=protected,
            tables=rows, build_receipt=str(build.SERVER_BUILD / "Receipt.json"), gameplay_verified=False))
        command = "$p=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' " \
            "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' " \
            "-WindowStyle Hidden -PassThru; $p.Id"
        started = run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
            check=True, capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        task.save(task.DELIVERY / "Started.json", dict(pid=int(started.stdout.strip()),
            utc=datetime.now(timezone.utc).isoformat(), executable=server_build["products"]["exe"]))
        print("Wraith Walk server data, SQL and binaries deployed; worldserver started", flush=True)


if __name__ == "__main__":
    assert __debug__
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("clients", "servers", "sources"))
    mode = parser.parse_args().mode
    if mode == "sources":
        with task.lease("server-publish"):
            task.save(task.DELIVERY / "Source_Mirrors.json", dict(passed=True, files=sources()))
    else:
        {"clients":clients, "servers":servers}[mode]()
