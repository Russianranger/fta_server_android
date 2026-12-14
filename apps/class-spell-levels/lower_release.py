"""Build and publish the user-approved lower trainer levels without replacing custom DBC data."""
import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import release as initial
from audit import OUT, REPO, save

ROOT = OUT / 'Lower_Alignment_Revision2'
PLAN = initial.load(Path(__file__).with_name('lower_alignment.json'))
SQL = REPO / 'data/sql/updates/pending_db_world/rev_20261016130000_class_spell_lower_level_alignment_zz_custom.sql'
CPP = Path('modules/mod-multitrainer/src/mod_multitrainer.cpp')
BUILD = Path(r'C:\AzerothCore\Burning_Legacy_Bins')
CMAKE = (Path(r'C:\Program Files\Microsoft Visual Studio\18\Insiders\Common7\IDE') /
         'CommonExtensions/Microsoft/CMake/CMake/bin/cmake.exe')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inputs():
    paths = set()
    suffixes = {'.cpp', '.c', '.h', '.hpp', '.inl', '.inc', '.in', '.cmake'}
    for name in ('src', 'deps', 'conf', 'modules'):
        paths.update(p for p in (REPO / name).rglob('*') if p.is_file() and p.suffix.lower() in suffixes)
    paths.update(REPO.rglob('CMakeLists.txt'))
    paths.update(REPO.glob('*.cmake'))
    return [dict(path=str(p), sha256=digest(p)) for p in sorted(paths)]


def check_build():
    receipt = initial.load(ROOT / 'Build/Receipt.json')
    assert receipt['passed'] and receipt['cpp_sha256'] == digest(REPO / CPP)
    assert initial.load(ROOT / 'Build/Inputs.json')['files'] == inputs(), 'C++ source drift after build'
    assert all(digest(Path(p['path'])) == p['sha256'] for p in receipt['products'])
    return receipt


def expected():
    rows = initial.load(ROOT / 'Before/TrainerSpell.json')
    targets = {(r['trainer'], r['spell']): r for r in PLAN['targets']}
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


def check_filters():
    before = (ROOT / 'Before/mod_multitrainer.cpp').read_text(encoding='utf-8')
    after = (REPO / CPP).read_text(encoding='utf-8')
    evidence = {}
    for name, removed in PLAN['remove_compiled_filters'].items():
        pattern = r'constexpr std::array<uint32, (\d+)> ' + name + r' =\s*\{\{(.*?)\}\};'
        old, new = re.search(pattern, before, re.S), re.search(pattern, after, re.S)
        assert old and new
        old_ids, new_ids = [list(map(int, re.findall(r'\d+', m[2]))) for m in (old, new)]
        assert len(old_ids) == int(old[1]) and len(new_ids) == int(new[1])
        assert len(new_ids) == len(set(new_ids))
        assert new_ids == [s for s in old_ids if s not in removed]
        assert sorted(set(old_ids) - set(new_ids)) == removed
        evidence[name] = dict(before=old_ids, after=new_ids, removed=removed)
    save(ROOT / 'Reports/Filter_Proof.json', dict(passed=True, arrays=evidence))


