"""Build, publish and verify the authorized existing Glyph of Envenom repair."""
from contextlib import ExitStack
from pathlib import Path
import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import time

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / 'apps/glyph-mage-repairs'))
from glyph_common import Archive, CLIENTS, EDITOR, SERVERS, digest, load, module, query, save, sha
from native_io import DBC

ROOT = Path(r'G:\Codex_Workspace\DeploymentArtifacts\Envenom_Glyph_20261017')
SOURCE = Path('src/server/game/Spells/SpellEffects.cpp')


def build():
    recipe = module('envenom_build_recipe', 'apps/glyph-death-strike/build_server.py')
    recipe.ROOT = ROOT
    recipe.main()


def clients():
    result = []
    for label, root in CLIENTS.items():
        path = root / 'Data/Patch-I.mpq'
        entry = dict(label=label, path=str(path), stamp=[path.stat().st_size, path.stat().st_mtime_ns], members={})
        with Archive(path) as archive:
            for name in ('Spell', 'GlyphProperties'):
                raw = archive.read('DBFilesClient\\' + name + '.dbc')
                entry['members'][name] = sha(raw)
                rows = DBC(name, raw).rows
                if name == 'Spell':
                    assert rows[64199]['EffectAura[0]'] == 4
                    assert 'no longer consumes Deadly Poison' in rows[64199]['Description_Lang[0]']
                    assert rows[64200]['EffectMiscValue[0]'] == 791
                else:
                    assert rows[791]['SpellID'] == 64199
        result.append(entry)
    return result


def deploy():
    assert not (ROOT / 'Reports/Installed.json').exists(), 'Inspect the existing delivery receipt first'
    receipt = load(ROOT / 'Build/Receipt.json')
    baseline = load(ROOT / 'Reports/Native_Envenom_before.json')
    assert receipt['passed'] and receipt['source_unchanged'] and baseline['passed'] and baseline['cleanup_complete']
    for entry in load(receipt['inputs'])['files']:
        assert digest(entry['path']) == entry['sha256'], ('Build input changed', entry['path'])
    assert not query('SELECT ID FROM spell_dbc WHERE ID=64199')
    publisher = module('envenom_publish_leases', 'apps/world-discoveries/deploy.py')
    server = module('envenom_server_runtime', 'apps/glyph-death-strike/deploy_server.py')
    server.ROOT = ROOT
    protected, files = [], []

    def stage(target, source):
        prior = digest(target) if target.exists() else None
        backup = ROOT / 'Rollback/Objects' / prior if prior else None
        if backup:
            backup.parent.mkdir(parents=True, exist_ok=True)
            if not backup.exists():
                shutil.copy2(target, backup)
            assert digest(backup) == prior
        candidate = ROOT / 'Payload' / str(len(files))
        candidate.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, candidate)
        files.append(dict(target=str(target), before=prior, after=digest(candidate),
                          backup=str(backup) if backup else None, staged=str(candidate)))

    with ExitStack() as locks:
        for name in ('server-publish', 'server-publish.lock', 'server-dbc-write', 'server-dbc-write.lock',
                     'client-archive-write', 'client-archive-write.lock'):
            locks.enter_context(publisher.lease(name))
        processes = server.processes()
        world = [p for p in processes if p['Name'] == 'worldserver.exe']
        assert len(world) == 1 and Path(world[0]['ExecutablePath']) == SERVERS['dinklepack'] / 'worldserver.exe'
        assert not query("SELECT id FROM acore_auth.account WHERE username IN "
                         "('CLASSFIX420261012','CLASSFIX820261012')"), 'Native fixture remains active'
        occupied = int(query('SELECT COUNT(*) AS n FROM acore_characters.characters WHERE online=1')[0]['n'])
        client_before = clients()
        for root in SERVERS.values():
            for path in [root / 'authserver.exe', *list((root / 'configs').rglob('*.conf')),
                         *list((root / 'Data/dbc').glob('*.dbc'))]:
                if path.exists():
                    protected.append(dict(path=str(path), sha256=digest(path)))
            for suffix, product in receipt['products'].items():
                assert digest(product['path']) == product['sha256']
                stage(root / ('worldserver.' + suffix), Path(product['path']))
            target = root / 'Source/AzerothCore' / SOURCE
            assert target.read_bytes() == (ROOT / 'Before/SpellEffects.cpp').read_bytes(), ('Mirror drift', target)
            stage(target, REPO / SOURCE)
            for source in sorted(Path(__file__).parent.iterdir()):
                if source.is_file():
                    target = root / 'Source/AzerothCore' / source.relative_to(REPO)
                    assert not target.exists(), ('Existing new application path', target)
                    stage(target, source)
        for relative in ('WoW Spell Editor/DBC_335_wotlk/Spell.dbc', 'Export/Spell.dbc'):
            path = EDITOR / relative
            protected.append(dict(path=str(path), sha256=digest(path)))
        save(ROOT / 'Rollback/Delivery.json', dict(files=files, protected=protected, clients=client_before,
                                                  processes=processes, build=receipt))
        for entry in files:
            path = Path(entry['target'])
            assert (digest(path) if path.exists() else None) == entry['before'], path
            assert digest(entry['staged']) == entry['after']
        print('Rollback preimages and all three client glyph definitions verified; stopping normally', flush=True)
        server.stop(world[0]['ProcessId'], occupied=occupied > 0)
        for entry in files:
            target = Path(entry['target'])
            assert (digest(target) if target.exists() else None) == entry['before'], target
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.envenom-stage')
            assert not temporary.exists(), temporary
            shutil.copy2(entry['staged'], temporary)
            assert digest(temporary) == entry['after']
            os.replace(temporary, target)
            assert digest(target) == entry['after']
        for entry in protected:
            assert digest(entry['path']) == entry['sha256'], entry['path']
        assert clients() == client_before, 'Client glyph data or archives changed'
        report = dict(installed=True, runtime_ready=False, files=files, protected=protected,
                      clients=client_before, build=receipt, no_dbc_or_sql_changes=True)
        save(ROOT / 'Reports/Installed.json', report)
        pid = int(server.powershell(
            r"$envenomProcess = Start-Process -FilePath 'F:\Desktop\Dinklepack\worldserver.exe' "
            r"-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\Desktop\Dinklepack' "
            "-WindowStyle Hidden -PassThru; $envenomProcess.Id"))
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
        print('PASS: three server builds/source mirrors installed; normal server ready as PID', pid, flush=True)


