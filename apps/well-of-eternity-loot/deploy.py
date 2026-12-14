"""Publish the reviewed raid, addon and druid changes across maintained F:/G: roots."""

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
from woe_loot import ROOT, REPO, common

checks = common.module("woe_deploy_checks", Path(__file__).with_name("verify.py"))
dark = common.module("woe_deploy_dark", Path(__file__).with_name("dark_portal.py"))
SQL = checks.SQL
MODULE = checks.MODULE
MODULE_SOURCE = Path("modules/mod-individual-progression/src/IndividualProgressionPlayer.cpp")


def builder():
    path = REPO / "apps/questie-server-bridge/deploy.py"
    tree = ast.parse(path.read_text())
    tree.body = [
        n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ("head", "native_inputs", "build", "ready")
    ]
    scope = dict(
        Path=Path,
        subprocess=subprocess,
        common=common,
        datetime=datetime,
        timezone=timezone,
        REPO=REPO,
        ROOT=ROOT,
        BUILD=Path(r"C:\AzerothCore\Burning_Legacy_Bins"),
    )
    exec(compile(tree, str(path), "exec"), scope)
    return SimpleNamespace(**scope)


def owned_sources():
    return [MODULE_SOURCE, SQL.relative_to(REPO)] + dark.sources() + [
        p.relative_to(REPO) for p in Path(__file__).parent.rglob("*") if p.is_file() and "__pycache__" not in p.parts
    ]


def add(plan, path, target):
    target = Path(target)
    plan.append(
        dict(
            path=str(path),
            target=str(target),
            sha256=common.digest(path),
            before_sha256=common.digest(target) if target.exists() else None,
        )
    )


def stage():
    plan = []
    addons = []
    for label, root in common.SERVERS.items():
        for relative in owned_sources():
            target = root / "Source/AzerothCore" / relative
            result = (REPO / relative).read_bytes()
            if relative == dark.CONFIG and target.exists():
                result = dark.config_text(target.read_bytes())
            if relative == dark.CPP and target.exists():
                old = subprocess.check_output(["git", "show", "14f136366d76abd8b5187b1a31f907cc84f2807a:" +
                                               relative.as_posix()], cwd=REPO)
                assert target.read_bytes().replace(b"\r\n", b"\n") in (
                    old.replace(b"\r\n", b"\n"), result.replace(b"\r\n", b"\n")), "Dark Portal source drift"
            if relative == MODULE_SOURCE and target.exists():
                raw = target.read_bytes()
                text = raw.decode("utf-8-sig").replace("\r\n", "\n")
                old = subprocess.check_output(
                    ["git", "show", checks.MODULE_BASE + ":src/IndividualProgressionPlayer.cpp"], cwd=MODULE
                )
                a = old.decode("utf-8-sig").replace("\r\n", "\n").splitlines(True)
                b = result.decode("utf-8-sig").replace("\r\n", "\n").splitlines(True)
                for group in SequenceMatcher(a=a, b=b, autojunk=False).get_grouped_opcodes(3):
                    before = "".join(a[group[0][1] : group[-1][2]])
                    after = "".join(b[group[0][3] : group[-1][4]])
                    if text.count(before) == 1:
                        text = text.replace(before, after, 1)
                    else:
                        assert text.count(after) == 1, (target, "Source mirror drift")
                result = text.replace("\n", "\r\n" if b"\r\n" in raw else "\n").encode()
            path = ROOT / "Staged" / label / "Source" / relative
            common.publisher.install_bytes(path, result)
            add(plan, path, target)
        add(plan, SQL, root / "Data/data/sql/updates/pending_db_world" / SQL.name)
        add(plan, dark.SQL, root / "Data/data/sql/updates/pending_db_world" / dark.SQL.name)
        config = root / "configs/worldserver.conf"
        staged = ROOT / "Staged" / label / "worldserver.conf"
        common.publisher.install_bytes(staged, dark.config_text(config.read_bytes()))
        add(plan, staged, config)
    for label, root in common.CLIENTS.items():
        for folder in ("AtlasLoot", "AtlasLoot_BurningCrusade"):
            target = root / "Interface/AddOns" / folder
            source = Path(__file__).parent / "addon" / folder / "custom_raid_loot.lua"
            add(addons, source, target / source.name)
            toc = target / (folder + ".toc")
            raw = toc.read_bytes()
            line = source.name
            output = (
                raw
                if line in raw.decode("utf-8-sig").splitlines()
                else raw.rstrip(b"\r\n") + b"\n" + line.encode() + b"\n"
            )
            staged = ROOT / "Staged" / label / (folder + ".toc")
            common.publisher.install_bytes(staged, output)
            add(addons, staged, toc)
    common.save(ROOT / "Source_Plan.json", plan)
    common.save(ROOT / "Addon_Plan.json", addons)
    print("Staged three server source/SQL mirrors and all three AtlasLoot deployments", flush=True)