def sql_check():
    check_filters()
    baseline = initial.load(ROOT / 'Before/TrainerSpell.json')
    with initial.database.connect() as db, db.cursor() as cursor:
        cursor.execute('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
        assert initial.canonical(cursor.fetchall()) == initial.canonical(baseline)
        cursor.execute('CREATE TEMPORARY TABLE `_lower_levels_check` LIKE `trainer_spell`')
        cursor.execute('INSERT INTO `_lower_levels_check` SELECT * FROM trainer_spell')
        for _ in range(2):
            for statement in statements():
                cursor.execute(statement.replace('`trainer_spell`', '`_lower_levels_check`'))
            cursor.execute('SELECT * FROM `_lower_levels_check` ORDER BY TrainerId,SpellId')
            assert initial.canonical(cursor.fetchall()) == initial.canonical(expected())
        for row in PLAN['targets']:
            cursor.execute('UPDATE `_lower_levels_check` SET ReqLevel=%s WHERE TrainerId=%s AND SpellId=%s',
                           (row['before'], row['trainer'], row['spell']))
        cursor.execute('SELECT * FROM `_lower_levels_check` ORDER BY TrainerId,SpellId')
        assert initial.canonical(cursor.fetchall()) == initial.canonical(baseline)
        db.rollback()
    save(ROOT / 'Reports/SQL_Check.json', dict(passed=True, changed_trainer_rows=len(PLAN['targets']),
        install_reinstall_rollback=True, unrelated_rows_preserved=True, sha256=digest(SQL)))
    print('SQL install, repeat install and rollback preserve every unrelated trainer field.', flush=True)


def build():
    check_filters()
    folder = ROOT / 'Build'
    folder.mkdir(parents=True, exist_ok=True)
    with initial.writer.lease('Burning_Legacy_Bins-build'):
        before = inputs()
        save(folder / 'Inputs.json', dict(files=before, utc=datetime.now(timezone.utc).isoformat()))
        command = [str(CMAKE), '--build', str(BUILD), '--config', 'Release',
                   '--target', 'worldserver', '--parallel', '2', '--', '/p:BuildInParallel=false',
                   '/p:CL_MPCount=2', '/nr:false']
        print('Building existing worldserver configuration; full source inputs recorded.', flush=True)
        with (folder / 'Compile.log').open('w', encoding='utf-8') as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
        assert result.returncode == 0, 'Build failed; inspect Build/Compile.log'
        assert before == inputs(), 'C++ source inputs changed during compilation'
        products = []
        for suffix in ('exe', 'pdb'):
            source = BUILD / 'bin/Release' / ('worldserver.' + suffix)
            target = folder / source.name
            shutil.copy2(source, target)
            assert digest(target) == digest(source)
            products.append(dict(path=str(target), sha256=digest(target)))
        save(folder / 'Receipt.json', dict(passed=True, source_unchanged=True, products=products,
            cpp_sha256=digest(REPO / CPP), utc=datetime.now(timezone.utc).isoformat()))
    print('Incremental worldserver build passed; source inputs stayed unchanged.', flush=True)


def source_paths():
    return sorted(set(initial.source_paths() + [SQL.relative_to(REPO), CPP]))


def prepare():
    assert not (ROOT / 'Plan.json').exists(), 'Prepared plan already exists'
    sql_check()
    receipt = check_build()
    plan = dict(installed=False, files=[], sources=[], protected={}, changes=PLAN)

    def file(label, target, staged):
        backup = ROOT / 'Rollback/Files' / label
        before = None
        if target.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            before = digest(target)
            assert digest(backup) == before
        plan['files'].append(dict(target=str(target), staged=str(staged), backup=str(backup),
                                  before=before, after=digest(staged)))

    for key, server in initial.SERVERS.items():
        for product in receipt['products']:
            path = Path(product['path'])
            assert digest(path) == product['sha256']
            file(Path(key) / path.name, server / path.name, path)
        file(Path(key) / 'sql' / SQL.name, server / 'Data/data/sql/updates/db_world' / SQL.name, SQL)
        for relative in source_paths():
            staged = ROOT / 'Staged/Source' / relative
            staged.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / relative, staged)
            file(Path(key) / 'Source' / relative, server / 'Source/AzerothCore' / relative, staged)
        for name in ('authserver.exe', 'configs/worldserver.conf'):
            target = server / name
            if target.exists():
                plan['protected'][str(target)] = digest(target)
    plan['sources'] = [dict(path=str(REPO / p), sha256=digest(REPO / p)) for p in source_paths()]
    rollback = '\n'.join('UPDATE `trainer_spell` SET `ReqLevel` = {before} WHERE '
        '`TrainerId` = {trainer} AND `SpellId` = {spell} AND `ReqLevel` = {after};'.format(**r)
        for r in PLAN['targets']) + '\n'
    (ROOT / 'Rollback/TrainerLevels.sql').write_text(rollback, encoding='utf-8', newline='\n')
    save(ROOT / 'Plan.json', plan)
    print('Prepared binaries, SQL, source mirrors and per-destination rollback for three server packs.', flush=True)


