"""Merge only owned DBC fields/assets and publish the checked release to maintained roots."""
from contextlib import ExitStack
from hashlib import sha1
import argparse
from pathlib import Path
import shutil
import subprocess

from feral_common import (ASSETS, Archive, BIN, CLIENTS, DBC, EDITOR, PRIMAL, REPO, ROOT, SERVERS, SQL, TABLES,
                          delivery, digest, effective, load, module, query, save, sha)
from feral_data import patch

runtime = module("feral_publish", "apps/raid-warframes/release.py")
runtime.ROOT = ROOT
connect = runtime.connect


def sources():
    result = [Path(v) for v in ("src/server/scripts/Spells/spell_druid.cpp",
        "src/server/game/Spells/Auras/SpellAuraEffects.cpp", "src/server/game/AI/NpcBots/bot_druid_ai.cpp",
        "src/server/game/World/World.cpp", "src/server/scripts/Custom/dark_portal_siege.cpp",
        "src/server/game/Entities/Creature/Trainer.cpp",
        "src/server/scripts/Custom/DarkPortalSiege_README.md",
        "apps/dark-portal-raid/README.md",
        "apps/lightforged-warframe/refine_assets.py")]
    result += [p.relative_to(REPO) for p in Path(__file__).parent.rglob("*")
               if p.is_file() and "__pycache__" not in p.parts]
    result += [SQL.relative_to(REPO)]
    for row in load(ROOT / "Prepared/Wing_Changes.json"):
        result.append(Path("apps/lightforged-warframe/assets") / row["member"])
    return sorted(set(result))


def prepare():
    assert not (ROOT / "Plan.json").exists(), "A deployment plan already exists"
    plan = dict(archives=[], files=[], installed=False)

    def file(label, target, raw):
        staged, backup = ROOT / "Staged" / label, ROOT / "Rollback/Files" / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
        plan["files"].append(dict(target=str(target), staged=str(staged), backup=str(backup),
            before=digest(target) if target.exists() else None, after=digest(staged)))

    wing_assets = REPO / "apps/lightforged-warframe/assets"
    changes = []
    for row in load(ROOT / "Before/Warframe_Assets.json"):
        path = wing_assets / row["member"]
        if digest(path) != row["sha256"]:
            changes.append(dict(member=row["member"], path=str(path), before=row["sha256"], after=digest(path)))
    assert any(Path(r["member"]).name == "LightforgedWarframe.m2" for r in changes)
    assert all(Path(r["member"]).name.startswith("LightforgedWarframe") for r in changes)
    save(ROOT / "Prepared/Wing_Changes.json", changes)
    additions = [p for p in sorted(ASSETS.rglob("*")) if p.is_file()]
    assert len(additions) == 6
    for label, client in CLIENTS.items():
        with effective.Effective(client) as current:
            for archive_name in ("Patch-I.mpq", "patch-ZB.mpq"):
                path = client / "Data" / archive_name
                entries = []
                with Archive(path) as archive:
                    if archive_name == "Patch-I.mpq":
                        for name in TABLES:
                            member = "DBFilesClient\\" + name + ".dbc"
                            raw, origin = current.read(member)
                            output, proof = patch(name, raw)
                            staged = ROOT / "Staged/Archives" / label / (name + ".dbc")
                            backup = ROOT / "Rollback/Archives" / label / (name + ".dbc")
                            staged.parent.mkdir(parents=True, exist_ok=True)
                            backup.parent.mkdir(parents=True, exist_ok=True)
                            staged.write_bytes(output)
                            backup.write_bytes(archive.read(member))
                            entries.append(dict(member=member, path=str(staged), backup=str(backup),
                                before=digest(backup), after=digest(staged), proof=proof,
                                previous_effective_archive=str(origin)))
                    else:
                        for row in changes:
                            member = row["member"].replace("/", "\\")
                            raw = archive.read(member)
                            assert sha(raw) == row["before"], (label, member, "Wing baseline drift")
                            backup = ROOT / "Rollback/Archives" / label / member.replace("\\", "/")
                            backup.parent.mkdir(parents=True, exist_ok=True)
                            backup.write_bytes(raw)
                            entries.append(dict(member=member, path=row["path"], backup=str(backup),
                                before=row["before"], after=row["after"]))
                        for source in additions:
                            member = str(source.relative_to(ASSETS)).replace("/", "\\")
                            assert all(not a.has(member) for _, a in current.archives), (label, member, "Asset collision")
                            entries.append(dict(member=member, path=str(source), before=None, after=digest(source)))
                plan["archives"].append(dict(key=label, target=str(path), entries=entries,
                    stamp=[path.stat().st_size, path.stat().st_mtime_ns]))
        print("Prepared client merges:", label, flush=True)
    for label, server in SERVERS.items():
        for name in TABLES:
            target = server / "Data/dbc" / (name + ".dbc")
            output, proof = patch(name, target.read_bytes())
            file(label + "/Data/dbc/" + target.name, target, output)
            plan["files"][-1]["proof"] = proof
        print("Prepared server DBCs:", label, flush=True)
    for directory in (EDITOR / "WoW Spell Editor/DBC_335_wotlk", EDITOR / "Export", EDITOR / "WoW Spell Editor/Export"):
        for name in TABLES:
            target = directory / (name + ".dbc")
            if target.exists():
                output, proof = patch(name, target.read_bytes())
                file("editor/" + str(target.relative_to(EDITOR)), target, output)
                plan["files"][-1]["proof"] = proof
    save(ROOT / "Plan.json", plan)
    print("Prepared six archive merges and", len(plan["files"]), "individual DBC files.", flush=True)