def seal():
    for name in ("SQL", "Access", "Assets", "Lint", "AtlasLoot", "DarkPortal_SQL", "DarkPortal_Data",
                 "Distinct_Weapons", "Defender_Pose"):
        assert common.load(ROOT / f"Verification/{name}.json")["passed"], name
    assert common.load(ROOT / "Art/Glow_Protection.json")
    assert len(common.load(ROOT / "Art/Preview_Proof.json")) == 8
    common.save(
        ROOT / "Verification.json",
        dict(
            passed=True,
            gameplay_verified=False,
            source_hashes={str(p): common.digest(REPO / p) for p in owned_sources()},
            plans={
                n: common.digest(ROOT / n)
                for n in (
                    "Asset_Plan.json",
                    "DBC_Plan.json",
                    "Source_Plan.json",
                    "Addon_Plan.json",
                    "Items.json",
                    "Expected_SQL.json",
                    "Druid/Plan.json",
                    "Extra_Items.json",
                    "DarkPortal/Expected_SQL.json",
                )
            },
        ),
    )


def reviewed():
    proof = common.load(ROOT / "Verification.json")
    assert proof["passed"]
    assert all(common.digest(REPO / p) == digest for p, digest in proof["source_hashes"].items())
    assert all(common.digest(ROOT / p) == digest for p, digest in proof["plans"].items())
    return builder().ready()


def protected():
    records = common.load(ROOT / "Protected.json") + common.load(ROOT / "Druid/Plan.json")["protected"]
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as reader:
            for r in records:
                if r["label"] == label:
                    assert common.sha(reader.read(r["member"])[0]) == r["sha256"], r["member"]


def install_files(plan):
    for r in plan:
        target = Path(r["target"])
        current = common.digest(target) if target.exists() else None
        assert current in (r["before_sha256"], r["sha256"]), (target, "Changed since staging")
        assert common.digest(r["path"]) == r["sha256"]
    for r in plan:
        target = Path(r["target"])
        if target.exists() and common.digest(target) != r["sha256"]:
            backup = ROOT / "Before/Files" / (common.digest(target) + "_" + target.name)
            common.copy(target, backup)
    return [common.copy(r["path"], r["target"]) for r in plan]


def clients():
    reviewed()
    archives = []
    caches = []
    publisher = common.publisher
    publisher.ROOT = ROOT
    publisher.save = lambda name, obj: common.save(ROOT / name, obj)
    dbcs = common.load(ROOT / "DBC_Plan.json")
    assets = common.load(ROOT / "Asset_Plan.json")
    druid = common.load(ROOT / "Druid/Plan.json")["assets"]
    with common.lease("client-archive-write"), common.lease("client-addon-write"):
        publisher.closed(("Wow", "WarcraftXLHost"))
        protected()
        for label, root in common.CLIENTS.items():
            tables = [r for r in dbcs if r["label"] == label and r["kind"] == "client"]
            models = [r for r in druid if r["label"] == label]
            with common.Effective(root) as reader:
                for r in tables + models:
                    assert common.sha(reader.read(r["member"])[0]) in (r["before_sha256"], r["sha256"])
                for r in assets:
                    raw, _ = reader.read(r["member"])
                    assert raw is None or common.sha(raw) == r["sha256"], (label, r["member"], "Asset collision")
            archives.append(publisher.publish_archive(label + "_dbc", root / "Data/Patch-I.mpq", tables))
            archives.append(publisher.publish_archive(label + "_assets", root / "Data/patch-ZB.mpq", assets + models))
            with common.Effective(root) as reader:
                for r in tables + assets + models:
                    assert common.sha(reader.read(r["member"])[0]) == r["sha256"]
        addons = install_files(common.load(ROOT / "Addon_Plan.json"))
        for label, root in common.CLIENTS.items():
            cache_root = (root / "Cache").resolve()
            if not cache_root.exists():
                continue
            for cache in cache_root.rglob("itemcache.wdb"):
                resolved = cache.resolve()
                assert resolved.is_relative_to(cache_root) and resolved.name.lower() == "itemcache.wdb"
                caches.append(dict(label=label, path=str(resolved), size=resolved.stat().st_size))
                resolved.unlink()
        protected()
    common.save(ROOT / "Published_Clients.json", dict(archives=archives, addons=addons, cleared_item_caches=caches,
                                                      gameplay_verified=False))
    print("Client assets, item DBCs, druid models and AtlasLoot verified across all three clients", flush=True)