def verify():
    installed = load(ROOT / 'Reports/Installed.json')
    assert installed['runtime_ready']
    for name in ('Native_Envenom_after.json', 'Native_Mage_after.json'):
        native = load(ROOT / 'Reports' / name)
        assert native['passed'] and native['cleanup_complete'], name
    for entry in installed['files']:
        assert digest(entry['target']) == entry['after'], entry['target']
    for entry in installed['protected']:
        assert digest(entry['path']) == entry['sha256'], entry['path']
    assert clients() == installed['clients']
    assert not query("SELECT id FROM acore_auth.account WHERE username IN "
                     "('CLASSFIX420261012','CLASSFIX820261012')")
    assert not query('SELECT ID FROM spell_dbc WHERE ID=64199')
    for entry in load(installed['build']['inputs'])['files']:
        assert digest(entry['path']) == entry['sha256']
    subprocess.run(['git', 'diff', '--check'], cwd=REPO, check=True)
    result = dict(passed=True, installed=str(ROOT / 'Reports/Installed.json'),
                  native_envenom=str(ROOT / 'Reports/Native_Envenom_after.json'),
                  native_mage=str(ROOT / 'Reports/Native_Mage_after.json'),
                  exe_sha256=installed['build']['products']['exe']['sha256'],
                  protected_files=len(installed['protected']), clients_verified=3,
                  client_dbc_edits_required=False, no_new_glyphs=True, no_sql_changes=True,
                  rendered_client_tested=False)
    save(ROOT / 'Reports/Final.json', result)
    print('PASS: native combat, build/source readbacks, clients and cleanup verified', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('build', 'deploy', 'verify'))
    globals()[parser.parse_args().action]()