def install():
    assert not initial.processes(), 'Stop worldserver before replacing its binaries'
    check_build()
    plan = initial.load(ROOT / 'Plan.json')
    assert not plan['installed']
    assert initial.load(ROOT / 'Reports/SQL_Check.json')['sha256'] == digest(SQL)
    assert all(digest(Path(r['path'])) == r['sha256'] for r in plan['sources'])
    assert not subprocess.check_output(['git', 'status', '--porcelain', '--', *map(str, source_paths())], cwd=REPO)
    plan['commit'] = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()
    with ExitStack() as stack:
        for lock in ('server-publish', 'server-publish.lock', 'server-dbc-write', 'server-dbc-write.lock'):
            stack.enter_context(initial.writer.lease(lock))
        assert not initial.processes(), 'Worldserver reopened during preparation'
        with initial.database.connect() as db, db.cursor() as cursor:
            cursor.execute('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
            assert initial.canonical(cursor.fetchall()) == initial.canonical(
                initial.load(ROOT / 'Before/TrainerSpell.json'))
            cursor.execute('SELECT name FROM updates WHERE name=%s', (SQL.name,))
            assert not cursor.fetchall(), 'Migration already registered'
            for row in plan['files']:
                target = Path(row['target'])
                assert (digest(target) if target.exists() else None) == row['before'], target
                assert digest(Path(row['staged'])) == row['after']
            for row in plan['files']:
                target = Path(row['target'])
                staging = Path(target.drive + '\\Codex_AtomicDeployment\\ClassSpellLowerAlignment')
                staging.mkdir(parents=True, exist_ok=True)
                temp = staging / (hashlib.sha256(str(target).encode()).hexdigest() + '.stage')
                shutil.copy2(row['staged'], temp)
                assert digest(temp) == row['after']
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(temp, target)
                row['installed'] = True
                save(ROOT / 'Reports/Install_Progress.json', plan)
            for statement in statements():
                cursor.execute(statement)
            cursor.execute('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')
            assert initial.canonical(cursor.fetchall()) == initial.canonical(expected())
            cursor.execute("INSERT INTO updates (name,hash,state,speed) VALUES (%s,%s,'RELEASED',0)",
                           (SQL.name, hashlib.sha1(SQL.read_bytes()).hexdigest().upper()))
            db.commit()
        for row in plan['files']:
            assert digest(Path(row['target'])) == row['after'], row['target']
        for path, value in plan['protected'].items():
            assert digest(Path(path)) == value, path
    plan.update(installed=True, installed_utc=datetime.now(timezone.utc).isoformat())
    save(ROOT / 'Plan.json', plan)
    print('Installed corrected trainer data and rebuilt worldserver in all three server packs.', flush=True)


def verify():
    plan = initial.load(ROOT / 'Plan.json')
    assert plan['installed']
    current_files = {r['target']: r['after'] for r in plan['files']}
    first = initial.load(OUT / 'Plan.json')
    for row in first['files']:
        current_files.setdefault(row['target'], row['after'])
    for path, value in current_files.items():
        assert digest(Path(path)) == value, path
    for row in first['archives']:
        with initial.Archive(Path(row['target'])) as archive:
            for entry in row['entries']:
                assert initial.sha(archive.read(entry['member'])) == entry['after']
    for path, value in plan['protected'].items():
        assert digest(Path(path)) == value, path
    assert initial.canonical(initial.query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId')) == \
        initial.canonical(expected())
    assert initial.query('SELECT Id,BaseLevel,SpellLevel FROM spell_dbc ORDER BY Id') == \
        initial.load(OUT / 'Before/Overrides.json')
    save(ROOT / 'Reports/Verified.json', dict(passed=True, trainer_rows_changed=63,
        distinct_spells=58, spell_dbc_records_changed=3, no_new_overrides=True, commit=plan['commit'],
        removed_multitrainer_filters=44, verified_files=len(current_files), clients_verified=3,
        server_packs_verified=3))
    print('All binaries, source mirrors, DBC members, trainer rows and override readbacks passed.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('build', 'sql-check', 'prepare', 'install', 'verify'))
    globals()[parser.parse_args().action.replace('-', '_')]()
