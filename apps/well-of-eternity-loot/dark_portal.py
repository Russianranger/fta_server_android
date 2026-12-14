"""Repair the level-60 roster and publish independent MCR settings and native banner interaction."""

from pathlib import Path
import re
import sys
from woe_loot import ROOT, REPO, common

SQL = REPO / "data/sql/updates/pending_db_world/rev_20261011020000_dark_portal_vanguard_repair_zz_custom.sql"
SLOTS = (0, 1, 3, 4, 6, 8, 10, 11, 12, 13, 14, 16)
ADDED = (1, 4, 11, 13)
CAST = 901402
CPP = Path("src/server/scripts/Custom/dark_portal_siege.cpp")
CONFIG = Path("src/server/apps/worldserver/worldserver.conf.dist")
WHERE = {
    "creature_template": "`entry` BETWEEN 68100 AND 68138 OR `entry`=68038",
    "creature": "`guid` IN (9200101,9200104,9200111,9200113)",
    "spell_script_names": "`spell_id`=901402",
    "item_template": "`entry` IN (564200,564201,901107,902143)",
    "reference_loot_template": "`Entry` IN (36137,36138) AND `Item` IN (564200,564201)",
}


def sources():
    return [CPP, CONFIG, SQL.relative_to(REPO), Path("apps/dark-portal-60/author.py"),
            Path("apps/dark-portal-60/verify.py"), Path("apps/dark-portal-60/README.md")]


def commands():
    text = re.sub(r"(?m)^\s*--.*$", "", SQL.read_text())
    return [x.strip() for x in text.split(";") if x.strip()]


def snapshot(cur, prefix=""):
    result = {}
    for table, where in WHERE.items():
        cur.execute(f"SELECT * FROM `{prefix}{table}` WHERE {where}")
        result[table] = sorted(cur.fetchall(), key=repr)
    return result


