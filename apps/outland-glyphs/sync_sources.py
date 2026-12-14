"""Publish final test/documentation sources without changing the running server or native data."""
from contextlib import ExitStack
from pathlib import Path
import os
import shutil

from catalog import REPO, ROOT
from delivery import SOURCES
from glyph_common import SERVERS, digest, load, module, save


def main():
    receipts = [ROOT / 'Reports/Installed.json']
    for family in ('RuntimeRepairs', 'SourceSync'):
        directory = ROOT / family
        if directory.exists():
            for revision in sorted(directory.iterdir(), key=lambda path: int(path.name)):
                if (revision / 'Installed.json').exists():
                    receipts.append(revision / 'Installed.json')
    previous = {}
    # Code repairs and source-only syncs can alternate; use their actual publication order.
    for receipt in sorted(receipts, key=lambda path: path.stat().st_mtime_ns):
        previous.update({row['target']: row for row in load(receipt)['files']})
    directory = ROOT / 'SourceSync'
    destination = directory / str(len(list(directory.iterdir())) + 1 if directory.exists() else 1)
    destination.mkdir(parents=True)
    publisher = module('outland_source_sync_leases', 'apps/world-discoveries/deploy.py')
    files = []
    with ExitStack() as stack:
        for name in ('server-publish', 'server-publish.lock'):
            stack.enter_context(publisher.lease(name))
        for root in SERVERS.values():
            for relative in SOURCES:
                assert (root / 'Source/AzerothCore' / relative).read_bytes() == (REPO / relative).read_bytes()
            for source in sorted((REPO / 'apps/outland-glyphs').rglob('*')):
                if not source.is_file() or '__pycache__' in source.parts:
                    continue
                target = root / 'Source/AzerothCore' / source.relative_to(REPO)
                before = digest(target) if target.exists() else None
                if before == digest(source):
                    continue
                expected = previous.get(str(target))
                assert before == (expected['after'] if expected else None), ('Concurrent source change', target)
                backup = destination / ('Before/' + str(len(files))) if before else None
                staged = destination / ('After/' + str(len(files)))
                staged.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, staged)
                if backup:
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(target, backup)
                    assert digest(backup) == before
                files.append(dict(target=str(target), before=before, after=digest(staged),
                                  staged=str(staged), backup=str(backup) if backup else None))
        save(destination / 'Plan.json', dict(files=files))
        for row in files:
            target = Path(row['target'])
            assert (digest(target) if target.exists() else None) == row['before']
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(target.name + '.outland-source-sync')
            assert not temporary.exists()
            shutil.copy2(row['staged'], temporary)
            os.replace(temporary, target)
            assert digest(target) == row['after']
        save(destination / 'Installed.json', dict(passed=True, files=files, running_server_untouched=True))
    print('PASS: final scoped sources synchronized to all three server distributions')


if __name__ == '__main__':
    main()
