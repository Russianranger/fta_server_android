"""Run the migration twice on connection-local shadow tables, including unchanged control rows."""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
from data import BINDINGS, BURSTS, ITEMS, PROCS, REPO, ROOT, SQL

dependency_root = Path(r'G:\WoW Stuff\Tools-master\Codex Research\Deployment Work 20261016')
sys.path.insert(0,str(dependency_root/'Beginner_Glider_20261009/Dependencies'))
spec = importlib.util.spec_from_file_location('artifact_database_connection',REPO/'apps/dk-tier6/verify_database.py')
database = importlib.util.module_from_spec(spec)
spec.loader.exec_module(database)
OWNED = {'item_template':('entry',tuple(ITEMS)),
    'spell_script_names':('spell_id',tuple(BINDINGS)),
    'spell_proc':('SpellId',tuple(row[0] for row in PROCS)),
    'spell_bonus_data':('entry',BURSTS)}
CONTROLS = {'item_template':49623,'spell_script_names':71903,'spell_proc':71903,'spell_bonus_data':71904}


def predicate(table,control=False):
    key,ids = OWNED[table]
    ids = ids+(CONTROLS[table],) if control else ids
    return '`'+key+'` IN ('+','.join(map(str,ids))+')'


def capture(cursor,prefix='',controls=True):
    result = {}
    for table in OWNED:
        cursor.execute(f'SELECT * FROM `{prefix}{table}` WHERE '+predicate(table,controls))
        result[table] = sorted(cursor.fetchall(),key=repr)
    return result


def literal(value):
    if value is None:
        return 'NULL'
    if isinstance(value,str):
        return "'"+value.replace('\\','\\\\').replace("'","''").replace('\n','\\n')+"'"
    return str(value)


def main():
    expected = json.loads((ROOT/'Expected_Items.json').read_text())
    text = SQL.read_text()
    commands = [s.strip() for s in re.sub(r'(?m)^\s*--.*$','',text).split(';')
        if s.strip() not in ('','START TRANSACTION','COMMIT')]
    with database.connect() as connection,connection.cursor() as cursor:
        before = capture(cursor)
        audit = json.loads((ROOT/'Audit/Database.json').read_text())
        for row in before['item_template']:
            if row['entry'] in ITEMS:
                old = next(r for r in audit['items'] if int(r['entry']) == row['entry'])
                assert str(row['ItemLevel']) == old['ItemLevel'] and row['spellid_1'] == 0
        for table in OWNED:
            if table != 'item_template':
                key,ids = OWNED[table]
                assert not [row for row in before[table] if row[key] in ids], ('Occupied spell data',table)
            cursor.execute(f'CREATE TEMPORARY TABLE `_artifact_{table}` LIKE `{table}`')
            cursor.execute(f'INSERT INTO `_artifact_{table}` SELECT * FROM `{table}` WHERE '+predicate(table,True))
        previous = None
        for attempt in range(2):
            for command in commands:
                assert any('`'+table+'`' in command for table in OWNED)
                for table in OWNED:
                    command = command.replace('`'+table+'`','`_artifact_'+table+'`')
                cursor.execute(command)
            after = capture(cursor,'_artifact_')
            for table in OWNED:
                key,ids = OWNED[table]
                assert [r for r in before[table] if r[key] not in ids] == [r for r in after[table] if r[key] not in ids]
            for old in before['item_template']:
                if old['entry'] not in ITEMS:
                    continue
                wanted = dict(old,**expected[str(old['entry'])])
                actual = next(row for row in after['item_template'] if row['entry'] == old['entry'])
                assert actual == wanted, (old['entry'],[(k,actual[k],v) for k,v in wanted.items() if actual[k] != v])
            actual_bindings = {r['spell_id']:r['ScriptName'] for r in after['spell_script_names']
                if r['spell_id'] in BINDINGS}
            assert actual_bindings == BINDINGS
            assert len([r for r in after['spell_proc'] if r['SpellId'] in OWNED['spell_proc'][1]]) == len(PROCS)
            assert len([r for r in after['spell_bonus_data'] if r['entry'] in BURSTS]) == len(BURSTS)
            if previous is not None:
                assert previous == after, 'Migration is not idempotent'
            previous = deepcopy(after)
        assert capture(cursor) == before, 'Live source rows changed during shadow-table validation'
    (ROOT/'Audit/Owned_SQL_Before.json').write_text(json.dumps(before,indent=2)+'\n')
    (ROOT/'Expected_SQL_After.json').write_text(json.dumps(after,indent=2)+'\n')
    rollback = '-- Restore only artifact-owned item fields and spell support rows.\nSTART TRANSACTION;\n'
    for row in before['item_template']:
        if row['entry'] in ITEMS:
            fields = expected[str(row['entry'])]
            rollback += 'UPDATE `item_template` SET\n'+',\n'.join(
                f'    `{key}` = {literal(row[key])}' for key in fields)+f"\nWHERE `entry` = {row['entry']};\n"
    for table in ('spell_script_names','spell_proc','spell_bonus_data'):
        rollback += f'DELETE FROM `{table}` WHERE '+predicate(table)+';\n'
    rollback += 'COMMIT;\n'
    (ROOT/'Rollback').mkdir(exist_ok=True)
    (ROOT/'Rollback/world_rows.sql').write_text(rollback,encoding='utf-8',newline='\n')
    proof = dict(passed=True,rounds=2,connection_local_shadow_tables=True,live_data_unchanged=True,
        item_entries=list(ITEMS),spell_bindings=len(BINDINGS),proc_rows=len(PROCS),bonus_rows=len(BURSTS),
        unchanged_control_rows=True,sql_sha256=hashlib.sha256(SQL.read_bytes()).hexdigest(),
        spell_dbc_overrides_added=False)
    (ROOT/'Reports').mkdir(exist_ok=True)
    (ROOT/'Reports/SQL_Validation.json').write_text(json.dumps(proof,indent=2)+'\n')
    print('PASS two idempotent shadow-table migrations, exact item fields, bindings and unchanged live/control rows')


if __name__ == '__main__':
    main()