SCOPES = {"spell_script_names": "spell_id IN (-6807,-779,979631,979632,979633)",
          "spell_proc": "SpellId IN (-33851,979631)", "trainer_spell": "TrainerId=33 AND SpellId=979634"}


def sql_check():
    scope = ",".join(map(str, (*PRIMAL, 779, 780, 769, 9754, 9908, 26997, 48561, 48562, *range(979630, 979635))))
    with connect() as db, db.cursor() as cursor:
        cursor.execute("SELECT * FROM spell_dbc WHERE ID IN (" + scope + ")")
        assert not cursor.fetchall(), "A new/pre-existing SQL override needs individual review"
        before, unrelated = {}, {}
        for table, where in SCOPES.items():
            cursor.execute(f"SELECT * FROM `{table}` WHERE {where}")
            before[table] = cursor.fetchall()
            cursor.execute(f"CREATE TEMPORARY TABLE `_feral_{table}` LIKE `{table}`")
            cursor.execute(f"INSERT INTO `_feral_{table}` SELECT * FROM `{table}`")
            cursor.execute(f"SELECT * FROM `_feral_{table}` WHERE NOT ({where})")
            unrelated[table] = sorted(cursor.fetchall(), key=repr)
        snapshots = []
        for _ in range(2):
            for sql in runtime.statements(SQL):
                for table in SCOPES:
                    sql = sql.replace("`" + table + "`", "`_feral_" + table + "`")
                cursor.execute(sql)
            current = {}
            for table, where in SCOPES.items():
                cursor.execute(f"SELECT * FROM `_feral_{table}` WHERE NOT ({where})")
                assert sorted(cursor.fetchall(), key=repr) == unrelated[table], table
                cursor.execute(f"SELECT * FROM `_feral_{table}` WHERE {where}")
                current[table] = sorted(cursor.fetchall(), key=repr)
            snapshots.append(current)
        assert snapshots[0] == snapshots[1]
        assert {k: len(v) for k, v in current.items()} == {"spell_script_names": 5, "spell_proc": 2, "trainer_spell": 1}
        db.rollback()
    if not (ROOT / "Before/SQL.json").exists():
        save(ROOT / "Before/SQL.json", before)
    save(ROOT / "Reports/SQL_Check.json", dict(passed=True, idempotent=True, new_spell_overrides=0,
        unrelated_rows_preserved=True, migration_sha256=digest(SQL), expected=current))
    print("SQL check passed twice on temporary tables; unrelated rows preserved.", flush=True)


def install():
    delivery.idle()
    plan, build = load(ROOT / "Plan.json"), load(ROOT / "Build/Receipt.json")
    assert not plan["installed"] and build["passed"]
    inputs = load(ROOT / "Build/Inputs.json")["files"]
    assert all(digest(r["path"]) == r["sha256"] for r in inputs), "Build inputs changed"
    assert load(ROOT / "Reports/Validation.json")["passed"]
    assert load(ROOT / "Reports/SQL_Check.json")["migration_sha256"] == digest(SQL)
    for row in plan["files"]:
        assert digest(row["target"]) == row["before"], row["target"]
    receipts = []
    with ExitStack() as stack:
        for name in ("client-archive-write", "client-archive-write.lock", "server-publish", "server-publish.lock",
                     "server-dbc-write", "server-dbc-write.lock"):
            stack.enter_context(delivery.lease(name))
        delivery.idle()
        for row in plan["archives"]:
            if not row.get("installed"):
                delivery.archive(ROOT, row)
                save(ROOT / "Plan.json", plan)
        for row in plan["files"]:
            runtime.publish(Path(row["target"]), Path(row["staged"]).read_bytes(),
                Path(row["staged"]).relative_to(ROOT / "Staged"), receipts)
        for label, server in SERVERS.items():
            for path in sources():
                runtime.publish(server / "Source/AzerothCore" / path, (REPO / path).read_bytes(),
                    Path(label) / "Source/AzerothCore" / path, receipts)
            runtime.publish(server / "Data/data/sql/updates/db_world" / SQL.name, SQL.read_bytes(),
                Path(label) / "SQL" / SQL.name, receipts)
            for row in build["products"]:
                source = Path(row["path"])
                assert digest(source) == row["sha256"] == digest(BIN / source.name)
                runtime.publish(server / source.name, source.read_bytes(), Path(label) / source.name, receipts)
        with connect() as db, db.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
            for sql in runtime.statements(SQL):
                cursor.execute(sql)
            cursor.execute("INSERT INTO updates (name,hash,state,speed) VALUES (%s,%s,'RELEASED',0)",
                (SQL.name, sha1(SQL.read_bytes()).hexdigest().upper()))
            db.commit()
    plan.update(installed=True, published=receipts, rendered_client_tested=False)
    save(ROOT / "Plan.json", plan)
    print("Installed the checked release in all three clients and server packs.", flush=True)


