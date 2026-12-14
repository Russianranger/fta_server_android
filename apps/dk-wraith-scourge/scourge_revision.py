"""Deploy the requested 85/14 revision without changing power, other spells or runtime binaries."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import re
import socket
import struct
import subprocess
import sys
import data as task
from control_build import module
from control_deploy import copy, digest
from verify_database import connect

prior = module("scourge_prior_deploy", Path(__file__).with_name("deploy.py"))
ROOT = task.ROOT / "Scourge_85_14"
DELIVERY = task.DELIVERY / "Scourge_85_14"
MIGRATION = task.REPO / "data/sql/updates/pending_db_world/rev_20261009223000_scourge_strike_tuning_zz_custom.sql"
MEMBER = r"DBFilesClient\Spell.dbc"
FIELDS = {"EffectBasePoints[1]": (89, 84), "EffectBasePoints[2]": (15, 13)}
SQL_FIELDS = {"EffectBasePoints_2": 84, "EffectBasePoints_3": 13}
SELECTOR = "`ID` IN (55090,55265,55270,55271)"


def statement():
    sql = re.sub(r"(?m)^\s*--.*$", "", MIGRATION.read_text(encoding="utf-8")).strip()
    assert sql.endswith(";") and sql.count(";") == 1
    return sql


def database_rows(cursor):
    cursor.execute("SELECT * FROM `spell_dbc` ORDER BY `ID`")
    spells = cursor.fetchall()
    cursor.execute("SELECT * FROM `spellrunecost_dbc` ORDER BY `ID`")
    return dict(spells=spells, costs=cursor.fetchall())


def expected_database(before):
    expected = dict(costs=before["costs"], spells=[])
    found = set()
    for row in before["spells"]:
        result = dict(row)
        if row["ID"] in task.RANKS:
            assert row["EffectBasePoints_2"] in (89, 84) and row["EffectBasePoints_3"] in (15, 13)
            assert row["EffectDieSides_2"] == row["EffectDieSides_3"] == 1
            result.update(SQL_FIELDS)
            found.add(row["ID"])
        expected["spells"].append(result)
    assert found == set(task.RANKS)
    costs = {r["ID"]: r for r in before["costs"]}
    for identity in task.COSTS:
        row = costs[identity]
        assert (row["Blood"], row["Unholy"], row["Frost"], row["RunicPower"]) == (0, 1, 1, 200)
    return expected


def candidate(label, kind, raw, target):
    table = task.DBC("Spell", raw)
    assert all(f[2] in ("I", "i", "f") for f in table.fields)
    offsets = {name: 4 * i for i, (name, _, _) in enumerate(table.fields) if name in FIELDS}
    output, allowed, found = bytearray(raw), set(), set()
    for offset in range(20, 20 + len(table.records) * table.size, table.size):
        identity = struct.unpack_from("<I", raw, offset)[0]
        if identity not in task.RANKS:
            continue
        row = table.rows[identity]
        assert row["RuneCostID"] == task.COSTS[task.RANKS.index(identity)]
        assert row["EffectDieSides[1]"] == row["EffectDieSides[2]"] == 1
        assert "$s2%" in row["Description_Lang[0]"] and "$s3%" in row["Description_Lang[0]"]
        assert [row[f"Effect[{i}]"] for i in range(3)] == [121, 31, 3]
        for name, (old, new) in FIELDS.items():
            assert row[name] in (old, new), (label, identity, name, "baseline drift")
            start = offset + offsets[name]
            struct.pack_into("<i", output, start, new)
            allowed.update(range(start, start + 4))
        found.add(identity)
    assert found == set(task.RANKS)
    changed = {i for i, (a, b) in enumerate(zip(raw, output)) if a != b}
    assert len(output) == len(raw) and changed <= allowed
    # Patch numeric cells in place: header, string offsets, string block and all other bytes stay exact.
    encoded = bytes(output)
    path = ROOT / "DBCs" / ("Spell_" + task.sha(encoded) + ".dbc")
    task.publisher.install_bytes(path, encoded)
    return dict(label=label, kind=kind, member=MEMBER, path=str(path), target=str(target),
                before_sha256=task.sha(raw), sha256=task.sha(encoded), changed_bytes=len(changed),
                unrelated_bytes_exact=True)


def prepare():
    assert not (ROOT / "Plan.json").exists(), "Do not overwrite the reviewed baseline"
    tables, protected = [], prior.runtime_protection()
    with task.lease("client-archive-write"), task.lease("server-dbc-write"):
        for label, root in task.CLIENTS.items():
            with task.Effective(root) as effective:
                raw, source = effective.read(MEMBER)
                assert Path(source).name.lower() == "patch-i.mpq"
                tables.append(candidate(label, "client", raw, root / "Data/Patch-I.mpq"))
                member = r"DBFilesClient\SpellRuneCost.dbc"
                costs = effective.read(member)[0]
                assert all(task.DBC("SpellRuneCost", costs).rows[i]["RunicPower"] == 200 for i in task.COSTS)
                protected.append(dict(label=label, member=member, sha256=task.sha(costs)))
        for label, root in task.SERVERS.items():
            path = root / "Data/dbc/Spell.dbc"
            tables.append(candidate(label, "server", path.read_bytes(), path))
            path = root / "Data/dbc/SpellRuneCost.dbc"
            assert all(task.DBC("SpellRuneCost", path.read_bytes()).rows[i]["RunicPower"] == 200 for i in task.COSTS)
            protected.append(dict(path=str(path), sha256=digest(path)))
    with connect() as connection, connection.cursor() as cursor:
        before = database_rows(cursor)
        expected = expected_database(before)
        cursor.execute("CREATE TEMPORARY TABLE `_scourge_spell` LIKE `spell_dbc`")
        cursor.execute("INSERT INTO `_scourge_spell` SELECT * FROM `spell_dbc`")
        for _ in range(2):
            cursor.execute(statement().replace("`spell_dbc`", "`_scourge_spell`"))
            cursor.execute("SELECT * FROM `_scourge_spell` ORDER BY `ID`")
            assert cursor.fetchall() == expected["spells"]
        assert database_rows(cursor) == before
        connection.rollback()
    task.save(ROOT / "Database_Before.json", before)
    task.save(ROOT / "Database_Expected.json", expected)
    task.save(ROOT / "Plan.json", dict(tables=tables, protected=protected, sql_sha256=digest(MIGRATION),
        sql_runs=2, sql_idempotent=True, unrelated_sql_fields_exact=True, runic_power=20,
        description="Scourge Strike ranks 1-4: 85% weapon, 14% Shadow per disease", gameplay_verified=False))
    print("Prepared six exact DBC patches; real SQL passed twice without changing the live database", flush=True)


def check_protected(plan):
    for row in plan["protected"]:
        if "path" in row:
            assert digest(row["path"]) == row["sha256"], row["path"]
        else:
            with task.Effective(task.CLIENTS[row["label"]]) as effective:
                assert task.sha(effective.read(row["member"])[0]) == row["sha256"]


def publish():
    plan = task.load(ROOT / "Plan.json")
    assert plan["sql_idempotent"] and digest(MIGRATION) == plan["sql_sha256"]
    assert all(digest(r["path"]) == r["sha256"] for r in plan["tables"])
    with (task.lease("client-archive-write"), task.lease("server-dbc-write"),
          task.lease("server-publish"), task.lease("wxl-runtime-write")):
        task.publisher.closed(("WoW", "WarcraftXLHost", "worldserver"))
        check_protected(plan)
        before = task.load(ROOT / "Database_Before.json")
        expected = task.load(ROOT / "Database_Expected.json")
        with connect() as connection, connection.cursor() as cursor:
            assert database_rows(cursor) in (before, expected), "Database changed since review"
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
        # Confirm every destination before writing anything; reject drift rather than replacing other work.
        for row in plan["tables"]:
            if row["kind"] == "client":
                with task.Effective(task.CLIENTS[row["label"]]) as effective:
                    raw, source = effective.read(MEMBER)
                    assert Path(source).name.lower() == "patch-i.mpq"
                    actual = task.sha(raw)
            else:
                actual = digest(row["target"])
            assert actual in (row["before_sha256"], row["sha256"]), row["target"]
        archives, files = [], []
        task.publisher.ROOT = DELIVERY
        task.publisher.save = lambda name, value: task.save(DELIVERY / name, value)
        for row in plan["tables"]:
            if row["kind"] == "client":
                archives.append(task.publisher.publish_archive(row["label"], Path(row["target"]), [row]))
            else:
                files.append(copy(row["path"], row["target"]))
        for root in task.SERVERS.values():
            for source in (Path(__file__), MIGRATION, Path(__file__).with_name("README.md")):
                files.append(copy(source, root / "Source/AzerothCore" / source.relative_to(task.REPO)))
            files.append(copy(MIGRATION, root / "Data/data/sql/updates/pending_db_world" / MIGRATION.name))
        with connect() as connection, connection.cursor() as cursor:
            try:
                assert database_rows(cursor) in (before, expected), "Database changed during publication"
                cursor.execute(statement())
                assert database_rows(cursor) == expected
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        check_protected(plan)
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=task.REPO, text=True).strip()
        task.save(DELIVERY / "Published.json", dict(files=files, archives=archives, source_commit=commit))
    print("Published 85/14/20 to all maintained client/server/source folders and the live database", flush=True)


def validate():
    plan, receipt = task.load(ROOT / "Plan.json"), task.load(DELIVERY / "Published.json")
    check_protected(plan)
    for row in receipt["files"]:
        assert digest(row["path"]) == row["sha256"]
    for row in plan["tables"]:
        if row["kind"] == "client":
            with task.Effective(task.CLIENTS[row["label"]]) as effective:
                actual = task.sha(effective.read(MEMBER)[0])
        else:
            actual = digest(row["target"])
        assert actual == row["sha256"]
    with connect() as connection, connection.cursor() as cursor:
        assert database_rows(cursor) == task.load(ROOT / "Database_Expected.json")
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (MIGRATION.name,))
        update = cursor.fetchone()
        assert update and update["hash"].lower() == hashlib.sha1(MIGRATION.read_bytes()).hexdigest()
        assert update["state"] == "PENDING"
    started = task.load(DELIVERY / "Runtime/runtime_receipt.json")
    command = ("Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
               "Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress")
    process = json.loads(subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command],
                                                text=True, stdin=subprocess.DEVNULL))
    root = task.SERVERS["dinklepack"]
    assert process["ProcessId"] == started["new_pid"] and process["ExecutablePath"] == str(root / "worldserver.exe")
    log = root / "Logs/Server.log"
    assert log.stat().st_mtime >= datetime.fromisoformat(started["started_utc"]).timestamp()
    assert "(worldserver-daemon) ready..." in log.read_text(errors="replace")
    assert not (root / "Logs/Errors.log").read_text(errors="replace").strip()
    with socket.create_connection(("127.0.0.1", 8085), timeout=5) as stream:
        header = b""
        while len(header) < 4:
            chunk = stream.recv(4 - len(header))
            assert chunk
            header += chunk
        assert int.from_bytes(header[2:4], "little") == 0x01EC
    task.save(DELIVERY / "Final_Verification.json", dict(passed=True, utc=datetime.now(timezone.utc).isoformat(),
        process=process, updater=update, source_commit=receipt["source_commit"], client_roots=3, server_roots=3,
        unrelated_mpq_blocks=sum(r["unrelated_blocks_exact"] for r in receipt["archives"]),
        weapon_percent=85, shadow_percent_per_disease=14, base_runic_power=20,
        startup_ready=True, errors_empty=True, native_world_auth_challenge="0x01EC", gameplay_verified=False))
    print("All copies, live SQL, updater hash and restarted server verified; in-game check remains pending", flush=True)


def finish():
    report = task.load(DELIVERY / "Final_Verification.json")
    assert report["passed"]
    text = f"""# Scourge Strike 85/14/20 - deployed 2026-10-09