def servers():
    receipt = reviewed()
    files = common.load(ROOT / "Source_Plan.json") + [
        r for r in common.load(ROOT / "DBC_Plan.json") if r["kind"] == "server"
    ]
    with common.lease("server-publish"), common.lease("server-dbc-write"):
        common.publisher.closed(("worldserver",))
        with common.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) n FROM acore_characters.characters WHERE online<>0")
            assert cur.fetchone()["n"] == 0
            before = checks.snapshot(cur)
            assert before in (
                common.load(ROOT / "Before_SQL.json"),
                common.load(ROOT / "Expected_SQL.json"),
            ), "SQL drift"
            assert dark.snapshot(cur) in (common.load(ROOT / "DarkPortal/Before_SQL.json"),
                                          common.load(ROOT / "DarkPortal/Expected_SQL.json")), "Dark Portal SQL drift"
            for command in checks.statements():
                cur.execute(command)
            after = checks.snapshot(cur)
            assert after == common.load(ROOT / "Expected_SQL.json")
            for command in dark.commands():
                cur.execute(command)
            assert dark.snapshot(cur) == common.load(ROOT / "DarkPortal/Expected_SQL.json")
            conn.commit()
            common.save(ROOT / "Database_After.json", after)
        installed = install_files(files)
        for root in common.SERVERS.values():
            for suffix, row in receipt["products"].items():
                # These are reproducible build outputs; do not duplicate large previous EXE/PDB backups.
                installed.append(common.copy(row["path"], root / f"worldserver.{suffix}"))
        common.save(
            ROOT / "Published_Servers.json",
            dict(
                files=installed,
                source_head=receipt["source_head"],
                module_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=MODULE, text=True).strip(),
                worldserver_sha256=receipt["products"]["exe"]["sha256"],
                utc=datetime.now(timezone.utc).isoformat(),
            ),
        )
    print("Applied raid SQL and published matching binaries, DBCs and source to F: and both G: repacks", flush=True)


def share():
    receipt = reviewed()
    target = ROOT / "Share"
    for relative in owned_sources():
        common.copy(REPO / relative, target / "Source/AzerothCore" / relative)
    common.copy(SQL, target / "Server/Data/data/sql/updates/pending_db_world" / SQL.name)
    common.copy(dark.SQL, target / "Server/Data/data/sql/updates/pending_db_world" / dark.SQL.name)
    common.publisher.install_bytes(target / "Server/Config_Append/worldserver.conf.fragment", dark.config_text(b""))
    common.copy(receipt["products"]["exe"]["path"], target / "Server/worldserver.exe")
    common.copy(Path(__file__).with_name("README.md"), target / "README.md")
    for r in common.load(ROOT / "DBC_Plan.json"):
        if r["kind"] == "server" and r["label"] == "dinklepack":
            common.copy(r["path"], target / "Server/Data/dbc" / (r["table"] + ".dbc"))
        elif r["kind"] == "client" and r["label"] == "chromiecraft":
            common.copy(r["path"], target / "Client/MPQ_Source/Patch-I" / r["member"].replace("\\", "/"))
    assets = common.load(ROOT / "Asset_Plan.json") + [
        r for r in common.load(ROOT / "Druid/Plan.json")["assets"] if r["label"] == "chromiecraft"
    ]
    for r in assets:
        common.copy(r["path"], target / "Client/MPQ_Source/patch-ZB" / r["member"].replace("\\", "/"))
    for r in common.load(ROOT / "Addon_Plan.json"):
        path = Path(r["target"])
        if path.is_relative_to(common.CLIENTS["chromiecraft"]):
            common.copy(r["path"], target / "Client" / path.relative_to(common.CLIENTS["chromiecraft"]))
    for name in ("Items.json", "Extra_Items.json", "Encounter_Tuning.json", "Owned_DBC_Rows.json"):
        common.copy(ROOT / name, target / name)
    common.copy(ROOT / "Native_3D_Review/Race_3D_Preview_Standalone.html", target / "Armor_Weapon_Review.html")
    common.save(
        ROOT / "Share_Manifest.json",
        [
            dict(path=str(p.relative_to(target)), size=p.stat().st_size, sha256=common.digest(p))
            for p in target.rglob("*")
            if p.is_file()
        ],
    )
    print("Loose server/client/source share package prepared", flush=True)


