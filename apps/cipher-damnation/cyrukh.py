"""Repair the two movement-dependent combat handoffs in quest 10588 using SmartAI data."""
from copy import deepcopy
from pathlib import Path
import argparse
import ast
import contextlib
import io
import json
import sys

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r"G:\WoW Stuff\Tools-master\Cyrukh_20261010")
SQL = REPO / "data/sql/updates/pending_db_world/rev_20261010230000_cyrukh_combat_handoff_zz_custom.sql"
sys.path.insert(0, str(REPO / "apps/hunter-cobra-range"))
import cobra as common

ENTRIES = (21181, 21685)
PHASE_MOVING, PHASE_READY = 1, 2


def snapshot(cursor):
    cursor.execute("SELECT * FROM smart_scripts WHERE entryorguid IN (21181,21685) "
                   "AND source_type=0 ORDER BY entryorguid,id")
    return list(cursor.fetchall())


def prepare():
    baseline = ROOT / "Handoff_Before.json"
    if not baseline.exists():
        with common.connect() as conn, conn.cursor() as cur:
            common.save(baseline, snapshot(cur))
    before = common.load(baseline)
    rows = deepcopy(before)
    for entry, start, arrival, point, timeout, next_id in (
            (21181, 4, 5, 1, 12000, 13), (21685, 5, 6, 12, 30000, 19)):
        block = {r['id']: r for r in rows if r['entryorguid'] == entry}
        assert max(block) < next_id
        assert block[start]['action_type'] == 53 and block[start]['link'] == 0
        assert block[arrival]['event_type'] == 40 and block[arrival]['action_type'] == 101
        assert block[arrival]['event_param1'] == point and block[arrival]['event_param2'] == entry

        def add(identity, event, action, link=0, phase=0, event_params=(), action_params=()):
            row = {k: ('' if k == 'comment' else 0) for k in rows[0]}
            row.update(entryorguid=entry, source_type=0, id=identity, link=link,
                       event_type=event, event_chance=100, event_flags=512,
                       event_phase_mask=phase, action_type=action, target_type=1)
            for i, value in enumerate(event_params, 1):
                row[f'event_param{i}'] = value
            for i, value in enumerate(action_params, 1):
                row[f'action_param{i}'] = value
            rows.append(row)
            return row

        # Keep the original home/flags/faction/attack chain, reachable from either completion path.
        block[arrival]['event_type'] = 61
        block[arrival]['event_param1'] = block[arrival]['event_param2'] = 0
        block[arrival]['comment'] = f'Quest 10588 - {entry} - Combat handoff - Set home position'
        block[start]['link'] = next_id
        add(next_id, 61, 22, action_params=(PHASE_MOVING,))['comment'] = (
            f'Quest 10588 - {entry} - Escort started - Arm movement recovery')
        add(next_id + 1, 40, 22, link=arrival, phase=1,
            event_params=(point, entry), action_params=(PHASE_READY,))['comment'] = (
            f'Quest 10588 - {entry} - Destination reached - Disarm recovery and start combat')
        add(next_id + 2, 1, 22, link=next_id + 3, phase=1,
            event_params=(timeout, timeout, timeout, timeout),
            action_params=(PHASE_READY,))['comment'] = (
            f'Quest 10588 - {entry} - Movement timeout - Disarm recovery')
        add(next_id + 3, 61, 55, link=arrival)['comment'] = (
            f'Quest 10588 - {entry} - Movement timeout - Stop escort and finish combat handoff')

    rows.sort(key=lambda r: (r['entryorguid'], r['id']))
    columns = list(rows[0])

    def literal(value):
        if isinstance(value, str):
            return "'" + value.replace("'", "''") + "'"
        return str(value)

    text = ["-- Quest 10588: recover stalled movement only after Oronok's ready gossip starts the event.",
            "-- Phase 1 = moving; phase 2 = combat handoff completed. Normal arrival cancels recovery.",
            "-- Preserve the introduction, abilities, quest credit, ending and existing immunity flags.",
            "START TRANSACTION;", ""]
    for entry in ENTRIES:
        text.append(f"DELETE FROM `smart_scripts` WHERE `entryorguid` = {entry} AND `source_type` = 0;")
        text.append("INSERT INTO `smart_scripts` (" + ', '.join('`' + c + '`' for c in columns) + ") VALUES")
        values = ['(' + ', '.join(literal(r[c]) for c in columns) + ')'
                  for r in rows if r['entryorguid'] == entry]
        text.append(',\n'.join(values) + ';')
        text.append('')
    text.append('COMMIT;')
    SQL.write_text('\n'.join(text) + '\n', encoding='utf-8', newline='\n')
    common.save(ROOT / 'Handoff_After.json', rows)
    print('Prepared full SmartAI blocks:', len(before), '->', len(rows))


def statements():
    return [s.strip() for s in '\n'.join(line for line in SQL.read_text().splitlines()
                                         if not line.startswith('--')).split(';')
            if s.strip() and s.strip() not in ('START TRANSACTION', 'COMMIT')]


