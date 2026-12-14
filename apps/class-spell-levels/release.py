"""Prepare and deliver the scoped class-level correction with member-level rollback."""
from contextlib import ExitStack
from datetime import datetime, timezone
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import sys
import time

from audit import CLIENT, DBC, OUT, REPO, SERVER, Archive, priority, query, save, sha, spells

PLAN = json.loads(Path(__file__).with_name('plan.json').read_text())
SQL = REPO / 'data/sql/updates/pending_db_world/rev_20261016120000_class_spell_learning_levels_zz_custom.sql'
CLIENTS = {'chromie': CLIENT, 'client': Path(r'G:\From_The_Ashes_Client'),
           'client_updates': Path(r'G:\From_The_Ashes_Client_Updates')}
SERVERS = {'dinklepack': SERVER, 'repack': Path(r'G:\From_The_Ashes_Repack'),
           'repack_updates': Path(r'G:\From_The_Ashes_Repack_Updates')}
EDITOR = Path(r'G:\WoW Stuff\WoW Spell Editor\WoW-Spell-Editor')


def module(name, relative):
    path = REPO / relative
    sys.path.insert(0, str(path.parent))
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


writer = module('class_levels_archive_writer', 'apps/world-discoveries/deploy.py')
database = module('class_levels_database', 'apps/dk-tier6/verify_database.py')


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def canonical(rows):
    return sorted(tuple((k, str(v) if v is not None else None) for k, v in sorted(r.items())) for r in rows)


def expected_trainers():
    rows = load(OUT / 'Before/TrainerSpell.json')
    targets = {(r['trainer'], r['spell']): r for r in PLAN['trainer_levels']}
    seen = set()
    for row in rows:
        key = (int(row['TrainerId']), int(row['SpellId']))
        if key in targets:
            assert int(row['ReqLevel']) == targets[key]['before']
            row['ReqLevel'] = str(targets[key]['after'])
            seen.add(key)
    assert seen == targets.keys()
    return rows


def statements():
    text = re.sub(r'(?m)^\s*--.*$', '', SQL.read_text(encoding='utf-8'))
    return [s.strip() for s in text.split(';') if s.strip()]


def classify():
    audit = load(OUT / 'Reports/Audit.json')
    standard = spells(Path(audit['stock']['file']).read_bytes())
    stock_text = (REPO / 'data/sql/base/db_world/trainer_spell.sql').read_text(encoding='utf-8')
    ip_text = (REPO / 'modules/mod-individual-progression/data/sql/world/base/class_trainers.sql').read_text()
    pattern = r'(?m)^\((\d+(?:,\s*\d+){9})\)[,;]'
    stock = {(r[0], r[1]): r for r in (list(map(int, x.split(','))) for x in re.findall(pattern, stock_text))}
    ip = {r[1]: r[8] for r in (list(map(int, x.split(','))) for x in re.findall(pattern, ip_text))}
    selected = {(r['trainer'], r['spell']) for r in PLAN['trainer_levels']}
    review = []
    for row in audit['trainer_spell_level_mismatches']:
        key = (row['trainer'], row['spell'])
        if key in selected:
            reason = 'FIX: trainer retained its old level after the custom DBC unlock changed'
        elif row['spell'] in (49358, 49359):
            reason = 'PRESERVE: existing teleport policy, explicitly outside class-toolkit edits'
        elif row['spell'] == 34768:
            reason = 'PRESERVE: level-zero mount/riding learning wrapper; its trainer gate is separate policy'
        elif ip.get(row['spell']) == row['trainer_level']:
            reason = 'PRESERVE: explicit Individual Progression book, quest or mobility gate'
        elif key in stock and stock[key][8] == row['trainer_level']:
            reason = 'PRESERVE: native trainer gate, including passive skills and book ranks'
        else:
            raise AssertionError(('Unclassified trainer mismatch', row))
        review.append(dict(row, disposition=reason))
    for row in audit['nonincreasing_chains']:
        if row['root'] == 779:
            row['disposition'] = 'FIX: first three ranks were collapsed to level 40'
        else:
            assert all(s['level'] == 60 for s in row['entries'] if s['id'] in sum(row['bad'], []))
            assert all(s['level'] == standard[s['id']]['level'] for s in row['entries'])
            row['disposition'] = 'PRESERVE: stock level-60 endgame/book ranks, not collapsed early ranks'
    elevated = []
    for row in audit['elevated_vs_stock']:
        identity = row['current']['id']
        if identity in (779, 780, 769):
            reason = 'FIX: restore native Bear Swipe rank levels'
        else:
            assert identity in (469, 702, 14295, 27022, 33076, 48113)
            reason = 'PRESERVE: authored custom rank progression; current trainer and DBC levels agree'
        elevated.append(dict(row, disposition=reason))
    save(OUT / 'Reports/Reviewed_Findings.json', dict(trainer_mismatches=review,
        rank_chains=audit['nonincreasing_chains'], elevated_vs_stock=elevated, changes=PLAN,
        coverage={k: audit[k] for k in ('class_trainers', 'trainer_rows', 'unique_trained_spells', 'ranked_chains')},
        stock_trainer_source=('https://github.com/azerothcore/azerothcore-wotlk/'
                              'blob/master/data/sql/base/db_world/trainer_spell.sql')))


