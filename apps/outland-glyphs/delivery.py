"""Publish the coupled native data, world migration, spell build and AtlasLoot overlay."""
from contextlib import ExitStack
from pathlib import Path
import difflib
import json
import os
import shutil
import socket
import subprocess
import sys
import time

from catalog import GLYPHS, REPO, ROOT
from author import MIGRATION, NAMES
from glyph_common import Archive, CLIENTS, SERVERS, digest, load, module, query, save, sha

SOURCES = [Path(name) for name in (
    'src/server/game/Entities/Unit/Unit.cpp',
    'src/server/game/Scripting/ScriptDefines/UnitScript.cpp',
    'src/server/game/Scripting/ScriptDefines/UnitScript.h', 'src/server/game/Scripting/ScriptMgr.h',
    'src/server/scripts/Custom/custom_script_loader.cpp', 'src/server/scripts/Custom/dk_control.cpp',
    'src/server/scripts/Spells/spell_druid.cpp', 'src/server/scripts/Spells/spell_shaman.cpp',
    'src/server/game/Spells/OutlandGlyphs.h', 'src/server/scripts/Custom/outland_glyphs.cpp',
    'src/server/game/Spells/DeathKnightCustom.h',
)]
SOURCES += [Path('src/server/game/AI/NpcBots/bot_' + name + '_ai.cpp') for name in
            ('death_knight', 'druid', 'hunter', 'mage', 'paladin', 'priest', 'rogue', 'shaman', 'warlock', 'warrior')]


def merge_source(relative, target):
    new = (REPO / relative).read_bytes()
    if not target.exists():
        return new
    if relative.name in ('OutlandGlyphs.h', 'outland_glyphs.cpp'):
        assert not target.exists() or target.read_bytes() == new, ('New source collision', target)
        return new
    old = subprocess.check_output(['git', 'show', '191aa1cd6c:' + relative.as_posix()], cwd=REPO)
    actual = target.read_bytes()
    if actual == new:
        return new
    original, replacement = old.decode().splitlines(True), new.decode().splitlines(True)
    # Patch only unique contextual hunks; never replace a divergent portable source wholesale.
    result = actual.decode()
    changes = []
    for group in difflib.SequenceMatcher(None, original, replacement).get_grouped_opcodes(3):
        before = ''.join(original[group[0][1]:group[-1][2]])
        after = ''.join(replacement[group[0][3]:group[-1][4]])
        assert result.count(before) == 1, ('Portable source hunk drift', target, before[:100])
        assert after not in result, ('Partially applied source', target)
        result = result.replace(before, after, 1)
        changes.append((before, after))
    restored = result
    for before, after in reversed(changes):
        assert restored.count(after) == 1
        restored = restored.replace(after, before, 1)
    assert restored.encode() == actual
    return result.encode()