All four ranks (55090, 55265, 55270, 55271) now deal 85% weapon damage plus 14% of physical
damage dealt as Shadow damage per disease, and retain 20 base Runic Power generation.
Only the two effect base-point fields changed (84 and 13, plus the native one-point offset).
The rank-specific bonus damage, one Frost/one Unholy rune cost, talents, glyphs and modifiers
remain intact. NPCBots use these same spell and rune-cost stores. Wraith Walk and free Death
and Decay are unchanged. This is a data revision; no runtime build was needed.

Updated all three maintained Patch-I archives, F: Dinklepack and both G: repack/server update
DBC, SQL and source folders. Each DBC has only eight changed bytes; all other bytes are exact.
SpellRuneCost, runtime binaries and protected visual/creature/item tables retain their hashes.
{report['unrelated_mpq_blocks']:,} unrelated compressed archive blocks passed exact verification.
The actual SQL passed twice on a temporary copy with all other columns and rows unchanged.
Live SQL, six deployed DBCs and the server updater's migration hash passed readback.
Worldserver PID {report['process']['ProcessId']} reached ready with an empty Errors.log and
answered its native 0x01EC challenge. No full MPQ backups were created.

Source commit: `{report['source_commit']}`.
Migration: `{MIGRATION.name}`.
Receipt: `{DELIVERY / 'Final_Verification.json'}`.

