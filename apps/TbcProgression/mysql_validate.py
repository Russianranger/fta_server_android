#!/usr/bin/env python3
"""Fingerprint live rows read-only; test generated SQL against session-local copies.

The supplied connector is the existing capture helper. Every UPDATE/DELETE used
by this test runs after a TEMPORARY item_template has shadowed the real table.
No database is created and no persistent table is written.
"""

import argparse
import importlib.util
import inspect
import json
import pathlib
import subprocess
import time

import sql_package


def save(root, name, value):
    (root / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def prepare(snapshot, query):
    before = {r["entry"]: r for r in json.loads((snapshot / "before_items.json").read_text(encoding="utf-8"))}
    after = json.loads((snapshot / "after_items.json").read_text(encoding="utf-8"))
    columns = [r.split("\t")[0] for r in query("SHOW COLUMNS FROM `item_template`;").splitlines()]
    ddl = query("SHOW CREATE TABLE `item_template`;")
    assert "ENGINE=InnoDB" in ddl
    save(snapshot, "mysql_columns.json", columns)
    (snapshot / "item_template.ddl").write_text(ddl.split("\t", 1)[1].strip() + ";\n", encoding="utf-8")
    stat_cols = sql_package.STAT_COLUMNS
    sql = "CREATE TEMPORARY TABLE `_tbc_final_stats` (`entry` INT UNSIGNED PRIMARY KEY, "
    sql += ", ".join(f"`{c}` INT NOT NULL" for c in stat_cols) + ") ENGINE=InnoDB;\n"
    sql += "INSERT INTO `_tbc_final_stats` VALUES " + ",\n".join(
        "(" + ",".join(str(r[c]) for c in ["entry"] + stat_cols) + ")" for r in after) + ";\n"
    obj = "JSON_OBJECT(" + ",".join(f"'{c}', `i`.`{c}`" for c in columns) + ")"
    old_hash = sql_package.fingerprint(columns)
    replacements = {c: f"`s`.`{c}`" for c in stat_cols}
    new_hash = sql_package.fingerprint(columns, replacements=replacements)
    sql += "START TRANSACTION READ ONLY;\n"
    sql += f"SELECT {obj}, {old_hash}, {new_hash} FROM `item_template` AS `i` "
    sql += "INNER JOIN `_tbc_final_stats` AS `s` ON `i`.`entry` = `s`.`entry`; ROLLBACK;\n"
    fingerprints = {}
    for line in query(sql).splitlines():
        text, old, new = line.split("\t")
        row = json.loads(text)
        assert row == before[row["entry"]], f"Live item {row['entry']} drifted since the frozen export"
        assert old != new, row["entry"]
        fingerprints[row["entry"]] = [old, new]
    assert len(fingerprints) == len(before)
    save(snapshot, "mysql_fingerprints.json", fingerprints)
    return columns


def test(snapshot, query, paths, columns):
    after = json.loads((snapshot / "after_items.json").read_text(encoding="utf-8"))
    ids = sorted(r["entry"] for r in after)
    count = len(ids)
    id_list = ",".join(map(str, ids))
    apply, rollback, verify = [p.read_text(encoding="utf-8") for p in paths]
    # Copy the persistent table BEFORE shadowing it. Fully qualifying a name
    # would not bypass a same-schema temporary table, so two copies are needed.
    fixture = """
CREATE TEMPORARY TABLE `_tbc_fixture_before` LIKE `item_template`;
INSERT INTO `_tbc_fixture_before` SELECT * FROM `item_template`;
CREATE TEMPORARY TABLE `item_template` LIKE `_tbc_fixture_before`;
INSERT INTO `item_template` SELECT * FROM `_tbc_fixture_before`;
"""
    row_hash = sql_package.fingerprint(columns)
    old_hash = sql_package.fingerprint(columns, alias="b")
    difference = ("SELECT COUNT(*) FROM `item_template` AS `i` INNER JOIN `_tbc_fixture_before` AS `b` "
                  f"ON `i`.`entry` = `b`.`entry` WHERE `i`.`entry` IN ({id_list}) AND {row_hash} <> {old_hash}")
    stat_compare = " OR ".join(f"`i`.`{c}` <> `b`.`{c}`" for c in sql_package.STAT_COLUMNS)
    non_target_diff = ("SELECT COUNT(*) FROM `item_template` AS `i` INNER JOIN `_tbc_fixture_before` AS `b` "
                       f"ON `i`.`entry` = `b`.`entry` WHERE `i`.`entry` NOT IN ({id_list}) AND ({stat_compare});")
    # Non-stat columns must remain equal even on the changed rows.
    fixed = [c for c in columns if c not in sql_package.STAT_COLUMNS]
    fixed_diff = ("SELECT COUNT(*) FROM `item_template` AS `i` INNER JOIN `_tbc_fixture_before` AS `b` "
                  f"ON `i`.`entry` = `b`.`entry` WHERE `i`.`entry` IN ({id_list}) AND " + sql_package.fingerprint(fixed)
                  + " <> " + sql_package.fingerprint(fixed, alias="b") + ";")
    result = query(fixture + apply + f"SELECT 'FIRST_APPLY_DIFF'; {difference};\n"
                   + "SELECT 'NON_TARGET_DIFF'; " + non_target_diff
                   + "SELECT 'FIXED_FIELD_DIFF'; " + fixed_diff
                   + verify + apply + rollback + f"SELECT 'ROLLBACK_DIFF'; {difference};\n"
                   + rollback + f"SELECT 'SECOND_ROLLBACK_DIFF'; {difference};\n")
    lines = result.splitlines()
    assert lines[lines.index("FIRST_APPLY_DIFF") + 1] == str(count)
    for marker in ("NON_TARGET_DIFF", "FIXED_FIELD_DIFF", "ROLLBACK_DIFF", "SECOND_ROLLBACK_DIFF"):
        assert lines[lines.index(marker) + 1] == "0", marker
    statuses = [line.split("\t") for line in lines if line.startswith(("APPLY\t", "ROLLBACK\t"))]
    assert [(s[0], int(s[3]), s[4]) for s in statuses] == [
        ("APPLY", count, "OK"), ("APPLY", 0, "OK"), ("ROLLBACK", count, "OK"), ("ROLLBACK", 0, "OK")]
    assert not any("NOT_APPLIED_OR_CHANGED" in line or "MISSING_OR_CHANGED" in line for line in lines)
    print(f"MySQL: {count} exact changes; fixed fields/non-targets preserved; repeat/rollback passed", flush=True)
    # The complete table was checked above. Use the affected rows plus protected
    # Vanilla and Wrath controls for the independent error-injection fixtures.
    fixture = fixture.replace("SELECT * FROM `item_template`;",
                              f"SELECT * FROM `item_template` WHERE `entry` IN ({id_list},22691,22496,37222);")
    # Test actual scripts under a client that deliberately continues after errors.
    # Only connection plumbing is reused; it is never logged or serialized.
    connector = inspect.getclosurevars(query).nonlocals
    def force(sql):
        command = list(connector["command"]) + ["--force"]
        completed = subprocess.run(command, input=sql, capture_output=True, text=True,
                                   encoding="utf-8", env=connector["env"], timeout=120)
        assert "Duplicate entry" in completed.stderr and "1062" in completed.stderr
        return completed.stdout
    first = ids[0]
    # Drift affects an unrelated preserved field: a stats-only guard would miss it.
    drift = f"UPDATE `item_template` SET `spellid_5` = `spellid_5` + 1 WHERE `entry` = {first};\n"
    output = force(fixture + drift + apply + f"SELECT 'AFTER_DRIFT'; {difference};\n")
    assert "ABORTED_BASELINE_MISMATCH" in output
    assert output.splitlines()[-1] == "1", "Partial application after drift"
    output = force(fixture + f"DELETE FROM `item_template` WHERE `entry` = {first};\n" + apply
                   + f"SELECT 'AFTER_MISSING'; {difference};\n")
    assert "ABORTED_BASELINE_MISMATCH" in output and output.splitlines()[-1] == "0"
    # Mixed before/after rows are supported: finish the remaining half exactly once.
    half = after[::2]
    partial = "\n".join("UPDATE `item_template` SET " + ",".join(f"`{c}`={r[c]}" for c in sql_package.STAT_COLUMNS)
                        + f" WHERE `entry`={r['entry']};" for r in half)
    output = query(fixture + partial + apply + verify)
    status = next(line.split("\t") for line in output.splitlines() if line.startswith("APPLY\t"))
    assert int(status[3]) == count - len(half) and status[4] == "OK"
    assert "NOT_APPLIED_OR_CHANGED" not in output
    # Rollback drift must also abort as a whole, even with a continue-on-error client.
    output = force(fixture + apply + drift + rollback + f"SELECT 'ROLLBACK_DRIFT'; {difference};\n")
    assert "ABORTED_BASELINE_MISMATCH" in output and output.splitlines()[-1] == str(count)
    print("MySQL: drift, missing-row, partial-state, and rollback-drift guards passed", flush=True)
    # A fresh connection sees only the persistent table. Confirm no production
    # row changed during preparation or any fixture test.
    fingerprints = json.loads((snapshot / "mysql_fingerprints.json").read_text(encoding="utf-8"))
    live = query(f"START TRANSACTION READ ONLY; SELECT `i`.`entry`, {row_hash} FROM `item_template` AS `i` "
                 f"WHERE `i`.`entry` IN ({id_list}); ROLLBACK;")
    assert all(fingerprints[e][0] == h for e, h in (line.split("\t") for line in live.splitlines()))
    assert len(live.splitlines()) == count
    save(snapshot, "mysql_validation.json", {
        "mysql_version": query("SELECT VERSION();").strip(), "changed_rows": count,
        "full_table_fixture": True, "apply_exact": True, "repeat_apply_noop": True,
        "all_non_stat_fields_preserved": True, "all_non_target_rows_preserved": True,
        "rollback_exact": True, "repeat_rollback_noop": True, "read_only_verification": True,
        "full_row_drift_aborts_batch": True, "missing_row_aborts_batch": True,
        "continue_on_error_client_cannot_partly_apply": True, "partial_before_after_state": True,
        "rollback_drift_aborts_batch": True, "persistent_rows_unchanged": True,
    })


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=pathlib.Path)
    cli.add_argument("helper", type=pathlib.Path)
    cli.add_argument("destination", type=pathlib.Path)
    cli.add_argument("--revision", type=int, default=int(time.time()))
    args = cli.parse_args()
    spec = importlib.util.spec_from_file_location("capture_helper", args.helper)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    query = module.connect()
    columns = prepare(args.snapshot, query)
    paths = sql_package.generate(args.snapshot, args.destination, args.revision)
    save(args.snapshot, "package_paths.json", [str(p.resolve()) for p in paths])
    print("Fingerprints verified against live baseline; SQL files generated", flush=True)
    test(args.snapshot, query, paths, columns)
