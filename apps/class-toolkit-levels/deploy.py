"""Deploy an already verified toolkit release while worldserver and WoW are stopped."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess

from prepare import Archive, CLIENT, MEMBER, SERVER, SQL_PATH, query, save, sha


def replace_file(source, destination):
    temporary = destination.with_name(destination.name + '.toolkit-stage')
    assert not temporary.exists(), temporary
    shutil.copy2(source, temporary)
    os.replace(temporary, destination)


def main(out, executable):
    manifest = json.loads((out / 'manifest.json').read_text())
    stage = json.loads((out / 'stage.json').read_text())
    backup = Path(stage['backup'])
    processes = subprocess.run(['powershell', '-NoProfile', '-Command',
        '@(Get-Process worldserver,Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count'],
        capture_output=True, text=True, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    assert processes.stdout.strip() == '0', 'Stop worldserver, WoW and WarcraftXLHost first'
    assert query('SELECT COUNT(*) AS n FROM characters WHERE online=1', database='Character')[0]['n'] == '0'
    before = json.loads((out / 'before/trainer_spell.json').read_text())
    expected = json.loads((out / 'expected-trainer_spell.json').read_text())
    assert query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId') == before
    assert sha(SQL_PATH.read_bytes()) == manifest['sql_sha256']
    patch = CLIENT / 'Data/patch-ZC.mpq'
    dbc = SERVER / 'Data/dbc/Spell.dbc'
    live_exe = SERVER / 'worldserver.exe'
    assert sha(dbc.read_bytes()) == manifest['before']['server']
    assert sha(patch.read_bytes()) == stage['patch_before_sha256']
    assert sha((out / 'patch-ZC.mpq').read_bytes()) == stage['patch_after_sha256']
    for label in ('server', 'client'):
        assert sha((out / (label + '-Spell.dbc')).read_bytes()) == manifest['after'][label]
    assert executable.is_file() and executable.resolve() != live_exe.resolve()
    assert (backup / 'patch-ZC.mpq').is_file() and (backup / 'Spell.dbc').is_file()
    assert not (backup / 'worldserver.exe').exists(), 'Preserve existing binary backup'
    shutil.copy2(live_exe, backup / 'worldserver.exe')
    for name in ('Server.log', 'Errors.log'):
        source = SERVER / 'Logs' / name
        if source.exists():
            shutil.copy2(source, backup / name)
    mirror = SERVER / 'Data/data/sql/updates/pending_db_world' / SQL_PATH.name
    assert not mirror.exists()
    changed = [(old, new) for old, new in zip(before, expected) if old != new]
    restore = '\n'.join('UPDATE `trainer_spell` SET `ReqLevel` = ' + old['ReqLevel'] +
                        ' WHERE `TrainerId` = ' + old['TrainerId'] + ' AND `SpellId` = ' + old['SpellId'] + ';'
                        for old, new in changed)
    save(backup / 'changed-trainer-rows.json', [{'before': old, 'after': new} for old, new in changed])
    try:
        replace_file(out / 'server-Spell.dbc', dbc)
        replace_file(out / 'patch-ZC.mpq', patch)
        replace_file(executable, live_exe)
        query('START TRANSACTION;\n' + SQL_PATH.read_text(encoding='utf-8') + '\nCOMMIT;', xml=False)
        assert query('SELECT * FROM trainer_spell ORDER BY TrainerId,SpellId') == expected
        assert sha(dbc.read_bytes()) == manifest['after']['server']
        assert sha(patch.read_bytes()) == stage['patch_after_sha256']
        assert sha(live_exe.read_bytes()) == sha(executable.read_bytes())
        with Archive(patch) as archive:
            assert sha(archive.read(MEMBER)) == manifest['after']['client']
        shutil.copy2(SQL_PATH, mirror)
    except Exception:
        query('START TRANSACTION;\n' + restore + '\nCOMMIT;', xml=False)
        replace_file(backup / 'Spell.dbc', dbc)
        replace_file(backup / 'patch-ZC.mpq', patch)
        replace_file(backup / 'worldserver.exe', live_exe)
        if mirror.exists():
            mirror.unlink()
        raise
    result = dict(deployed=True, trainer_rows=len(changed), spells=52, level_60_spells=51,
                  army_of_the_dead_level=70, portals_and_teleports_unchanged=True,
                  backup=str(backup), source_sql=str(SQL_PATH), mirrored_sql=str(mirror),
                  server_spell_sha256=manifest['after']['server'],
                  client_spell_sha256=manifest['after']['client'],
                  patch_sha256=stage['patch_after_sha256'],
                  executable_sha256=sha(live_exe.read_bytes()),
                  unchanged_trainer_rows_preserved=True, gameplay_verified=False)
    save(out / 'deployment.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('executable', type=Path)
    args = parser.parse_args()
    main(args.output, args.executable)
