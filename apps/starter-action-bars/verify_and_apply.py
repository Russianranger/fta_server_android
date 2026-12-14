"""Validate starter actions on connection-local tables; optionally apply the reviewed migration."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import pymysql


TABLES = ("playercreateinfo", "playercreateinfo_action", "playercreateinfo_spell_custom")
REQUESTS = ((2, 35395, 0, 5), (2, 100108, 0, 6), (7, 100112, 0, 5), (None, 981316, 128, 8))


def snapshot(cursor):
    result = {}
    for table in TABLES:
        cursor.execute(f"SELECT * FROM `{table}`")
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def apply(cursor, statements):
    for statement in statements:
        cursor.execute(statement)


def validate(before, after, preferred=True):
    assert before["playercreateinfo"] == after["playercreateinfo"], "Supported creation data changed"
    actions = after["playercreateinfo_action"]
    for row in before["playercreateinfo_action"]:
        assert row in actions, f"Existing starter action changed: {row}"
    expected = 0
    for pair in after["playercreateinfo"]:
        for class_id, action, action_type, button in REQUESTS:
            if class_id is not None and pair["class"] != class_id:
                continue
            matches = [row for row in actions if row["race"] == pair["race"]
                       and row["class"] == pair["class"] and row["action"] == action
                       and row["type"] == action_type]
            assert len(matches) == 1, f"Missing or duplicate starter action: {pair['race'], pair['class'], action}"
            if preferred:
                assert matches[0]["button"] == button, "Preferred clear button was not used"
            assert 0 <= matches[0]["button"] < 144
            expected += 1
    def affected(row):
        return ((row["classmask"] == 2 and row["Spell"] in (35395, 100108))
                or (row["classmask"] == 64 and row["Spell"] == 100112))
    assert [row for row in before["playercreateinfo_spell_custom"] if not affected(row)] == [
        row for row in after["playercreateinfo_spell_custom"] if not affected(row)], "Unrelated grant changed"
    for spell, mask in ((35395, 2), (100108, 2), (100112, 64)):
        grants = [row for row in after["playercreateinfo_spell_custom"]
                  if row["Spell"] == spell and row["classmask"] == mask]
        assert len(grants) == 1 and grants[0]["racemask"] == 0, "All-race spell grant missing"
    return expected


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--migration", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--apply", action="store_true", help="Commit to the actual world DB after validation")
    args = parser.parse_args()
    sql = args.migration.read_text(encoding="utf-8")
    statements = [part.strip() for part in re.sub(r"(?m)^\s*--.*$", "", sql).split(";") if part.strip()]
    value = re.search(r'^WorldDatabaseInfo\s*=\s*"([^"]+)"',
                      args.config.read_text(encoding="utf-8-sig"), re.M)[1]
    host, port, user, password, database = value.split(";")
    connection = pymysql.connect(host=host, port=int(port), user=user, password=password,
                                 database=database, autocommit=False, cursorclass=pymysql.cursors.DictCursor)
    report = {"migration_sha256": hashlib.sha256(args.migration.read_bytes()).hexdigest()}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with connection, connection.cursor() as cursor:
        before = snapshot(cursor)
        definitions = {}
        for table in TABLES:
            cursor.execute(f"SHOW CREATE TABLE `{table}`")
            definitions[table] = cursor.fetchone()["Create Table"]
        for table in TABLES:
            cursor.execute(definitions[table].replace("CREATE TABLE", "CREATE TEMPORARY TABLE", 1))

        def restore():
            for table in TABLES:
                cursor.execute(f"DELETE FROM `{table}`")  # These names are now connection-local shadows.
                rows = before[table]
                if rows:
                    columns = ",".join(f"`{column}`" for column in rows[0])
                    values = ",".join(["%s"] * len(rows[0]))
                    cursor.executemany(f"INSERT INTO `{table}` ({columns}) VALUES ({values})",
                                       [tuple(row.values()) for row in rows])

        restore()
        apply(cursor, statements)
        after = snapshot(cursor)
        report["requested_buttons"] = validate(before, after)
        apply(cursor, statements)
        assert snapshot(cursor) == after, "Migration is not idempotent"
        report.update(temporary_table_tests=True, idempotent=True, existing_actions_preserved=True,
                      supported_pairs=len(before["playercreateinfo"]))

        # Exercise occupied preferred slots, an existing off-slot Crusader Strike, and a full main bar.
        restore()
        extras = [(1, 2, 5, 635, 0), (1, 2, 6, 21084, 0), (1, 2, 7, 35395, 0),
                  (1, 7, 5, 331, 0), (1, 7, 8, 6603, 0)]
        occupied = {row["button"] for row in before["playercreateinfo_action"]
                    if row["race"] == 1 and row["class"] == 6}
        extras.extend((1, 6, button, 6603, 0) for button in range(12) if button not in occupied)
        cursor.executemany("INSERT INTO playercreateinfo_action (race,class,button,action,type) "
                           "VALUES (%s,%s,%s,%s,%s)", extras)
        collision_before = snapshot(cursor)
        apply(cursor, statements)
        collision_after = snapshot(cursor)
        validate(collision_before, collision_after, preferred=False)
        apply(cursor, statements)
        assert snapshot(cursor) == collision_after
        for row in collision_after["playercreateinfo_action"]:
            if row["race"] == 1 and row["class"] == 6 and row["action"] == 981316:
                assert row["button"] >= 12, "A full main bar was overwritten"
        report.update(occupied_slot_fallback=True, existing_requested_button_retained=True,
                      full_main_bar_preserved=True, unrelated_creation_spells_preserved=True)

        for table in TABLES:
            cursor.execute(f"DROP TEMPORARY TABLE `{table}`")
        assert snapshot(cursor) == before, "Live tables changed during temporary-table validation"
        connection.rollback()
        report["live_applied"] = False
        if args.apply:
            connection.begin()
            assert snapshot(cursor) == before, "Live creation data changed since preflight"
            apply(cursor, statements)
            live_after = snapshot(cursor)
            validate(before, live_after)
            apply(cursor, statements)
            assert snapshot(cursor) == live_after
            connection.commit()
            assert snapshot(cursor) == live_after, "Committed readback diverged"
            report.update(live_applied=True, added_buttons=len(live_after["playercreateinfo_action"])
                          - len(before["playercreateinfo_action"]))
            (args.report.parent / "database-after.json").write_text(
                json.dumps(live_after, indent=2, default=str) + "\n", encoding="utf-8")
        report.update(passed=True, gameplay_verified=False, server_creation_cache_restart_required=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
