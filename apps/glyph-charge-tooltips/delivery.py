"""Publish text-only glyph descriptions after verifying existing core/addon charge behavior."""
from contextlib import ExitStack
from pathlib import Path
import argparse
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Glyph_Charge_Tooltips_20261017')
sys.path.insert(0, str(REPO / 'apps/glyph-mage-repairs'))
from glyph_common import (Archive, CLIENTS, EDITOR, SERVERS, digest, load, module, query,
                          save, sha, spell_rows)

GLYPHS = {
    56824: (56869, 'Aimed Shot', 'Charges spent on Aimed Shot recover ${$56824m1/-1000} sec. faster. '
            'Aimed Shot and Multi-Shot share charges, and each spent charge recovers independently.'),
    56836: (56882, 'Multi-Shot', 'Charges spent on Multi-Shot recover ${$56836m1/-1000} sec. faster. '
            'Multi-Shot and Aimed Shot share charges, and each spent charge recovers independently.'),
    55452: (55561, 'Elemental Mastery', 'Charges spent on Elemental Mastery recover ${$55452m1/-1000} sec. faster. '
            "Elemental Mastery and Nature's Swiftness share charges, and each spent charge recovers independently. "
            "This glyph does not shorten recovery for Nature's Swiftness uses."),
}
TEXTS = {sid: text for glyph, (application, _, text) in GLYPHS.items() for sid in (glyph, application)}


def patch(raw):
    rows = spell_rows(raw)
    end = 20 + len(rows) * 936
    strings, records, changed = bytearray(raw[end:]), bytearray(raw[:end]), []
    for sid, text in TEXTS.items():
        offset, row = rows[sid]
        old = raw[end + row[170]:raw.index(0, end + row[170])].decode('utf-8')
        assert 'cooldown' in old.lower() or old == text, ('Unexpected existing description', sid, old)
        value = text.encode('utf-8') + b'\0'
        at = strings.find(value)
        if at < 0:
            at = len(strings)
            strings.extend(value)
        struct.pack_into('<I', records, offset + 170 * 4, at)
        if old != text:
            changed.append(dict(spell=sid, before=old, after=text))
    struct.pack_into('<I', records, 16, len(strings))
    output = bytes(records + strings)
    check = spell_rows(output)
    restored = bytearray(output[:end])
    for sid in TEXTS:
        offset, row = rows[sid]
        struct.pack_into('<I', restored, offset + 170 * 4, row[170])
        position = end + check[sid][1][170]
        assert output[position:output.index(0, position)].decode('utf-8') == TEXTS[sid]
    restored[16:20] = raw[16:20]
    assert bytes(restored) == raw[:end]
    assert output[end:end + len(raw[end:])] == raw[end:]
    return output, dict(changed=changed, records=len(rows), only_six_enus_description_pointers=True,
                        original_strings_exact=True, all_numeric_spell_fields_exact=True)