def start():
    with common.lease("server-publish"):
        common.publisher.closed(("worldserver",))
        expected = common.load(ROOT / "Published_Servers.json")["worldserver_sha256"]
        assert common.digest(common.SERVERS["dinklepack"] / "worldserver.exe") == expected
        command = "$woeProcess=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' "
        command += "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' "
        command += "-WindowStyle Hidden -PassThru; $woeProcess.Id"
        pid = int(
            subprocess.check_output(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                text=True,
                stdin=subprocess.DEVNULL,
            ).strip()
        )
        common.save(ROOT / "Started.json", dict(pid=pid, utc=datetime.now(timezone.utc).isoformat()))
    print("Updated worldserver started", flush=True)


def installed():
    receipt = common.load(ROOT / "Published_Servers.json")
    protected()
    assert all(common.digest(r["path"]) == r["sha256"] for r in receipt["files"])
    clients = common.load(ROOT / "Published_Clients.json")
    assert all(common.digest(r["path"]) == r["sha256"] for r in clients["addons"])
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as reader:
            for archive in clients["archives"]:
                if Path(archive["archive"]).parent.parent == root:
                    for r in archive["assets"]:
                        assert common.sha(reader.read(r["member"])[0]) == r["sha256"]
    with common.connect() as conn, conn.cursor() as cur:
        assert checks.snapshot(cur) == common.load(ROOT / "Expected_SQL.json")
        assert dark.snapshot(cur) == common.load(ROOT / "DarkPortal/Expected_SQL.json")
        update = []
        for sql in (SQL, dark.SQL):
            cur.execute("SELECT name,hash,state FROM updates WHERE name=%s", (sql.name,))
            row = cur.fetchone()
            assert row and row["hash"].lower() == hashlib.sha1(sql.read_bytes()).hexdigest()
            update.append(row)
    started = common.load(ROOT / "Started.json")
    root = common.SERVERS["dinklepack"]
    command = "Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
    command += "Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress"
    process = json.loads(subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True))
    assert process["ProcessId"] == started["pid"] and process["ExecutablePath"] == str(root / "worldserver.exe")
    log = root / "Logs/Server.log"
    assert log.stat().st_mtime >= datetime.fromisoformat(started["utc"]).timestamp()
    assert "(worldserver-daemon) ready..." in log.read_text(errors="replace")
    errors = (root / "Logs/Errors.log").read_text(errors="replace")
    assert not errors.strip(), errors[-4000:]
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as stream:
        header = b""
        while len(header) < 4:
            part = stream.recv(4 - len(header))
            assert part
            header += part
        assert int.from_bytes(header[2:4], "little") == 0x01EC
    common.save(
        ROOT / "Final_Verification.json",
        dict(
            passed=True,
            process=process,
            updater=update,
            source_head=receipt["source_head"],
            module_head=receipt["module_head"],
            client_roots=3,
            server_roots=3,
            live_sql=True,
            startup_ready=True,
            gameplay_verified=False,
        ),
    )
    print("All installed hashes, SQL, source, updater, clean startup and world socket verified", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("stage", "seal", "build", "clients", "servers", "share", "start", "verify"))
    {
        "stage": stage,
        "seal": seal,
        "build": lambda: builder().build(),
        "clients": clients,
        "servers": servers,
        "share": share,
        "start": start,
        "verify": installed,
    }[parser.parse_args().mode]()