def verify():
    rows = common.load(ROOT / 'Handoff_After.json')
    old = common.load(ROOT / 'Handoff_Before.json')
    blocks = {entry: {r['id']: r for r in rows if r['entryorguid'] == entry} for entry in ENTRIES}
    for r in old:
        if (r['entryorguid'], r['id']) not in ((21181, 4), (21181, 5), (21685, 5), (21685, 6)):
            assert blocks[r['entryorguid']][r['id']] == r
    for entry, block in blocks.items():
        for r in block.values():
            if r['link']:
                assert block[r['link']]['event_type'] == 61, (entry, r)
            assert r['event_phase_mask'] in (0, 1)

    # Exercise the data's actual event/link graph, including loss of either movement completion.
    # This checks transition data, not a claim of an in-game movement or quest-completion test.
    def run(oronok_arrives, cyrukh_arrives, gossip=True):
        phases = {e: 0 for e in ENTRIES}
        actions = []

        def fire(entry, identity):
            r = blocks[entry][identity]
            mask = 1 << (phases[entry] - 1) if phases[entry] else 0
            if r['event_phase_mask'] and not r['event_phase_mask'] & mask:
                return
            actions.append((entry, r['action_type'], r['action_param1']))
            if r['action_type'] == 22:
                phases[entry] = r['action_param1']
            if r['action_type'] == 45 and r['target_param1'] == 21181:
                fire(21181, 4)
            if r['link']:
                fire(entry, r['link'])

        if gossip:
            fire(21685, 1)
        else:
            fire(21685, 21)
            fire(21181, 15)
            assert not actions and phases == {21181: 0, 21685: 0}
            return
        fire(21685, 20 if oronok_arrives else 21)
        fire(21181, 14 if cyrukh_arrives else 15)
        assert phases == {21181: 2, 21685: 2}
        assert actions.count((21181, 19, 768)) == 1
        assert actions.count((21181, 49, 0)) == 1
        length = len(actions)
        for entry, arrival, timeout in ((21181, 14, 15), (21685, 20, 21)):
            fire(entry, arrival)
            fire(entry, timeout)
        assert len(actions) == length, 'Late arrival/timeout must not restart a completed handoff'

    for a in (False, True):
        for b in (False, True):
            run(a, b)
    run(False, False, gossip=False)
    # Execute twice in a rollback-only transaction to check SQL/schema/idempotency against the live baseline.
    conn = common.connect()
    try:
        with conn.cursor() as cur:
            baseline = snapshot(cur)
            assert baseline in (old, rows), 'SmartAI data drift; review before replacing either block'
            for _ in range(2):
                for command in statements():
                    cur.execute(command)
                assert snapshot(cur) == rows
        conn.rollback()
    finally:
        conn.close()
    # Apply the repository linter to this migration, avoiding an unrelated branch-wide audit.
    path = REPO / 'apps/codestyle/codestyle-sql.py'
    tree = ast.parse(path.read_text())
    tree.body = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom, ast.FunctionDef))]
    scope = {'error_handler': False, 'results': {}}
    exec(compile(tree, str(path), 'exec'), scope)
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        for check in ('multiple_blank_lines_check', 'trailing_whitespace_check', 'sql_check',
                      'insert_delete_safety_check', 'semicolon_check', 'backtick_check',
                      'non_innodb_engine_check'):
            scope[check](io.StringIO(SQL.read_text()), str(SQL))
    (ROOT / 'SQL_Lint.txt').write_text(output.getvalue(), encoding='utf-8')
    assert not scope['error_handler']
    common.save(ROOT / 'Verification.json', dict(passed=True, event_graph_scenarios=5,
                sql_idempotent=True, unrelated_original_events_preserved=True,
                migration_sha256=common.digest(SQL), gameplay_verified=False))
    print('Passed: normal/stalled/late/no-gossip transitions, SQL rollback and idempotency checks')


def deploy():
    verify()
    with common.lease('server-publish'), common.connect() as conn, conn.cursor() as cur:
        current = snapshot(cur)
        assert current in (common.load(ROOT / 'Handoff_Before.json'), common.load(ROOT / 'Handoff_After.json'))
        for command in statements():
            cur.execute(command)
        assert snapshot(cur) == common.load(ROOT / 'Handoff_After.json')
        conn.commit()
        files = []
        for root in common.SERVERS.values():
            files.append(common.copy(SQL, root / 'Data/data/sql/updates/pending_db_world' / SQL.name))
            for src in [SQL] + list(Path(__file__).parent.glob('*')):
                if src.is_file():
                    files.append(common.copy(src, root / 'Source/AzerothCore' / src.relative_to(REPO)))
        common.save(ROOT / 'Published.json', dict(files=files, migration_sha256=common.digest(SQL),
                    smartai_reload_required=True, gameplay_verified=False))
    print('Applied live world DB and all three maintained SQL/source folders; SmartAI reload still required')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('prepare', 'verify', 'deploy'))
    args = parser.parse_args()
    globals()[args.command]()
