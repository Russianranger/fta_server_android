"""Install only this collection's additive data, with semantic merges and external rollback files."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil
import struct

from support import (CLIENTS, SERVERS, DBC, FIRST, FIRST_SPELL, LAST, MIGRATION, REPO, ROOT,
                     Archive, Effective, connect, digest, lease, legacy, load, publisher, query, save, sha)

SCOPES = {"item_template": f"entry BETWEEN {FIRST} AND {LAST}",
          "spell_bonus_data": f"entry BETWEEN {FIRST_SPELL} AND {FIRST_SPELL + 5}",
          "gameobject_template": f"entry BETWEEN {FIRST} AND {LAST}",
          "gameobject_loot_template": f"Entry BETWEEN {FIRST} AND {LAST}",
          "world_discovery_template": f"entry BETWEEN {FIRST} AND {LAST}"}
EDITOR = Path(r"G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor")


def merge(name, raw, additions):
    result, proof = legacy.semantic_merge(name, raw, additions)
    check = DBC(name, result)
    assert bytes(check.strings).startswith(bytes(DBC(name, raw).strings))
    assert all(all((struct.pack("<f", check.rows[r["ID"]][key]) == struct.pack("<f", value)
                    if isinstance(value, float) else check.rows[r["ID"]][key] == value)
                   for key, value in r.items()) for r in additions)
    proof["original_string_block_prefix_exact"] = True
    return result, proof


def prepare():
    assert not (ROOT / "Reports/Deployment_Plan.json").exists(), "Retain the existing reviewed plan"
    additions = load(ROOT / "Payload/DBC_Additions.json")
    plan = dict(archives=[], files=[], protected=[], installed=False)

    def file(label, target, raw):
        stage = ROOT / "Staged" / label
        stage.parent.mkdir(parents=True, exist_ok=True)
        stage.write_bytes(raw)
        backup = ROOT / "Rollback/Files" / label
        before = None
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            before = digest(backup)
        row = dict(target=str(target), path=str(stage), backup=str(backup), before_sha256=before, sha256=sha(raw))
        plan["files"].append(row)
        return row

    with lease("client-archive-write"), lease("server-dbc-write"):
        for label, client in CLIENTS.items():
            assets, tables = [], []
            with Effective(client) as effective:
                for source in sorted((ROOT / "Payload/Client/World").rglob("*")):
                    if source.is_file():
                        member = str(source.relative_to(ROOT / "Payload/Client")).replace("/", "\\")
                        assert effective.read(member)[0] is None, (label, "Private asset collision", member)
                        assets.append(dict(member=member, path=str(source), sha256=digest(source), before_sha256=None))
                for name, rows in additions.items():
                    member = "DBFilesClient\\" + name + ".dbc"
                    raw, archive = effective.read(member)
                    assert Path(archive).name.casefold() == "patch-i.mpq", (label, member, archive)
                    output, proof = merge(name, raw, rows)
                    backup = ROOT / "Rollback/ArchiveMembers" / label / (name + ".dbc")
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    backup.write_bytes(raw)
                    stage = ROOT / "Staged/Archives" / label / (name + ".dbc")
                    stage.parent.mkdir(parents=True, exist_ok=True)
                    stage.write_bytes(output)
                    tables.append(dict(member=member, path=str(stage), before_sha256=sha(raw),
                                       sha256=sha(output), proof=proof, backup=str(backup)))
                for name in ("SpellVisual", "ItemDisplayInfo", "CreatureDisplayInfo"):
                    member = "DBFilesClient\\" + name + ".dbc"
                    raw, archive = effective.read(member)
                    plan["protected"].append(dict(client=label, member=member, sha256=sha(raw), archive=archive))
            for name, entries in (("patch-ZB.mpq", assets), ("Patch-I.mpq", tables)):
                plan["archives"].append(dict(label=label + "_" + Path(name).stem, client=label,
                    target=str(client / "Data" / name), entries=entries))
            csv = client / "Utils/WarcraftXL/FileDataID.csv"
            raw = csv.read_bytes()
            append = (ROOT / "Payload/Client/WorldDiscoveries_Expansion20261013_FileDataID_append.csv").read_bytes()
            prior = [v.split(";", 1) for v in raw.decode("utf-8-sig").splitlines() if ";" in v]
            new = [v.split(";", 1) for v in append.decode().splitlines()]
            assert not {v[0] for v in prior} & {v[0] for v in new}
            assert not {v[1].casefold() for v in prior} & {v[1].casefold() for v in new}
            file(label + "/FileDataID.csv", csv, raw + (b"" if raw.endswith(b"\n") else b"\n") + append)
            for relative in ("Wow.exe", "Utils/WarcraftXL/WarcraftXL.dll", "WTF/Config.wtf"):
                path = client / relative
                if path.exists():
                    plan["protected"].append(dict(path=str(path), sha256=digest(path)))
        migration = REPO / "data/sql/updates/pending_db_world" / MIGRATION
        for label, server in SERVERS.items():
            for name, rows in additions.items():
                path = server / "Data/dbc" / (name + ".dbc")
                output, proof = merge(name, path.read_bytes(), rows)
                file(label + "/dbc/" + name + ".dbc", path, output)["proof"] = proof
            sql_folders = [("Runtime", "Data/data/sql/updates/db_world")]
            if label != "repack_updates":
                sql_folders.append(("Source", "Source/AzerothCore/data/sql/updates/pending_db_world"))
            for kind, relative in sql_folders:
                file(label + "/" + kind + "/" + MIGRATION, server / relative / MIGRATION, migration.read_bytes())
            for path in [server / "worldserver.exe", server / "authserver.exe"] + list(
                    (server / "configs").rglob("*.conf")):
                if path.exists():
                    plan["protected"].append(dict(path=str(path), sha256=digest(path)))
        for name in additions:
            path = EDITOR / "WoW Spell Editor/DBC_335_wotlk" / (name + ".dbc")
            if path.exists():
                output, proof = merge(name, path.read_bytes(), additions[name])
                file("editor/" + name + ".dbc", path, output)["proof"] = proof
        path = EDITOR / "Export/Spell.dbc"
        if path.exists():
            output, proof = merge("Spell", path.read_bytes(), additions["Spell"])
            file("editor/Export/Spell.dbc", path, output)["proof"] = proof
    save(ROOT / "Reports/Deployment_Plan.json", plan)
    print("Prepared six client archives, three server data sets, source/runtime SQL and available editor DBCs.")


def statements():
    raw = (REPO / "data/sql/updates/pending_db_world" / MIGRATION).read_text(encoding="utf-8")
    return [v.strip() for v in re.sub(r"(?m)^\s*--.*$", "", raw).split(";")
            if v.strip() and v.strip() not in ("START TRANSACTION", "COMMIT")]


def snapshot(cursor):
    result = {}
    for table, where in SCOPES.items():
        cursor.execute(f"SELECT * FROM `{table}` WHERE {where}")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def sql_check():
    with connect() as db, db.cursor() as cursor:
        before = snapshot(cursor)
        # Connection-local tables validate the migration's DML without mutating live rows.
        for table in SCOPES:
            cursor.execute(f"SHOW CREATE TABLE `{table}`")
            definition = cursor.fetchone()["Create Table"]
            cursor.execute(definition.replace("CREATE TABLE", "CREATE TEMPORARY TABLE", 1))
        first = None
        for _ in range(2):
            for statement in statements():
                cursor.execute(statement)
            actual = snapshot(cursor)
            if first is None:
                first = actual
            else:
                assert actual == first, "Migration is not idempotent"
        counts = {k: len(v) for k, v in first.items()}
        assert list(counts.values()) == [28, 6, 60, 152, 60], counts
        assert all(v["bonding"] == 1 and v["Quality"] == 2 and 1 <= v["RequiredLevel"] <= 20
                   for v in first["item_template"])
    with connect() as db, db.cursor() as cursor:
        assert snapshot(cursor) == before, "Live rows changed during the isolated validation"
    save(ROOT / "Reports/SQL_Validation.json", dict(counts=counts, idempotent=True,
        migration_dml_executed_on_connection_local_tables=True, live_rows_unchanged=True))
    print("SQL verified twice on isolated temporary tables:", counts)


def checkpoint():
    claims = query("SELECT * FROM acore_characters.character_world_discovery ORDER BY guid,spawn_id")
    return dict(spawns=query("SELECT COUNT(*) AS n, SUM(guid) AS ids, SUM(id) AS entries FROM gameobject"),
                claims=claims, templates=query("SELECT COUNT(*) AS n FROM world_discovery_template")[0]["n"])


def install():
    publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
    assert load(ROOT / "Reports/SQL_Validation.json")["idempotent"]
    plan = load(ROOT / "Reports/Deployment_Plan.json")
    assert not plan["installed"]
    with lease("server-publish"), lease("server-dbc-write"), lease("client-archive-write"):
        for row in plan["files"]:
            target = Path(row["target"])
            assert (digest(target) if target.exists() else None) == row["before_sha256"], target
            assert digest(row["path"]) == row["sha256"]
        for row in plan["protected"]:
            if "path" in row:
                assert digest(row["path"]) == row["sha256"], row["path"]
        before = checkpoint()
        rollback = "START TRANSACTION;\n"
        for table, where in SCOPES.items():
            assert not query(f"SELECT * FROM `{table}` WHERE {where}"), (table, "Rebase occupied IDs")
            rollback += f"DELETE FROM `{table}` WHERE {where};\n"
        rollback += f"DELETE FROM `updates` WHERE `name`='{MIGRATION}';\nCOMMIT;\n"
        (ROOT / "Rollback/world.sql").write_text(rollback, encoding="utf-8", newline="\n")
        save(ROOT / "Rollback/Database.json", before)
        # The shared archive writer preserves and verifies every unrelated compressed MPQ block.
        publisher.ROOT = ROOT
        publisher.save = lambda relative, value: save(ROOT / relative, value)
        for row in plan["archives"]:
            publisher.closed(("worldserver",))
            row["receipt"] = publisher.publish_archive(row["label"], Path(row["target"]), row["entries"])
            save(ROOT / "Reports/Install_Progress.json", plan)
        for row in plan["files"]:
            publisher.install_bytes(row["target"], Path(row["path"]).read_bytes())
            assert digest(row["target"]) == row["sha256"]
        migration = REPO / "data/sql/updates/pending_db_world" / MIGRATION
        with connect() as db, db.cursor() as cursor:
            cursor.execute("SELECT name FROM updates WHERE name=%s", (MIGRATION,))
            assert cursor.fetchone() is None
            for statement in statements():
                cursor.execute(statement)
            cursor.execute("INSERT INTO updates (name,hash,state) VALUES (%s,%s,'RELEASED')",
                           (MIGRATION, hashlib.sha1(migration.read_bytes()).hexdigest()))
            db.commit()
        for label, client in CLIENTS.items():
            with Effective(client) as effective:
                for row in next(r["entries"] for r in plan["archives"]
                                if r["client"] == label and r["target"].lower().endswith("patch-i.mpq")):
                    assert sha(effective.read(row["member"])[0]) == row["sha256"]
                for row in (r for r in plan["protected"] if r.get("client") == label):
                    raw, archive = effective.read(row["member"])
                    assert sha(raw) == row["sha256"] and archive == row["archive"]
        after = checkpoint()
        assert before["spawns"] == after["spawns"] and before["claims"] == after["claims"]
        assert after["templates"] == before["templates"] + 60
        for row in (r for r in plan["protected"] if "path" in r):
            assert digest(row["path"]) == row["sha256"]
        plan.update(installed=True, old_claims_and_spawns_preserved=True, permanent_spawns_added=0)
        save(ROOT / "Reports/Installed.json", plan)
    print("Installed all three clients, all three server data folders, SQL source mirrors and editor DBCs.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "sql-check", "install"))
    {"prepare": prepare, "sql-check": sql_check, "install": install}[parser.parse_args().action]()
