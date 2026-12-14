#!/usr/bin/env python3
"""Render atomic, guarded apply/rollback SQL from verified MySQL fingerprints."""

import argparse
import json
import pathlib


STAT_COLUMNS = [f"stat_{kind}{i}" for i in range(1, 11) for kind in ("type", "value")]


def fingerprint(columns, alias="i", replacements=None):
    replacements = replacements or {}
    fields = [replacements.get(c, f"`{alias}`.`{c}`") for c in columns]
    return "SHA2(JSON_ARRAY(" + ", ".join(fields) + "), 256)"


def wrap_sql(text, width=116):
    """Wrap long generated expressions at commas without splitting literals."""
    output = []
    for line in text.splitlines():
        while len(line) > width and ", " in line[:width]:
            point = line.rfind(", ", 0, width)
            output.append(line[:point + 1])
            line = "    " + line[point + 2:]
        output.append(line)
    return "\n".join(output) + "\n"


def render(rows, hashes, columns, reverse=False):
    action = "ROLLBACK" if reverse else "APPLY"
    stage = "_tbc_progression_values"
    gate = "_tbc_progression_guard"
    count = len(rows)
    lines = [
        f"-- TBC equipment progression: {action}; {count} explicit item IDs.",
        "-- Only raw stat slots change. Item effects, damage, armor, sockets and item levels are preserved.",
        "-- Full-row fingerprints accept only the frozen before state or this package's after state.",
        "-- Any missing/drifted item aborts the WHOLE batch. Do not bypass the duplicate-key guard error.",
        "-- Safe to re-run. Run against the world database; back up item_template first.",
        "-- Rollback preserves this snapshot, including the already-applied TBC plate cleanup.",
        "-- Included outlier IDs: 31062, 31432, 31488, 31521, 31540, 34542, 37739, 37740.",
        "-- 31062 Torn-heart Axe of Battle: 17 general crit + 17 general hit.",
        "-- 31432 Explorer's Boots / 31488 Boots of the Ancient-Killer: 10 / 13 general crit.",
        "-- 31521 Expedition Defender's Shoulders / 31540 Fairweather's Wristguards: 11 / 21 general crit.",
        "-- 34542 Skyshatter Cord: 50 spell power once; no duplicated damage/healing contribution.",
        "-- 37739/37740 Gladiator haste weapons: intentional 30 general haste + 242 spell power rebalance.",
        "-- Those are APPLY targets. This ROLLBACK script, when used, restores the original frozen rows."
        if reverse else "-- The six duplicate-stat fixes match the pinned stock 3.3.5a database.",
        f"DROP TEMPORARY TABLE IF EXISTS `{stage}`;",
        f"CREATE TEMPORARY TABLE `{stage}` (",
        "    `entry` INT UNSIGNED NOT NULL PRIMARY KEY,",
        "    `before_hash` CHAR(64) CHARACTER SET `ascii` COLLATE `ascii_bin` NOT NULL,",
        "    `after_hash` CHAR(64) CHARACTER SET `ascii` COLLATE `ascii_bin` NOT NULL,",
    ]
    lines.extend(f"    `{c}` INT NOT NULL" + ("," if c != STAT_COLUMNS[-1] else "") for c in STAT_COLUMNS)
    lines.extend([
        ") ENGINE=InnoDB;",
        f"DELETE FROM `{stage}`;",
        f"INSERT INTO `{stage}` (`entry`, `before_hash`, `after_hash`, "
        + ", ".join(f"`{c}`" for c in STAT_COLUMNS) + ") VALUES",
    ])
    for index, row in enumerate(rows):
        ident = row["entry"]
        before_hash, after_hash = hashes[str(ident)]
        if reverse:
            before_hash, after_hash = after_hash, before_hash
        values = [str(ident), f"'{before_hash}'", f"'{after_hash}'"]
        values.extend(str(row[c]) for c in STAT_COLUMNS)
        lines.append("(" + ", ".join(values) + (");" if index == count - 1 else "),"))
    row_hash = fingerprint(columns)
    lines.extend([
        f"DROP TEMPORARY TABLE IF EXISTS `{gate}`;",
        f"CREATE TEMPORARY TABLE `{gate}` (",
        "    `baseline_mismatch_aborts_batch` TINYINT NOT NULL PRIMARY KEY",
        ") ENGINE=InnoDB;",
        f"DELETE FROM `{gate}`;",
        f"INSERT INTO `{gate}` VALUES (1);",
        "START TRANSACTION;",
        "SET @tbc_valid = 0, @tbc_needed = 0, @tbc_allowed = 0;",
        f"SELECT COUNT(*), COALESCE(SUM({row_hash} = `s`.`before_hash`), 0)",
        "INTO @tbc_valid, @tbc_needed",
        f"FROM `item_template` AS `i` INNER JOIN `{stage}` AS `s` ON `i`.`entry` = `s`.`entry`",
        f"WHERE {row_hash} IN (`s`.`before_hash`, `s`.`after_hash`) FOR UPDATE;",
        f"SET @tbc_allowed = (@tbc_valid = {count});",
        "-- List drifted or missing IDs before the deliberate guard error.",
        "SELECT `s`.`entry`, `i`.`name`, 'MISSING_OR_CHANGED_BASELINE' AS `problem`",
        f"FROM `{stage}` AS `s` LEFT JOIN `item_template` AS `i` ON `i`.`entry` = `s`.`entry`",
        f"WHERE `i`.`entry` IS NULL OR {row_hash} NOT IN (`s`.`before_hash`, `s`.`after_hash`);",
        f"DELETE FROM `{gate}` WHERE `baseline_mismatch_aborts_batch` <> 1;",
        f"INSERT INTO `{gate}` SELECT 1 WHERE @tbc_allowed = 0;",
        "-- The UPDATE is also gated, so clients that continue after errors cannot partly apply this batch.",
        f"UPDATE `item_template` AS `i` INNER JOIN `{stage}` AS `s` ON `i`.`entry` = `s`.`entry`",
        "SET " + ", ".join(f"`i`.`{c}` = `s`.`{c}`" for c in STAT_COLUMNS),
        f"WHERE @tbc_allowed = 1 AND {row_hash} = `s`.`before_hash`;",
        "SET @tbc_changed = ROW_COUNT();",
        "COMMIT;",
        f"SELECT '{action}' AS `operation`, {count} AS `expected_items`, @tbc_needed AS `needed`,",
        "    @tbc_changed AS `changed`,",
        "    IF(@tbc_allowed = 0, 'ABORTED_BASELINE_MISMATCH',",
        "        IF(@tbc_changed = @tbc_needed, 'OK', 'ERROR_VERIFY_ROWS')) AS `result`;",
        f"DROP TEMPORARY TABLE `{stage}`;",
        f"DROP TEMPORARY TABLE `{gate}`;",
    ])
    return wrap_sql("\n".join(lines))


