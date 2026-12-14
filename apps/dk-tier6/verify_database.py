"""Execute the actual migration on connection-local shadow tables; never modify live data."""
from pathlib import Path
from copy import deepcopy
import hashlib
import json
import math
import re
import sys

sys.path.insert(0, r"D:\Codex_Workspace\DeploymentArtifacts\Beginner_Glider_20261009\Dependencies")
import pymysql

ROOT = Path(r"G:\WoW Stuff\Tools-master\DK_Tier6_Gravebound_20261009")
MIGRATION = Path(__file__).resolve().parents[2] / "data/sql/updates/pending_db_world/rev_20261009080000_dk_tier6_gravebound_zz_custom.sql"
TOKENS = (31096, 31102, 31090, 31093, 31099, 34852, 34855, 34858)
SELECTORS = {
    "item_template": "entry BETWEEN 931400 AND 931423 OR entry IN ("+",".join(map(str, TOKENS))+",30974)",
    "npc_vendor": "item BETWEEN 931400 AND 931423 OR entry IN (37527,931490)",
    "creature_template": "entry IN (37527,931490)",
    "creature_template_model": "CreatureID IN (37527,931490)",
    "creature": "guid=931490 OR id IN (37527,931490)",
    "mod_dress_npc_outfit": "entry IN (68028,931490)",
    "item_set_names": "entry BETWEEN 931400 AND 931423 OR entry=30974",
    "spell_script_names": "ABS(spell_id) BETWEEN 970350 AND 970366 OR spell_id=970320",
    "spell_proc": "ABS(SpellId) BETWEEN 970350 AND 970366 OR SpellId=970320",
    "spell_bonus_data": "entry BETWEEN 970350 AND 970366 OR entry=970327",
    "spell_dbc": "Id BETWEEN 970350 AND 970366 OR Id=600700",
}


def connect():
    text = Path(r"F:\Desktop\Dinklepack\configs\worldserver.conf").read_text(encoding="utf-8-sig")
    host, port, user, password, database = re.search(r'^WorldDatabaseInfo\s*=\s*"([^"]+)"', text, re.M)[1].split(";")
    return pymysql.connect(host=host, port=int(port), user=user, password=password, database=database,
                           autocommit=False, cursorclass=pymysql.cursors.DictCursor)


def snapshot(cursor, limited=False):
    result = {}
    for table, where in SELECTORS.items():
        cursor.execute(f"SHOW COLUMNS FROM `{table}`")
        columns = [f"CAST(`{r['Field']}` AS DOUBLE) AS `{r['Field']}`" if r["Type"].startswith("float")
                   else f"`{r['Field']}`" for r in cursor.fetchall()]
        # MySQL's FLOAT text display rounds to six significant digits; compare the stored value instead.
        cursor.execute(f"SELECT {','.join(columns)} FROM `{table}`"+(" WHERE "+where if limited else ""))
        result[table] = sorted(cursor.fetchall(), key=repr)
    return result


def insert(cursor, table, rows):
    if not rows:
        return
    columns = list(rows[0])
    cursor.executemany(f"INSERT INTO `{table}` ("+",".join("`"+c+"`" for c in columns)+") VALUES ("+
                       ",".join("%s" for _ in columns)+")", [[r[c] for c in columns] for r in rows])


