"""Freeze, validate and publish the additive weapon collection through existing deployment leases."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil

import batch as b

SCOPES = {"item_template": "entry", "gameobject_template": "entry",
          "gameobject_loot_template": "Entry", "world_discovery_template": "entry"}


def checked_payload():
    proof = b.s.load(b.ROOT / "Reports/Native_Asset_Validation.json")
    assert proof["passed"]
    payload = b.ROOT / "Payload/Client"
    actual = {p.relative_to(payload).as_posix(): b.s.digest(p) for p in payload.rglob("*")
              if p.suffix.casefold() in (".m2", ".skin", ".blp")}
    assert actual == proof["payload_sha256"], "Artwork changed since native validation"
    assert b.s.digest(b.ROOT / "Payload/DBC_Additions.json") == proof["dbc_additions_sha256"]
    source = b.REPO / "data/sql/updates/pending_db_world" / b.MIGRATION
    assert b.s.digest(source) == b.s.load(b.ROOT / "Reports/Data.json")["sql_sha256"]
    assert b.s.digest(source) == b.s.load(b.ROOT / "Reports/SQL_Validation.json")["sql_sha256"]


def freeze():
    data = b.s.load(b.ROOT / "Reports/Data.json")
    assert b.s.load(b.ROOT / "Reports/Texture_Refresh.json")["count"] == 25
    assert len(b.s.load(b.ROOT / "Reports/Icons.json")) == 25
    report = b.s.load(b.ROOT / "Reports/Assets.json")
    for model in report["models"]:
        assert Path(model["item_model"]).exists()
        model["sha256"] = b.s.digest(model["model"])
    b.s.save(b.ROOT / "Reports/Assets.json", report)
    lines = ["-- Twenty-five uncommon weapon discoveries for levels 8-22.\n",
             "-- New, previously unused IDs only; no permanent placements or spell overrides.\n",
             "START TRANSACTION;\n"]
    for table, field in (("item_template", "items"), ("gameobject_template", "gameobjects"),
                         ("gameobject_loot_template", "loot"), ("world_discovery_template", "discoveries")):
        key = SCOPES[table]
        identities = sorted({r[key] for r in data[field]})
        assert identities == list(range(b.FIRST, b.LAST + 1))
        for i in range(0, len(identities), 8):
            lines.append(f"DELETE FROM `{table}` WHERE `{key}` IN (" +
                         ", ".join(map(str, identities[i:i + 8])) + ");\n")
        lines.append(b.s.insert(table, data[field]))
    lines.append("COMMIT;\n")
    target = Path(data["sql"])
    assert not target.exists() or target.read_text(encoding="utf-8") == "".join(lines)
    target.write_text("".join(lines), encoding="utf-8", newline="\n")
    data["sql_sha256"] = b.s.digest(target)
    b.s.save(b.ROOT / "Reports/Data.json", data)
    append = "".join(f"{identity};{member.replace(chr(47), chr(92))}\n"
                     for member, identity in report["fdids"].items())
    (b.ROOT / "Payload/FileDataID_append.csv").write_text(append, encoding="utf-8", newline="\n")
    print("Frozen 25 items, 25 loot pools, 25 discoveries and complete private artwork.")


def statements():
    source = b.REPO / "data/sql/updates/pending_db_world" / b.MIGRATION
    return [r.strip() for r in re.sub(r"(?m)^\s*--.*$", "", source.read_text(encoding="utf-8")).split(";")
            if r.strip() and r.strip() not in ("START TRANSACTION", "COMMIT")]


def snapshot(cursor):
    result = {}
    for table, key in SCOPES.items():
        cursor.execute(f"SELECT * FROM `{table}` WHERE `{key}` BETWEEN {b.FIRST} AND {b.LAST}")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def sql_check():
    with b.s.connect() as db, db.cursor() as cursor:
        before = snapshot(cursor)
        assert not any(before.values()), "Rebase occupied live IDs"
        for table in SCOPES:
            cursor.execute(f"SHOW CREATE TABLE `{table}`")
            cursor.execute(cursor.fetchone()["Create Table"].replace("CREATE TABLE", "CREATE TEMPORARY TABLE", 1))
        previous = None
        for _ in range(2):
            for statement in statements():
                cursor.execute(statement)
            current = snapshot(cursor)
            assert all(len(v) == 25 for v in current.values())
            if previous is not None:
                assert current == previous
            previous = current
        assert all(r["Quality"] == 2 and r["bonding"] == 1 and 8 <= r["RequiredLevel"] <= 22
                   and not r["RandomProperty"] and not r["RandomSuffix"] for r in current["item_template"])
        assert all(r["Chance"] == 100 and r["MinCount"] == 1 and r["MaxCount"] == 1
                   and r["Item"] == r["Entry"] for r in current["gameobject_loot_template"])
    with b.s.connect() as db, db.cursor() as cursor:
        assert snapshot(cursor) == before
    b.s.save(b.ROOT / "Reports/SQL_Validation.json", dict(passed=True, idempotent=True,
        sql_sha256=b.s.digest(b.REPO / "data/sql/updates/pending_db_world" / b.MIGRATION),
        temporary_table_replays=2, live_tables_unchanged=True, counts={k: len(v) for k, v in current.items()}))
    print("SQL passed two connection-local replays; live tables unchanged.")


def prepare():
    checked_payload()
    assert not (b.ROOT / "Reports/Deployment_Plan.json").exists(), "Preserve the reviewed delivery plan"
    additions = b.s.load(b.ROOT / "Payload/DBC_Additions.json")
    plan = dict(archives=[], files=[], installed=False)

    def file(label, target, raw):
        stage = b.ROOT / "Staged" / label
        stage.parent.mkdir(parents=True, exist_ok=True)
        stage.write_bytes(raw)
        backup = b.ROOT / "Rollback/Files" / label
        before = None
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            before = b.s.digest(backup)
        plan["files"].append(dict(target=str(target), path=str(stage), backup=str(backup),
                                  before_sha256=before, sha256=b.s.sha(raw)))

    def merged(label, target, name):
        raw = target.read_bytes()
        output, proof = b.s.legacy.semantic_merge(name, raw, additions[name])
        assert bytes(b.s.DBC(name, output).strings).startswith(bytes(b.s.DBC(name, raw).strings))
        file(label, target, output)
        plan["files"][-1]["proof"] = proof

    assets = []
    payload = b.ROOT / "Payload/Client"
    for path in sorted(payload.rglob("*")):
        if path.suffix.casefold() in (".m2", ".skin", ".blp"):
            assets.append(dict(member=str(path.relative_to(payload)).replace("/", "\\"), path=str(path),
                               sha256=b.s.digest(path), before_sha256=None))
    append = (b.ROOT / "Payload/FileDataID_append.csv").read_bytes()
    registry = b.s.load(b.ROOT / "Reports/Assets.json")["fdids"]
    assert set(registry) == {r["member"].replace("\\", "/") for r in assets}
    with b.s.lease("client-archive-write"), b.s.lease("server-dbc-write"):
        for label, client in b.s.CLIENTS.items():
            tables = []
            with b.s.Effective(client) as effective:
                for row in assets:
                    assert effective.read(row["member"])[0] is None, (label, row["member"], "Private path occupied")
                for name, rows in additions.items():
                    member = "DBFilesClient\\" + name + ".dbc"
                    raw, archive = effective.read(member)
                    assert Path(archive).name.casefold() == "patch-i.mpq"
                    output, proof = b.s.legacy.semantic_merge(name, raw, rows)
                    assert bytes(b.s.DBC(name, output).strings).startswith(bytes(b.s.DBC(name, raw).strings))
                    stage = b.ROOT / "Staged/Archives" / label / (name + ".dbc")
                    stage.parent.mkdir(parents=True, exist_ok=True)
                    stage.write_bytes(output)
                    backup = b.ROOT / "Rollback/ArchiveMembers" / label / (name + ".dbc")
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    backup.write_bytes(raw)
                    tables.append(dict(member=member, path=str(stage), before_sha256=b.s.sha(raw),
                                       sha256=b.s.sha(output), proof=proof, backup=str(backup)))
            for name, rows in (("patch-ZB.mpq", assets), ("Patch-I.mpq", tables)):
                plan["archives"].append(dict(label=label + "_" + Path(name).stem, client=label,
                    target=str(client / "Data" / name), entries=rows))
            csv = client / "Utils/WarcraftXL/FileDataID.csv"
            raw = csv.read_bytes()
            old = [r.split(";", 1) for r in raw.decode("utf-8-sig").splitlines() if ";" in r]
            assert not {str(v) for v in registry.values()} & {r[0] for r in old}
            assert not {k.casefold() for k in registry} & {r[1].replace("\\", "/").casefold() for r in old}
            file(label + "/FileDataID.csv", csv, raw + (b"" if raw.endswith(b"\n") else b"\n") + append)
        source = b.REPO / "data/sql/updates/pending_db_world" / b.MIGRATION
        for label, server in b.s.SERVERS.items():
            for name in additions:
                target = server / "Data/dbc" / (name + ".dbc")
                if target.exists():
                    merged(label + "/dbc/" + name + ".dbc", target, name)
                else:
                    assert name == "ItemDisplayInfo", target
            file(label + "/Runtime/" + b.MIGRATION,
                 server / "Data/data/sql/updates/db_world" / b.MIGRATION, source.read_bytes())
            if label != "repack_updates":
                file(label + "/Source/" + b.MIGRATION,
                     server / "Source/AzerothCore/data/sql/updates/pending_db_world" / b.MIGRATION, source.read_bytes())
        editor = Path(r"G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor\WoW Spell Editor\DBC_335_wotlk")
        for name in additions:
            target = editor / (name + ".dbc")
            if target.exists():
                merged("editor/" + name + ".dbc", target, name)
    b.s.save(b.ROOT / "Reports/Deployment_Plan.json", plan)
    rollback = ["-- Stop worldserver before rollback; restore DBC/MPQ members using the saved plan.\n",
                "-- Remove or replace these new weapons from inventories before removing item definitions.\n",
                "START TRANSACTION;\n"]
    for table, key in reversed(tuple(SCOPES.items())):
        rollback.append(f"DELETE FROM `{table}` WHERE `{key}` BETWEEN {b.FIRST} AND {b.LAST};\n")
    rollback.extend([f"DELETE FROM `updates` WHERE `name`='{b.MIGRATION}';\n", "COMMIT;\n"])
    (b.ROOT / "Rollback/World.sql").write_text("".join(rollback), encoding="utf-8", newline="\n")
    print("Prepared six client archives, three server data folders, five SQL copies and available editor DBCs.")


def install():
    checked_payload()
    plan = b.s.load(b.ROOT / "Reports/Deployment_Plan.json")
    assert not plan["installed"] and b.s.load(b.ROOT / "Reports/SQL_Validation.json")["passed"]
    assert b.s.load(b.ROOT / "Reports/Native_Asset_Validation.json")["passed"]
    b.s.publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
    assert not b.s.query("SELECT guid FROM acore_characters.characters WHERE online<>0")
    with b.s.lease("server-publish"), b.s.lease("server-dbc-write"), b.s.lease("client-archive-write"):
        for row in plan["files"]:
            target = Path(row["target"])
            assert (b.s.digest(target) if target.exists() else None) == row["before_sha256"], target
            assert b.s.digest(row["path"]) == row["sha256"]
        with b.s.connect() as db, db.cursor() as cursor:
            before = snapshot(cursor)
            assert not any(before.values()), "Rebase occupied IDs"
            cursor.execute("SELECT name FROM updates WHERE name=%s", (b.MIGRATION,))
            assert cursor.fetchone() is None
        b.s.save(b.ROOT / "Rollback/Database.json", before)
        b.s.publisher.ROOT = b.ROOT
        b.s.publisher.save = lambda relative, value: b.s.save(b.ROOT / relative, value)
        for row in plan["archives"]:
            row["receipt"] = b.s.publisher.publish_archive(row["label"], Path(row["target"]), row["entries"])
            b.s.save(b.ROOT / "Reports/Install_Progress.json", plan)
        for row in plan["files"]:
            b.s.publisher.install_bytes(row["target"], Path(row["path"]).read_bytes())
            assert b.s.digest(row["target"]) == row["sha256"]
        source = b.REPO / "data/sql/updates/pending_db_world" / b.MIGRATION
        with b.s.connect() as db, db.cursor() as cursor:
            assert not any(snapshot(cursor).values())
            for statement in statements():
                cursor.execute(statement)
            cursor.execute("INSERT INTO updates (name,hash,state) VALUES (%s,%s,'RELEASED')",
                           (b.MIGRATION, hashlib.sha1(source.read_bytes()).hexdigest()))
            db.commit()
        for label, client in b.s.CLIENTS.items():
            with b.s.Effective(client) as effective:
                for archive in (r for r in plan["archives"] if r["client"] == label):
                    for row in archive["entries"]:
                        assert b.s.sha(effective.read(row["member"])[0]) == row["sha256"]
        plan["installed"] = True
        b.s.save(b.ROOT / "Reports/Installed.json", plan)
    print("Installed all three clients, server data/runtime SQL, full source SQL mirrors and editor tables.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("freeze", "sql-check", "prepare", "install"))
    {"freeze": freeze, "sql-check": sql_check, "prepare": prepare, "install": install}[parser.parse_args().action]()