def prepare():
    sys.path.insert(0, str(REPO / "apps/dark-portal-60"))
    util = common.module("dp_repair_sql_util", REPO / "apps/dark-portal-60/package.py")
    audit = common.load(ROOT / "DarkPortal/Audit.json")
    templates = [r for r in audit["templates"] if 68100 <= r["entry"] <= 68138]
    assert len(templates) == 38 and sum(1 << i for i in SLOTS) == 0x17D5B
    lines = ["-- Level-60 NPC health rises exactly once by 20%, including defenders and camp NPCs.",
             "-- Absolute values make retries idempotent. The separate Vanguard MCR profile stays neutral."]
    for r in templates:
        lines.append(f"UPDATE `creature_template` SET `HealthModifier` = {r['HealthModifier'] * 1.2:.8f} "
                     f"WHERE `entry` = {r['entry']};")
    lines += ["\n-- Living combat soldiers must not inherit client corpse/feign-death flags.",
              "UPDATE `creature_template` SET `dynamicflags` = `dynamicflags` & ~0x20,",
              "`unit_flags2` = `unit_flags2` & ~0x1",
              "WHERE `entry` BETWEEN 68106 AND 68117 OR `entry` IN (68129,68130);",
              "\n-- Four additional garrison posts plus the two restored stair slots yield eighteen defenders."]
    spawns = []
    for slot in ADDED:
        source = next(r for r in audit["creatures"] if r["guid"] == 9100100 + slot)
        row = dict(source, guid=9200100 + slot, id=source["id"] + 100, map=902, curhealth=0, curmana=0)
        row["Comment"] = "Dark Portal Vanguard - additional coalition defender"
        spawns.append(row)
        lines += [f"DELETE FROM `creature` WHERE `guid` = {row['guid']};",
                  "INSERT INTO `creature` (\n" + util.wrap([f"`{k}`" for k in row]) + "\n) VALUES (\n" +
                  util.wrap([util.literal(v) for v in row.values()]) + "\n);"]
    lines += ["\n-- Keep the established gossip handler; Interact supplies the native cog cursor.",
              "UPDATE `creature_template` SET `IconName` = 'Interact' WHERE `entry` IN (68038,68138);",
              "DELETE FROM `spell_script_names` WHERE `spell_id` = 901402;",
              "INSERT INTO `spell_script_names` (`spell_id`, `ScriptName`)",
              "VALUES (901402, 'spell_dark_portal_tear_down_banner');"]
    if (ROOT / "Extra_Items.json").exists():
        lines.append("\n-- Named weapon choices: two new Illidan swords and reskinned Dark Portal healing hammers.")
        for extra in common.load(ROOT / "Extra_Items.json"):
            row = extra["item"]
            if row["entry"] in (901107, 902143):
                lines += [f"UPDATE `item_template` SET `name` = {util.literal(row['name'])}, "
                          f"`displayid` = {row['displayid']} WHERE `entry` = {row['entry']};"]
            else:
                lines += [f"DELETE FROM `item_template` WHERE `entry` = {row['entry']};",
                          "INSERT INTO `item_template` (\n" + util.wrap([f"`{k}`" for k in row]) + "\n) VALUES (\n" +
                          util.wrap([util.literal(v) for v in row.values()]) + "\n);"]
        for pool, identity in ((36137, 564200), (36138, 564201)):
            name = next(r["item"]["name"] for r in common.load(ROOT / "Extra_Items.json")
                        if r["item"]["entry"] == identity)
            lines += [f"DELETE FROM `reference_loot_template` WHERE `Entry` = {pool} AND `Item` = {identity};",
                      "INSERT INTO `reference_loot_template` (`Entry`, `Item`, `Reference`, `Chance`, "
                      "`QuestRequired`, `LootMode`, `GroupId`, `MinCount`, `MaxCount`, `Comment`)",
                      f"VALUES ({pool}, {identity}, 0, 0, 0, 1, 1, 1, 1, {util.literal(name)});"]
    SQL.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    dbcroot = common.SERVERS["dinklepack"] / "Data/dbc"
    spells = common.DBC("Spell", (dbcroot / "Spell.dbc").read_bytes())
    assert CAST not in spells.rows
    with common.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT Id FROM spell_dbc WHERE Id=%s", (CAST,))
        assert not cur.fetchall(), "Custom spell allocation collides with an existing override"
    casts = common.DBC("SpellCastTimes", (dbcroot / "SpellCastTimes.dbc").read_bytes())
    casttime = next(r["ID"] for r in casts.rows.values() if r["Base"] == 3000 and not r["PerLevel"])
    spell = dict(spells.rows[21651], ID=CAST, CastingTimeIndex=casttime, Targets=2,
                 AttributesExC=0, AttributesExF=8)
    spell.update({"Effect[0]": 3, "EffectBasePoints[0]": 0, "EffectDieSides[0]": 0,
                  "EffectMiscValue[0]": 0, "ImplicitTargetA[0]": 25,
                  "Name_Lang[0]": "Tear Down Banner", "Description_Lang[0]": "Tear down the Legion's command banner."})
    ui = common.DBC("WorldStateUI", (dbcroot / "WorldStateUI.dbc").read_bytes())
    row = dict(ui.rows[9022], **{"Tooltip_Lang[0]": "Protect the eighteen coalition defenders."})
    common.save(ROOT / "DarkPortal/DBC.json", {"Spell": [spell], "WorldStateUI": [row]})
    displays = common.DBC("ItemDisplayInfo", (dbcroot / "ItemDisplayInfo.dbc").read_bytes())
    common.save(ROOT / "DarkPortal/DBC_Before.json", {"WorldStateUI": {"9022": ui.rows[9022]},
                "ItemDisplayInfo": {str(i): displays.rows[i] for i in (901107, 902143)}})
    common.save(ROOT / "DarkPortal/Tuning.json", dict(
        spawns=spawns, garrison_slots=SLOTS, stair_count=6, defenders=18, health=[
            dict(entry=r["entry"], old=r["HealthModifier"], new=r["HealthModifier"] * 1.2) for r in templates],
        banner_cast_ms=3000, banner_spell=CAST, spell_dbc_added=False))