def prepare():
    assert not (ROOT / 'Plan.json').exists(), 'Preserve the existing plan and preimages'
    publisher = module('glyph_charge_prepare_leases', 'apps/world-discoveries/deploy.py')
    ids = ','.join(map(str, TEXTS))
    overrides = query('SELECT * FROM spell_dbc WHERE ID IN (' + ids + ')')
    assert not overrides, 'Review pre-existing overrides before editing descriptions'
    save(ROOT / 'Before/Overrides.json', overrides)
    save(ROOT / 'Before/Charges.json', dict(definitions=query('SELECT * FROM spell_charge_cooldowns'),
                                          links=query('SELECT * FROM spell_charge_cooldown_links')))
    plan = dict(archives=[], files=[])
    with publisher.lease('client-archive-write.lock'), publisher.lease('server-dbc-write.lock'):
        for label, root in CLIENTS.items():
            path, member = root / 'Data/Patch-I.mpq', 'DBFilesClient\\Spell.dbc'
            with Archive(path) as archive:
                raw = archive.read(member)
            output, proof = patch(raw)
            assert len(proof['changed']) == 6
            backup, candidate = ROOT / 'Rollback/Archives' / label / 'Spell.dbc', \
                ROOT / 'Payload/Archives' / label / 'Spell.dbc'
            for target, data in ((backup, raw), (candidate, output)):
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            plan['archives'].append(dict(key=label, target=str(path),
                stamp=[path.stat().st_size, path.stat().st_mtime_ns],
                entries=[dict(member=member, path=str(candidate), backup=str(backup),
                              before=sha(raw), after=sha(output), proof=proof)]))
        targets = [(label, root / 'Data/dbc/Spell.dbc') for label, root in SERVERS.items()]
        targets += [('editor_' + str(index), EDITOR / relative) for index, relative in enumerate(
            ('WoW Spell Editor/DBC_335_wotlk/Spell.dbc', 'Export/Spell.dbc'))]
        for label, target in targets:
            raw = target.read_bytes()
            output, proof = patch(raw)
            assert len(proof['changed']) == 6
            backup, candidate = ROOT / 'Rollback/Files' / label / 'Spell.dbc', \
                ROOT / 'Payload/Files' / label / 'Spell.dbc'
            for path, data in ((backup, raw), (candidate, output)):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            plan['files'].append(dict(target=str(target), backup=str(backup), staged=str(candidate),
                                      before=sha(raw), after=sha(output), proof=proof))
    save(ROOT / 'Plan.json', plan)
    print('Prepared six descriptions in three client members, three server DBCs and two editor DBCs', flush=True)