Restart WoW to refresh its tooltip data. In-game combat is not verified: check the 85%/14%
tooltip, 20 base RP gain and Shadow damage with one or multiple diseases on players/NPCBots,
allowing for their existing talent, glyph, equipment and income-rate modifiers.
"""
    for root in (ROOT, DELIVERY):
        task.publisher.install_bytes(root / "Findings.md", text.encode("utf-8"))
    heading = "## 2026-10-09 - Scourge Strike follow-up: 85/14 with 20 RP retained"
    entry = f"""\n\n{heading}

- Revised all four ranks from 90% weapon / 16% Shadow per disease to 85% / 14%; base RP stays 20.
- Players and NPCBots share the revised data; other spell/rune records and runtime binaries are unchanged.
- Three client archives and F:/G: server/update/source folders verified; live SQL and startup passed.
- Source {report['source_commit']}; worldserver PID {report['process']['ProcessId']} ready, Errors.log empty.
- Findings: {ROOT / 'Findings.md'}. Restarted-client gameplay remains unverified.
"""
    with task.lease("running-changelog"):
        path = Path(r"G:\Codex_Workspace\Changelogs\From_The_Ashes_Running_Changelog.md")
        raw = path.read_bytes()
        if heading not in raw.decode("utf-8-sig"):
            task.publisher.install_bytes(path, raw + entry.encode("utf-8"))
    with task.lease("wxl-runtime-write"):
        path = Path(r"G:\Codex_Workspace\DeploymentArtifacts\WarcraftXL_CURRENT_RELEASE.json")
        current = task.load(path)
        current["scourge_strike_85_14"] = dict(report, receipt=str(DELIVERY / "Final_Verification.json"),
            receipt_sha256=digest(DELIVERY / "Final_Verification.json"), findings=str(ROOT / "Findings.md"))
        task.save(path, current)
    print("Findings, running changelog and release metadata recorded", flush=True)


if __name__ == "__main__":
    {"prepare": prepare, "publish": publish, "validate": validate, "finish": finish}[sys.argv[1]]()