def verification(hashes, columns):
    values = []
    for ident, (_, after) in hashes.items():
        values.append(f"SELECT {ident} AS `entry`, '{after}' AS `expected_hash`")
    query = "WITH `expected` AS (\n" + "\nUNION ALL\n".join(values) + ")\n"
    query += ("SELECT `e`.`entry`, `i`.`name`, "
              "IF(`i`.`entry` IS NULL, 'MISSING', 'NOT_APPLIED_OR_CHANGED') AS `problem`\n")
    query += "FROM `expected` AS `e` LEFT JOIN `item_template` AS `i` ON `e`.`entry` = `i`.`entry`\n"
    query += f"WHERE `i`.`entry` IS NULL OR {fingerprint(columns)} <> `e`.`expected_hash`;\n"
    return wrap_sql("-- Read-only verification: zero rows means every expected item matches.\n" + query)


def generate(snapshot, destination, revision):
    rows = json.loads((snapshot / "after_items.json").read_text(encoding="utf-8"))
    before = json.loads((snapshot / "before_items.json").read_text(encoding="utf-8"))
    hashes = json.loads((snapshot / "mysql_fingerprints.json").read_text(encoding="utf-8"))
    columns = json.loads((snapshot / "mysql_columns.json").read_text(encoding="utf-8"))
    destination.mkdir(parents=True, exist_ok=True)
    stem = f"rev_{revision}_tbc_equipment_progression_zz_custom"
    apply_path = destination / f"{stem}.sql"
    apply_path.write_text(render(rows, hashes, columns), encoding="utf-8", newline="\n")
    rollback = destination / "manual_rollback"
    rollback.mkdir(exist_ok=True)
    rollback_path = rollback / f"rollback_{revision}_tbc_equipment_progression_zz_custom.sql.disabled"
    rollback_path.write_text(render(before, hashes, columns, True), encoding="utf-8", newline="\n")
    verify_path = rollback / f"verify_{revision}_tbc_equipment_progression_zz_custom.sql.disabled"
    verify_path.write_text(verification(hashes, columns), encoding="utf-8", newline="\n")
    return apply_path, rollback_path, verify_path


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("snapshot", type=pathlib.Path)
    cli.add_argument("destination", type=pathlib.Path)
    cli.add_argument("revision", type=int)
    args = cli.parse_args()
    for path in generate(args.snapshot, args.destination, args.revision):
        print(path)
