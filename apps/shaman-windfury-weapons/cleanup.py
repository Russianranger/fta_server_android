"""Remove confirmed newly introduced overrides; retain the tuned native DBC definitions."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import task

MIGRATION = task.REPO / (
    "data/sql/updates/pending_db_world/"
    "rev_20261009235900_remove_redundant_spell_overrides_zz_custom.sql")
OWNED = {"spell_dbc": (19498, 19499, 19500, 55090, 55265, 55270, 55271, 601650),
         "spellrunecost_dbc": (101, 791, 792, 793, 1145, 1174, 1176, 1177)}
GUIDANCE = (Path("AGENTS.md"), Path(".agents/docs/sql-guidelines.md"))


def statements():
    lines = [line for line in MIGRATION.read_text().splitlines() if not line.startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";")
            if s.strip() and s.strip() not in ("START TRANSACTION", "COMMIT")]


def read_tables(cursor, prefix=""):
    result = {}
    for name in OWNED:
        cursor.execute(f"SELECT * FROM `{prefix + name}` ORDER BY `ID`")
        result[name] = list(cursor.fetchall())
    return result


def target_rows(tables):
    return {name: [r for r in rows if r["ID"] in OWNED[name]] for name, rows in tables.items()}


def assert_cleanup(before, after):
    for name, ids in OWNED.items():
        assert not any(r["ID"] in ids for r in after[name])
        assert [r for r in before[name] if r["ID"] not in ids] == after[name]


def native_compatibility(expected):
    with task.common.connect() as connection, connection.cursor() as cursor:
        cursor.execute("SHOW COLUMNS FROM spell_dbc")
        columns = [r["Field"] for r in cursor.fetchall()]
    seen, hashes = set(), []
    for label, root in list(task.CLIENTS.items()) + list(task.SERVERS.items()):
        if label in task.CLIENTS:
            with task.Effective(root) as effective:
                raw = effective.read(task.MEMBER)[0]
                costs = effective.read(r"DBFilesClient\SpellRuneCost.dbc")[0]
        else:
            raw, costs = ((root / "Data/dbc" / name).read_bytes() for name in ("Spell.dbc", "SpellRuneCost.dbc"))
        signature = task.sha(raw)
        if signature not in seen:
            table = task.DBC("Spell", raw)
            for row in expected["spell_dbc"]:
                task.common.assert_spell(row, table.rows[row["ID"]], columns, table.fields)
            seen.add(signature)
        table = task.DBC("SpellRuneCost", costs)
        assert all(row == table.rows[row["ID"]] for row in expected["spellrunecost_dbc"])
        hashes.append(dict(label=label, spell_sha256=signature, rune_sha256=task.sha(costs)))
    return hashes


def prepare():
    assert not (task.ROOT / "Cleanup_Plan.json").exists(), "Preserve the cleanup before-state"
    before_scourge = task.load(Path(r"G:\Codex_Workspace\DeploymentArtifacts\DK_Wraith_Scourge_20261009") /
                              "Database_Preimage.json")
    before_cobra = task.load(Path(r"G:\WoW Stuff\Tools-master\Hunter_Cobra_Range_20261009/Database_Before.json"))
    assert not before_scourge["spellrunecost_dbc"]
    assert {r["ID"] for r in before_scourge["spell_dbc"]} == {979600}
    assert {r["ID"] for r in before_cobra} == {979613}
    with task.common.connect() as connection, connection.cursor() as cursor:
        before = read_tables(cursor)
        targets = target_rows(before)
        assert all(len(targets[name]) == len(ids) for name, ids in OWNED.items())
        for name in OWNED:
            cursor.execute(f"CREATE TEMPORARY TABLE `_wf_cleanup_{name}` LIKE `{name}`")
            cursor.execute(f"INSERT INTO `_wf_cleanup_{name}` SELECT * FROM `{name}`")
        for _ in range(2):
            for statement in statements():
                for name in OWNED:
                    statement = statement.replace("`" + name + "`", "`_wf_cleanup_" + name + "`")
                cursor.execute(statement)
            assert_cleanup(before, read_tables(cursor, "_wf_cleanup_"))
    hashes = native_compatibility(targets)
    task.save(task.ROOT / "Cleanup_Plan.json", dict(passed=True, targets=targets, native_hashes=hashes,
        sql_sha256=task.digest(MIGRATION), temporary_migration_runs=2, unrelated_rows_preserved=True,
        required_preexisting_overrides_preserved=True, gameplay_values_unchanged=True))
    print("Cleanup verified twice on temporary tables; all six native DBC pairs retain the intended values")


def merge_guidance(relative, target):
    current = (task.REPO / relative).read_text(encoding="utf-8")
    if not target.exists():
        return current.encode("utf-8")
    original = target.read_text(encoding="utf-8-sig")
    if relative.name == "AGENTS.md":
        start = current.index("- **Do not automatically mirror DBC edits")
        section = current[start:current.index("- **Do not configure", start)]
        if section in original:
            return target.read_bytes()
        assert "- **Do not automatically mirror DBC edits" not in original
        anchor = "## Agent rules\n"
        assert original.count(anchor) == 1
        merged = original.replace(anchor, anchor + "\n" + section, 1)
    else:
        start = current.index("## DBC edits and database overrides")
        section = current[start:current.index("## The three databases", start)]
        if section in original:
            return target.read_bytes()
        assert "## DBC edits and database overrides" not in original
        merged = original.rstrip() + "\n\n" + section.rstrip() + "\n"
    return merged.encode("utf-8")


def publish():
    plan = task.load(task.ROOT / "Cleanup_Plan.json")
    assert plan["passed"] and task.digest(MIGRATION) == plan["sql_sha256"]
    assert task.load(task.ROOT / "Verification/Cleanup_SQL_Lint.json")["passed"]
    assert native_compatibility(plan["targets"]) == plan["native_hashes"]
    files = []
    with task.lease("server-publish"), task.lease("server-dbc-write"):
        task.publisher.closed(("worldserver",))
        guidance = []
        for root in task.SERVERS.values():
            for relative in GUIDANCE:
                target = root / "Source/AzerothCore" / relative
                guidance.append((target, task.digest(target) if target.exists() else None,
                                 merge_guidance(relative, target)))
        with task.common.connect() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online<>0")
            assert cursor.fetchone()["n"] == 0
            before = read_tables(cursor)
            targets = target_rows(before)
            assert targets == plan["targets"] or all(not rows for rows in targets.values())
            task.save(task.DELIVERY / "Cleanup_Database_Preimage.json", targets)
            connection.begin()
            try:
                for statement in statements():
                    cursor.execute(statement)
                after = read_tables(cursor)
                assert_cleanup(before, after)
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
        for root in task.SERVERS.values():
            files.append(task.copy(MIGRATION, root / "Source/AzerothCore" / MIGRATION.relative_to(task.REPO)))
            files.append(task.copy(MIGRATION, root / "Data/data/sql/updates/pending_db_world" / MIGRATION.name))
            for source in sorted(Path(__file__).parent.iterdir()):
                if source.is_file():
                    files.append(task.copy(source, root / "Source/AzerothCore" / source.relative_to(task.REPO)))
        for target, before_hash, raw in guidance:
            assert (task.digest(target) if target.exists() else None) == before_hash
            task.publisher.install_bytes(target, raw)
            files.append(dict(path=str(target), sha256=task.digest(target)))
        files.append(task.copy(MIGRATION,
                               task.SHARE / "Server/Data/data/sql/updates/pending_db_world" / MIGRATION.name))
    task.save(task.DELIVERY / "Cleanup_Published.json", dict(passed=True, files=files,
        deleted={name: list(ids) for name, ids in OWNED.items()}, unrelated_rows_preserved=True,
        required_preexisting_overrides_preserved=True, native_dbc_values_preserved=True,
        source_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, cwd=task.REPO).strip()))
    print("Deleted only the eight new spell and eight rune-cost duplicates; cleanup and guidance deployed")


def validate():
    receipt = task.load(task.DELIVERY / "Cleanup_Published.json")
    for row in receipt["files"]:
        assert task.digest(row["path"]) == row["sha256"]
    plan = task.load(task.ROOT / "Cleanup_Plan.json")
    assert native_compatibility(plan["targets"]) == plan["native_hashes"]
    with task.common.connect() as connection, connection.cursor() as cursor:
        assert all(not rows for rows in target_rows(read_tables(cursor)).values())
        cursor.execute("SELECT name,hash,state FROM updates WHERE name=%s", (MIGRATION.name,))
        update = cursor.fetchone()
        assert update and update["hash"].lower() == hashlib.sha1(MIGRATION.read_bytes()).hexdigest()
    task.save(task.DELIVERY / "Cleanup_Verification.json", dict(receipt, updater=update, passed=True))
    print("Cleanup files, updater record, preserved DBC values and absent duplicate rows verified")


if __name__ == "__main__":
    {"prepare": prepare, "publish": publish, "validate": validate}[sys.argv[1]]()