def deploy():
    assert not (ROOT / 'Reports/Installed.json').exists(), 'Inspect the existing delivery receipt'
    for name in ('Native_hunter.json', 'Native_shaman.json'):
        report = load(ROOT / 'Reports' / name)
        assert report['passed'] and report['cleanup_complete']
    assert load(ROOT / 'Reports/Addon_Glyph_Display.json')['passed']
    plan = load(ROOT / 'Plan.json')
    publisher = module('glyph_charge_publisher', 'apps/world-discoveries/deploy.py')
    server = module('glyph_charge_server', 'apps/glyph-death-strike/deploy_server.py')
    server.ROOT = ROOT
    files, protected = list(plan['files']), []
    with ExitStack() as locks:
        for name in ('server-publish', 'server-publish.lock', 'server-dbc-write', 'server-dbc-write.lock',
                     'client-archive-write', 'client-archive-write.lock'):
            locks.enter_context(publisher.lease(name))
        processes = server.processes()
        world = [p for p in processes if p['Name'] == 'worldserver.exe']
        assert len(world) <= 1
        if world:
            assert Path(world[0]['ExecutablePath']) == SERVERS['dinklepack'] / 'worldserver.exe'
        assert server.powershell('@(Get-Process Wow,WarcraftXLHost -ErrorAction SilentlyContinue).Count') == '0'
        assert not query("SELECT id FROM acore_auth.account WHERE username IN "
                         "('CLASSFIX320261012','CLASSFIX720261012','RNDBOTCLASSFIX620261012')")
        for root in SERVERS.values():
            for path in [root / 'worldserver.exe', root / 'worldserver.pdb', root / 'authserver.exe',
                         *list((root / 'configs').rglob('*.conf')), *list((root / 'Data/dbc').glob('*.dbc'))]:
                if path.exists() and path.name != 'Spell.dbc':
                    protected.append(dict(path=str(path), sha256=digest(path)))
            for source in sorted(Path(__file__).parent.iterdir()):
                if not source.is_file():
                    continue
                target = root / 'Source/AzerothCore' / source.relative_to(REPO)
                assert not target.exists(), ('New source mirror path already exists', target)
                candidate = ROOT / 'Payload/Source' / source.name
                candidate.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, candidate)
                files.append(dict(target=str(target), backup=None, staged=str(candidate),
                                  before=None, after=digest(candidate)))
        for root in CLIENTS.values():
            for name in ('SpellChargeCooldowns.lua', 'SpellChargeCooldowns.toc'):
                path = root / 'Interface/AddOns/SpellChargeCooldowns' / name
                protected.append(dict(path=str(path), sha256=digest(path)))
        for row in plan['archives']:
            path = Path(row['target'])
            assert [path.stat().st_size, path.stat().st_mtime_ns] == row['stamp'], ('Archive drift', path)
            publisher.exclusive(path)
            for entry in row['entries']:
                assert digest(entry['backup']) == entry['before'] and digest(entry['path']) == entry['after']
        for row in files:
            path = Path(row['target'])
            assert (digest(path) if path.exists() else None) == row['before'], ('Destination drift', path)
            assert digest(row['staged']) == row['after']
            if row['backup']:
                assert digest(row['backup']) == row['before']
        save(ROOT / 'Rollback/Delivery.json', dict(files=files, archives=plan['archives'], protected=protected,
                                                  processes=processes))
        print('Rollback/preflight verified; requiring a normal shutdown before the DBC update', flush=True)
        if world:
            # The normal command/countdown also handles an inherited Windows Ctrl+C ignore flag.
            server.stop(world[0]['ProcessId'], occupied=True)
        else:
            log = (SERVERS['dinklepack'] / 'Logs/Server.log').read_text(encoding='utf-8', errors='replace')[-15000:]
            assert "All connections on DatabasePool 'acore_world' closed." in log, 'Unverified prior shutdown'
            (ROOT / 'Reports/Shutdown.log').write_text(log, encoding='utf-8', newline='\n')
        publisher.idle()
        for row in plan['archives']:
            publisher.archive(ROOT, row)
            save(ROOT / 'Reports/Archive_Progress.json', plan['archives'])
        for row in files:
            path = Path(row['target'])
            assert (digest(path) if path.exists() else None) == row['before'], path
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_name(path.name + '.glyph-tooltip-stage')
            assert not temporary.exists(), temporary
            shutil.copy2(row['staged'], temporary)
            assert digest(temporary) == row['after']
            os.replace(temporary, path)
            assert digest(path) == row['after']
        for row in protected:
            assert digest(row['path']) == row['sha256'], row['path']
        report = dict(installed=True, runtime_ready=False, files=files, archives=plan['archives'],
                      protected=protected, text_only=True, rebuilt=False)
        save(ROOT / 'Reports/Installed.json', report)
        pid = int(server.powershell(
            r"$glyphTooltipProcess = Start-Process -FilePath 'F:\Desktop\Dinklepack\worldserver.exe' "
            r"-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\Desktop\Dinklepack' "
            "-WindowStyle Hidden -PassThru; $glyphTooltipProcess.Id"))
        report['pid'] = pid
        save(ROOT / 'Reports/Installed.json', report)
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            current = server.processes()
            assert any(p['ProcessId'] == pid for p in current), 'Worldserver exited during startup'
            try:
                with socket.create_connection(('127.0.0.1', 8085), timeout=1):
                    break
            except OSError:
                time.sleep(2)
        else:
            raise AssertionError('Worldserver startup timed out')
        port = json.loads(server.powershell('Get-NetTCPConnection -LocalPort 8085 -State Listen | '
                                           'Select-Object OwningProcess | ConvertTo-Json -Compress'))
        assert (port[0] if isinstance(port, list) else port)['OwningProcess'] == pid
        assert [p for p in current if p['Name'] == 'authserver.exe'] == \
            [p for p in processes if p['Name'] == 'authserver.exe']
        report.update(runtime_ready=True, port8085_owned=True, authserver_unchanged=True)
        save(ROOT / 'Reports/Installed.json', report)
        log = (SERVERS['dinklepack'] / 'Logs/Server.log').read_text(encoding='utf-8', errors='replace')[-40000:]
        (ROOT / 'Reports/Startup.log').write_text(log, encoding='utf-8', newline='\n')
        print('PASS: tooltip data/source mirrors published; unchanged server build is ready as PID', pid, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('prepare', 'deploy'))
    globals()[parser.parse_args().action]()