def sql_check():
    expected = expected_trainers()
    with database.connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
        assert canonical(cursor.fetchall()) == canonical(load(OUT / 'Before/TrainerSpell.json'))
        cursor.execute('CREATE TEMPORARY TABLE `_class_levels_check` LIKE `trainer_spell`')
        cursor.execute('INSERT INTO `_class_levels_check` SELECT * FROM `trainer_spell`')
        for _ in range(2):
            for statement in statements():
                cursor.execute(statement.replace('`trainer_spell`', '`_class_levels_check`'))
            cursor.execute('SELECT * FROM `_class_levels_check` ORDER BY TrainerId,SpellId')
            assert canonical(cursor.fetchall()) == canonical(expected)
        for row in PLAN['trainer_levels']:
            cursor.execute('UPDATE `_class_levels_check` SET ReqLevel=%s WHERE TrainerId=%s AND SpellId=%s',
                           (row['before'], row['trainer'], row['spell']))
        cursor.execute('SELECT * FROM `_class_levels_check` ORDER BY TrainerId,SpellId')
        assert canonical(cursor.fetchall()) == canonical(load(OUT / 'Before/TrainerSpell.json'))
        ids = tuple(r['spell'] for r in PLAN['trainer_levels'])
        cursor.execute('SELECT Id FROM spell_dbc WHERE Id IN (' + ','.join('%s' for _ in ids) + ')', ids)
        assert not cursor.fetchall(), 'Selected pre-existing override needs separate ownership review'
        db.rollback()
    save(OUT / 'Reports/SQL_Check.json', dict(passed=True, install_reinstall_rollback=True,
        changed_rows=7, unrelated_rows_preserved=True, spell_dbc_rows_added=0, sha256=sha(SQL.read_bytes())))
    print('SQL install/reinstall/rollback passed; exactly seven trainer levels change.', flush=True)


def patch(raw):
    magic, count, fields, size, strings = struct.unpack_from('<4s4I', raw)
    assert magic == b'WDBC' and fields == 234 and size == 936
    levels = {int(k): v for k, v in PLAN['spell_levels'].items()}
    output, spans, seen = bytearray(raw), [], set()
    for at in range(20, 20 + count * size, size):
        identity = struct.unpack_from('<I', raw, at)[0]
        if identity not in levels:
            continue
        previous = struct.unpack_from('<2I', raw, at + 152)
        assert previous in ((40, 40), (levels[identity], levels[identity])), (identity, previous)
        struct.pack_into('<2I', output, at + 152, levels[identity], levels[identity])
        spans.append((at + 152, at + 160))
        seen.add(identity)
    assert seen == levels.keys()
    before = 0
    for start, end in sorted(spans):
        assert output[before:start] == raw[before:start]
        before = end
    assert output[before:] == raw[before:]
    return bytes(output)


def source_paths():
    return [SQL.relative_to(REPO)] + [p.relative_to(REPO) for p in sorted(Path(__file__).parent.iterdir())
        if p.is_file() and p.suffix in ('.py', '.json', '.md')]