def main():
    assert not (ROOT / 'Reports/Installed.json').exists(), 'Inspect the existing delivery receipt'
    assert load(ROOT / 'Reports/Staged_Verification.json')['passed']
    assert load(ROOT / 'Reports/AtlasLoot_Verification.json')['passed']
    build = load(ROOT / 'Build/Receipt.json')
    assert build['passed'] and build['source_unchanged']
    for source in load(build['inputs'])['files']:
        assert digest(source['path']) == source['sha256'], ('Build source drift', source['path'])
    publisher = module('outland_publisher', 'apps/world-discoveries/deploy.py')
    server = module('outland_server', 'apps/glyph-death-strike/deploy_server.py')
    server.ROOT = ROOT
    plan = load(ROOT / 'Plan.json')
    files, protected = list(plan['files']), []

    def stage(target, data):
        prior = digest(target) if target.exists() else None
        backup = ROOT / 'Rollback/Objects' / prior if prior else None
        if backup and not backup.exists():
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
        if backup:
            assert digest(backup) == prior
        candidate = ROOT / 'Payload/Delivery' / str(len(files))
        candidate.parent.mkdir(parents=True, exist_ok=True)
        candidate.write_bytes(data)
        files.append(dict(target=str(target), staged=str(candidate), before=prior, after=sha(data),
                          backup=str(backup) if backup else None))

    with ExitStack() as locks:
        for name in ('server-publish', 'server-publish.lock', 'server-dbc-write', 'server-dbc-write.lock',
                     'client-archive-write', 'client-archive-write.lock'):
            locks.enter_context(publisher.lease(name))
        processes = server.processes()
        worlds = [p for p in processes if p['Name'] == 'worldserver.exe']
        assert len(worlds) == 1
        assert Path(worlds[0]['ExecutablePath']) == SERVERS['dinklepack'] / 'worldserver.exe'
        assert server.powershell('@(Get-Process Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count') == '0'
        assert not query('SELECT entry FROM item_template WHERE entry BETWEEN 985000 AND 985999')
        assert not query("SELECT name FROM updates WHERE name='" + MIGRATION.name + "'")
        assert not query("SELECT id FROM acore_auth.account WHERE username LIKE '%CLASSFIX%20261012'")
        before_db = dict(override=query('SELECT * FROM spell_dbc WHERE ID=979610'),
                         scripts=query("SELECT * FROM spell_script_names WHERE ScriptName LIKE 'spell_outland_%'"))
        assert before_db['override'] == load(ROOT / 'Before/Overrides.json') and not before_db['scripts']
        save(ROOT / 'Rollback/Database.json', before_db)
        for root in SERVERS.values():
            for path in [root / 'authserver.exe', *list((root / 'configs').rglob('*.conf')),
                         *list((root / 'Data/dbc').glob('*.dbc'))]:
                if path.exists() and path.stem not in NAMES:
                    protected.append(dict(path=str(path), sha256=digest(path)))
            for suffix, product in build['products'].items():
                assert digest(product['path']) == product['sha256']
                stage(root / ('worldserver.' + suffix), Path(product['path']).read_bytes())
            for relative in SOURCES:
                target = root / 'Source/AzerothCore' / relative
                stage(target, merge_source(relative, target))
            for source in sorted(Path(__file__).parent.rglob('*')):
                if source.is_file() and '__pycache__' not in source.parts:
                    stage(root / 'Source/AzerothCore' / source.relative_to(REPO), source.read_bytes())
            stage(root / 'Source/AzerothCore' / MIGRATION.relative_to(REPO), MIGRATION.read_bytes())
            stage(root / 'Data/data/sql/updates/db_world' / MIGRATION.name, MIGRATION.read_bytes())
        for root in CLIENTS.values():
            for addon in ('AtlasLoot', 'AtlasLoot_BurningCrusade'):
                source = Path(__file__).parent / 'addon' / addon / 'custom_outland_glyphs.lua'
                stage(root / 'Interface/AddOns' / addon / source.name, source.read_bytes())
                toc = root / 'Interface/AddOns' / addon / (addon + '.toc')
                raw = toc.read_bytes()
                assert b'custom_outland_glyphs.lua' not in raw, toc
                newline = b'\r\n' if b'\r\n' in raw else b'\n'
                stage(toc, raw.rstrip(b'\r\n') + newline + b'custom_outland_glyphs.lua' + newline)
            addon = root / 'Interface/AddOns/SpellChargeCooldowns'
            for path in addon.iterdir():
                if path.is_file():
                    protected.append(dict(path=str(path), sha256=digest(path)))
        for row in plan['archives']:
            path = Path(row['target'])
            assert [path.stat().st_size, path.stat().st_mtime_ns] == row['stamp'], ('Archive drift', path)
            publisher.exclusive(path)
            for entry in row['entries']:
                assert digest(entry['backup']) == entry['before'] and digest(entry['path']) == entry['after']
        for row in files:
            target = Path(row['target'])
            assert (digest(target) if target.exists() else None) == row['before'], ('Destination drift', target)
            assert digest(row['staged']) == row['after']
            if row['backup']:
                assert digest(row['backup']) == row['before']
        save(ROOT / 'Rollback/Delivery.json', dict(files=files, archives=plan['archives'], protected=protected,
             processes=processes, build=build, database=before_db))
        print('All preimages and scoped source merges verified; requesting the normal shutdown', flush=True)
        server.stop(worlds[0]['ProcessId'], occupied=True)
        publisher.idle()
        for row in plan['archives']:
            publisher.archive(ROOT, row)
        for row in files:
            target = Path(row['target'])
            assert (digest(target) if target.exists() else None) == row['before'], target
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.outland-stage')
            assert not temporary.exists(), temporary
            shutil.copy2(row['staged'], temporary)
            assert digest(temporary) == row['after']
            os.replace(temporary, target)
            assert digest(target) == row['after']
        for row in protected:
            assert digest(row['path']) == row['sha256'], row['path']
        report = dict(installed=True, runtime_ready=False, files=files, archives=plan['archives'],
                      protected=protected, build=build)
        save(ROOT / 'Reports/Installed.json', report)
        pid = int(server.powershell(
            r"$outlandWorld = Start-Process -FilePath 'F:\Desktop\Dinklepack\worldserver.exe' "
            r"-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\Desktop\Dinklepack' "
            '-WindowStyle Hidden -PassThru; $outlandWorld.Id'))
        report['pid'] = pid
        save(ROOT / 'Reports/Installed.json', report)
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            current = server.processes()
            assert any(p['ProcessId'] == pid for p in current), 'Worldserver exited during startup'
            try:
                with socket.create_connection(('127.0.0.1', 8085), timeout=1):
                    break
            except OSError:
                time.sleep(2)
        else:
            raise AssertionError('Worldserver readiness timed out')
        update = query("SELECT * FROM updates WHERE name='" + MIGRATION.name + "'")
        assert len(update) == 1, 'World migration was not imported'
        assert len(query('SELECT entry FROM item_template WHERE entry BETWEEN 985000 AND 985999')) == 56
        assert len(query('SELECT item FROM npc_vendor WHERE item BETWEEN 985400 AND 985427')) == 35
        assert len(query("SELECT spell_id FROM spell_script_names WHERE ScriptName LIKE 'spell_outland_%'")) == 30
        assert [p for p in current if p['Name'] == 'authserver.exe'] == \
            [p for p in processes if p['Name'] == 'authserver.exe']
        report.update(runtime_ready=True, migration=update, authserver_unchanged=True)
        save(ROOT / 'Reports/Installed.json', report)
        log = (SERVERS['dinklepack'] / 'Logs/Server.log').read_text(encoding='utf-8', errors='replace')
        (ROOT / 'Reports/Startup.log').write_text(log, encoding='utf-8', newline='\n')
        print('PASS: native data, world migration, server build and AtlasLoot published; PID', pid, flush=True)


if __name__ == '__main__':
    main()
