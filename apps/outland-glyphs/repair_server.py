"""Publish a verified code-only forward repair without rewriting any native data or SQL."""
from contextlib import ExitStack
from pathlib import Path
import os
import shutil
import socket
import time

from catalog import REPO, ROOT
from delivery import SOURCES
from glyph_common import SERVERS, digest, load, module, save


def main():
    build = load(ROOT / 'Build/Receipt.json')
    assert build['passed'] and build['source_unchanged']
    for source in load(build['inputs'])['files']:
        assert digest(source['path']) == source['sha256'], source['path']
    installed = load(ROOT / 'Reports/Installed.json')
    previous = {row['target']: row for row in installed['files']}
    repairs = ROOT / 'RuntimeRepairs'
    if repairs.exists():
        for folder in sorted(repairs.iterdir(), key=lambda p: int(p.name)):
            if (folder / 'Installed.json').exists():
                previous.update({row['target']: row for row in load(folder / 'Installed.json')['files']})
    publisher = module('outland_repair_publisher', 'apps/world-discoveries/deploy.py')
    server = module('outland_repair_server', 'apps/glyph-death-strike/deploy_server.py')
    server.ROOT = ROOT
    destination = ROOT / 'RuntimeRepairs'
    revision = destination / str(len(list(destination.iterdir())) + 1 if destination.exists() else 1)
    revision.mkdir(parents=True)
    files, protected = [], []

    def stage(target, data):
        before = digest(target) if target.exists() else None
        after_path = revision / ('After/' + str(len(files)))
        before_path = revision / ('Before/' + str(len(files))) if before else None
        for path in (after_path, before_path):
            if path:
                path.parent.mkdir(parents=True, exist_ok=True)
        after_path.write_bytes(data)
        if before_path:
            shutil.copy2(target, before_path)
            assert digest(before_path) == before
        files.append(dict(target=str(target), before=before, after=digest(after_path),
                          staged=str(after_path), backup=str(before_path) if before_path else None))

    with ExitStack() as stack:
        for name in ('server-publish', 'server-publish.lock'):
            stack.enter_context(publisher.lease(name))
        processes = server.processes()
        worlds = [p for p in processes if p['Name'] == 'worldserver.exe']
        assert len(worlds) <= 1
        for world in worlds:
            assert Path(world['ExecutablePath']) == SERVERS['dinklepack'] / 'worldserver.exe'
        for root in SERVERS.values():
            for path in [root / 'authserver.exe', *list((root / 'configs').rglob('*.conf')),
                         *list((root / 'Data/dbc').glob('*.dbc'))]:
                if path.exists():
                    protected.append(dict(path=str(path), sha256=digest(path)))
            for suffix, product in build['products'].items():
                assert digest(product['path']) == product['sha256']
                stage(root / ('worldserver.' + suffix), Path(product['path']).read_bytes())
            for relative in SOURCES:
                target = root / 'Source/AzerothCore' / relative
                row = previous[str(target)]
                assert digest(target) == row['after'], ('Concurrent portable source change', target)
                # Portable preimages already contain the first scoped merge. Rebase only its owned delta.
                primary_before = Path(row['staged']).read_bytes()
                current = (REPO / relative).read_bytes()
                if primary_before != current:
                    stage(target, current)
            for path in sorted((REPO / 'apps/outland-glyphs').rglob('*')):
                if path.is_file() and '__pycache__' not in path.parts:
                    target = root / 'Source/AzerothCore' / path.relative_to(REPO)
                    if not target.exists() or digest(path) != digest(target):
                        stage(target, path.read_bytes())
        old_errors = SERVERS['dinklepack'] / 'Logs/Errors.log'
        if old_errors.exists():
            shutil.copy2(old_errors, revision / 'Errors_Before.log')
        save(revision / 'Plan.json', dict(files=files, build=build, protected=protected, processes=processes))
        if worlds:
            server.stop(worlds[0]['ProcessId'], occupied=True)
        for row in files:
            target = Path(row['target'])
            assert (digest(target) if target.exists() else None) == row['before'], target
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.outland-repair')
            assert not temporary.exists(), temporary
            shutil.copy2(row['staged'], temporary)
            os.replace(temporary, target)
            assert digest(target) == row['after'], target
        for row in protected:
            assert digest(row['path']) == row['sha256'], row['path']
        pid = int(server.powershell(
            r"$outlandWorld = Start-Process -FilePath 'F:\Desktop\Dinklepack\worldserver.exe' "
            r"-ArgumentList @('-c','configs/worldserver.conf') -WorkingDirectory 'F:\Desktop\Dinklepack' "
            '-WindowStyle Hidden -PassThru; $outlandWorld.Id'))
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            assert any(p['ProcessId'] == pid for p in server.processes()), 'Repaired worldserver exited'
            try:
                with socket.create_connection(('127.0.0.1', 8085), timeout=1):
                    break
            except OSError:
                time.sleep(2)
        else:
            raise AssertionError('Repaired worldserver readiness timed out')
        errors = old_errors.read_text(encoding='utf-8', errors='replace')
        (revision / 'Errors_After.log').write_text(errors, encoding='utf-8', newline='\n')
        assert 'spell_outland_' not in errors, 'Glyph startup script validation failed'
        save(revision / 'Installed.json', dict(passed=True, pid=pid, build=build, files=files,
             unchanged_data_and_configs=protected, resumed_after_native_test_crash=not worlds))
        print('PASS: code-only repair installed and server ready, PID', pid, flush=True)


if __name__ == '__main__':
    main()