def prepare():
    assert not (OUT / 'Plan.json').exists()
    classify()
    sql_check()
    plan = dict(installed=False, files=[], archives=[], protected={}, sources=[], changes=PLAN)
    def file(label, target, data):
        staged, backup = OUT / 'Staged/Files' / label, OUT / 'Rollback/Files' / label
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(data)
        previous = sha(target.read_bytes()) if target.exists() else None
        if previous is not None:
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            assert sha(backup.read_bytes()) == previous
        plan['files'].append(dict(target=str(target), staged=str(staged), backup=str(backup),
                                  before=previous, after=sha(data)))
    for key, client in CLIENTS.items():
        target = client / 'Data/Patch-I.mpq'
        member = r'DBFilesClient\Spell.dbc'
        with Archive(target) as archive:
            raw = archive.read(member)
        for later in sorted((client / 'Data').glob('*.mpq'), key=priority, reverse=True):
            if priority(later) <= priority(target):
                continue
            with Archive(later) as archive:
                assert not archive.has(member), ('Higher priority Spell.dbc', later)
        assert not (client / member).exists()
        output = patch(raw)
        assert patch(output) == output
        staged, backup = OUT / 'Staged/Archives' / key / 'Spell.dbc', OUT / 'Rollback/Archives' / key / 'Spell.dbc'
        staged.parent.mkdir(parents=True, exist_ok=True)
        backup.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(output)
        backup.write_bytes(raw)
        plan['archives'].append(dict(key=key, target=str(target),
            stamp=[target.stat().st_size, target.stat().st_mtime_ns],
            entries=[dict(member=member, path=str(staged), backup=str(backup), before=sha(raw), after=sha(output))]))
    for key, server in SERVERS.items():
        target = server / 'Data/dbc/Spell.dbc'
        file(key + '/dbc/Spell.dbc', target, patch(target.read_bytes()))
        file(key + '/sql/' + SQL.name, server / 'Data/data/sql/updates/db_world' / SQL.name, SQL.read_bytes())
        for source in source_paths():
            file(str(Path(key) / 'Source' / source), server / 'Source/AzerothCore' / source,
                 (REPO / source).read_bytes())
        for name in ('worldserver.exe', 'authserver.exe', 'configs/worldserver.conf'):
            target = server / name
            if target.exists():
                plan['protected'][str(target)] = sha(target.read_bytes())
    for directory in (EDITOR / 'WoW Spell Editor/DBC_335_wotlk', EDITOR / 'Export', EDITOR / 'WoW Spell Editor/Export'):
        target = directory / 'Spell.dbc'
        if target.exists():
            file(str(Path('editor') / target.relative_to(EDITOR)), target, patch(target.read_bytes()))
    plan['sources'] = [dict(path=str(REPO / p), sha256=sha((REPO / p).read_bytes())) for p in source_paths()]
    save(OUT / 'Plan.json', plan)
    print('Prepared three client archives, three server packs, editor data and source mirrors.', flush=True)


def processes():
    raw = subprocess.check_output(['powershell.exe', '-NoProfile', '-Command',
        "@(Get-CimInstance Win32_Process -Filter \"Name='worldserver.exe'\" | "
        'Select-Object ProcessId,ExecutablePath) | ConvertTo-Json -Compress'], text=True)
    value = json.loads(raw) if raw.strip() else []
    return value if isinstance(value, list) else [value]


def stop():
    running = processes()
    assert len(running) == 1 and Path(running[0]['ExecutablePath']) == SERVER / 'worldserver.exe'
    assert load(OUT / 'Reports/SQL_Check.json')['passed']
    subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('native_check.py')), 'shutdown'], check=True)
    until = time.monotonic() + 55
    while processes():
        assert time.monotonic() < until, 'Graceful shutdown timed out'
        time.sleep(.5)
    print('Worldserver stopped gracefully.', flush=True)