def source_sync():
    receipts = []
    paths = sources()
    revision = sha("\n".join(f"{p}: {digest(REPO / p)}" for p in paths).encode())[:12]
    with delivery.lease("server-publish"), delivery.lease("server-publish.lock"):
        for label, server in SERVERS.items():
            for path in paths:
                runtime.publish(server / "Source/AzerothCore" / path, (REPO / path).read_bytes(),
                    Path("Final-source") / revision / label / path, receipts)
    save(ROOT / "Reports/Final_Source.json", receipts)


def server_refinement():
    def stopped():
        running = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
            "@(Get-Process worldserver -ErrorAction SilentlyContinue).Count"], text=True)
        assert running.strip() == "0", "Stop worldserver before replacing its executable"

    stopped()
    build = load(ROOT / "Build/Receipt.json")
    assert build["passed"] and all(digest(r["path"]) == r["sha256"] for r in load(ROOT / "Build/Inputs.json")["files"])
    revision = build["products"][0]["sha256"][:12]
    receipts = []
    with delivery.lease("server-publish"), delivery.lease("server-publish.lock"):
        stopped()
        for label, server in SERVERS.items():
            for row in build["products"]:
                source = Path(row["path"])
                assert digest(source) == row["sha256"]
                runtime.publish(server / source.name, source.read_bytes(),
                    Path("Server-refinement") / revision / label / source.name, receipts)
            for path in sources():
                runtime.publish(server / "Source/AzerothCore" / path, (REPO / path).read_bytes(),
                    Path("Server-refinement") / revision / label / "Source" / path, receipts)
    save(ROOT / f"Reports/Server_Refinement_{revision}.json", receipts)


def refresh_sql():
    """Refresh this task's uncommitted migration after native proc metadata review."""
    assert load(ROOT / "Plan.json")["installed"]
    assert load(ROOT / "Reports/SQL_Check.json")["migration_sha256"] == digest(SQL)
    receipts = []
    with delivery.lease("server-publish"), delivery.lease("server-publish.lock"):
        with connect() as db, db.cursor() as cursor:
            cursor.execute("SELECT hash FROM updates WHERE name=%s", (SQL.name,))
            before = cursor.fetchone()
            assert before
            for sql in runtime.statements(SQL):
                cursor.execute(sql)
            cursor.execute("UPDATE updates SET hash=%s WHERE name=%s AND hash=%s",
                (sha1(SQL.read_bytes()).hexdigest().upper(), SQL.name, before["hash"]))
            db.commit()
        for label, server in SERVERS.items():
            runtime.publish(server / "Data/data/sql/updates/db_world" / SQL.name, SQL.read_bytes(),
                Path("SQL-refine") / label / SQL.name, receipts)
    save(ROOT / "Reports/SQL_Refined.json", receipts)


def verify():
    plan = load(ROOT / "Plan.json")
    assert plan["installed"]
    for row in plan["files"]:
        assert digest(row["target"]) == row["after"], row["target"]
    for row in plan["archives"]:
        with Archive(row["target"]) as archive:
            for entry in row["entries"]:
                assert sha(archive.read(entry["member"])) == entry["after"], entry["member"]
        with effective.Effective(CLIENTS[row["key"]]) as current:
            for entry in row["entries"]:
                assert sha(current.read(entry["member"])[0]) == entry["after"], entry["member"]
    for label, server in SERVERS.items():
        for row in load(ROOT / "Build/Receipt.json")["products"]:
            assert digest(server / Path(row["path"]).name) == row["sha256"]
        for path in sources():
            assert digest(server / "Source/AzerothCore" / path) == digest(REPO / path), (label, path)
        assert digest(server / "Data/data/sql/updates/db_world" / SQL.name) == digest(SQL)
    expected = load(ROOT / "Reports/SQL_Check.json")["expected"]
    with connect() as db, db.cursor() as cursor:
        for table, where in SCOPES.items():
            cursor.execute(f"SELECT * FROM `{table}` WHERE {where}")
            assert sorted(expected[table], key=repr) == sorted(cursor.fetchall(), key=repr), table
    save(ROOT / "Reports/Deployed.json", dict(passed=True, clients=3, servers=3,
        effective_archive_readback=True, loose_files=True, live_sql=True, source_mirrors=True))
    print("Deployment readback passed for all clients, server packs, editor DBCs and live SQL.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "sql-check", "install", "source-sync", "refresh-sql",
                                        "server-refinement", "verify"))
    args = parser.parse_args()
    globals()[args.mode.replace("-", "_")]()
