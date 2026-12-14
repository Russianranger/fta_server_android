"""Publish the reviewed raid rewards without replacing unrelated DBC records or archive members."""
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from types import SimpleNamespace
import argparse
import ast
import hashlib
import json
import socket
import subprocess
from rewards import BASE, CPP, REPO, ROOT, SQL, common, snapshot, statements

SHARE = ROOT.with_name("Raid_Presentation_Repair_20261011") / "Share"
ADDON_ROOT = Path("apps/well-of-eternity-loot/addon")


def sources():
    return CPP + [SQL.relative_to(REPO)] + [Path(p) for p in (
        "apps/dark-portal-60/verify.py", "apps/well-of-eternity-palace/finale_test.cpp.in",
        "apps/well-of-eternity-loot/atlasloot.py",
        "apps/well-of-eternity-loot/addon/AtlasLoot/custom_raid_loot.lua",
        "apps/well-of-eternity-loot/addon/AtlasLoot_BurningCrusade/custom_raid_loot.lua",
    )] + [p.relative_to(REPO) for p in Path(__file__).parent.iterdir() if p.is_file()]


def builder():
    path = REPO / "apps/questie-server-bridge/deploy.py"
    tree = ast.parse(path.read_text())
    tree.body = [n for n in tree.body if isinstance(n, ast.FunctionDef) and
                 n.name in ("head", "native_inputs", "build", "ready")]
    scope = dict(Path=Path, subprocess=subprocess, common=common, datetime=datetime, timezone=timezone,
                 REPO=REPO, ROOT=ROOT, BUILD=Path(r"C:\AzerothCore\Burning_Legacy_Bins"))
    exec(compile(tree, str(path), "exec"), scope)
    return SimpleNamespace(**scope)


def add(plan, source, target):
    raw = target.read_bytes() if target.exists() else None
    if raw is not None and common.sha(raw) != common.digest(source):
        common.publisher.install_bytes(ROOT / "Before/Files" / (common.sha(raw) + "_" + target.name), raw)
    plan.append(dict(path=str(source), target=str(target), sha256=common.digest(source),
                     before_sha256=common.sha(raw) if raw is not None else None))


def stage():
    files, addons = [], []
    for label, root in common.SERVERS.items():
        for relative in sources():
            target = root / "Source/AzerothCore" / relative
            output = (REPO / relative).read_bytes()
            if target.exists() and target.read_bytes() != output:
                baseline = subprocess.run(["git", "show", BASE + ":" + relative.as_posix()], cwd=REPO,
                                          capture_output=True)
                assert baseline.returncode == 0, (target, "Unexpected existing file")
                text = target.read_text(encoding="utf-8-sig")
                old = baseline.stdout.decode("utf-8-sig").replace("\r\n", "\n").splitlines(True)
                new = output.decode("utf-8-sig").replace("\r\n", "\n").splitlines(True)
                for group in SequenceMatcher(a=old, b=new, autojunk=False).get_grouped_opcodes(3):
                    before = "".join(old[group[0][1]:group[-1][2]])
                    after = "".join(new[group[0][3]:group[-1][4]])
                    if text.count(before) == 1:
                        text = text.replace(before, after, 1)
                    else:
                        assert text.count(after) == 1, (target, "Source drift")
                output = text.encode("utf-8")
            staged = ROOT / "Staged" / label / relative
            common.publisher.install_bytes(staged, output)
            add(files, staged, target)
        add(files, SQL, root / "Data/data/sql/updates/pending_db_world" / SQL.name)
    for root in common.CLIENTS.values():
        for folder in ("AtlasLoot", "AtlasLoot_BurningCrusade"):
            source = REPO / ADDON_ROOT / folder / "custom_raid_loot.lua"
            target = root / "Interface/AddOns" / folder / source.name
            baseline = subprocess.check_output(["git", "show", BASE + ":" + source.relative_to(REPO).as_posix()],
                                               cwd=REPO)
            assert target.read_bytes().replace(b"\r\n", b"\n") in (baseline, source.read_bytes()), target
            assert source.name in (target.parent / (folder + ".toc")).read_text(encoding="utf-8-sig")
            add(addons, source, target)
    common.save(ROOT / "Source_Plan.json", files)
    common.save(ROOT / "Addon_Plan.json", addons)
    for name in ("Lint", "SQL", "Native", "Contracts", "AtlasLoot"):
        assert common.load(ROOT / f"Verification/{name}.json")["passed"]
    common.save(ROOT / "Seal.json", dict(sources={str(p): common.digest(REPO / p) for p in sources()},
        plans={n: common.digest(ROOT / n) for n in ("DBC_Plan.json", "Source_Plan.json", "Addon_Plan.json",
                                                  "Expected_SQL.json", "Before_SQL.json")}))
    print("Source mirrors, runtime migration and addons staged and sealed", flush=True)