def install():
    writer.idle()
    plan = load(OUT / 'Plan.json')
    assert not plan['installed']
    assert load(OUT / 'Reports/SQL_Check.json')['sha256'] == sha(SQL.read_bytes())
    assert all(sha(Path(r['path']).read_bytes()) == r['sha256'] for r in plan['sources'])
    assert not subprocess.check_output(['git', 'status', '--porcelain', '--', *map(str, source_paths())], cwd=REPO)
    plan['commit'] = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()
    with ExitStack() as stack:
        for lock in ('server-publish', 'server-publish.lock', 'server-dbc-write', 'server-dbc-write.lock',
                     'client-archive-write', 'client-archive-write.lock'):
            stack.enter_context(writer.lease(lock))
        writer.idle()
        for row in plan['files']:
            target = Path(row['target'])
            assert (sha(target.read_bytes()) if target.exists() else None) == row['before'], target
            assert sha(Path(row['staged']).read_bytes()) == row['after']
        for row in plan['archives']:
            writer.archive(OUT, row)
            save(OUT / 'Reports/Progress.json', plan)
        for row in plan['files']:
            target = Path(row['target'])
            staging = Path(target.drive + '\\Codex_AtomicDeployment\\ClassSpellLevels')
            staging.mkdir(parents=True, exist_ok=True)
            temp = staging / (sha(str(target).encode()) + '.stage')
            shutil.copy2(row['staged'], temp)
            assert sha(temp.read_bytes()) == row['after']
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(temp, target)
        with database.connect() as db, db.cursor() as cursor:
            cursor.execute('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
            assert canonical(cursor.fetchall()) == canonical(load(OUT / 'Before/TrainerSpell.json'))
            for statement in statements():
                cursor.execute(statement)
            cursor.execute('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
            assert canonical(cursor.fetchall()) == canonical(expected_trainers())
            cursor.execute('INSERT INTO updates (name,hash,state,speed) VALUES (%s,%s,\'RELEASED\',0)',
                           (SQL.name, hashlib.sha1(SQL.read_bytes()).hexdigest().upper()))
            db.commit()
        for row in plan['files']:
            assert sha(Path(row['target']).read_bytes()) == row['after'], row['target']
        for target, expected in plan['protected'].items():
            assert sha(Path(target).read_bytes()) == expected, target
    plan.update(installed=True, installed_utc=datetime.now(timezone.utc).isoformat())
    save(OUT / 'Plan.json', plan)
    print('Installed all three clients and server packs; selected readbacks and unrelated blocks passed.', flush=True)


def start():
    assert load(OUT / 'Plan.json')['installed'] and not processes()
    # Worldserver deliberately stops at EOF on its console input. A persistent
    # hidden host owns that pipe; the deployment shell must not own its lifetime.
    host = subprocess.Popen([sys.executable, '-B', str(Path(__file__).with_name('server_host.py'))],
        cwd=REPO, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW)
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        assert host.poll() is None, 'Worldserver host exited; inspect the saved startup logs'
        try:
            with socket.create_connection(('127.0.0.1', 8085), timeout=1):
                print('Worldserver listening on 8085; native purchase validation is next.', flush=True)
                return
        except OSError:
            time.sleep(1)
    raise TimeoutError('Worldserver readiness timeout')


def verify():
    plan = load(OUT / 'Plan.json')
    assert plan['installed']
    for row in plan['files']:
        assert sha(Path(row['target']).read_bytes()) == row['after'], row['target']
    for row in plan['archives']:
        with Archive(Path(row['target'])) as archive:
            for entry in row['entries']:
                assert sha(archive.read(entry['member'])) == entry['after']
    for path, expected in plan['protected'].items():
        assert sha(Path(path).read_bytes()) == expected, path
    assert canonical(query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')) == canonical(expected_trainers())
    assert query('SELECT Id,BaseLevel,SpellLevel FROM spell_dbc ORDER BY Id') == load(OUT / 'Before/Overrides.json')
    save(OUT / 'Reports/Verified.json', dict(passed=True, trainer_rows_changed=7, spell_rows_changed=3,
        no_new_overrides=True, source_commit=plan['commit'],
        preserved_archive_blocks=sum(r['preserved_blocks'] for r in plan['archives'])))
    print('Full file, DBC, trainer and pre-existing override readbacks passed.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'sql-check', 'stop', 'install', 'start', 'verify'))
    action = parser.parse_args().action
    globals()[action.replace('-', '_')]()