def config_text(raw):
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    additions = []
    for rank in ("Normal", "Elite", "RareElite", "WorldBoss", "Rare"):
        for kind in ("HP", "Damage", "SpellDamage"):
            key = f"Rate.Creature.Map.DarkPortalVanguard.{rank}.{kind}"
            matches = re.findall(r"(?m)^" + re.escape(key) + r"\s*=\s*([^\n#]+)", text)
            assert len(matches) <= 1
            if matches:
                assert float(matches[0].strip()) == 1.0, (key, "Unexpected administrator rate")
            else:
                additions.append(key + " = 1.0")
    if additions:
        text += ("\n# DARK PORTAL VANGUARD - level 60, ten players, map 902\n"
                 "# Independent of BattleForTheDarkPortal (level 70, twenty-five players, map 901).\n"
                 "# The 20% health increase is in the level-60 templates, including coalition defenders.\n"
                 "# These neutral rates prevent double scaling; friendly NPCs retain the MCR exclusion.\n" +
                 "\n".join(additions) + "\n")
    return text.replace("\n", "\r\n" if b"\r\n" in raw else "\n").encode("utf-8")


def validate_sql():
    with common.connect() as conn, conn.cursor() as cur:
        before = snapshot(cur)
        schema = {}
        keys = {}
        for table in WHERE:
            cur.execute(f"SHOW COLUMNS FROM `{table}`")
            schema[table] = [r["Field"] for r in cur.fetchall()]
            cur.execute(f'SHOW KEYS FROM `{table}` WHERE Key_name="PRIMARY"')
            keys[table] = [r["Column_name"] for r in sorted(cur.fetchall(), key=lambda r: r["Seq_in_index"])]
            cur.execute(f"SHOW CREATE TABLE `{table}`")
            create = cur.fetchone()["Create Table"]
            create = create.replace(f"CREATE TABLE `{table}`", f"CREATE TEMPORARY TABLE `_dpr_{table}`", 1)
            create = re.sub(r"(?m)^\s*FULLTEXT KEY[^\n]*\n", "", create)
            create = re.sub(r",\n\)", r"\n)", create)
            cur.execute(create)
            cur.execute(f"INSERT INTO `_dpr_{table}` SELECT * FROM `{table}`")
        previous = None
        for _ in range(2):
            for command in commands():
                for table in WHERE:
                    command = command.replace(f"`{table}`", f"`_dpr_{table}`")
                cur.execute(command)
            result = snapshot(cur, "_dpr_")
            if previous is not None:
                assert result == previous
            previous = result
            for table, where in WHERE.items():
                join = " AND ".join(f"a.`{k}` <=> b.`{k}`" for k in (keys[table] or schema[table]))
                equals = " AND ".join(f"(a.`{k}` <=> b.`{k}`)" for k in schema[table])
                outer = re.sub(r"`([^`]+)`", r"a.`\1`", where)
                cur.execute(f"SELECT COUNT(*) n FROM `{table}` a LEFT JOIN `_dpr_{table}` b ON {join} "
                            f"WHERE NOT ({outer}) AND NOT ({equals})")
                assert cur.fetchone()["n"] == 0, (table, "Unrelated changes")
                cur.execute(f"SELECT COUNT(*) n FROM `{table}` WHERE NOT ({where})")
                count = cur.fetchone()["n"]
                cur.execute(f"SELECT COUNT(*) n FROM `_dpr_{table}` WHERE NOT ({where})")
                assert cur.fetchone()["n"] == count
        old = {r["entry"]: r for r in before["creature_template"]}
        for r in result["creature_template"]:
            if r["entry"] != 68038:
                assert abs(r["HealthModifier"] / old[r["entry"]]["HealthModifier"] - 1.2) < 0.00002
            assert r["DamageModifier"] == old[r["entry"]]["DamageModifier"]
        assert len(result["creature"]) == 4
        expected_items = {r["item"]["entry"]: r["item"] for r in common.load(ROOT / "Extra_Items.json")}
        for row in result["item_template"]:
            expected = expected_items[row["entry"]]
            assert all(row[k] == v or isinstance(v, float) and abs(row[k] - v) < 0.0001
                       for k, v in expected.items()), row["entry"]
        assert {(r["Entry"], r["Item"]) for r in result["reference_loot_template"]} == {
            (36137, 564200), (36138, 564201)}
    common.save(ROOT / "DarkPortal/Before_SQL.json", before)
    common.save(ROOT / "DarkPortal/Expected_SQL.json", result)
    common.save(ROOT / "Verification/DarkPortal_SQL.json", dict(passed=True, isolated_runs=2,
                all_unrelated_rows_preserved=True, health_multiplier=1.2, defender_count=18))
    print("Dark Portal SQL: isolated idempotency, 20% health and unchanged 25-player data passed")


if __name__ == "__main__":
    prepare()
    validate_sql()
