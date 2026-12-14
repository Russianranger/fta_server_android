"""Publish the narrow follow-up without replacing binaries or unrelated MPQ members."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import re
import socket
import subprocess
import sys
from repair import ROOT, REPO, PRIOR, SQL, common

BASE = "38262d0fbb97a84e1e3818f81331ac802ce08871"
TRINKETS = SQL.with_name("rev_20261011040000_well_eternity_trinket_limits_zz_custom.sql")
MIGRATIONS = (SQL, TRINKETS)


def sources():
    files = [p.relative_to(REPO) for p in Path(__file__).parent.iterdir() if p.is_file()]
    files += [p.relative_to(REPO) for p in MIGRATIONS]
    files += [Path("apps/dark-portal-60/author.py")]
    files += [Path("apps/well-of-eternity-loot") / p for p in (
        "atlasloot.py", "itemization.py", "raid_selector.lua", "README.md",
        "addon/AtlasLoot/custom_raid_loot.lua", "addon/AtlasLoot_BurningCrusade/custom_raid_loot.lua")]
    return files


def add_file(plan, source, target):
    plan.append(dict(path=str(source), target=str(target), sha256=common.digest(source),
                     before_sha256=common.digest(target) if target.exists() else None))


def stage():
    dbcs, assets, protected, files, addons = [], [], [], [], []
    changes = common.load(ROOT / "Display_Changes.json")

    def patch(label, kind, raw, target):
        table = common.DBC("ItemDisplayInfo", raw)
        before = dict(table.records)
        strings = bytes(table.strings)
        for change in changes:
            identity = change["after"]["ID"]
            assert table.rows[identity] in (change["before"], change["after"]), (label, identity, "Display drift")
            if table.rows[identity] != change["after"]:
                table.put(change["after"])
        owned = {r["after"]["ID"] for r in changes}
        assert all(table.records[i] == row for i, row in before.items() if i not in owned)
        assert bytes(table.strings).startswith(strings)
        result = table.encode()
        check = common.DBC("ItemDisplayInfo", result)
        assert all(check.rows[r["after"]["ID"]] == r["after"] for r in changes)
        path = ROOT / "Payload/DBCs" / ("ItemDisplayInfo_" + common.sha(result) + ".dbc")
        common.publisher.install_bytes(path, result)
        common.publisher.install_bytes(ROOT / "Before/DBCs" / (common.sha(raw) + ".dbc"), raw)
        dbcs.append(dict(label=label, kind=kind, path=str(path), target=str(target), table="ItemDisplayInfo",
                         member=r"DBFilesClient\ItemDisplayInfo.dbc", sha256=common.sha(result),
                         before_sha256=common.sha(raw), unrelated_records_exact=True))

    with common.lease("server-dbc-write"), common.lease("client-archive-write"):
        for label, root in common.SERVERS.items():
            target = root / "Data/dbc/ItemDisplayInfo.dbc"
            patch(label, "server", target.read_bytes(), target)
            for name in ("Spell.dbc", "CreatureDisplayInfo.dbc", "CreatureModelData.dbc"):
                path = root / "Data/dbc" / name
                protected.append(dict(path=str(path), sha256=common.digest(path)))
            path = root / "worldserver.exe"
            protected.append(dict(path=str(path), sha256=common.digest(path)))
        for label, root in common.CLIENTS.items():
            with common.Effective(root) as reader:
                raw, _ = reader.read(r"DBFilesClient\ItemDisplayInfo.dbc")
                patch(label, "client", raw, root / "Data/Patch-I.mpq")
                for name in (r"DBFilesClient\Spell.dbc", r"DBFilesClient\CreatureDisplayInfo.dbc",
                             r"DBFilesClient\CreatureModelData.dbc", r"DBFilesClient\SpellVisual.dbc",
                             r"Item\ObjectComponents\Weapon\knife_1h_felfireraid_d_04.m2"):
                    raw, _ = reader.read(name)
                    assert raw
                    protected.append(dict(label=label, member=name, sha256=common.sha(raw)))
                for asset in common.load(ROOT / "Assets.json"):
                    raw, archive = reader.read(asset["member"])
                    actual = common.sha(raw) if raw is not None else None
                    assert actual in (asset["before_sha256"], asset["sha256"]), (label, asset["member"], "Asset drift")
                    if raw is not None:
                        common.publisher.install_bytes(ROOT / "Before/Assets" / (actual + ".bin"), raw)
                    assets.append(dict(asset, label=label, target=str(root / "Data/patch-ZB.mpq"),
                                       effective_source=str(archive)))

    for label, root in common.SERVERS.items():
        for relative in sources():
            source, target = REPO / relative, root / "Source/AzerothCore" / relative
            if target.exists() and target.read_bytes() != source.read_bytes():
                old = subprocess.run(["git", "show", BASE + ":" + relative.as_posix()], cwd=REPO,
                                     capture_output=True, check=False)
                assert old.returncode == 0 and target.read_bytes().replace(b"\r\n", b"\n") == \
                    old.stdout.replace(b"\r\n", b"\n"), (target, "Source mirror drift")
            add_file(files, source, target)
        for migration in MIGRATIONS:
            add_file(files, migration, root / "Data/data/sql/updates/pending_db_world" / migration.name)
    for root in common.CLIENTS.values():
        for folder in ("AtlasLoot", "AtlasLoot_BurningCrusade"):
            source = REPO / "apps/well-of-eternity-loot/addon" / folder / "custom_raid_loot.lua"
            target = root / "Interface/AddOns" / folder
            assert source.name in (target / (folder + ".toc")).read_text(encoding="utf-8-sig").splitlines()
            add_file(addons, source, target / source.name)
    for name, value in (("DBC_Plan", dbcs), ("Asset_Plan", assets), ("Protected", protected),
                        ("Source_Plan", files), ("Addon_Plan", addons)):
        common.save(ROOT / (name + ".json"), value)
    common.copy(PRIOR / "Verification/AtlasLoot.json", ROOT / "Verification/AtlasLoot.json")
    print("Staged six ItemDisplayInfo merges, eleven assets per client, source/SQL and addon mirrors")


def protect():
    rows = common.load(ROOT / "Protected.json")
    for row in rows:
        if "path" in row:
            assert common.digest(row["path"]) == row["sha256"], row
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as reader:
            for row in rows:
                if row.get("label") == label:
                    assert common.sha(reader.read(row["member"])[0]) == row["sha256"], row


def seal():
    for name in ("SQL", "Trinkets", "Native", "Staff", "Balance", "AtlasLoot", "Lint"):
        assert common.load(ROOT / f"Verification/{name}.json")["passed"], name
    for name in ("DBC_Plan", "Asset_Plan", "Source_Plan", "Addon_Plan"):
        for row in common.load(ROOT / (name + ".json")):
            assert common.digest(row["path"]) == row["sha256"], (name, "Restage changed payload")
    common.save(ROOT / "Verified.json", dict(passed=True, gameplay_verified=False,
        sources={str(p): common.digest(REPO / p) for p in sources()},
        plans={name: common.digest(ROOT / name) for name in (
            "DBC_Plan.json", "Asset_Plan.json", "Assets.json", "Display_Changes.json", "Effect_Proof.json",
            "Source_Plan.json", "Addon_Plan.json", "Protected.json",
            "Expected_Templates.json", "Expected_Items.json")}))
    print("Verification and source manifest sealed")


def reviewed():
    receipt = common.load(ROOT / "Verified.json")
    for name, expected in receipt["sources"].items():
        assert common.digest(REPO / name) == expected, (name, "Source changed after review")
    for name, expected in receipt["plans"].items():
        assert common.digest(ROOT / name) == expected, (name, "Plan changed after review")


def install_files(plan):
    for row in plan:
        path = Path(row["target"])
        assert (common.digest(path) if path.exists() else None) in (row["before_sha256"], row["sha256"]), path
        assert common.digest(row["path"]) == row["sha256"]
    result = []
    for row in plan:
        path = Path(row["target"])
        if path.exists() and common.digest(path) != row["sha256"]:
            common.copy(path, ROOT / "Before/Files" / (common.digest(path) + "_" + path.name))
        common.publisher.install_bytes(path, Path(row["path"]).read_bytes())
        result.append(dict(path=str(path), sha256=common.digest(path)))
    return result


def clients():
    reviewed()
    archives = []
    publisher = common.publisher
    publisher.ROOT = ROOT
    publisher.save = lambda name, value: common.save(ROOT / name, value)
    with common.lease("client-archive-write"), common.lease("client-addon-write"):
        publisher.closed(("Wow", "WarcraftXLHost"))
        protect()
        for label, root in common.CLIENTS.items():
            for name, filename in (("DBC_Plan", "Patch-I.mpq"), ("Asset_Plan", "patch-ZB.mpq")):
                plan = [r for r in common.load(ROOT / (name + ".json")) if r["label"] == label]
                with common.Effective(root) as reader:
                    for row in plan:
                        raw, _ = reader.read(row["member"])
                        assert (common.sha(raw) if raw else None) in (row["before_sha256"], row["sha256"])
                archives.append(publisher.publish_archive(label + "_" + name, root / "Data" / filename, plan))
                with common.Effective(root) as reader:
                    assert all(common.sha(reader.read(r["member"])[0]) == r["sha256"] for r in plan)
        addons = install_files(common.load(ROOT / "Addon_Plan.json"))
        caches = []
        for root in common.CLIENTS.values():
            cache_root = (root / "Cache").resolve()
            for path in cache_root.rglob("itemcache.wdb") if cache_root.exists() else []:
                resolved = path.resolve()
                assert resolved.is_relative_to(cache_root) and resolved.name.lower() == "itemcache.wdb"
                caches.append(str(resolved))
                resolved.unlink()
        protect()
    common.save(ROOT / "Published_Clients.json", dict(archives=archives, addons=addons, cleared_item_caches=caches))
    print("All three client archives and AtlasLoot copies verified")


def snapshot(cur):
    cur.execute("SELECT * FROM creature_template WHERE entry BETWEEN 68000 AND 68138 ORDER BY entry")
    templates = list(cur.fetchall())
    ids = [r["entry"] for r in common.load(ROOT / "Expected_Items.json")]
    cur.execute("SELECT * FROM item_template WHERE entry IN (" + ",".join(map(str, ids)) + ") ORDER BY entry")
    return dict(templates=templates, items=list(cur.fetchall()))


def servers():
    reviewed()
    plan = common.load(ROOT / "Source_Plan.json") + [
        r for r in common.load(ROOT / "DBC_Plan.json") if r["kind"] == "server"]
    with common.lease("server-publish"), common.lease("server-dbc-write"):
        common.publisher.closed(("worldserver",))
        with common.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) n FROM acore_characters.characters WHERE online<>0")
            assert cur.fetchone()["n"] == 0
            before = snapshot(cur)
            expected = dict(templates=common.load(ROOT / "Expected_Templates.json"),
                            items=common.load(ROOT / "Expected_Items.json"))
            baseline = dict(templates=sorted(common.load(ROOT / "Audit/World.json")["templates"],
                                            key=lambda r: r["entry"]),
                            items=sorted(common.load(ROOT / "Audit/Balance.json")["well_items"],
                                         key=lambda r: r["entry"]))
            assert before in (baseline, expected), "Live SQL drift"
            for migration in MIGRATIONS:
                text = re.sub(r"(?m)^\s*--.*$", "", migration.read_text())
                for command in text.split(";"):
                    if command.strip():
                        cur.execute(command)
            assert snapshot(cur) == expected
            conn.commit()
            common.save(ROOT / "Database_After.json", expected)
        result = install_files(plan)
        protect()
        common.save(ROOT / "Published_Servers.json", dict(files=result,
            source_head=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO, text=True).strip(),
            worldserver_sha256=common.digest(common.SERVERS["dinklepack"] / "worldserver.exe"),
            binaries_unchanged=True, utc=datetime.now(timezone.utc).isoformat()))
    print("Two SQL fixes and five display rows published across all three server folders; binaries unchanged")


def share():
    reviewed()
    target = ROOT / "Share"
    for path in (PRIOR / "Share").rglob("*"):
        if path.is_file():
            common.copy(path, target / path.relative_to(PRIOR / "Share"))
    common.copy(target / "README.md", target / "Baseline_Release_Notes.md")
    common.copy(Path(__file__).with_name("README.md"), target / "README.md")
    for relative in sources():
        common.copy(REPO / relative, target / "Source/AzerothCore" / relative)
    for migration in MIGRATIONS:
        common.copy(migration, target / "Server/Data/data/sql/updates/pending_db_world" / migration.name)
    for row in common.load(ROOT / "DBC_Plan.json"):
        if row["label"] == "dinklepack":
            common.copy(row["path"], target / "Server/Data/dbc/ItemDisplayInfo.dbc")
        elif row["label"] == "chromiecraft":
            common.copy(row["path"], target / "Client/MPQ_Source/Patch-I/DBFilesClient/ItemDisplayInfo.dbc")
    for row in common.load(ROOT / "Assets.json"):
        common.copy(row["path"], target / "Client/MPQ_Source/patch-ZB" / row["member"].replace("\\", "/"))
    for row in common.load(ROOT / "Addon_Plan.json"):
        path = Path(row["target"])
        if path.is_relative_to(common.CLIENTS["chromiecraft"]):
            common.copy(row["path"], target / "Client" / path.relative_to(common.CLIENTS["chromiecraft"]))
    owned = common.load(target / "Owned_DBC_Rows.json")
    replacements = {r["after"]["ID"]: r["after"] for r in common.load(ROOT / "Display_Changes.json")}
    owned["ItemDisplayInfo"] = [replacements.pop(r["ID"], r) for r in owned["ItemDisplayInfo"]]
    owned["ItemDisplayInfo"] += list(replacements.values())
    common.save(target / "Owned_DBC_Rows.json", owned)
    for name in ("Items.json", "Extra_Items.json"):
        rows = common.load(target / name)
        for row in rows:
            if row["item"]["entry"] in (939346, 939347, 939348, 939349):
                row["item"]["Flags"] = (row["item"]["Flags"] & ~0x1000) | 0x80000
        common.save(target / name, rows)
    for path in (ROOT / "Verification").glob("*.json"):
        common.copy(path, target / "Verification" / path.name)
    for name in ("Effect_Proof.json", "Display_Changes.json", "Verified.json"):
        common.copy(ROOT / name, target / name)
    common.save(ROOT / "Share_Manifest.json", [dict(path=str(p.relative_to(target)),
                size=p.stat().st_size, sha256=common.digest(p)) for p in target.rglob("*") if p.is_file()])
    print("Complete loose release refreshed with the reviewed follow-up")


def start():
    with common.lease("server-publish"):
        common.publisher.closed(("worldserver",))
        expected = common.load(ROOT / "Published_Servers.json")["worldserver_sha256"]
        assert common.digest(common.SERVERS["dinklepack"] / "worldserver.exe") == expected
        command = "$rprProcess=Start-Process -FilePath 'F:\\Desktop\\Dinklepack\\worldserver.exe' "
        command += "-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\\Desktop\\Dinklepack' "
        command += "-WindowStyle Hidden -PassThru; $rprProcess.Id"
        pid = int(subprocess.check_output(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command],
                                         text=True, stdin=subprocess.DEVNULL).strip())
        common.save(ROOT / "Started.json", dict(pid=pid, utc=datetime.now(timezone.utc).isoformat()))
    print("Worldserver started with the existing verified binary")


def installed():
    reviewed()
    protect()
    server = common.load(ROOT / "Published_Servers.json")
    clients = common.load(ROOT / "Published_Clients.json")
    assert all(common.digest(r["path"]) == r["sha256"] for r in server["files"] + clients["addons"])
    for label, root in common.CLIENTS.items():
        with common.Effective(root) as reader:
            for archive in clients["archives"]:
                if Path(archive["archive"]).parent.parent == root:
                    assert all(common.sha(reader.read(r["member"])[0]) == r["sha256"] for r in archive["assets"])
    with common.connect() as conn, conn.cursor() as cur:
        assert snapshot(cur) == common.load(ROOT / "Database_After.json")
        updates = []
        for migration in MIGRATIONS:
            cur.execute("SELECT name,hash,state FROM updates WHERE name=%s", (migration.name,))
            row = cur.fetchone()
            assert row and row["hash"].lower() == hashlib.sha1(migration.read_bytes()).hexdigest()
            updates.append(row)
    started = common.load(ROOT / "Started.json")
    command = "Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
    command += "Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress"
    process = json.loads(subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command], text=True))
    root = common.SERVERS["dinklepack"]
    assert process["ProcessId"] == started["pid"] and process["ExecutablePath"] == str(root / "worldserver.exe")
    log = root / "Logs/Server.log"
    assert log.stat().st_mtime >= datetime.fromisoformat(started["utc"]).timestamp()
    assert "(worldserver-daemon) ready..." in log.read_text(errors="replace")
    errors = (root / "Logs/Errors.log").read_text(errors="replace")
    assert not errors.strip(), errors[-3000:]
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as stream:
        header = b""
        while len(header) < 4:
            part = stream.recv(4 - len(header))
            assert part
            header += part
        assert int.from_bytes(header[2:4], "little") == 0x01EC
    common.save(ROOT / "Final_Verification.json", dict(passed=True, process=process, updater=updates,
                source_head=server["source_head"], client_roots=3, server_roots=3, startup_ready=True,
                binaries_unchanged=True, live_sql=True, gameplay_verified=False))
    print("All installed files, effective archives, SQL updater hashes and clean startup verified")


if __name__ == "__main__":
    {"stage": stage, "seal": seal, "clients": clients, "servers": servers,
     "share": share, "start": start, "verify": installed}[sys.argv[1]]()