def reviewed():
    seal = common.load(ROOT / "Seal.json")
    assert all(common.digest(REPO / p) == sha for p, sha in seal["sources"].items()), "Source changed since validation"
    assert all(common.digest(ROOT / p) == sha for p, sha in seal["plans"].items())
    # Packaging-only commits do not require recompiling identical native inputs.
    receipt = common.load(ROOT / "Build_Receipt.json")
    assert receipt["passed"] and receipt["source_unchanged"]
    assert common.load(ROOT / "Build_Inputs.json") == builder().native_inputs()
    for product in receipt["products"].values():
        assert common.digest(product["path"]) == product["sha256"]
    return receipt


def install_files(plan):
    for row in plan:
        target = Path(row["target"])
        assert common.digest(row["path"]) == row["sha256"]
        current = common.digest(target) if target.exists() else None
        assert current in (row["before_sha256"], row["sha256"]), (target, "Changed since staging")
    result = []
    for row in plan:
        common.publisher.install_bytes(Path(row["target"]), Path(row["path"]).read_bytes())
        assert common.digest(row["target"]) == row["sha256"]
        result.append(dict(path=row["target"], sha256=row["sha256"]))
    return result


def protected():
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as reader:
            for row in common.load(ROOT / "Protected.json"):
                if row["label"] == label:
                    assert common.sha(reader.read(row["member"])[0]) == row["sha256"]


def clients():
    reviewed()
    publisher = common.publisher
    publisher.ROOT = ROOT
    publisher.save = lambda name, value: common.save(ROOT / name, value)
    archives = []
    with common.lease("client-archive-write"), common.lease("client-addon-write"):
        publisher.closed(("Wow", "WarcraftXLHost"))
        protected()
        for label, root in common.CLIENTS.items():
            plan = [r for r in common.load(ROOT / "DBC_Plan.json") if r["kind"] == "client" and r["label"] == label]
            with common.Effective(root) as reader:
                for row in plan:
                    assert common.sha(reader.read(row["member"])[0]) in (row["before_sha256"], row["sha256"])
            archives.append(publisher.publish_archive(label, root / "Data/Patch-I.mpq", plan))
        addons = install_files(common.load(ROOT / "Addon_Plan.json"))
        protected()
    common.save(ROOT / "Published_Clients.json", dict(archives=archives, addons=addons))
    print("Achievement/item records and AtlasLoot published to all three clients", flush=True)


def servers():
    receipt = reviewed()
    files = common.load(ROOT / "Source_Plan.json") + [r for r in common.load(ROOT / "DBC_Plan.json")
                                                    if r["kind"] == "server"]
    with common.lease("server-publish"), common.lease("server-dbc-write"):
        common.publisher.closed(("worldserver",))
        with common.connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
            before = snapshot(cursor)
            assert before in (common.load(ROOT / "Before_SQL.json"), common.load(ROOT / "Expected_SQL.json"))
            connection.begin()
            try:
                for statement in statements():
                    cursor.execute(statement)
                assert snapshot(cursor) == common.load(ROOT / "Expected_SQL.json")
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        installed = install_files(files)
        for root in common.SERVERS.values():
            old = root / "worldserver.exe"
            if old.exists():
                backup = ROOT / "Before/Server" / (common.digest(old) + "_worldserver.exe")
                if not backup.exists():
                    common.copy(old, backup)
            for suffix, product in receipt["products"].items():
                installed.append(common.copy(product["path"], root / ("worldserver." + suffix)))
    common.save(ROOT / "Published_Servers.json", dict(files=installed, source_head=receipt["source_head"],
                worldserver_sha256=receipt["products"]["exe"]["sha256"]))
    print("SQL, DBCs, source and matching binaries published to all three server roots", flush=True)