def main():
    payload = json.loads((ROOT / "Database/Payload.json").read_text())
    plan = json.loads((ROOT / "Database/Item_Plan.json").read_text())
    vendor_plan = json.loads((ROOT / "Database/Vendor_Plan.json").read_text())
    overflow = {r["item"] for r in vendor_plan["overflow"]}
    sql = MIGRATION.read_text(encoding="utf-8")
    statements = [s.strip() for s in re.sub(r"(?m)^\s*--.*$", "", sql).split(";") if s.strip()]
    report = dict(migration_sha256=hashlib.sha256(MIGRATION.read_bytes()).hexdigest(), live_applied=False)
    with connect() as connection, connection.cursor() as cursor:
        live_before = snapshot(cursor, True)
        definitions = {}
        for table in SELECTORS:
            cursor.execute(f"SHOW CREATE TABLE `{table}`")
            definitions[table] = cursor.fetchone()["Create Table"]
        for table, ddl in definitions.items():
            cursor.execute(ddl.replace("CREATE TABLE", "CREATE TEMPORARY TABLE", 1))

        def restore():
            for table in SELECTORS:
                cursor.execute(f"DELETE FROM `{table}`")
                insert(cursor, table, live_before[table])
            connection.commit()

        def apply():
            for statement in statements:
                cursor.execute(statement)

        restore()
        apply()
        first = snapshot(cursor)
        for table, expected in payload.items():
            for row in expected:
                # SQL converts the source XML numeric strings to typed values.
                assert any(all(str(actual[k]) == str(v) or isinstance(actual[k], (int, float)) and
                    isinstance(v, (int, float, str)) and math.isclose(float(actual[k]), float(v), rel_tol=1e-6, abs_tol=1e-6)
                    for k, v in row.items()) for actual in first[table]), (table, row)
        for token in TOKENS:
            before = next(r for r in live_before["item_template"] if r["entry"] == token)
            after = next(r for r in first["item_template"] if r["entry"] == token)
            expected = dict(before, AllowableClass=before["AllowableClass"] | 32)
            assert after == expected
        for table, rows in live_before.items():
            for row in rows:
                if table == "item_template" and row["entry"] in TOKENS:
                    continue
                if table == "npc_vendor" and row["entry"] == 37527 and row["item"] in overflow:
                    assert row not in first[table] and dict(row, entry=931490) in first[table]
                    continue
                assert row in first[table], ("Unrelated row changed", table, row)
        assert len([r for r in first["npc_vendor"] if r["entry"] == 37527]) == 150
        assert len([r for r in first["npc_vendor"] if r["entry"] == 931490]) == 38
        outfit = next(r for r in first["mod_dress_npc_outfit"] if r["entry"] == 931490)
        assert (outfit["race"], outfit["gender"], outfit["head"]) == (26, 1, 0)
        apply()
        assert snapshot(cursor) == first, "Migration is not idempotent"
        report.update(idempotent=True, unrelated_shadow_rows_preserved=True, tokens_preserve_existing_classes=True,
                      rows={table: len(rows) for table, rows in payload.items()})

        collisions = []
        for table, column, value in (("item_template", "name", "Foreign item"),
                ("npc_vendor", "entry", 9999999), ("item_set_names", "name", "Foreign set"),
                ("spell_script_names", "ScriptName", "foreign_spell_script"),
                ("spell_proc", "Chance", 73), ("spell_bonus_data", "direct_bonus", 1),
                ("creature_template", "name", "Foreign creature"),
                ("creature_template_model", "CreatureDisplayID", 19707),
                ("creature", "position_x", 1), ("mod_dress_npc_outfit", "gender", 0)):
            restore()
            row = dict(payload[table][0])
            row[column] = value
            insert(cursor, table, [row])
            connection.commit()
            before = snapshot(cursor)
            try:
                apply()
            except pymysql.err.IntegrityError as error:
                assert error.args[0] == 1062
                connection.rollback()
            else:
                raise AssertionError("Failed to reject collision: "+table)
            assert snapshot(cursor) == before, ("Collision modified data", table)
            collisions.append(table)
        restore()
        cursor.execute("INSERT INTO spell_dbc (Id) VALUES (970350)")
        connection.commit()
        before = snapshot(cursor)
        try:
            apply()
        except pymysql.err.IntegrityError as error:
            assert error.args[0] == 1062
            connection.rollback()
        else:
            raise AssertionError("spell_dbc collision accepted")
        assert snapshot(cursor) == before
        collisions.append("spell_dbc")
        restore()
        cursor.execute("UPDATE item_template SET AllowableClass=32 WHERE entry=31096")
        connection.commit()
        before = snapshot(cursor)
        try:
            apply()
        except pymysql.err.IntegrityError as error:
            assert error.args[0] == 1062
            connection.rollback()
        else:
            raise AssertionError("Changed token eligibility accepted")
        assert snapshot(cursor) == before
        collisions.append("token_eligibility")
        restore()
        cursor.execute("UPDATE npc_vendor SET ExtendedCost=0 WHERE entry=37527 AND item=34562")
        connection.commit()
        before = snapshot(cursor)
        try:
            apply()
        except pymysql.err.IntegrityError as error:
            assert error.args[0] == 1062
            connection.rollback()
        else:
            raise AssertionError("Modified overflow cost accepted")
        assert snapshot(cursor) == before
        collisions.append("overflow_offer_changed")
        report["collision_tests"] = collisions
        report.update(halduron_stock=150, veyra_stock=38, moved_exact_offers=14,
                      eredar_female_warrior_t6_no_helmet=True)
        for table in SELECTORS:
            cursor.execute(f"DROP TEMPORARY TABLE `{table}`")
        connection.commit()
        assert snapshot(cursor, True) == live_before
        report["live_targeted_rows_unchanged"] = True
    for theme in ("Blood", "Frost", "Unholy"):
        pieces = [p for p in plan if p["theme"] == theme]
        assert len(pieces) == 8 and len({p["slot"] for p in pieces}) == 8
        assert [int(p["item"]["ItemLevel"]) for p in pieces] == [146]*5+[154]*3
        assert all(int(p["item"]["AllowableClass"]) == 32 for p in pieces)
        for piece in pieces:
            assert all(int(k) not in (5, 6, 15, 48) for k in piece["stats"])
    report["passed"] = True
    (ROOT / "Database/Validation_Proof.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
