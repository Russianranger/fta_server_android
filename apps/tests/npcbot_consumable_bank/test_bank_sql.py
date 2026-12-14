"""Exercise the production prepared SQL and migration in a disposable MySQL schema, never live rows."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--config', type=Path, required=True)
parser.add_argument('--mysql', type=Path, required=True)
options = parser.parse_args()
root = Path(__file__).resolve().parents[3]
config = options.config.read_text()
host, port, user, password, live = re.search(r'^CharacterDatabaseInfo\s*=\s*"([^"]+)"', config, re.M)[1].split(';')
env = dict(os.environ, MYSQL_PWD=password)
schema = f'codex_bank_test_20260928_{os.getpid()}'
assert re.fullmatch(r'codex_bank_test_20260928_\d+', schema)
args = [str(options.mysql), f'--host={host}', f'--port={port}',
        f'--user={user}', '--batch', '--skip-column-names']
source = (root / 'src/server/database/Database/Implementation/CharacterDatabase.cpp').read_text()
def stmt(name, *values):
    expression = re.search(r'PrepareStatement\(' + name + r',\s*((?:"[^"]*"\s*)+),\s*CONNECTION_', source)[1]
    sql = ''.join(re.findall(r'"([^"]*)"', expression))
    assert sql.count('?') == len(values)
    for value in values:
        literal = str(value) if isinstance(value, int) else "'" + value.replace("'", "''") + "'"
        sql = sql.replace('?', literal, 1)
    return sql + ';'
def run(sql, *, database=schema, success=True):
    result = subprocess.run(args + ([database] if database else []), input=sql, text=True,
                            capture_output=True, env=env)
    assert (result.returncode == 0) == success, result.stderr
    return result.stdout.strip()
def snapshot():
    return run('SELECT guid,count FROM item_instance ORDER BY guid; SELECT item_count FROM '
               'mod_npcbot_paperdoll_consumable ORDER BY id;')
created = False
checks = []
try:
    run(f'CREATE DATABASE `{schema}`;', database=None)
    created = True
    run(f'CREATE TABLE item_instance LIKE `{live}`.item_instance; '
        f'CREATE TABLE character_inventory LIKE `{live}`.character_inventory;')
    migration = (root / 'data/sql/updates/pending_db_characters/2026_09_28_00_npcbot_consumable_integrity_zz_custom.sql').read_text()
    run(migration); run(migration)
    checks.append('migration idempotency')
    item = lambda guid, count: stmt('CHAR_REP_ITEM_INSTANCE', 100, 1, 0, 0, count, 0, '0 0 0 0 0 ',
                                    0, '0 '*36, 0, 0, 0, '', guid)
    run(item(1, 10) + item(2, 20))
    transfer = (stmt('CHAR_INS_BOT_CONSUMABLE', 1, 1, 100, 3) + item(2, 17) +
                stmt('CHAR_REP_BOT_CONSUMABLE_RECEIPT', 1, 'partial'))
    run('START TRANSACTION;' + transfer + 'COMMIT;')
    assert snapshot() == '1\t10\n2\t17\n3'
    checks.append('partial deposit persists selected stack and credit')
    before = snapshot()
    # A real SQL failure between the two writes rolls back the entire connection transaction.
    run('START TRANSACTION;' + stmt('CHAR_INS_BOT_CONSUMABLE', 1, 1, 100, 2) +
        'INSERT INTO item_instance SELECT * FROM item_instance WHERE guid=1;COMMIT;', success=False)
    assert snapshot() == before
    checks.append('constraint failure rolls back bank credit')
    # A delayed commit exposes neither half of a transfer to a separate connection.
    pending = subprocess.Popen(args + [schema], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, env=env)
    pending.stdin.write('START TRANSACTION;' + stmt('CHAR_INS_BOT_CONSUMABLE', 1, 1, 100, 2) +
                        'SELECT SLEEP(2);' + item(2, 15) +
                        stmt('CHAR_REP_BOT_CONSUMABLE_RECEIPT', 1, 'delayed') + 'COMMIT;\n')
    pending.stdin.close()
    time.sleep(0.3)
    assert snapshot() == before
    assert pending.wait(timeout=10) == 0, pending.stderr.read()
    assert snapshot() == '1\t10\n2\t15\n5'
    checks.append('delayed commit visibility is atomic')
    bank_id = int(run('SELECT id FROM mod_npcbot_paperdoll_consumable WHERE owner_guid=1;'))
    run('START TRANSACTION;' + item(3, 5) + stmt('CHAR_REP_INVENTORY_ITEM', 1, 0, 23, 3) +
        stmt('CHAR_DEL_BOT_CONSUMABLE', 1, bank_id) +
        stmt('CHAR_REP_BOT_CONSUMABLE_RECEIPT', 1, 'withdraw') + 'COMMIT;')
    assert snapshot() == '1\t10\n2\t15\n3\t5'
    assert run(stmt('CHAR_SEL_BOT_CONSUMABLE_RECEIPT', 1, 'withdraw')) == '1'
    assert run(stmt('CHAR_SEL_BOT_CONSUMABLE_RECEIPT', 1, 'delayed')) == '0'
    assert run('SELECT item FROM character_inventory WHERE guid=1 AND slot=23;') == '3'
    checks.append('withdrawal inventory identity and durable receipt')
    print(json.dumps({'passed': checks, 'schema': schema, 'live_data_modified': False}, indent=2))
finally:
    if created:
        run(f'DROP DATABASE `{schema}`;', database=None)