def share():
    receipt = reviewed()
    assert SHARE.is_dir()
    for relative in sources():
        common.copy(REPO / relative, SHARE / "Source/AzerothCore" / relative)
    common.copy(SQL, SHARE / "Server/Data/data/sql/updates/pending_db_world" / SQL.name)
    common.copy(receipt["products"]["exe"]["path"], SHARE / "Server/worldserver.exe")
    for row in common.load(ROOT / "DBC_Plan.json"):
        if row["kind"] == "server" and row["label"] == "dinklepack":
            common.copy(row["path"], SHARE / "Server/Data/dbc" / (row["table"] + ".dbc"))
        if row["kind"] == "client" and row["label"] == "chromiecraft":
            common.copy(row["path"], SHARE / "Client/MPQ_Source/Patch-I" / row["member"].replace("\\", "/"))
    for folder in ("AtlasLoot", "AtlasLoot_BurningCrusade"):
        common.copy(REPO / ADDON_ROOT / folder / "custom_raid_loot.lua",
                    SHARE / "Client/Interface/AddOns" / folder / "custom_raid_loot.lua")
    common.copy(Path(__file__).with_name("README.md"), SHARE / "Raid_Challenge_Rewards.md")
    readme = SHARE / "README.md"
    text = readme.read_text(encoding="utf-8-sig")
    text = text.replace(
        "Server/worldserver.exe is the same binary as the preceding release; this follow-up needs no new C++ build.",
        "Server/worldserver.exe includes the new raid challenge scripts; install it with these DBCs and SQL.")
    if "Raid_Challenge_Rewards.md" not in text:
        text += "\nRaid challenge achievements, title requirements and bonus necklaces: "
        text += "[Raid_Challenge_Rewards.md](Raid_Challenge_Rewards.md).\n"
    common.publisher.install_bytes(readme, text.encode("utf-8"))
    common.copy(ROOT / "Necklaces.json", SHARE / "Challenge_Necklaces.json")
    common.copy(ROOT / "Owned_DBC_Rows.json", SHARE / "Challenge_Owned_DBC_Rows.json")
    common.copy(ROOT / "Build_Receipt.json", SHARE / "Verification/Raid_Challenges/Build_Receipt.json")
    for path in (ROOT / "Verification").glob("*.json"):
        common.copy(path, SHARE / "Verification/Raid_Challenges" / path.name)
    for name in ("Release.json", "Verified.json", "Release_Verification.json"):
        old = SHARE / name
        previous = SHARE / "Verification/Before_Raid_Challenges" / name
        if old.exists() and not previous.exists():
            common.copy(old, previous)
    common.save(SHARE / "Release.json", dict(source_head=builder().head(),
        build_source_head=receipt["source_head"], worldserver_sha256=receipt["products"]["exe"]["sha256"],
        packaged_utc=datetime.now(timezone.utc).isoformat(), gameplay_verified=False))
    common.save(SHARE / "Verified.json", dict(passed=True, gameplay_verified=False,
        sources=common.load(ROOT / "Seal.json")["sources"], native_inputs_unchanged=True))
    common.save(SHARE / "Release_Verification.json", dict(passed=True, gameplay_verified=False,
        checks=["SQL", "Native", "Contracts", "Lint", "AtlasLoot"], build_source_head=receipt["source_head"]))
    common.save(ROOT / "Share_Manifest.json", [dict(path=str(p.relative_to(SHARE)), sha256=common.digest(p))
                                              for p in SHARE.rglob("*") if p.is_file()])
    print("Updated the complete loose release:", SHARE, flush=True)


def start():
    with common.lease("server-publish"):
        common.publisher.closed(("worldserver",))
        root = common.SERVERS["dinklepack"]
        expected = common.load(ROOT / "Published_Servers.json")["worldserver_sha256"]
        assert common.digest(root / "worldserver.exe") == expected
        command = r"$raidProcess = Start-Process -FilePath 'F:\Desktop\Dinklepack\worldserver.exe' "
        command += r"-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\Desktop\Dinklepack' "
        command += "-WindowStyle Hidden -PassThru; $raidProcess.Id"
        pid = int(subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                         stdin=subprocess.DEVNULL, text=True).strip())
        common.save(ROOT / "Started.json", dict(pid=pid, utc=datetime.now(timezone.utc).isoformat()))
    print("Updated worldserver started", flush=True)


def installed():
    reviewed()
    protected()
    servers = common.load(ROOT / "Published_Servers.json")
    clients = common.load(ROOT / "Published_Clients.json")
    for row in servers["files"] + clients["addons"]:
        assert common.digest(row["path"]) == row["sha256"]
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as reader:
            for row in common.load(ROOT / "DBC_Plan.json"):
                if row["kind"] == "client" and row["label"] == label:
                    assert common.sha(reader.read(row["member"])[0]) == row["sha256"]
    for row in common.load(ROOT / "Share_Manifest.json"):
        assert common.digest(SHARE / row["path"]) == row["sha256"]
    with common.connect() as connection, connection.cursor() as cursor:
        assert snapshot(cursor) == common.load(ROOT / "Expected_SQL.json")
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (SQL.name,))
        update = cursor.fetchone()
        assert update and update["hash"].lower() == hashlib.sha1(SQL.read_bytes()).hexdigest()
    command = "Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
    command += "Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress"
    process = json.loads(subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True))
    started = common.load(ROOT / "Started.json")
    assert process["ProcessId"] == started["pid"]
    assert process["ExecutablePath"] == str(common.SERVERS["dinklepack"] / "worldserver.exe")
    logs = common.SERVERS["dinklepack"] / "Logs"
    assert (logs / "Server.log").stat().st_mtime >= datetime.fromisoformat(started["utc"]).timestamp()
    assert "(worldserver-daemon) ready..." in (logs / "Server.log").read_text(errors="replace")
    errors = (logs / "Errors.log").read_text(errors="replace")
    assert not errors.strip(), errors[-4000:]
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as connection:
        header = connection.recv(4)
        assert len(header) == 4 and int.from_bytes(header[2:4], "little") == 0x01EC
    common.save(ROOT / "Final_Verification.json", dict(passed=True, process=process, updater=update,
        source_head=builder().head(), build_source_head=servers["source_head"],
        client_roots=3, server_roots=3, loose_release=str(SHARE),
        startup_ready=True, gameplay_verified=False))
    print("All deployed copies, live SQL, complete package, updater and clean startup verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("stage", "build", "clients", "servers", "share", "start", "verify"))
    {"stage": stage, "build": lambda: builder().build(), "clients": clients, "servers": servers,
     "share": share, "start": start, "verify": installed}[parser.parse_args().mode]()
