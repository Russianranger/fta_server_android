"""Verify the actual migration and prepared SQL in a disposable, isolated character schema."""

from pathlib import Path
import argparse
import json
import os
import re
import subprocess
import uuid


def prepared(source, name):
    expression = re.compile(
        r"PrepareStatement\(" + re.escape(name) + r",\s*((?:\"(?:\\.|[^\"\\])*\"\s*)+),\s*(CONNECTION_\w+)\)"
    )
    match = expression.search(source)
    if not match:
        raise RuntimeError("Prepared statement not found: " + name)
    strings = re.findall(r'\"(?:\\.|[^\"\\])*\"', match.group(1))
    return "".join(json.loads(value) for value in strings), match.group(2)


def bind(statement, *values):
    sql = statement
    for value in values:
        if not isinstance(value, int) or not 0 <= value <= 4294967295:
            raise ValueError("Only unsigned integer fixture parameters are supported")
        sql = sql.replace("?", str(value), 1)
    if "?" in sql:
        raise ValueError("Missing prepared statement parameter")
    return sql + ";"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--mysql", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    match = re.search(
        r'^CharacterDatabaseInfo\s*=\s*"([^"]+)"',
        args.config.read_text(encoding="utf-8-sig"), re.MULTILINE,
    )
    if not match:
        raise RuntimeError("CharacterDatabaseInfo is not configured")
    host, port, user, password, live_schema = match.group(1).split(";")
    environment = os.environ.copy()
    environment["MYSQL_PWD"] = password
    command = [
        str(args.mysql), "--host=" + host, "--port=" + port, "--user=" + user,
        "--batch", "--raw", "--skip-column-names", "--connect-timeout=5",
    ]

    def execute(sql, schema=None):
        options = command + (["--database=" + schema] if schema else [])
        result = subprocess.run(options, input=sql, env=environment, capture_output=True, text=True)
        if result.returncode:
            raise RuntimeError(result.stderr.strip())
        return result.stdout.strip()

    guid_definition = execute("SHOW COLUMNS FROM characters LIKE 'guid';", live_schema).split("\t")
    if len(guid_definition) < 2 or not re.fullmatch(r"int(?:\(\d+\))? unsigned", guid_definition[1]):
        raise RuntimeError("Live character guid type differs from the migration's unsigned int")
    source = (args.repo / "src/server/database/Database/Implementation/CharacterDatabase.cpp").read_text(
        encoding="utf-8"
    )
    select, select_connection = prepared(source, "CHAR_SEL_IPP_PENDING_PROGRESSION")
    insert, insert_connection = prepared(source, "CHAR_INS_IPP_PENDING_PROGRESSION")
    delete, delete_connection = prepared(source, "CHAR_DEL_IPP_PENDING_PROGRESSION")
    reward, _ = prepared(source, "CHAR_INS_CHAR_QUESTSTATUS_REWARDED")
    if (select_connection, insert_connection, delete_connection) != (
        "CONNECTION_SYNCH", "CONNECTION_SYNCH", "CONNECTION_BOTH"
    ):
        raise RuntimeError("Pending credit must support synchronous recording and transactional acknowledgement")
    migration = next(
        (args.repo / "data/sql/updates/pending_db_characters").glob("*_ip_pending_progression_zz_custom.sql")
    )
    migration_text = migration.read_text(encoding="utf-8")
    schema = "codex_ip_credit_test_" + uuid.uuid4().hex[:12]
    if not re.fullmatch(r"codex_ip_credit_test_[a-f0-9]{12}", schema) or schema == live_schema:
        raise RuntimeError("Unsafe test schema name")
    created = False
    checks = 0
    results = []

    def require(condition, label):
        nonlocal checks
        checks += 1
        if not condition:
            raise RuntimeError("SQL check failed: " + label)
        results.append(label)

    try:
        execute("CREATE DATABASE `" + schema + "`;")
        created = True
        execute("""
CREATE TABLE `characters` (`guid` int unsigned NOT NULL PRIMARY KEY) ENGINE=InnoDB;
CREATE TABLE `character_queststatus_rewarded` (
    `guid` int unsigned NOT NULL,
    `quest` int unsigned NOT NULL,
    `active` tinyint unsigned NOT NULL DEFAULT 1,
    PRIMARY KEY (`guid`, `quest`)
) ENGINE=InnoDB;
INSERT INTO `characters` (`guid`) VALUES (42), (43);
""" + migration_text + bind(insert, 42, 7), schema)
        execute(migration_text, schema)
        require(execute(bind(select, 42), schema) == "7", "migration rerun retains earned credit")
        execute(bind(insert, 42, 17) + bind(insert, 42, 9), schema)
        require(execute(bind(select, 42), schema) == "17", "upsert preserves highest pending stage")
        execute(bind(delete, 42, 9), schema)
        require(execute(bind(select, 42), schema) == "17", "lower quest cannot acknowledge a higher stage")
        transaction = bind(delete, 42, 17) + bind(reward, 42, 66017)
        execute("START TRANSACTION;" + transaction + "ROLLBACK;", schema)
        require(execute(bind(select, 42), schema) == "17", "rollback retains pending credit")
        require(execute("SELECT COUNT(*) FROM character_queststatus_rewarded;", schema) == "0",
            "rollback also removes the uncommitted hidden quest")
        execute("START TRANSACTION;" + transaction + "COMMIT;", schema)
        require(execute(bind(select, 42), schema) == "", "commit acknowledges credit")
        require(execute("SELECT quest FROM character_queststatus_rewarded WHERE guid = 42;", schema) == "66017",
            "acknowledgement and actual hidden-quest statement commit together")
        execute(bind(insert, 43, 9) + "DELETE FROM characters WHERE guid = 43;", schema)
        require(execute(bind(select, 43), schema) == "", "character deletion cascades pending credit")
    finally:
        if created:
            execute("DROP DATABASE `" + schema + "`;")
        environment.pop("MYSQL_PWD", None)
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    (output / "sql_verification.json").write_text(json.dumps({
        "checks": checks, "results": results, "test_schema_removed": True,
        "live_schema_changed": False, "migration": migration.name,
    }, indent=2) + "\n", encoding="utf-8")
    print(str(checks) + " actual prepared-SQL checks passed; disposable schema removed.")


if __name__ == "__main__":
    main()
